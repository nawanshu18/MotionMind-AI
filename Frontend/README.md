# MotionMind AI frontend

## Run (Node 20.19+ or 22.12+)
    npm install
    npm run dev

`.env` has VITE_USE_MOCK=true, so it works without a backend.

## Connect FastAPI
    cd backend
    pip install fastapi uvicorn
    uvicorn main:app --reload --port 8000

Set VITE_USE_MOCK=false in `.env` and restart `npm run dev`.

## API contract (share with the backend developer)
| Method | Path | Purpose |
|---|---|---|
| POST | /api/videos | Body: prompt, duration, aspect_ratio, style, language |
| GET | /api/videos | History, newest first |
| GET | /api/videos/{id} | Progress |
| DELETE | /api/videos/{id} | Delete |

Video object: the request fields plus id, status (queued, processing, completed, failed),
progress (0-100), video_url, and optional error.
