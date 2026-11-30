# ApkiAwaaj – multilingual E5 NLU prototype

Voice ticket-booking prototype (simulated payment). `intfloat/multilingual-e5-small` proposes intents and
station matches; rules and the station database validate everything; the passenger must confirm.

## Run
```bash
pip install -r requirements.txt          # first run downloads the model (~120 MB)
cd backend
python eval.py --calibrate               # REQUIRED once with the real model: writes config.json thresholds
uvicorn app:app --port 8000              # open http://localhost:8000 in Chrome
```
Offline / no model: it starts in **degraded mode** (spelling-only matching, banner shown). Force it with `APKI_FORCE_FALLBACK=1`.

## Layout
- `backend/embedder.py` model loading (once) + degraded fallback · `matcher.py` index, `query:`/`passage:` prefixes, cosine, cached embeddings, confidence decisions
- `backend/engine.py` dialogue, slot filling, route/passenger rules, confirmation gate · `data.py` intents + stations + sample lines
- `backend/app.py` `/converse`, `/embed/match-intent`, `/embed/match-station`, `/health` · `frontend/index.html` React UI (Web Speech API for ASR/TTS)
- `backend/eval.py` accuracy, wrong-match rate, latency, threshold sweep · `tests/` datasets + dialogue tests

## Honest status
Tested here: engine, matcher and tests in degraded mode only. NOT tested here: E5 itself, FastAPI app, browser UI
(no network or packages in the build sandbox). Thresholds for E5 are provisional until you calibrate; extend
`tests/*_eval.jsonl` with real passenger speech before trusting the numbers. Browser ASR quality for Hinglish varies.
