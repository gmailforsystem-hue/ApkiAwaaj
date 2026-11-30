"""Evaluate matching and calibrate thresholds.
  python eval.py                              metrics with current thresholds
  python eval.py --calibrate [--max-wrong .03]  sweep thresholds and write config.json for this backend
Negative station rows (cities that are NOT in the database) calibrate the station floor,
so an unknown city is never 'suggested' as some other station."""
import json, statistics, sys, time
from pathlib import Path
from embedder import load_embedder
from matcher import Matcher, normalize, HERE

def load(p): return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
def arg(n, d): return float(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d

def sweep(rows, max_wrong, min_cov=0.3):
    for th in sorted({round(r[0], 3) for r in rows}):
        acc = [r for r in rows if r[0] >= th]
        if not acc: break
        w = sum(not r[1] for r in acc) / len(acc)
        if w <= max_wrong and len(acc) >= min_cov * len(rows): return th, len(acc) / len(rows), w
    return None, 0, 0

def tradeoff(rows, name):
    ths = sorted({round(r[0], 3) for r in rows}); print(f"  {name} threshold -> coverage / wrong-among-accepted")
    for th in ths[:: max(1, len(ths) // 6)]:
        acc = [r for r in rows if r[0] >= th]
        print(f"    {th:.3f} -> {len(acc)/len(rows):.0%} / {sum(not r[1] for r in acc)/max(1,len(acc)):.1%}")

def main():
    cal = "--calibrate" in sys.argv
    emb, err = load_embedder(); m = Matcher(emb)
    print(f"backend={emb.name} ({err or 'ok'})")
    d = HERE.parent / "tests"; lat = []
    irows = []
    for r in load(d / "intents_eval.jsonl"):
        t = time.perf_counter(); res = m.intent(normalize(r["text"])); lat.append((time.perf_counter() - t) * 1000)
        irows.append((res["score"], res["best"] == r["intent"], res, r))
    if cal: m.cfg["station_floor"] = 0.0          # score every span; the floor itself is calibrated below
    srows, neg, false_sug = [], [], 0
    for r in load(d / "stations_eval.jsonl"):
        n = normalize(r["text"]); t = time.perf_counter(); f = m.stations_in(n); lat.append((time.perf_counter() - t) * 1000)
        if r.get("negative"):
            neg.append(m.max_span_score(n)); false_sug += bool(f); continue
        top = max(f, key=lambda x: x["top"]) if f else None; exp = set(r["codes"])
        ok = bool(top) and (set(top["codes"]) == exp if r.get("ambiguous") else top["codes"][0] in exp)
        srows.append((top["top"] if top else 0.0, ok, top, r))
    i_ok = [x for x in irows if x[2]["status"] == "ok"]
    print(f"intent  top-1 acc (no threshold): {sum(x[1] for x in irows)/len(irows):.1%}   accepted: {len(i_ok)/len(irows):.1%}   wrong among accepted: {sum(not x[1] for x in i_ok)/max(1,len(i_ok)):.1%}")
    s_ok = [x for x in srows if x[2] and x[2]["status"] == "ok"]
    s_good = [x for x in srows if x[1] and x[2] and (x[2]["status"] == "ok" or x[3].get("ambiguous"))]
    print(f"station correct-or-clarified: {len(s_good)/len(srows):.1%}   wrong among auto-accepted: {sum(not x[1] for x in s_ok)/max(1,len(s_ok)):.1%} ({len(s_ok)} accepted)")
    if not cal: print(f"unknown cities wrongly suggested as a station: {false_sug}/{len(neg)}")
    lat.sort(); print(f"latency ms  p50={statistics.median(lat):.1f}  p95={lat[int(.95*(len(lat)-1))]:.1f}")
    for x in irows + srows:
        if not x[1]: print("  MISS:", x[3]["text"], "->", x[2].get("best") if "best" in x[2] else (x[2]["codes"] if x[2] else None))
    if not cal: return
    mw = arg("--max-wrong", 0.03)
    tradeoff([(x[0], x[1]) for x in irows], "intent"); tradeoff([(x[0], x[1]) for x in srows if not x[3].get("ambiguous")], "station")
    ti, ci, wi = sweep([(x[0], x[1]) for x in irows], mw)
    ts, cs, ws = sweep([(x[0], x[1]) for x in srows if not x[3].get("ambiguous")], mw)
    cfg = dict(m.cfg); cfg["intent_accept"] = ti or cfg["intent_accept"]; cfg["station_accept"] = ts or cfg["station_accept"]
    if neg: cfg["station_floor"] = round(min(max(neg) + 0.002, cfg["station_accept"] - 0.001), 3)
    cfg["calibrated"] = ti is not None and ts is not None      # only claim calibration if BOTH thresholds met the target
    print(f"intent_accept={ti} (coverage {ci:.0%}, wrong {wi:.1%})  station_accept={ts} (coverage {cs:.0%}, wrong {ws:.1%})  station_floor={cfg['station_floor']}")
    if not cfg["calibrated"]: print(f"NOT fully calibrated at max-wrong={mw:.0%}: raise --max-wrong or add eval data. The UI will keep showing the 'provisional' banner.")
    p = HERE / "config.json"; allc = json.loads(p.read_text()) if p.exists() else {}
    allc[emb.name] = cfg; p.write_text(json.dumps(allc, indent=1)); print("wrote", p, "- now run: python eval.py")

if __name__ == "__main__":
    main()
