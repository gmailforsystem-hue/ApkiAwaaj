"""FastAPI service. Run: uvicorn app:app --port 8000   (from backend/). Serves ../frontend at /."""
import uuid, time, logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from embedder import load_embedder
from matcher import Matcher, normalize
from engine import Engine, Session
from trains import SampleProvider, now_ist, mod
from data import STATIONS

S = {}  # model + sessions, filled at startup (model loaded ONCE)

@asynccontextmanager
async def lifespan(app):
    emb, err = load_embedder()
    S.update(matcher=Matcher(emb), err=err, sessions={}, prov=SampleProvider())
    S["engine"] = Engine(S["matcher"], S["prov"])
    yield

app = FastAPI(title="ApkiAwaaj NLU", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://localhost:8000"], allow_methods=["*"], allow_headers=["*"])

class Utter(BaseModel):
    text: str
    session_id: str | None = None
    lang: str = "hn"
    kiosk: str | None = None

class Action(BaseModel):
    action: str
    value: str | int | dict | None = None
    session_id: str | None = None
    lang: str = "hn"
    kiosk: str | None = None

def _session(sid, kiosk):
    sid = sid or uuid.uuid4().hex
    if sid not in S["sessions"]:
        S["sessions"][sid] = Session(kiosk=kiosk if kiosk in S["matcher"].stations else "NDLS")
    return sid, S["sessions"][sid]

@app.get("/health")
def health():
    m = S["matcher"]
    return dict(backend=m.emb.name, model=m.emb.model_id, degraded=m.emb.name != "e5", load_error=S["err"], sample_train_data=S["prov"].sample,
                calibrated=m.cfg["calibrated"], thresholds={k: v for k, v in m.cfg.items() if k != "calibrated"})

@app.get("/stations")
def stations():
    return [dict(code=s["code"], name=s["name"], hi=s["hi"], city=s["city"]) for s in STATIONS]

@app.get("/departures")
def departures(station: str = "NDLS"):
    return S["prov"].departures(station, mod(now_ist()))

@app.get("/trains")
def trains(src: str, dst: str):
    return S["prov"].trains_between(src, dst, mod(now_ist()))

@app.get("/train/{no}/status")
def train_status(no: str):
    r = S["prov"].status(no)
    if not r: raise HTTPException(404, "unknown train")
    return r

@app.post("/embed/match-intent")
def match_intent(u: Utter):
    t = time.perf_counter(); r = S["matcher"].intent(normalize(u.text))
    return dict(transcript=u.text, normalized=normalize(u.text), **r, latency_ms=round((time.perf_counter() - t) * 1000, 1))

@app.post("/embed/match-station")
def match_station(u: Utter):
    t = time.perf_counter(); n = normalize(u.text)
    return dict(transcript=u.text, normalized=n, stations=[{k: v for k, v in f.items() if k not in ("i", "j")} for f in S["matcher"].stations_in(n)],
                latency_ms=round((time.perf_counter() - t) * 1000, 1))

@app.post("/converse")
def converse(u: Utter):
    sid, s = _session(u.session_id, u.kiosk)
    try:
        return dict(session_id=sid, **S["engine"].handle(s, u.text, u.lang))
    except Exception as e:  # never leave the passenger with a dead UI
        logging.exception("converse failed")
        raise HTTPException(500, f"NLU error: {type(e).__name__}")

@app.post("/action")
def action(a: Action):
    sid, s = _session(a.session_id, a.kiosk)
    return dict(session_id=sid, **S["engine"].act(s, a.action, a.value, a.lang))

@app.post("/reset/{sid}")
def reset(sid: str):
    S["sessions"].pop(sid, None); return {"ok": True}

FE = Path(__file__).parent.parent / "frontend"
if FE.exists():
    app.mount("/", StaticFiles(directory=FE, html=True), name="fe")
