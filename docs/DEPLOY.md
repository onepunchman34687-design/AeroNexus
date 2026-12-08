# Deploying AeroNexus (Vercel + Render)

A click-by-click guide for a first deployment. Nothing here needs a credit
card: Vercel's hobby plan and Render's free web-service tier both work.

**What gets deployed**

| Piece | Host | Repo path | What it serves |
| --- | --- | --- | --- |
| React/Vite frontend | Vercel | `frontend/` | Static SPA on `/`, `/flights/:id`, `/disruptions/:id`, ... |
| Flask API + SQLite | Render | `backend/` | JSON on `/api/*` (dashboard, flights, disruptions, agents, cascade) |

The two talk over HTTPS: the frontend is built with `VITE_API_BASE_URL` set to
the Render URL, and Render only accepts browser calls from the Vercel origin
listed in `CORS_ORIGINS`.

```
Browser ──> Vercel (static files, SPA rewrites)
               │  fetch(import.meta.env.VITE_API_BASE_URL + "/api/...")
               ▼
          Render (gunicorn -> Flask -> SQLite)
```

---

## 0. Before you start

1. **Push the current code to GitHub.** All deployment files
   (`frontend/vercel.json`, `render.yaml`, `backend/wsgi.py`,
   `backend/app/bootstrap.py`, both `.env.example` files) must be in the
   repository branch Render and Vercel build (`main`). Note that this working
   tree currently holds many uncommitted changes (frontend pages, models,
   seed, `.github/`): Render and Vercel build **only what is on the pushed
   branch**, so commit and push the demo exactly as it runs locally.
   ```bash
   git add -A
   git commit -m "Make the repo deploy-ready for Vercel + Render"
   git push origin main
   ```
2. Have accounts ready on <https://render.com> and <https://vercel.com>, both
   signed in with the GitHub account that owns the repo.
3. **Do not commit secrets.** `backend/.env` and `frontend/.env.local` are
   git-ignored; keys go into the hosts' dashboards only.

---

## 1. Deploy the backend on Render

### 1a. Blueprint (recommended — reads `render.yaml`)

1. Render dashboard → **New +** → **Blueprint**.
2. **Connect a repository** → choose `onepunchman34687-design/AeroNexus` →
   **Connect**.
3. Render shows blueprint `AeroNexus` with one service, `aeronexus-api`.
   Review name/region if you like, then **Apply**.
4. It immediately asks for the values marked *sync: false* in `render.yaml`:
   - **CORS_ORIGINS** — put a temporary value `http://localhost:5173`. You will
     replace it in step 3 once the Vercel URL exists.
   - **GROQ_API_KEY** — leave empty. Without it the deterministic fallback
     planner runs and the demo is identical; you can add it later.
5. **Create / Apply**. The first build takes ~2–4 minutes.

### 1b. By hand (if you prefer not to use the blueprint)

Render dashboard → **New +** → **Web Service** → connect the repo, then:

| Field | Value |
| --- | --- |
| **Name** | `aeronexus-api` (any name; it becomes the URL) |
| **Language / Runtime** | `Python 3` |
| **Region** | anything close to you |
| **Branch** | `main` |
| **Root Directory** | `backend` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --preload --timeout 120 --access-logfile -` |
| **Instance Type** | `Free` |
| **Health Check Path** | `/api/health` |

Then **Advanced → Add Environment Variable**, one per row:

| Key | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.12.6` |
| `ENVIRONMENT` | `demo` |
| `AUTO_SEED` | `true` |
| `RESET_ALLOWED` | `true` |
| `DATABASE_URL` | *(optional)* managed Postgres URL — leave unset for SQLite, see §6 |
| `SECRET_KEY` | a long random string (Render's blueprint generates one for you) |
| `CORS_ORIGINS` | `http://localhost:5173` for now — replaced in step 3 |
| `GROQ_API_KEY` | *(empty / omit)* |

Click **Create Web Service**.

**Why these values**

- **Root Directory `backend`** — Render then finds `requirements.txt` and
  `wsgi.py` without `cd` gymnastics; the SQLite file lands in `backend/` too.
- **`PORT`** — Render injects it into the process; the app reads `PORT`
  (`backend/config.py`) and gunicorn binds `0.0.0.0:$PORT`. Nothing is
  hardcoded to 5000 in production. Locally `AERONEXUS_PORT` overrides `PORT`,
  so a stray `PORT` in your shell cannot move your dev server.
- **`--preload`** — runs the one-time database bootstrap in the gunicorn master
  *before* the workers fork. Without it, two workers could try to seed the same
  empty SQLite file simultaneously on the very first boot.
- **`ENVIRONMENT=demo`** — the demo's write endpoints (simulate delay, cancel,
  reset) stay open. `ENVIRONMENT=production` makes every write require an
  `X-Admin-Token` header that the UI has no field for, which would break the
  demo buttons with `403 WRITE_NOT_CONFIGURED`.
- **`AUTO_SEED=true`** — on every boot the app checks the database, creates the
  schema if missing, loads the 2025-08-15 baseline dataset and verifies it
  (`backend/app/bootstrap.py`). No `python seed.py` step is needed on the host.

### 1c. Wait for the first successful deploy

Logs should end with something like:

```
Empty database detected - seeding the demo dataset...
Dropping and recreating all 19 tables...
Seed complete.
  airports           : 3
  flights            : 12
...
Seed verification    : 49/49 checks passed
```

(`python: 12 flights` on subsequent boots instead, because the file already
exists for that instance.)

---

## 2. Get the API URL and check it

1. On the service page, copy the URL under the service name, e.g.
   `https://aeronexus-api.onrender.com` (no trailing slash).
2. Open `https://aeronexus-api.onrender.com/api/health` in a browser. Expected:

   ```json
   {"success": true, "data": {"status": "ok", "service": "AeroNexus API", "simulated_data": true}}
   ```

3. Open `https://aeronexus-api.onrender.com/api/dashboard/stats` — you should
   see `"flights": 12` and `"disruptions_total": 0`.

If `/api/health` does not answer, fix this **before** touching Vercel; see
[Failure modes](#5-failure-modes).

> **Free-tier cold start:** the service sleeps after ~15 minutes idle. The first
> request after that takes 30–60 s and may show a gateway error in the browser.
> Reload once. Vercel's build is unaffected.

---

## 3. Deploy the frontend on Vercel

This repo uses **Root Directory = `frontend`** rather than a root `vercel.json`
with a monorepo build. Reason: there are no npm workspaces at the root, the
backend is Python (Vercel cannot run it), and pointing Vercel at `frontend/`
means it installs and builds only the app that Vercel serves. The SPA rewrite
lives in `frontend/vercel.json`, which Vercel applies from the project root.

1. Vercel dashboard → **Add New...** → **Project** → **Import Git Repository**
   → `onepunchman34687-design/AeroNexus` → **Import**.
2. On the configuration screen set exactly:

   | Setting | Value |
   | --- | --- |
   | **Framework Preset** | `Vite` |
   | **Root Directory** | `frontend` (click **Edit**, type `frontend`, confirm) |
   | **Build Command** | `npm run build` (from `frontend/vercel.json`) |
   | **Output Directory** | `dist` (from `frontend/vercel.json`) |
   | **Install Command** | leave default (`npm install` / `npm ci`) |
   | **Node.js Version** | 20.x or newer |

3. Expand **Environment Variables** and add:

   | Name | Value | Environments |
   | --- | --- | --- |
   | `VITE_API_BASE_URL` | `https://aeronexus-api.onrender.com` (your URL from step 2) | Production, Preview, Development |

   No trailing slash. Must be `https://`.
4. **Deploy**. First build ~1 minute.
5. Copy the production URL, e.g. `https://aeronexus.vercel.app`.

> Vite **inlines** `VITE_*` variables at build time. Adding or changing
> `VITE_API_BASE_URL` later does nothing until you redeploy
> (**Deployments → ... → Redeploy**, with "Use existing build cache" **off**).

---

## 4. Connect the two (CORS) and verify

1. Back on Render → `aeronexus-api` → **Environment** → edit **CORS_ORIGINS** to
   the Vercel production URL, exactly:

   ```
   https://aeronexus.vercel.app
   ```

   No trailing slash, no `*`. Want preview deployments to work too? Add their
   origins comma-separated (`https://aeronexus-git-main-you.vercel.app,...`).
2. **Save Changes** — Render redeploys automatically (~2 min).
3. Open the Vercel site and check, in this order:
   - **Dashboard `/`** — 12 flights, 3 airports, 15 gates, 0 disruptions.
     Numbers proving the frontend reached the API, not a cached page.
   - **Flights `/flights`** — the 12 scheduled flights (AI101 HYD→BOM 10:00).
   - **Deep link** — open `/flights/1` directly and press **F5**. The detail
     page must reload, not 404 (this is the SPA rewrite working).
   - **Watch the network tab** — requests go to `aeronexus-api.onrender.com/api/...`
     and return `200`, not `CORS`/`net::ERR_FAILED`.
   - **Write path** — open AI101 → **Simulate 45 min delay**. You get a
     disruption, then **Run Agent Analysis**, **Trace Cascade**, and
     **Generate Recovery Plan** all populate. Then `/disruptions/1` survives a
     refresh. Finish with **Demo controls → Reset demo data** to return to the
     baseline.

Once those five checks pass, the public demo is live.

---

## 5. Failure modes

### "CORS policy: No 'Access-Control-Allow-Origin' header" / `net::ERR_FAILED` in console

The browser is on an origin that is not in `CORS_ORIGINS`.
- Render → Environment → `CORS_ORIGINS` must contain the **exact** origin shown
  in the address bar: scheme included, **no trailing slash**, no path.
  `https://app.vercel.app/` and `https://app.vercel.app` are different strings.
- One origin per comma, no spaces needed, never `*` while the API is
  credentialed.
- Changing the variable redeploys Render; wait for "live", then hard-reload the
  page (Ctrl/Cmd+Shift+R).

### 404 / "Page not found" when refreshing `/flights/12`

The SPA rewrite is missing or Vercel is not building the right directory.
- Confirm `frontend/vercel.json` exists in the deployed commit and contains the
  `rewrites` entry mapping `/(.*)` to `/index.html`.
- Confirm **Root Directory = `frontend`**. If it is blank, Vercel builds from the
  repo root, where `vercel.json` and `index.html` do not exist.
- Then **Redeploy** (rewrites are read at build time).

### Build fails: "No package.json found" / "vite: command not found"

Vercel's Root Directory is wrong — it is looking at the repo root or at
`backend/`. Set **Root Directory = `frontend`** and redeploy. The build command
`npm run build` must run in `/frontend`.

### Blank page, or "Cannot connect to server. Check if the backend is running."

The bundle was built without (or with the wrong) `VITE_API_BASE_URL`, so the
browser is calling `http://localhost:5000` — on a visitor's machine that is
their own computer, and the request fails.
- Vercel → Settings → Environment Variables → `VITE_API_BASE_URL` must be the
  Render https URL, scoped to Production (and Preview).
- **Redeploy with cache disabled**; the variable is baked into the JS at build
  time, so an old bundle keeps the old value.
- Verify in DevTools → Sources: search the built `index-*.js` for
  `onrender.com`; if it is absent, the env var was not present at build time.

### Dashboard loads but every panel says "Request failed" with `403`

`ENVIRONMENT=production` on Render while `ADMIN_TOKEN` is unset (or the UI
cannot send `X-Admin-Token`). Set `ENVIRONMENT=demo` for the public demo.

### API returns 502 / "Application failed to respond" on the first visit

Free-tier cold start — reload after ~60 s. If it persists, open **Logs** on
Render and look for the first traceback (most often a failed
`pip install` or a bad `Start Command`).

### Render logs show `ModuleNotFoundError: No module named 'wsgi'` or `'app'`

**Root Directory** is not `backend`, or the start command was edited. Use
`gunicorn wsgi:app ...` with Root Directory `backend`.

### The demo resets itself and disruptions vanish after a while

Expected on the free tier — see the SQLite section below. Nothing is broken.

---

## 6. Database: SQLite for the demo, managed Postgres when the data matters

The API reads `DATABASE_URL`. Left unset it uses SQLite at
`backend/aeronexus.db`. Point it at Postgres and the same code runs against a
managed instance — `backend/requirements.txt` ships `psycopg[binary]` and
`backend/config.py` accepts `postgres://`, `postgresql://` and
`postgresql+psycopg://`, normalising all three to the psycopg 3 driver.

**What SQLite costs on Render**

- Everything you do during one running instance is real database rows:
  simulated delays, cancellations, agent findings, cascade traces, recovery
  plans, notifications, timeline entries.
- Render's free web service has an **ephemeral filesystem**. The file is deleted
  whenever the service restarts, redeploys, or is moved — including after the
  free tier spins the service down from inactivity, and on every `git push`
  that triggers an auto-deploy.
- The next boot re-creates and re-seeds from scratch, so the site is never
  broken or empty: it just returns to the 2025-08-15 baseline (12 flights,
  0 disruptions). Demo state does not persist between visits if the instance
  recycled in between.
- Adding a Render **disk** would keep the file, but free instances cannot
  attach one and a single-disk SQLite does not survive scaling to more than one
  instance.

**Switching a deployment to managed Postgres**

1. Render dashboard → **New +** → **Postgres** → pick plan and region →
   **Create**. A paid plan is worth it if continuity matters: free databases
   expire, and backups depend on the plan.
2. Copy the **Internal Database URL** (starts `postgresql://`).
3. On `aeronexus-api` → **Environment** → add `DATABASE_URL` = that URL →
   **Save** (this redeploys).
4. First boot runs the Alembic baseline, then seeds: the schema is created by
   `flask db upgrade` (25 tables plus `alembic_version` at
   `b743bd28ffb2`), the demo dataset is loaded into it, and the log ends with
   `Seed verification : 49/49 checks passed`. There is no manual migration or
   stamp step — a fresh database is usable straight away, its data survives
   restarts/redeploys/spin-downs, and two instances share it.
5. From then on, schema changes go through Alembic, not `db.create_all()`:

   ```bash
   FLASK_APP=app flask db migrate -m "add x"   # review the generated file
   FLASK_APP=app flask db upgrade
   ```

   Never edit a revision that has already been applied anywhere. Run these with
   `FLASK_APP=app` (not `wsgi:app`): importing `wsgi` triggers the bootstrap,
   which would try to seed while you only meant to inspect the schema.

**Backups and restores**

- Render's Postgres page → **Backups** shows the automated snapshots and the
  plan's retention window. Check it before you need it.
- Test a restore: restore into a new database, point a throwaway service's
  `DATABASE_URL` at it, and confirm `/api/dashboard/stats` returns the counts you
  expect. A backup that has never been restored is not a backup.
- Ad-hoc export before anything destructive:

  ```bash
  pg_dump "$DATABASE_URL" > aeronexus-$(date +%F).sql
  ```

**Migrations in this repo**

`backend/migrations/` holds a single baseline revision
(`b743bd28ffb2_baseline_schema_for_the_demo_dataset`) generated from the current
models: `flask db upgrade` on an empty database yields exactly the 25 tables
`db.create_all()` produces. It replaced two older revisions that described an
earlier, larger schema and had never been applied, so an existing deployment
that predates this change (created by `db.create_all()`, so it has tables but no
`alembic_version`) should be `FLASK_APP=app flask db stamp head`-ed once rather
than upgraded. Local development is unchanged: SQLite, migrated and seeded on
first run; `python seed.py` re-creates the tables and stamps the same baseline,
so `flask db upgrade` stays a no-op afterwards.

---

## 7. Your checklist

1. Push the repo to GitHub (`main`).
2. Render → New + → Blueprint → pick the repo → Apply (or create the web
   service by hand with the table in §1b).
3. Set `CORS_ORIGINS` to a placeholder now (`http://localhost:5173`); add
   `GROQ_API_KEY` later if you want the LLM path. If the demo state has to
   survive a restart, create the Postgres instance and set `DATABASE_URL` now
   (§6).
4. Wait for the build; open `/api/health` and see `"status": "ok"`.
5. Copy the Render URL.
6. Vercel → Add New → Project → import the repo → **Root Directory `frontend`**,
   Framework `Vite`, build `npm run build`, output `dist`.
7. Add `VITE_API_BASE_URL` = Render URL (Production + Preview) → **Deploy**.
8. Copy the Vercel URL.
9. Render → `CORS_ORIGINS` = that Vercel URL → Save (auto redeploy).
10. Verify: dashboard numbers, `/flights/1` refresh, simulate a delay, reset.

## 8. Local development still works the same way

```bash
# terminal 1 — API on http://localhost:5000, DB auto-created and seeded
cd backend && python run.py

# terminal 2 — UI on http://localhost:5173
cd frontend && npm install && npm run dev
```

`.env` files are optional locally: `frontend/.env.example` and
`backend/.env.example` document every variable, and both sides fall back to
localhost defaults (`VITE_API_BASE_URL` → `http://localhost:5000`,
`CORS_ORIGINS` → the Vite dev/preview ports).
