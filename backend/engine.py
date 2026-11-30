"""Booking dialogue. Embeddings only *propose*; every slot is validated here by rules and data."""
import math, random, re, time
from dataclasses import dataclass, field
from datetime import timedelta
from trains import SampleProvider, now_ist
from matcher import normalize

T = {  # reply templates: en / hi (Devanagari) / hn (Hinglish)
 "ask_type": ("Which ticket do you need: unreserved or platform?", "आपको कौन सा टिकट चाहिए: अनारक्षित या प्लेटफॉर्म?", "Aapko kaun sa ticket chahiye: unreserved ya platform?"),
 "ask_dest": ("Where do you want to travel to?", "आप कहाँ जाना चाहते हैं?", "Aap kahan jana chahte hain?"),
 "ask_source": ("Which station are you starting from?", "आप किस स्टेशन से यात्रा शुरू करेंगे?", "Aap kis station se start karenge?"),
 "ask_station": ("Which station is the platform ticket for?", "प्लेटफॉर्म टिकट किस स्टेशन के लिए चाहिए?", "Platform ticket kis station ke liye chahiye?"),
 "ask_pax": ("How many passengers?", "कितने यात्री हैं?", "Kitne passengers hain?"),
 "ask_which": ("Is {a} your starting station or your destination?", "क्या {a} आपका शुरुआती स्टेशन है या मंज़िल?", "Kya {a} aapka source hai ya destination?"),
 "one": ("I couldn't confirm your {slot}. Did you say {a}?", "मैं आपका {slot} पक्का नहीं कर पाया। क्या आपने {a} कहा?", "Main aapka {slot} confirm nahi kar paya. Kya aap {a} keh rahe hain?"),
 "many": ("I found several matches for your {slot}: {a}. Which one do you mean?", "आपके {slot} के लिए कई स्टेशन मिले: {a}। आप कौन सा कह रहे हैं?", "Aapke {slot} ke liye kai stations mile: {a}. Aap kaun sa keh rahe hain?"),
 "repeat": ("Sorry, I didn't catch that. Please say it again.", "माफ़ कीजिए, मैं समझ नहीं पाया। कृपया फिर से बोलिए।", "Sorry, main samajh nahi paya. Please dobara boliye."),
 "same": ("Start and destination are both {a}. Please choose a different destination.", "शुरुआती स्टेशन और मंज़िल दोनों {a} हैं। कृपया दूसरी मंज़िल बताइए।", "Source aur destination dono {a} hain. Dusri destination batayein."),
 "noroute": ("There is no direct train service from {a} to {b} in my data. Please choose another destination.", "{a} से {b} के लिए सीधी सेवा नहीं मिली। कृपया दूसरी मंज़िल बताइए।", "{a} se {b} ke liye direct service nahi mili. Dusri destination batayein."),
 "badpax": ("I can book 1 to 6 passengers at a time. How many?", "एक बार में 1 से 6 यात्री बुक हो सकते हैं। कितने यात्री?", "Ek baar mein 1 se 6 passengers book ho sakte hain. Kitne?"),
 "summary": ("{type} ticket, {route}, {n} passenger(s), fare ₹{fare}. Shall I confirm?", "{type} टिकट, {route}, {n} यात्री, किराया ₹{fare}। क्या कन्फर्म करूँ?", "{type} ticket, {route}, {n} passenger(s), kiraya ₹{fare}. Confirm karun?"),
 "done": ("Booked (simulated). Ticket {tid}. No real payment was made.", "बुकिंग हो गई (सिमुलेशन)। टिकट {tid}। कोई असली भुगतान नहीं हुआ।", "Booking ho gayi (simulated). Ticket {tid}. Koi real payment nahi hua."),
 "reject": ("Okay, I won't confirm. What should I change?", "ठीक है, मैं कन्फर्म नहीं करूँगा। क्या बदलना है?", "Theek hai, confirm nahi karunga. Kya badalna hai?"),
 "cancel": ("Booking cancelled.", "बुकिंग रद्द कर दी गई।", "Booking cancel ho gayi."),
 "restart": ("Starting over. Where would you like to go?", "फिर से शुरू करते हैं। आप कहाँ जाना चाहते हैं?", "Phir se shuru karte hain. Aap kahan jana chahte hain?"),
 "pause": ("Paused. Say anything when you are ready.", "रुका हुआ हूँ। तैयार होने पर कुछ भी बोलिए।", "Ruka hua hoon. Ready hone par kuch bhi boliye."),
 "fare": ("The fare is ₹{fare} for {n} passenger(s).", "{n} यात्री के लिए किराया ₹{fare} है।", "{n} passenger(s) ka kiraya ₹{fare} hai."),
 "status": ("So far: {slots}.", "अब तक: {slots}।", "Ab tak: {slots}."),
 "nothing": ("There is nothing to repeat yet.", "दोहराने के लिए अभी कुछ नहीं है।", "Dohrane ke liye abhi kuch nahi hai."),
 "noconf": ("There is nothing to confirm yet.", "कन्फर्म करने के लिए अभी कुछ नहीं है।", "Confirm karne ke liye abhi kuch nahi hai."),
 "changed": ("Updated {slot} to {a}.", "{slot} बदलकर {a} कर दिया।", "{slot} badal kar {a} kar diya."),
}
SLOT_NAMES = {"destination": ("destination", "मंज़िल", "destination"), "source": ("starting station", "शुरुआती स्टेशन", "source station")}
TYPE_NAMES = {"unreserved": ("Unreserved", "अनारक्षित", "Unreserved"), "platform": ("Platform", "प्लेटफॉर्म", "Platform")}
LANGS = {"en": 0, "hi": 1, "hn": 2, "hinglish": 2}
NUMS = {"ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3, "char": 4, "four": 4, "paanch": 5, "panch": 5, "five": 5, "chhe": 6, "six": 6,
        "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6}
COUNT_RE = re.compile(r"(\d+|" + "|".join(NUMS) + r")\s*(?:ticket|tickets|log|logon|passenger|passengers|yatri|people|aadmi|seat|टिकट|लोग|यात्री)")
ORDINALS = {"pehla": 0, "pehle": 0, "first": 0, "पहला": 0, "doosra": 1, "dusra": 1, "second": 1, "दूसरा": 1, "teesra": 2, "third": 2, "तीसरा": 2}
YES = {"haan", "han", "ha", "haa", "ji", "yes", "yeah", "yep", "ok", "okay", "theek", "sahi", "हाँ", "हां", "जी", "ठीक", "सही"}
NO = {"no", "nahi", "nahin", "nai", "na", "galat", "nope", "नहीं", "नही", "गलत"}
GENERIC = {"CANCEL_BOOKING", "RESTART_BOOKING", "PAUSE_CONVERSATION", "REPEAT_RESPONSE"}


@dataclass
class Session:
    slots: dict = field(default_factory=lambda: dict(ticket_type=None, source=None, destination=None, passengers=None))
    pending: dict | None = None      # {"slot":..., "codes":[...]} awaiting station clarification
    status: str = "collecting"       # collecting | confirming | confirmed | paused
    last_reply: str = ""
    ticket: dict | None = None
    kiosk: str = "NDLS"              # station where this kiosk stands: default boarding station / platform-ticket station

    def __post_init__(self):
        self.slots["source"] = self.kiosk

    def reset(self):
        self.__init__(kiosk=self.kiosk)


def _dist(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


class Engine:
    def __init__(self, matcher, provider=None):
        self.m = matcher
        self.prov = provider or SampleProvider()

    # -- helpers -------------------------------------------------------
    def _sn(self, code, L):
        s = self.m.stations[code]; return s["hi"] if L == 1 else s["name"]

    def _r(self, key, L, **kw):
        return T[key][L].format(**kw)

    def fare(self, sl):
        n = sl["passengers"] or 1
        if sl["ticket_type"] == "platform":
            return 10 * n
        d = _dist(self.m.stations[sl["source"]], self.m.stations[sl["destination"]])
        return max(10, int(d * 0.35) // 5 * 5) * n

    def _required(self, sl):
        return ["ticket_type", "source", "passengers"] if sl["ticket_type"] == "platform" else ["ticket_type", "destination", "source", "passengers"]

    # -- main entry ----------------------------------------------------
    def handle(self, s, raw, lang="hn"):
        t0 = time.perf_counter(); L = LANGS.get(lang, 2)
        norm = normalize(raw)
        ir = self.m.intent(norm)
        sts = self.m.stations_in(norm)
        key, text = self._decide(s, raw, norm, ir, sts, L)
        s.last_reply = text if key != "repeat" else s.last_reply
        return self._pack(s, raw, norm, ir, sts, key, text, L, t0)

    def _pack(self, s, raw, norm, ir, sts, key, text, L, t0):
        labels = {k: (self.m.stations[v]["name"] if k in ("source", "destination") and v else v) for k, v in s.slots.items()}
        pn = [self.m.stations[c]["name"] for c in s.pending["codes"]] if s.pending else []
        return dict(slot_labels=labels, pending_names=pn, transcript=raw, normalized=norm, intent=ir, stations=[{k: v for k, v in f.items() if k not in ("i", "j")} for f in sts],
                    reply=text, reply_key=key, lang=["en", "hi", "hn"][L], slots=dict(s.slots), status=s.status, pending=s.pending,
                    ticket=s.ticket, latency_ms=round((time.perf_counter() - t0) * 1000, 1), backend=self.m.emb.name, calibrated=self.m.cfg["calibrated"])

    def _yn(self, intent, toks, sts):
        """Embedding intent plus a lexical safety net: short yes/no words are too ambiguous for embeddings alone."""
        if (toks and toks[0] in NO) or intent == "REJECT_BOOKING":
            return "no"
        if intent == "CONFIRM_BOOKING" or (toks and toks[0] in YES and not sts and len(toks) <= 4):
            return "yes"
        return None

    def _ask_slot(self, s, slot, L):
        key = "ask_dest" if slot == "destination" else ("ask_station" if s.slots["ticket_type"] == "platform" else "ask_source")
        return key, self._r(key, L)

    def _decide(self, s, raw, norm, ir, sts, L):
        intent = ir["intent"]; toks = norm.split()
        if not norm:
            return "repeat", self._r("repeat", L)
        yn = self._yn(intent, toks, sts)
        if s.status == "confirmed" and intent not in ("REPEAT_RESPONSE", "ASK_STATUS"):
            s.reset()                                   # a new request after a finished booking starts fresh
        if s.status == "paused":
            s.status = "collecting"
        if intent == "CANCEL_BOOKING":
            s.reset(); return "cancel", self._r("cancel", L)
        if intent == "RESTART_BOOKING":
            s.reset(); return "restart", self._r("restart", L)
        if intent == "PAUSE_CONVERSATION":
            s.status = "paused"; return "pause", self._r("pause", L)
        if intent == "REPEAT_RESPONSE":
            return ("repeat", s.last_reply) if s.last_reply else ("nothing", self._r("nothing", L))
        if s.pending:
            res = self._resolve_pending(s, norm, yn, sts, L)
            if res:
                return res                                  # None means: pending dropped, process the utterance normally
        if intent == "ASK_STATUS":
            return "status", self._r("status", L, slots=self._slots_text(s, L))
        if intent == "ASK_FARE":
            return self._fare_reply(s, L)
        if s.status == "confirming":
            if yn == "yes":
                return self._finalize(s, L)
            if yn == "no" and not sts:
                s.status = "collecting"; return "reject", self._r("reject", L)
        elif yn == "yes":
            return "noconf", self._r("noconf", L) + " " + self._next_prompt(s, L)
        elif yn == "no" and not sts:
            return "reject", self._r("reject", L)
        changed = self._fill(s, norm, intent, sts, L)       # "no, Lucknow" = a correction: stations are still filled
        if isinstance(changed, tuple):
            return changed
        if not changed and not intent:
            return "repeat", self._r("repeat", L)
        return self._advance(s, L)

    # -- slot filling --------------------------------------------------
    def _fill(self, s, norm, intent, sts, L):
        sl, did, unresolved, used = s.slots, False, None, set()
        if intent == "BOOK_PLATFORM_TICKET" or (intent == "CHANGE_TICKET_TYPE" and re.search(r"platform|प्लेटफ", norm)):
            sl["ticket_type"], did = "platform", True
        elif intent == "BOOK_UNRESERVED_TICKET" or (intent == "CHANGE_TICKET_TYPE" and re.search(r"unreserved|general|jenral|अनारक्षित|सामान्य", norm)):
            sl["ticket_type"], did = "unreserved", True
        m = COUNT_RE.search(norm) or (re.search(r"\b(\d+|" + "|".join(NUMS) + r")\b", norm) if intent == "CHANGE_PASSENGER_COUNT" else None)
        if m:
            tok = m.group(1); sl["passengers"], did = int(tok) if tok.isdigit() else NUMS[tok], True
        for f in sts:
            slot = f["role"] or self._default_slot(s, intent)
            if slot is None:
                s.pending = None
                return "ask_which", self._r("ask_which", L, a=self._sn(f["codes"][0], L))
            if slot in used and not f["role"]:
                slot = "source" if slot == "destination" else "destination"
            used.add(slot)
            if f["status"] != "ok":                         # never silently pick a station
                unresolved = unresolved or (slot, f["codes"])
                continue
            old = sl[slot]; sl[slot] = f["codes"][0]; did = True
            if old and old != sl[slot]:
                s.status = "collecting"
        if unresolved:
            s.pending = dict(slot=unresolved[0], codes=unresolved[1], tries=0)
            return self._clarify(s, L)
        return did

    @staticmethod
    def _default_slot(s, intent):
        sl = s.slots
        if intent == "CHANGE_SOURCE" or intent == "BOOK_PLATFORM_TICKET" or sl["ticket_type"] == "platform":
            return "source"
        if intent == "CHANGE_DESTINATION" or not sl["destination"]:
            return "destination"
        return "source" if not sl["source"] else None

    def _clarify(self, s, L):
        p = s.pending; sn = SLOT_NAMES[p["slot"]][L]
        if len(p["codes"]) == 1:
            return "one", self._r("one", L, slot=sn, a=self._sn(p["codes"][0], L))
        return "many", self._r("many", L, slot=sn, a=", ".join(f"{i+1}) {self._sn(c, L)}" for i, c in enumerate(p["codes"])))

    def _resolve_pending(self, s, norm, yn, sts, L):
        p = s.pending; codes = p["codes"]; pick = None
        if yn == "yes" and len(codes) == 1:
            pick = codes[0]
        elif yn == "no":                                    # rejected the suggestion; never loop on it
            s.pending = None
            return None if sts else self._ask_slot(s, p["slot"], L)
        else:
            ords = [ORDINALS[w] for w in norm.split() if w in ORDINALS and ORDINALS[w] < len(codes)]
            if ords:
                pick = codes[ords[0]]
            else:
                hit = [f for f in self.m.stations_in(norm, restrict=set(codes)) if f["status"] == "ok"]
                if len(hit) == 1:
                    pick = hit[0]["codes"][0]
                elif sts and not any(c in codes for f in sts for c in f["codes"]):
                    s.pending = None; return None           # they named a different station: use it instead
        if not pick:
            p["tries"] = p.get("tries", 0) + 1
            if p["tries"] >= 3:                             # give up asking the same question
                s.pending = None; return self._ask_slot(s, p["slot"], L)
            return self._clarify(s, L)
        s.slots[p["slot"]] = pick; s.pending = None; s.status = "collecting"
        return self._advance(s, L)

    # -- kiosk taps (non-voice) -----------------------------------------
    def act(self, s, action, value, lang="hn"):
        L = LANGS.get(lang, 2); sl = s.slots; t0 = time.perf_counter()
        ir = dict(intent=None, status="none", score=0.0, margin=0.0, top=[], masked="")
        if action == "kiosk" and value in self.m.stations:
            s.kiosk = value; s.reset(); key, text = "ask_type", self._r("ask_type", L)
        elif action == "mode" and value in ("unreserved", "platform"):
            sl["ticket_type"] = value; s.status = "collecting"; key, text = self._advance(s, L)
        elif action == "pax" and str(value).isdigit():
            sl["passengers"] = int(value); key, text = self._advance(s, L)
        elif action == "pick" and s.pending and value in s.pending["codes"]:
            sl[s.pending["slot"]] = value; s.pending = None; key, text = self._advance(s, L)
        elif action == "station" and isinstance(value, dict) and value.get("code") in self.m.stations and value.get("slot") in ("source", "destination"):
            sl[value["slot"]] = value["code"]; key, text = self._advance(s, L)
        elif action == "confirm" and s.status == "confirming":
            key, text = self._finalize(s, L)
        elif action == "reject" and s.status == "confirming":
            s.status = "collecting"; key, text = "reject", self._r("reject", L)
        elif action == "cancel":
            s.reset(); key, text = "cancel", self._r("cancel", L)
        else:
            key, text = "repeat", self._r("repeat", L)
        s.last_reply = text
        return self._pack(s, f"[tap] {action}", "", ir, [], key, text, L, t0)

    # -- progress / validation ----------------------------------------
    def _next_prompt(self, s, L):
        sl = s.slots
        for k in self._required(sl):
            if not sl[k]:
                key = {"ticket_type": "ask_type", "destination": "ask_dest", "passengers": "ask_pax",
                       "source": "ask_station" if sl["ticket_type"] == "platform" else "ask_source"}[k]
                return self._r(key, L)
        return ""

    def _advance(self, s, L):
        sl = s.slots; s.status = "collecting"
        if sl["passengers"] is not None and not 1 <= sl["passengers"] <= 6:
            sl["passengers"] = None; return "badpax", self._r("badpax", L)
        if sl["ticket_type"] != "platform" and sl["source"] and sl["destination"]:
            a, b = sl["source"], sl["destination"]
            if a == b:
                sl["destination"] = None; return "same", self._r("same", L, a=self._sn(a, L))
            if not self.prov.route_exists(a, b):                      # rule-based validation, never similarity
                sl["destination"] = None; return "noroute", self._r("noroute", L, a=self._sn(a, L), b=self._sn(b, L))
        prompt = self._next_prompt(s, L)
        if prompt:
            key = [k for k in T if T[k][L] == prompt][0]
            return key, prompt
        s.status = "confirming"
        return "summary", self._r("summary", L, type=TYPE_NAMES[sl["ticket_type"]][L], route=self._route_text(sl, L), n=sl["passengers"], fare=self.fare(sl))

    def _route_text(self, sl, L):
        if sl["ticket_type"] == "platform":
            return self._sn(sl["source"], L)
        return f"{self._sn(sl['source'], L)} → {self._sn(sl['destination'], L)}"

    def _slots_text(self, s, L):
        sl = s.slots; parts = []
        if sl["ticket_type"]: parts.append(TYPE_NAMES[sl["ticket_type"]][L])
        if sl["source"]: parts.append(f"{SLOT_NAMES['source'][L]}: {self._sn(sl['source'], L)}")
        if sl["destination"]: parts.append(f"{SLOT_NAMES['destination'][L]}: {self._sn(sl['destination'], L)}")
        if sl["passengers"]: parts.append(f"{sl['passengers']} passenger(s)")
        return ", ".join(parts) or "—"

    def _fare_reply(self, s, L):
        sl = s.slots
        if self._next_prompt(s, L):
            return "ask", self._next_prompt(s, L)
        return "fare", self._r("fare", L, fare=self.fare(sl), n=sl["passengers"])

    def _finalize(self, s, L):
        sl = s.slots
        # re-validate everything right before the (simulated) payment
        if self._next_prompt(s, L) or (sl["ticket_type"] == "unreserved" and not self.prov.route_exists(sl["source"], sl["destination"])):
            return self._advance(s, L)
        now = now_ist(); plat = sl["ticket_type"] == "platform"
        s.ticket = dict(id="SIM" + "".join(random.choices("0123456789", k=9)), simulated=True, fare=self.fare(sl), **sl,
                        issued=now.strftime("%d-%m-%Y %H:%M"), valid=(now + timedelta(hours=2)).strftime("%d-%m-%Y %H:%M") if plat else "Journey on date of issue")
        s.status = "confirmed"
        return "done", self._r("done", L, tid=s.ticket["id"])
