# Healthcare Cost Navigator
Minimal FastAPI demo project.

## Quickstart (Docker Compose)

1. Start Postgres and API (uses project name `hcnav` to avoid clashes):

```bash
docker compose -p hcnav up -d db
```

2. (Optional) Build and start API container:

```bash
docker compose -p hcnav up -d api
```

3. Seed the database using the provided CSV (run locally or inside container):

From repo root (local venv):

```bash
./scripts/seed.sh --prices MUP_INP_RY24_P03_V10_DY22_PrvSvc.csv --limit 500
```

Or, if you started the `api` container:

```bash
./scripts/seed.sh --prices MUP_INP_RY24_P03_V10_DY22_PrvSvc.csv
```

4. Start the API (if not started via compose):

```bash
# run via uvicorn in venv
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The API will be reachable on host port 8010 (compose mapping) or 8000 if run locally.

## Endpoints

- GET /providers?drg=470&zip=10001&radius_km=40
	- Returns providers matching DRG description within radius (km) sorted by average_covered_charges.

- POST /ask
	- Body: {"question": "Who is cheapest for DRG 470 within 25 miles of 10001?"}
	- Uses OpenAI if `OPENAI_API_KEY` is set to translate NL to a simple intent JSON then runs grounded DB queries. If no key, a fallback parser handles common patterns.

## Sample cURL

Get providers:

```bash
curl 'http://localhost:8010/providers?drg=470&zip=10001&radius_km=40'
```

Ask the assistant:

```bash
curl -X POST http://localhost:8010/ask -H 'Content-Type: application/json' -d '{"question":"Who is cheapest for DRG 470 within 25 miles of 10001?"}'
```

Out-of-scope example:

```bash
curl -X POST http://localhost:8010/ask -H 'Content-Type: application/json' -d '{"question":"What is the weather today?"}'
```

## Example prompts for the AI assistant

1. "Who is cheapest for DRG 470 within 25 miles of 10001?"
2. "Which hospitals have the highest ratings for heart surgery near 10032?"
3. "Find the top 5 cheapest hospitals for DRG 470 in zip 10027 within 40 km."
4. "Which hospitals in 10001 offer DRG 470 and have ratings above 8?"
5. "What's the estimated average covered charge for DRG 470 at Mount Sinai Hospital?"

## Notes and next steps

- The project is intentionally minimal: no frontend styling, simple JSON responses.
- `etl.py` will drop and recreate tables by default; use `scripts/db_init.py` to just create tables without dropping.
- For production, swap random ratings for actual quality data, add indexes for geospatial queries (or PostGIS), and use Alembic for migrations.

> Disclaimer  
> This project is a **minimal demo created for a coding exercise**.  
> It is **not production-ready** and must **not be used for real-world business purposes**.  
> It contains simplified ETL, mock ratings, and limited error handling, intended only as a technical demonstration.