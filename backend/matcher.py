"""Embedding index + semantic matching + confidence decisions (no booking logic here)."""
import hashlib, json, re, unicodedata
from pathlib import Path
import numpy as np
from data import INTENTS, STATIONS, BOOKING_INTENTS

HERE = Path(__file__).parent
DEFAULTS = {  # PROVISIONAL until `python eval.py --calibrate` writes config.json
 "e5": dict(intent_accept=0.85, intent_margin=0.015, station_floor=0.86, station_accept=0.92, station_margin=0.01, calibrated=False),
 "fallback": dict(intent_accept=0.45, intent_margin=0.03, station_floor=0.45, station_accept=0.70, station_margin=0.03, calibrated=False),
}
STOP = set("""mujhe mujhko main mai hum hai hain ho hoon jana jaana jaunga jaungi chahiye chahie chalna lena dena do de dijiye
karo kar kijiye banao book ticket tickets ka ki ke ko se tak liye ek teen char paanch panch log yatri nahi nahin haan ji
i me my we want to go travel from the a an for of need please station platform general unreserved kya kitna price fare
one two three four five six wala wali par pe mein aur or actually instead change make it is are and
मुझे मैं है हैं जाना टिकट चाहिए बुक करो का की के को से तक लिए एक दो तीन चार पांच स्टेशन""".split())
DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize(text):
    """Light normalisation; the caller keeps the raw transcript separately."""
    t = unicodedata.normalize("NFKC", text).lower().translate(DEV_DIGITS)
    t = "".join(c if (c.isalnum() or unicodedata.category(c).startswith("M") or c.isspace()) else " " for c in t)
    return re.sub(r"\s+", " ", t).strip()


ALIASES = {normalize(a) for st in STATIONS for a in st["aliases"] + [st["name"], st["hi"], st["city"]]}


def mask(norm):
    """Replace station names by a neutral word so intent matching sees the *sentence shape*, not the city."""
    toks, out, i = norm.split(), [], 0
    while i < len(toks):
        for n in (3, 2, 1):
            if i + n <= len(toks) and " ".join(toks[i:i + n]) in ALIASES:
                out.append("city"); i += n; break
        else:
            out.append(toks[i]); i += 1
    return " ".join(out)


def load_config(backend):
    cfg = dict(DEFAULTS[backend])
    p = HERE / "config.json"
    if p.exists():
        cfg.update(json.loads(p.read_text()).get(backend, {}))
    return cfg


class Matcher:
    def __init__(self, embedder, cache_dir=None):
        self.emb = embedder
        self.cfg = load_config(embedder.name)
        self.cache = Path(cache_dir or HERE / ".cache"); self.cache.mkdir(exist_ok=True)
        self.stations = {s["code"]: s for s in STATIONS}
        self.intent_rows = [(i, ex) for i, exs in INTENTS.items() for ex in exs]
        self.intent_mat = self._passages("intents-masked", [mask(normalize(e)) for _, e in self.intent_rows])
        self.alias_rows, seen = [], set()
        for s in STATIONS:
            for a in {normalize(x) for x in s["aliases"] + [s["name"], s["hi"], s["city"], s["code"]]}:
                self.alias_rows.append((s["code"], a))
        self.alias_mat = self._passages("stations", [a for _, a in self.alias_rows])

    def _passages(self, key, texts):
        """Embed reference text once (prefix 'passage: ') and cache on disk."""
        h = hashlib.sha1((self.emb.model_id + json.dumps(texts, ensure_ascii=False)).encode()).hexdigest()[:12]
        p = self.cache / f"{key}-{self.emb.name}-{h}.npy"
        if p.exists():
            return np.load(p)
        m = self.emb.encode(texts, "passage"); np.save(p, m)
        return m

    # ---- intents -------------------------------------------------------
    def intent(self, norm):
        if not norm:
            return dict(intent=None, status="none", score=0.0, margin=0.0, top=[])
        masked = mask(norm)
        sc = self.intent_mat @ self.emb.encode([masked], "query")[0]
        best = {}
        for (name, ex), s in zip(self.intent_rows, sc):
            if name not in best or s > best[name][0]:
                best[name] = (float(s), ex)
        top = sorted(((n, s, ex) for n, (s, ex) in best.items()), key=lambda x: -x[1])[:3]
        (n1, s1, _), (n2, s2, _) = top[0], top[1]
        # booking vs platform ticket may legitimately be close; the user confirms the summary anyway
        margin = 1.0 if {n1, n2} <= BOOKING_INTENTS else s1 - s2
        ok = s1 >= self.cfg["intent_accept"] and margin >= self.cfg["intent_margin"]
        status = "ok" if ok else ("ambiguous" if s1 >= self.cfg["intent_accept"] else "weak")
        return dict(intent=n1 if ok else None, best=n1, status=status, masked=masked, score=round(s1, 4), margin=round(margin, 4),
                    top=[dict(intent=n, score=round(s, 4), example=ex) for n, s, ex in top])

    # ---- stations ------------------------------------------------------
    def _candidates(self, texts, restrict=None):
        """Per text -> stations ranked by best alias score. Exact alias hit scores 1.0."""
        sims = self.alias_mat @ self.emb.encode(texts, "query").T
        res = []
        for k, t in enumerate(texts):
            per = {}
            for (code, alias), s in zip(self.alias_rows, sims[:, k]):
                if restrict and code not in restrict:
                    continue
                s = 1.0 if alias == t else float(s)
                if code not in per or s > per[code][0]:
                    per[code] = (s, alias)
            res.append(sorted(((c, s, a) for c, (s, a) in per.items()), key=lambda x: -x[1]))
        return res

    def resolve(self, ranked):
        """ranked -> status ok | ambiguous | weak | none (with candidate station codes)."""
        c = self.cfg
        if not ranked or ranked[0][1] < c["station_floor"]:
            return dict(status="none", codes=[])
        close = [x for x in ranked if ranked[0][1] - x[1] <= c["station_margin"]]
        cand = [dict(code=x[0], score=round(x[1], 4), alias=x[2]) for x in ranked[:4]]
        if len(close) > 1:
            return dict(status="ambiguous", codes=[x[0] for x in close[:4]], cands=cand)
        if ranked[0][1] >= c["station_accept"]:
            return dict(status="ok", codes=[ranked[0][0]], cands=cand)
        return dict(status="weak", codes=[ranked[0][0]], cands=cand)

    @staticmethod
    def _spans(toks):
        return [(i, j, " ".join(toks[i:j])) for i in range(len(toks)) for j in range(i + 1, min(i + 3, len(toks)) + 1)
                if not any(w in STOP or w.isdigit() for w in toks[i:j])]

    def max_span_score(self, norm):
        """Best raw station score over all spans, ignoring the floor (used to calibrate the floor)."""
        spans = self._spans(norm.split())
        return max((r[0][1] for r in self._candidates([x[2] for x in spans])), default=0.0) if spans else 0.0

    def stations_in(self, norm, restrict=None):
        """Find station mentions in an utterance. Returns non-overlapping spans, left to right."""
        toks = norm.split()
        spans = self._spans(toks)
        if not spans:
            return []
        ranked = self._candidates([s[2] for s in spans], restrict)
        found = []
        for (i, j, text), r in zip(spans, ranked):
            d = self.resolve(r)
            if d["status"] != "none":
                found.append(dict(i=i, j=j, span=text, top=r[0][1], **d))
        found.sort(key=lambda f: (-f["top"], -(f["j"] - f["i"])))
        chosen = []
        for f in found:
            if all(f["j"] <= c["i"] or f["i"] >= c["j"] for c in chosen):
                chosen.append(f)
        chosen.sort(key=lambda f: f["i"])
        for f in chosen:
            f["role"] = self._role(toks, f["i"], f["j"])
        return chosen

    @staticmethod
    def _role(toks, i, j):
        prev, nxt = (toks[i - 1] if i else ""), (toks[j] if j < len(toks) else "")
        if prev == "from" or nxt in ("se", "से", "to"):
            return "source"
        if prev in ("to", "for", "se", "से") or nxt in ("ko", "tak", "jana", "jaana", "ka", "ke", "ki", "को", "तक", "जाना", "का", "के"):
            return "destination"
        return None
