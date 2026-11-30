"""SAMPLE timetable + SIMULATED live status. This is NOT IRCTC / Where-Is-My-Train data.
To use real data, implement the same methods in a class backed by an authorised source and pass it to Engine(...)."""
import hashlib
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
def now_ist(): return datetime.now(IST)
def mod(dt): return dt.hour * 60 + dt.minute
def clock(m): return f"{(m // 60) % 24:02d}:{m % 60:02d}" + ("+1" if m >= 1440 else "")
def _hm(s): h, m = s.split(":"); return int(h) * 60 + int(m)

# (number, name, start, [(station, minutes_from_start, platform)])  -- return trains are generated
BASE = [
 ("12004", "Lucknow Shatabdi", "06:10", [("NDLS", 0, 3), ("CNB", 260, 1), ("LKO", 380, 2)]),
 ("12230", "Lucknow Mail", "22:10", [("NDLS", 0, 8), ("CNB", 330, 2), ("LKO", 505, 5)]),
 ("12033", "Lucknow Junction Intercity", "11:05", [("NDLS", 0, 9), ("CNB", 300, 3), ("LJN", 450, 2)]),
 ("12419", "Gomti Express", "15:00", [("DLI", 0, 2), ("CNB", 310, 4), ("LJN", 450, 1)]),
 ("12002", "Taj Express", "07:00", [("NZM", 0, 1), ("AGC", 135, 1)]),
 ("12957", "Jaipur Express", "19:40", [("NDLS", 0, 12), ("JP", 315, 1)]),
 ("12302", "Howrah Rajdhani", "16:55", [("NDLS", 0, 16), ("CNB", 290, 3), ("PRYJ", 450, 4), ("PNBE", 755, 9)]),
 ("12559", "Shiv Ganga Express", "18:35", [("NDLS", 0, 14), ("CNB", 335, 5), ("PRYJ", 545, 6), ("BSB", 705, 3)]),
 ("15203", "Lucknow Varanasi Express", "05:30", [("LKO", 0, 6), ("BSB", 360, 2)]),
 ("13019", "Prayagraj Fast Passenger", "06:00", [("LJN", 0, 3), ("PRYJ", 330, 1)]),
 ("12724", "Kanpur Agra Intercity", "07:15", [("CNB", 0, 6), ("AGC", 245, 2)]),
 ("12156", "Delhi Kanpur Intercity", "13:10", [("DLI", 0, 5), ("CNB", 350, 3)]),
]

def _build():
    out = []
    for no, name, start, stops in BASE:
        s0, total = _hm(start), stops[-1][1]
        out.append(dict(no=no, name=name, stops=[dict(code=c, t=s0 + o, plat=p) for c, o, p in stops]))
        r0 = (s0 + 600) % 1440                                   # generated return service
        out.append(dict(no=str(int(no) + 1), name=f"{name} (return)",
                        stops=[dict(code=c, t=r0 + total - o, plat=p) for c, o, p in reversed(stops)]))
    return out


class SampleProvider:
    sample = True
    def __init__(self): self.trains = _build()

    @staticmethod
    def _pair(t, a, b):
        ix = {s["code"]: i for i, s in enumerate(t["stops"])}
        return (t["stops"][ix[a]], t["stops"][ix[b]]) if a in ix and b in ix and ix[a] < ix[b] else None

    def route_exists(self, a, b): return any(self._pair(t, a, b) for t in self.trains)

    def trains_between(self, a, b, after=0):
        rows = []
        for t in self.trains:
            p = self._pair(t, a, b)
            if p: rows.append(dict(no=t["no"], name=t["name"], dep=clock(p[0]["t"]), arr=clock(p[1]["t"]), dep_min=p[0]["t"] % 1440,
                                   platform=p[0]["plat"], duration=p[1]["t"] - p[0]["t"]))
        return sorted(rows, key=lambda r: ((r["dep_min"] < after), r["dep_min"]))

    def departures(self, station, after=0, n=6):
        rows = []
        for t in self.trains:
            ix = [i for i, s in enumerate(t["stops"]) if s["code"] == station]
            if ix and ix[0] < len(t["stops"]) - 1:
                s = t["stops"][ix[0]]
                rows.append(dict(no=t["no"], name=t["name"], dep=clock(s["t"]), dep_min=s["t"] % 1440, platform=s["plat"],
                                 to=t["stops"][-1]["code"]))
        rows.sort(key=lambda r: ((r["dep_min"] < after), r["dep_min"]))
        return rows[:n]

    def status(self, no, now=None):
        """Deterministic pseudo-delay per train+date; position derived from the clock. SIMULATED."""
        now = now or now_ist(); t = next((x for x in self.trains if x["no"] == no), None)
        if not t: return None
        delay = int(hashlib.md5(f"{no}{now.date()}".encode()).hexdigest(), 16) % 36
        start, end, m = t["stops"][0]["t"], t["stops"][-1]["t"] + delay, mod(now)
        m = m + 1440 if end >= 1440 and m < start and m + 1440 <= end else m
        state = "not_started" if m < start else "arrived" if m > end else "running"
        passed = [state == "arrived" or (state == "running" and s["t"] + (delay if i else 0) <= m) for i, s in enumerate(t["stops"])]
        return dict(no=no, name=t["name"], delay=delay, state=state, simulated=True,
                    stops=[dict(code=s["code"], sched=clock(s["t"]), exp=clock(s["t"] + (delay if i else 0)), platform=s["plat"], passed=passed[i])
                           for i, s in enumerate(t["stops"])])
