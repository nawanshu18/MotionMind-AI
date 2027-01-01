# MotionMind AI frontend

## Run (Node 20.19+ or 22.12+)
    npm install
    npm run dev

Demo mode: create `.env` containing VITE_USE_MOCK=true. It shows sample clips only.
Real mode: set VITE_USE_MOCK=false and run the team's backend.

## Backend integration
Run the team's backend on http://127.0.0.1:8000. Used routes: POST /api/generate,
GET /api/jobs/{job_id}, GET /api/jobs/{job_id}/video/content.
History is kept per browser because the backend has no list route.
Video generation is unavailable until a real provider is connected.
