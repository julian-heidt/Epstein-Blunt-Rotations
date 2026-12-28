# Development Guide

## Prerequisites

- Docker & Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.12+ (for local backend development)

## Quick Start (Local)

`docker-compose.yml` is a Swarm stack file. It has no `build:` keys, publishes no ports, expects the external `proxy-net` network and pulls private GHCR images, so `docker compose up` does not work with it. Run the three pieces directly:

```bash
docker run -d --name ebr-mongo -p 127.0.0.1:27017:27017 mongo:7.0

cd backend
pip install -r requirements.txt
MONGO_HOST=localhost:27017 python -m scraper.run
MONGO_HOST=localhost:27017 uvicorn app.main:app --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

- Frontend: http://localhost:5173
- API: http://localhost:8000/api/health

## Building & Pushing Images

GitHub Actions builds and pushes both images on every push to `main` that touches `backend/`, `frontend/` or the workflow (`.github/workflows/build.yml`). You do not build or push by hand for a deployment. To build locally for a smoke test:

```bash
docker build -t evilblunts-backend:dev ./backend
docker build -t evilblunts-frontend:dev ./frontend
```

Pushed images live at `ghcr.io/julian-heidt/evilblunts-backend` and `ghcr.io/julian-heidt/evilblunts-frontend`, tagged `latest` and `sha-<short commit>`. The packages are private, so a Swarm that pulls them needs a registry login (see Deploying to Docker Swarm).

## Deploying to Docker Swarm

### Before the first deploy

- The stack file declares two external overlay networks, `proxy-net` and `monitoring`. Create any that do not exist yet, for example `docker network create -d overlay --attachable proxy-net`.
- Node labels: `avx=true` on each node with an AVX CPU (MongoDB needs one), and `ebr_mongo=true` on the one node that keeps the Mongo volume.
- Log in to `ghcr.io` on a manager with a token that has `read:packages`, so the Swarm can pull the images.

### Via CLI

The manager needs a GHCR login first, or `--with-registry-auth` sends no credentials. `docker login` prompts for a GitHub token with the `read:packages` scope. Enter it at the prompt; it never goes on the command line.

```bash
docker login ghcr.io -u julian-heidt
export $(grep -v '^#' .env | xargs)
docker stack deploy --with-registry-auth -c docker-compose.yml ebr
```

### Via Git-based stack (Portainer or similar)

1. Merge to `main` and wait for the **Build** workflow to go green
2. In your stack manager, create a new stack from a Git repository
3. Point to this repo and set `docker-compose.yml` as the compose file
4. Add environment variables: `MONGO_ROOT_USERNAME`, `MONGO_ROOT_PASSWORD`, `ALLOWED_ORIGINS`
5. Deploy. The manager pulls the compose file from Git and the images from `ghcr.io`, so it needs a `ghcr.io` registry login with a token that has `read:packages`.

> **Note:** `docker stack deploy` ignores `build:` directives. Images must exist in the registry before deploying.

## Run a branch in Docker

`docker-compose.local.yml` builds both images from the working tree and serves the site on http://localhost:3500.

```bash
docker compose -f docker-compose.local.yml up --build
docker compose -f docker-compose.local.yml down -v
```

## Tests

```bash
pip install -r backend/requirements.txt pytest
pytest backend/tests
```

## Local Development

### Backend

```bash
cd backend
pip install -r requirements.txt

# Run the scraper manually
python -m scraper.run

# Start the API server
uvicorn app.main:app --reload --port 8000
```

Requires a running MongoDB instance. The `docker run` command under Quick Start starts one without authentication and binds it to localhost only. The default `MONGO_HOST` is `mongo:27017`, the Swarm service name, so set `MONGO_HOST=localhost:27017` when MongoDB runs on your machine (see Quick Start).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server runs on port 5173 by default. Configure the API proxy in `vite.config.js` for local development.

## Environment Variables

| Variable         | Default                                      | Description                           |
|------------------|----------------------------------------------|---------------------------------------|
| `MONGO_URI`      | unset                                        | Full connection string. When set, it replaces the four variables below |
| `MONGO_HOST`     | `mongo:27017`                                | MongoDB host and port                 |
| `MONGO_DB`       | `evil_blunts`                                | Database name                         |
| `MONGO_USERNAME`, `MONGO_PASSWORD` | unset                      | Credentials (auth database `admin`). Authentication is on only when both are set |
| `FORCE_RESEED`   | `false`                                      | Set to `true` to re-scrape and reseed |
| `ALLOWED_ORIGINS` | `http://localhost:3500,http://localhost:5173,http://127.0.0.1:3500,http://127.0.0.1:5173` | Comma-separated CORS origins |
| `TRUSTED_PROXY_CIDRS` | `10.0.0.0/8`                            | Comma-separated networks whose `X-Real-IP` header the rate limiter trusts. See "Client address and rate limits" in the architecture doc |
| `PYTHONUNBUFFERED` | `1`                                        | Ensures real-time log output in Docker |

## Re-seeding the Database

To force a fresh scrape and reseed:

```bash
# Option 1: Environment variable (replaces the people collection only)
cd backend
FORCE_RESEED=true MONGO_HOST=localhost:27017 python -m scraper.run

# Option 2: Remove the MongoDB container and its anonymous volumes (-v), which deletes saved rotations and votes
docker rm -fv ebr-mongo
docker run -d --name ebr-mongo -p 127.0.0.1:27017:27017 mongo:7.0
```

## Project Structure

```
evil-blunts/
├── .github/workflows/build.yml  # Builds and pushes both images to GHCR
├── .env.example
├── docker-compose.yml
├── README.md
├── docs/
│   ├── architecture.md      # System design and API docs
│   ├── scrapers.md           # Scraper details and troubleshooting
│   └── development.md        # This file
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── scraper/
│   │   ├── __init__.py
│   │   ├── wikipedia.py      # Wikipedia scraper
│   │   ├── photos.py         # Commons photos for people without one
│   │   ├── jmail.py          # jmail.world scraper + fallback data
│   │   ├── merge.py          # Fuzzy merge logic
│   │   └── run.py            # Pipeline orchestrator
│   └── app/
│       ├── __init__.py
│       ├── database.py       # Motor (async MongoDB) setup
│       ├── models.py         # Pydantic request and response models
│       ├── routes.py         # People endpoints
│       ├── leaderboard.py    # Rotation, vote and leaderboard endpoints
│       ├── limiter.py        # slowapi rate limiter
│       └── main.py           # App entrypoint, CORS, index creation
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── api.js            # API client
        ├── components/
        │   ├── Header.jsx
        │   ├── NavBar.jsx
        │   ├── RotationTable.jsx
        │   ├── Seat.jsx
        │   ├── EpsteinSeat.jsx
        │   ├── PersonPhoto.jsx
        │   ├── PersonPicker.jsx
        │   ├── PersonModal.jsx
        │   ├── ShareButton.jsx
        │   ├── VoteButtons.jsx
        │   └── Leaderboard.jsx
        └── styles/
            ├── global.css
            ├── nav.css
            ├── table.css
            ├── picker.css
            ├── modal.css
            └── leaderboard.css
```

## Design Notes

- Two themes, `blueprint` and `forest`, each with a dark and a light mode. `NavBar.jsx` sets `data-theme` and `data-mode` on the `<html>` element and stores the choice in localStorage (`ebr-theme`, `ebr-mode`). The colour tokens are in `styles/global.css`.
- Fonts: Syne (headings) and DM Sans (body), self-hosted through the `@fontsource` npm packages. `src/main.jsx` imports the latin and latin-ext files, and Vite bundles them into `/assets/`, so the CSP needs no font source beyond `'self'`. Both fonts use the SIL Open Font License 1.1. The license texts are in `public/font-licenses/` and the site serves them at `/font-licenses/`.
- Round table seats positioned via trigonometry with Epstein at the top (12 o'clock)
