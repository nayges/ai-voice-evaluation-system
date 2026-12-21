# AI Voice Evaluation System

A full-stack **AI Voice & Speech Evaluation System** for benchmarking **TTS**, **ASR**, and **Voice Agent** models across multilingual datasets (**English**, **Quebec French `fr-CA`**, and **Persian `fa`**).

Built with **FastAPI**, **SQLAlchemy 2**, **Alembic**, **PostgreSQL 17**, **React + TypeScript + Tailwind + Recharts**, and **Playwright**.

---

## Problem Statement

Evaluating voice models in production requires more than a single accuracy number. Teams deploying multilingual TTS, ASR, and conversational voice agents need to track:

- **Transcript accuracy** across scripts and locales (Word Error Rate & Character Error Rate with Unicode/Persian ZWNJ and French apostrophe normalization).
- **Acoustic and prosodic defects** such as clipping, background noise, hesitation, audible breathing, robotic cadence, and mispronunciation.
- **Latency vs. quality trade-offs** (Time-To-First-Audio p50/p95 ms vs. composite Mean Opinion Score).
- **Human & automated blind A/B preference** summarized with an **Elo leaderboard** and **Cohen's kappa** inter-annotator agreement.
- **Run-to-run regression diffs** before shipping a new voice model release.

---

## Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Recharts UI"] -->|/api/*| API["FastAPI REST API"]
    API --> Engine["Deterministic Speech & Signal Eval Engine"]
    Engine --> Metrics["WER / CER · Defect Rules · MOS · Elo · Cohen's κ · Regression Diff"]
    API --> ORM["SQLAlchemy 2 + Alembic"]
    ORM --> PG[("PostgreSQL 17")]
    API --> Export["CSV / JSON Benchmark Exports"]
```

---

## Key Features

- **Multilingual Deterministic Evaluation Engine (`backend/app/services/evaluation_engine.py`)**
  - Exact Levenshtein **WER** and **CER** with script-aware normalization for `en`, `fr-CA`, and `fa` (Arabic/Persian Yeh & Kaf unification, ZWNJ handling).
  - Acoustic & speech **defect tagging** (`clipping`, `robotic`, `breathing`, `hesitation`, `mispronunciation`, `background_noise`).
  - Composite **MOS (1.0–5.0)**, **Prosody (0–100)**, and **Pronunciation (0–100)** scoring plus linear-interpolated **p50 / p95 TTFA latency**.
  - **Elo leaderboard** with win/loss/tie records and **Cohen's kappa** inter-annotator agreement across paired blind judgments.
  - **Run-to-run regression diffing** with per-sample metric deltas and `improved` / `regressed` / `neutral` verdicts.
- **Blind A/B Evaluation Arena** — Side-by-side hidden-model preference scoring, naturalness & intelligibility preferences, clickable defect tags, rationale logging, and instant Elo updates.
- **Datasets & Sample Inspector** — Browse multilingual benchmark suites (`en`, `fr-CA`, `fa`), inspect SNR / peak dBFS / speaking rate, and run an **Instant WER / CER & Defect Analyzer**.
- **CSV & JSON Exports** — Download full run reports (`/api/export/runs/{id}?format=csv|json`) and leaderboard snapshots (`/api/export/leaderboard?format=csv|json`).

---

## Screenshots

### 1. Overview & Elo Leaderboard
![Overview and Elo Leaderboard](docs/screenshots/01-overview-leaderboard.png)

### 2. Blind A/B Evaluation Arena
![Blind A/B Evaluation Arena](docs/screenshots/02-blind-ab-arena.png)

### 3. Datasets, Multilingual Samples & Instant WER/CER Evaluator
![Datasets and Sample Inspector](docs/screenshots/03-datasets-inspector.png)

### 4. Evaluation Runs & Regression Diff
![Evaluation Runs and Regression Diff](docs/screenshots/04-runs-regression-diff.png)

### 5. Voice Models Registry
![Voice Models Registry](docs/screenshots/05-models-registry.png)

---

## API Overview

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Database connectivity and service health check |
| `GET` | `/api/overview` | KPI summary, Elo leaderboard, Cohen's κ, defect & language breakdowns |
| `GET` / `POST` | `/api/models` | List or register voice models (`tts`, `asr`, `voice_agent`) |
| `GET` / `POST` | `/api/datasets` | List or create multilingual evaluation datasets |
| `GET` / `POST` | `/api/datasets/{id}/samples` | Inspect or add audio sample fixtures |
| `GET` / `POST` | `/api/runs` | List runs or execute a new deterministic evaluation run |
| `GET` | `/api/runs/compare` | Compute baseline-vs-candidate regression diff |
| `GET` | `/api/ab/next-pair` | Fetch next blind A/B model pair for evaluation |
| `GET` / `POST` | `/api/ab/comparisons` | List or submit blind A/B judgments |
| `GET` | `/api/ab/leaderboard` | Elo ratings, win rates, and inter-rater Cohen's κ |
| `POST` | `/api/evaluate/text` | Instant WER, CER, composite MOS, and defect analysis |
| `GET` | `/api/export/runs/{id}` | Export run results as `csv` or `json` |
| `GET` | `/api/export/leaderboard` | Export leaderboard as `csv` or `json` |

---

## Measured Test & Coverage Results

- **Backend pytest suite**: `18 passed` against PostgreSQL 17, **98.59% total line coverage** (`--cov-fail-under=90` enforced in CI).
- **Frontend build & typecheck**: `tsc --noEmit` and `vite build` pass with zero errors.
- **Playwright E2E suite**: `6 passed` (Overview & Leaderboard, Blind A/B Arena submission, Multilingual Dataset filtering & Instant WER/CER Evaluator, Regression Diff & New Run launch, Model Registration, and CSV/JSON Exports).
- **Secret scan**: Full git history verified with `gitleaks` in GitHub Actions CI.

---

## Local Quickstart

### Prerequisites
- Python 3.12+
- Node.js 22+
- PostgreSQL 17

### 1. Backend Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt

export DATABASE_URL="postgresql+psycopg://voiceeval:voiceeval_local_dev@localhost:5433/voiceeval"
alembic -c backend/alembic.ini upgrade head
PYTHONPATH=. python -m backend.app.services.seed
uvicorn backend.app.main:app --host 127.0.0.1 --port 8101
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5201`.

### 3. Running Tests
```bash
# Backend unit & API tests with coverage gate
TEST_DATABASE_URL="postgresql+psycopg://voiceeval:voiceeval_local_dev@localhost:5433/voiceeval_test" \
  python -m pytest --cov=backend/app --cov-report=term-missing --cov-fail-under=90

# Playwright E2E tests
cd tests/e2e
npm install
npx playwright test voice-eval.spec.ts
```

---

## Limitations

- **Synthetic audio & signal fixtures**: The seeded multilingual benchmarks (EN, FR-CA, FA) use deterministic synthetic signal metadata (SNR, peak dBFS, clipping ratio, pause ratio, speaking rate) and reference/hypothesis transcripts rather than live third-party TTS/ASR API calls or raw WAV files.
- **Composite MOS heuristic**: The automated MOS, prosody, and pronunciation scores are deterministic formulas derived from WER/CER, signal metrics, latency, and defect rules rather than a neural MOS predictor (e.g., UTMOS/NISQA).
- **Dockerfiles not executed locally**: `Dockerfile.backend` and `docker-compose.yml` are provided as standard deployment templates and were not executed in the local development environment because Docker is not installed on the build host.
- **Single-instance deployment**: No authentication layer or multi-tenant RBAC is included; intended for internal evaluation teams or local benchmarking.
