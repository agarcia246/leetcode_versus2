# LeetCode Versus

Timed head-to-head LeetCode matches. A host picks a duration, a difficulty, a topic, and how many problems to play. Friends join with a 6-letter room code, solve on leetcode.com, and this app scores the match from each player's public submissions.

Two services do that work. `catalog` knows LeetCode problems and topics. `matches` knows rooms, players, and scores. Each has its own database. The page is a static site and calls both.

Live site: https://agarciaieu2024ui.z43.web.core.windows.net

## Run it with compose

From the repository root, with Docker running:

```bash
docker compose up --build
```

Open http://localhost:8080.

| Container | What it does | Port on the host |
|---|---|---|
| `sqlserver` | SQL Server 2022. Not published. | — |
| `db-init` | Runs `db/init.sql` once, then exits. | — |
| `catalog` | Problem list, filters, problem picking. | 8001 |
| `matches` | Rooms, scoring, calls catalog at `http://catalog:8000`. | 8002 |
| `ui-build` | `npm ci && npm run build`, then exits. | — |
| `ui` | nginx serving `ui/dist`. | 8080 |

Passwords default to local-only values (`LocalOnlySa1`, `LocalCatalog1`, `LocalMatches1`). Copy `.env.example` to `.env` to override them. `.env` is gitignored.

`db/init.sql` creates the `catalog` and `matches` databases and the logins `catalog_app` and `matches_app`. Each login is a user only in its own database. A second `docker compose up` does not create them again, and each service applies a migration file only once.

LeetCode's public API has to be reachable to create a room or score a solve. A player only scores if that profile exposes recent submissions.

## Run one service

`docker compose up catalog` starts SQL Server, runs `db-init`, and starts catalog. Matches stays down. Catalog answers on http://localhost:8001 (`GET /health`, `GET /filters`).

`docker compose up matches` does the same for matches on http://localhost:8002. Creating or viewing a room also needs catalog, because matches calls it at `http://catalog:8000`.

To run a service as a process on the host, install that service's dependencies and point `DATABASE_URL` at a SQL Server it can reach. Compose does not publish port 1433, so the usual way to run one service is the `docker compose up <service>` command above.

```bash
cd services/catalog
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL='mssql+pymssql://catalog_app:LocalCatalog1@localhost:1433/catalog'
export CORS_ORIGINS='http://localhost:8080'
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Matches needs the same kind of URL for the `matches` database, plus `CATALOG_URL` (default `http://catalog:8000`) and `CATALOG_TIMEOUT_S` (default `20`).

## Tests and coverage

CI is the run that counts. For one service on your machine, from `services/catalog` or `services/matches`, with that service's virtualenv:

```bash
pip install -r requirements-dev.txt
ruff check .
python -m pytest --cov=app --cov-report=term --cov-fail-under=70
```

Without `DATABASE_URL` set to a `mssql+...` URL, pytest uses an in-memory SQLite database. CI does not. The `test` job in `.github/workflows/ci.yml` starts `mcr.microsoft.com/mssql/server:2022-latest`, creates `test_catalog` or `test_matches`, and runs the same pytest command against SQL Server. The gate is 70% of `app`. On the pipeline commit, catalog was about 91% and matches about 95% (ADR-9).

The cross-seam tests live in `services/matches/tests/`. They hit a real SQL Server database and stub catalog's HTTP API with `responses`. They cover a room created and then read, a 400, a 502, a 503, a timeout, and a room view that still returns players when catalog is down.

## How deployment works

`.github/workflows/cd.yml` runs only on a push to `main`.

1. It calls `.github/workflows/ci.yml` on that commit. A failed test, lint, contract check, image build, or UI build stops the deploy.
2. It builds `services/catalog` and `services/matches` and pushes `ghcr.io/agarcia246/leetcode-<service>:<full sha>`. `provenance` is false, because Container Apps rejects those attestations. Tags are the commit SHA, not `latest`.
3. `azure/login` uses OpenID Connect as the managed identity `agarcia-ieu2024-github`. No Azure password is stored in GitHub. The identity is Contributor on `rg-agarcia-ieu2024` only, and the federated credential accepts runs on `main` only.
4. Each database password from GitHub Secrets is URL-encoded into a connection string and stored as the Container App secret `db-url`. The app receives `DATABASE_URL=secretref:db-url`.
5. The UI is built in the runner. `dist/config.js` is written with the live catalog and matches URLs, then uploaded to the `$web` container of `agarciaieu2024ui`.
6. The job polls `GET /health` on both apps for up to five minutes (30 tries, 10 seconds apart) so a cold start and a paused database can finish.

CI itself (`.github/workflows/ci.yml`) also runs on pull requests and on pushes to branches other than `main`. A push to `main` does not start CI twice: CD calls it.

## Azure setup, once

These commands created the resources. Passwords were typed in the shell and saved as GitHub secrets. They are not in the repo. The region for the group, storage, and Container Apps is `spaincentral`. The SQL server is in `swedencentral` under the name `agarcia-ieu2024-sql2`, because the name `agarcia-ieu2024-sql` was stuck in regions where the free offer would not provision.

```bash
az account set --subscription "Azure for Students"
PREFIX=agarcia-ieu2024
RG=rg-$PREFIX
az group create -n "$RG" -l spaincentral

az storage account create -n agarciaieu2024ui -g "$RG" -l spaincentral --sku Standard_LRS
az storage blob service-properties update --account-name agarciaieu2024ui \
  --static-website --index-document index.html --404-document index.html

az sql server create -n agarcia-ieu2024-sql2 -g "$RG" -l swedencentral \
  --admin-user sqladmin --admin-password '<set in the shell, not committed>'
az sql server firewall-rule create -g "$RG" -s agarcia-ieu2024-sql2 \
  -n AllowAzureServices --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
for svc in catalog matches; do
  az sql db create -g "$RG" -s agarcia-ieu2024-sql2 -n "$PREFIX-$svc-db" \
    --edition GeneralPurpose --family Gen5 --capacity 1 --min-capacity 0.5 \
    --compute-model Serverless --auto-pause-delay 60 --use-free-limit true
done
```

Contained users `catalog_app` and `matches_app` were created the same way as `db/init.sql`: each login is a user only in its own database, with `db_ddladmin`, `db_datareader`, and `db_datawriter`. The firewall was opened to this machine for that step and closed afterwards. Azure services stay allowed.

```bash
az containerapp env create -n "$PREFIX-env" -g "$RG" -l spaincentral
for svc in catalog matches; do
  az containerapp create -n "$PREFIX-$svc" -g "$RG" \
    --environment "$PREFIX-env" --image mcr.microsoft.com/k8se/quickstart:latest \
    --ingress external --target-port 8000 \
    --min-replicas 0 --max-replicas 1 --cpu 0.25 --memory 0.5Gi
done

az identity create -n "$PREFIX-github" -g "$RG"
# Contributor on $RG only, then a federated credential whose subject is
# repo:agarcia246/leetcode_versus2:ref:refs/heads/main
```

The first CD run failed in `azure/login` with `AADSTS700213`: GitHub sent the numeric subject `repo:agarcia246@57685766/leetcode_versus2@1460505550:ref:refs/heads/main`. A second federated credential was added for that subject and the deploy job was re-run. That run is https://github.com/agarcia246/leetcode_versus2/actions/runs/46181008379.

GitHub variables: `PREFIX`, `RESOURCE_GROUP`, `SQL_SERVER` (`agarcia-ieu2024-sql2`), `UI_STORAGE`. GitHub secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `CATALOG_DB_PASSWORD`, `MATCHES_DB_PASSWORD`.

`amartini@faculty.ie.edu` and `bserra@faculty.ie.edu` have Reader on `rg-agarcia-ieu2024`.

After this setup, deploys change only what CD sets: the image, the env vars, the secret, and the files in `$web`.

## Configuration

Every variable a service reads is listed in `system.yaml`.

| Variable | Where | Default | What it does |
|---|---|---|---|
| `HOST` | both | `0.0.0.0` | Bind address |
| `PORT` | both | `8000` | Listen port |
| `GIT_SHA` | both | `dev` | Value returned by `/health` |
| `DATABASE_URL` | both | none (secret) | That service's SQL Server URL |
| `CORS_ORIGINS` | both | localhost 8080 and 5173 | Allowed browser origins |
| `CATALOG_URL` | matches | `http://catalog:8000` | Catalog base URL |
| `CATALOG_TIMEOUT_S` | matches | `20` | Timeout for those HTTP calls |

On Azure, CD sets `CORS_ORIGINS` to the static website origin and `CATALOG_URL` to the catalog app's public HTTPS URL.

## AI disclosure

I acknowledge the use of Nebula One, Claude Code, and Cursor to plan, draft, and check this project. Nebula One was used while the Assignment 1 schema and API were being designed. Claude Code and Cursor were used for the split, the containers, the pipeline, the Azure setup, and these write-ups. What I kept, what I changed, and what I rejected is in `docs/AI_USAGE.md`. I reviewed that output before it was committed.
