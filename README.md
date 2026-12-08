# PhotoWalk AI

PhotoWalk AI is a photography community MVP for discovering and organizing
photo walks with locally hosted, Ollama-powered multi-agent assistance.

## Project layout

- `frontend/`: Next.js, React, TypeScript, and Tailwind UI
- `backend/`: FastAPI API, LangGraph agents and evaluations
- `supabase/schema.sql`: Postgres schema with Row Level Security for the future Supabase move (not connected; the demo uses local SQLite)
- `prompt.txt`: product requirements and staged implementation plan
- `Pictures/`: original city and photo-walk photos. Resized copies live in `frontend/public/photos/<city>/`, and `frontend/lib/photos.ts` matches each event to a landmark photo (falling back to a same-city, same-style photo).

## Checks

```powershell
cd backend;  python -m pytest tests          # 47 unit tests
cd backend;  python -m pytest evaluations    # 30 agent evaluations, records results for /admin
cd frontend; npm run typecheck; npm run lint; npm run build
```

## Development

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload
```

Default local ports: frontend `npm run dev -- --port 8011`, backend
`uvicorn main:app --port 8020`, run from `backend/.venv-ai` (Python 3.14, which
has LangGraph and langchain-ollama installed:
`python -m venv .venv-ai; .venv-ai\Scripts\pip install -r requirements.txt langgraph langchain-ollama`).
**Everything is used from `http://localhost:8011`**: Next.js proxies `/api/*` to
the backend (`BACKEND_URL`, default `http://127.0.0.1:8020`), so the browser
never talks to another port. Backend health check: `http://localhost:8011/api/health`.

### AI agents

`backend/agents/` holds the agents, their prompts (`prompts.py`) and tools
(`tools/`). Tools are fixed, parameterised Python functions; agents never run
arbitrary SQL. The LLM (Ollama, `OLLAMA_MODEL`, default `smollm:latest`) only
interprets free text, and its output is validated against whitelists. If it
times out, the agent falls back to rule-based parsing. Every run is written to
`agent_logs`. Set `PHOTOWALK_LLM=off` to disable the model (tests do this).
Built so far: **Discovery Agent** (`POST /agents/discover`), which powers the
dashboard recommendations using your preferred city, interests, level, budget
and group size. Before a booking is confirmed, its match check (`POST /agents/event-match`)
shows a 0–100 fit score for that walk, what suits you, what to know, and the host
guidelines, which the user must accept. **Photography Expert** (`POST /agents/photography-advice`) gives
camera-aware tips for the dashboard challenge and Event Details. **Event Planner**
(`POST /agents/plan-event`) turns a natural-language idea into a draft and asks for
missing mandatory fields. It keeps the title, dates (26-11-2026, 26/11/26, 2026-11-26,
26th November 2026, "the twenty-sixth of November", tomorrow, weekdays) and times
(6am to 8am, 6-8am, 7:30 pm till 10, until 9am, for 2 hours) exactly as written, and it
never invents a meeting point: if none is named, it asks for one. **Trust & Safety** (`POST /agents/safety-check`) flags
problems in a draft but never edits or publishes it. Both are used on Create Event.
Each hosted walk also gets a **cover photo** from the `Pictures/` folder (one sub-folder per
city, scanned live, so photos you add there are picked up automatically; set
`PHOTOWALK_PICTURES_DIR` to use another folder). The Event Planner reads the title, area,
description, city and category (`POST /agents/suggest-photo`), shortlists photos from that
city's folder that are not already shown on the homepage or another walk, and the LLM chooses
one (it can't skip a photo of the exact place the walk names; if it doesn't answer, the best
rule-based match is used). Photos are served resized and cached from `GET /api/pictures/{city}/{file}`
(needs Pillow). New files are described from their file name, so name them after the place
(e.g. `Golconda fort at dawn.jpg`). The host can pick another suggestion or upload their own
JPG/PNG/WebP up to 5 MB (`POST /uploads`, stored in `data/uploads/`). If no photo is chosen,
one is chosen on save.
**Registration Agent** (`GET /events/{id}/registration-check`, `POST /events/{id}/register`,
`POST /bookings/{id}/cancel`) wraps the transactional booking, waitlist and cancel logic.
It confirms a booking only from a row it re-reads from the database after the write.
The **Master Orchestrator** (`POST /agents/ask`, a LangGraph in `agents/orchestrator.py`)
loads your profile, classifies the request, routes it to the specialists through shared
state with conditional edges (discovery then photography fit, photography advice, event
planning then safety review, or a registration check), and returns one reply plus the
agent steps taken. It never books or publishes from chat. It powers the Assistant page.

### Admin, walk approvals and evaluations

There is one **admin account**, created automatically at startup: `admin@gmail.com` /
`admin1234` (override with `PHOTOWALK_ADMIN_EMAIL` / `PHOTOWALK_ADMIN_PASSWORD`; change it
before any real deployment). The admin is sent to `/admin` after logging in; other users who open
`/admin` see "Admin only", and every `/admin/*` API returns 403 for them.

On `/admin` the admin reviews walks:

- Every new walk is saved as `pending_approval` and stays hidden until the admin approves it
  (`POST /admin/events/{id}/approve`). Hosts can't publish their own walks.
- Each pending walk shows its purpose (full description and equipment) and the host's details
  (name, email, phone, city, member since, experience, camera, walk stats and past
  approvals/denials) so the admin can check them before deciding.
- The host can open their pending or denied walk page. It shows a "waiting for approval" banner
  (or the denial reason), and booking stays closed until the walk is approved.
- The admin can deny a pending walk with a reason (`POST /admin/events/{id}/deny`). The host
  sees the reason under "Waiting on the admin" on their Profile.
- The admin can also deny a published walk with a reason. This removes it from public listings
  and cancels all confirmed and waitlisted bookings; attendees see the cancelled status in My
  bookings. The app uses demo payments and does not issue refunds or send notifications.
- Editing a denied walk sends it back for review. Edits to an already published walk stay live
  without re-approval.
- Walks whose date has passed can't be approved.
- `GET /admin/events?status=` lists all walks in any state, with counts per state.

The same page shows the real `agent_logs` history (`GET /admin/logs`, optional `?agent=`) and the
latest evaluation results (`GET /admin/evaluations`). Evaluations live in `backend/evaluations/`: pytest scenarios
tagged by agent and metric. Run `python -m pytest evaluations` in `backend/` to record
`evaluations/results/latest.json`; the dashboard computes scores only from that file and shows
"Not measured" until a run exists. Evals run with the LLM off, so they test the deterministic paths.

### Events, registration and bookings

Events live in the local SQLite store (24 synthetic sample events, labelled as
such). The sample events are hosted by the account `aryan.kollurishetty@wipro.com`
(Aryan): any walk without a host account is attached to it once that account exists;
set `PHOTOWALK_DEFAULT_HOST_EMAIL` to use another host. Logged-in users can register (confirmed, or waitlisted when full; paid
events show a simulated "demo payment pending" status, no real payment), view
and cancel bookings (cancelling promotes the first waitlisted person), and
create events. New events are saved as `pending_approval` and only become
public once the admin approves them (see above).

Each event page has a **Who's going** list (`GET /events/{id}/attendees`). Everyone sees the
confirmed people by first name and last initial, plus the waitlist size. The host and the admin
see each guest's full name, email, phone, device (the camera chosen in onboarding) and booking
date, and the waitlist in order.

Booking asks for a phone number in the reserve pop-up (10–15 digits, optional `+`). It is saved
to the account (`PUT /profile/phone` also updates it) and pre-filled next time. Bookings made
before this change show "Not given".

### Host profiles

Each event page has a **Meet your host** card: photo, name, city, and a link to the
host's public profile at `/hosts/{id}`. The profile shows:

- walks hosted and walks joined as a participant
- an attendance score out of 5 (how full their completed walks were)
- total attendees across past walks
- the host's upcoming and past walks

People add a profile photo (JPG/PNG/WebP, up to 5 MB) on the **Profile** page; until
then their initial is shown. API: `GET /hosts/{id}` (public), `PUT /profile/avatar`.
A few **synthetic past walks** (with sample attendees who cannot log in) are seeded once
so the default host has history. Past walks are hidden from Explore and can't be booked.

Hosts can **edit their upcoming walks**: use "Edit walk" on the event page, or the Edit links on
their walk cards (Profile page and their public profile). This opens `/create-event?edit={id}`.
Edits go through the same validation and safety check (`PUT /events/{id}`, host only).

- Past walks can't be edited.
- Capacity can't go below the number of confirmed people; added places go to the waitlist in order.
- The cover photo stays unless a new one is chosen.
- People already booked keep the price they paid.

### Sign up / log in (demo mode)

Users must sign up (or log in with the same credentials) before the 5-question
onboarding and the dashboard. Until Supabase is connected, accounts and
preferences are stored in a local SQLite file (`backend/data/`, git-ignored)
with PBKDF2-hashed passwords and signed tokens. Supabase Auth replaces this in
the database stage.
The local Ollama model is configured through `OLLAMA_MODEL`; no OpenAI API is
used. Stage 1 installs the API runtime from `backend/requirements.txt`. The
LangGraph, Ollama integration, and Supabase packages are isolated in
`backend/requirements-ai.txt` and will be installed during the multi-agent
stage after their Python 3.15-compatible versions are verified.
