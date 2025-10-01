1) Clean everything (one-time deep reset)

⚠️ This wipes the Postgres volume (fresh DB).

# from project root
docker compose -f docker-compose.yml -f docker-compose.test.yml down -v --remove-orphans
docker images | awk '/postgres_demo_app-api/ {print $3}' | xargs -r docker rmi
docker builder prune -af   # optional but recommended

2) Run the app (manual mode)
docker compose up --build
# API: http://localhost:8000
# Docs (Swagger UI): http://localhost:8000/docs

2a) Manual API smoke tests (curl)
# Health
curl -s http://localhost:8000/health | jq .

# Create users
curl -sX POST http://localhost:8000/users -H 'content-type: application/json' \
  -d '{"name":"Alice","email":"alice@example.com","balance":100,"meta":{"role":"admin"}}' | jq .
curl -sX POST http://localhost:8000/users -H 'content-type: application/json' \
  -d '{"name":"Bob","email":"bob@example.com","balance":25,"meta":{"role":"user"}}' | jq .

# List, get by id
curl -s http://localhost:8000/users | jq .
curl -s http://localhost:8000/users/1 | jq .

# Patch
curl -sX PATCH http://localhost:8000/users/1 -H 'content-type: application/json' \
  -d '{"balance":120,"meta":{"role":"admin","dept":"R&D"}}' | jq .

# Upsert (by email)
curl -sX PUT http://localhost:8000/users/upsert -H 'content-type: application/json' \
  -d '{"name":"Alice A.","email":"alice@example.com","balance":150,"meta":{"role":"admin","dept":"R&D"}}' | jq .

# Transfer funds
curl -sX POST http://localhost:8000/transfer -H 'content-type: application/json' \
  -d '{"from_id":1,"to_id":2,"amount":20}' | jq .

# By meta (the previously failing route)
curl -s 'http://localhost:8000/users/by_meta?key=role&value=admin' | jq .

# Aggregate
curl -s http://localhost:8000/stats/total_balance | jq .

2b) Browser-based tests (no extra tools)

You have two easy options:

Option 1 — Swagger UI (point-and-click)

Open http://localhost:8000/docs
 in your browser.

Expand each endpoint and click Try it out → fill fields → Execute.

Create two users via POST /users.

Verify with GET /users and GET /users/{user_id}.

Patch via PATCH /users/{user_id}.

Upsert via PUT /users/upsert.

Transfer via POST /transfer.

Test the fix: run GET /users/by_meta with key=role, value=admin.

Check totals via GET /stats/total_balance.

Option 2 — Browser DevTools Console (same origin)

With the app running, open http://localhost:8000
 in your browser.

Open DevTools Console and run:

// Health
await (await fetch('/health')).json();

// Create two users
await fetch('/users',{method:'POST',headers:{'content-type':'application/json'},
  body: JSON.stringify({name:'Alice',email:'alice@example.com',balance:100,meta:{role:'admin'}})}).then(r=>r.json());

await fetch('/users',{method:'POST',headers:{'content-type':'application/json'},
  body: JSON.stringify({name:'Bob',email:'bob@example.com',balance:25,meta:{role:'user'}})}).then(r=>r.json());

// List and by_meta
await (await fetch('/users')).json();
await (await fetch('/users/by_meta?key=role&value=admin')).json();

// Transfer (adjust IDs if needed)
await fetch('/transfer',{method:'POST',headers:{'content-type':'application/json'},
  body: JSON.stringify({from_id:1,to_id:2,amount:20})}).then(r=>r.json());

// Totals
await (await fetch('/stats/total_balance')).json();


Tip: Using relative URLs (/users, /users/by_meta?...) from http://localhost:8000 avoids CORS.

3) Run the automated tests (tester container)

Single run (builds, waits for /health, runs pytest, then exits):

docker compose -f docker-compose.yml -f docker-compose.test.yml \
  up --build --abort-on-container-exit tester


Quick re-run (no rebuild unless files changed):

docker compose -f docker-compose.yml -f docker-compose.test.yml \
  up --abort-on-container-exit tester


Clean re-run (wipe DB volume too):

docker compose -f docker-compose.yml -f docker-compose.test.yml down -v --remove-orphans
docker compose -f docker-compose.yml -f docker-compose.test.yml up --build --abort-on-container-exit tester

4) Handy troubleshooting (only if needed)
# Follow API logs during tests
docker compose logs -f api

# Confirm the code inside the container (sanity-check)
docker compose exec api sh -lc 'sed -n "1,260p" /app/main.py'

# Check /health from inside tester
docker compose run --rm tester sh -lc 'python - <<PY
import os, requests as r; BASE=os.getenv("BASE_URL","http://api:8000")
print(r.get(f"{BASE}/health").status_code)
PY'
