# Aireva

Aireva is an urban air-quality assistant for Indian cities. It combines live pollutant readings, health guidance, and practical clean-air actions for households and commuters.

## Features

- Live AQI and pollutant measurements from OpenAQ, with Open-Meteo CAMS fallback
- Seven-day hourly PM2.5 trends and locally archived observations
- Personalized recommendations and daily routine planning
- Indoor air-quality checklist and sustainable-lifestyle comparisons
- AI assistant with deterministic fallback, plus a what-if simulator
- Progress tracking, community guidance, and editable household profiles

## Project layout

- `backend/api/routes`: FastAPI endpoints
- `backend/services`: external data clients, AQI logic, and persistence
- `backend/decision_engine`: AQI classification and deterministic advice
- `backend/models` and `backend/schemas`: domain and API data contracts
- `frontend/src/pages`: application screens
- `frontend/src/components`: shared UI, charts, onboarding, and layout
- `frontend/src/services`: frontend API client

## Run locally

Start the backend in one terminal:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Start the frontend in another terminal:

```powershell
cd frontend
npm ci
npm run dev -- --host 0.0.0.0
```

Open `http://localhost:5173`. FastAPI documentation is available at `http://localhost:8000/docs`.

OpenAQ, Gemini, and Firebase credentials are optional. Without an OpenAQ API key, AQI data uses Open-Meteo CAMS where available. Gemini and Firebase features use their configured fallbacks when credentials are absent.

## Deploy without local Docker (Vercel + Render)

The frontend can run as a Vercel static site and the API as a native Python web service on Render. This requires connecting your GitHub repository to both services; no Docker Desktop installation is needed.

1. In Render, create a Blueprint from this repository and select `render.yaml`. Set `CORS_ORIGINS` to `http://localhost:5173` for the first deployment; add optional `GEMINI_API_KEY` and `OPENAQ_API_KEY` values if available.
2. Wait for the Render service to deploy and copy its public URL, for example `https://aireva-api.onrender.com`.
3. In Vercel, import the same repository and set the project root directory to `frontend`. Set the build output to `dist` if it is not detected automatically.
4. Add the Vercel environment variable `VITE_API_URL` with the Render URL followed by `/api`, for example `https://aireva-api.onrender.com/api`, then deploy.
5. Copy the Vercel production origin (for example `https://aireva.vercel.app`) into the Render `CORS_ORIGINS` environment variable, then redeploy the API. Use only the origin, without a trailing path.

The Render Blueprint exposes `/health`; `/api/health` is also available for the frontend API client. The Vercel rewrite supports React Router page refreshes. Keep API keys in the provider dashboards, not in Vercel's public frontend variables or Git.

The profile fallback and AQI history are file/SQLite-backed. Free or ephemeral hosting may lose these local files after a restart or redeploy; use shared persistent storage before relying on profile/history retention.

## Deploy with Docker Compose

This runs the production frontend (Nginx) and FastAPI backend as separate containers. Nginx serves the frontend and proxies API requests, so the browser uses one origin. Backend profile files and AQI history are stored in the `aireva-data` Docker volume.

1. Install Docker Engine and the Docker Compose plugin on your server.
2. Clone the repository and create the backend environment file:

   ```powershell
   # Linux/macOS
   cp backend/.env.example backend/.env

   # Windows PowerShell
   Copy-Item backend/.env.example backend/.env
   ```

3. Edit `backend/.env` and add any API credentials. Keep this file private and out of version control. `CORS_ORIGINS` should contain your public site origin if you enable cross-origin access; the standard Compose setup serves the API through the same origin.
4. Start the stack from the repository root:

   ```powershell
   docker compose up --build -d
   ```

5. Check readiness and logs:

   ```powershell
   docker compose ps
   docker compose logs -f
   ```

The site is available on port `8080` by default. Set `HTTP_PORT` in a root `.env` file to change the published port. To stop the containers without deleting user data, run `docker compose down`; the named volume remains. Back it up with your normal Docker volume backup process before upgrades or host changes.

For a public production deployment, point a domain at the server and put a TLS reverse proxy/load balancer (for example Caddy, Traefik, or your cloud provider's ingress) in front of this stack. Expose only the frontend port publicly; the backend is intentionally internal to the Compose network. Store secrets in your hosting provider's secret manager instead of committing them.

The current profile fallback and AQI history use local files/SQLite, so this is a single-backend-instance setup. Do not scale the backend horizontally until profile and history persistence have been moved to shared production storage (such as Firestore and PostgreSQL) and migration/backups are in place.

## Checks

GitHub Actions runs the backend tests and frontend checks on pushes and pull requests.

```powershell
cd frontend
npm run type-check
npm run lint
npm run build
```

```powershell
cd backend
python -m pytest -q
```