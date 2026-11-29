# LeetCode Versus — Assignment 2

Live site: https://agarciaieu2024ui.z43.web.core.windows.net

Deployed commit: `e0911c57b9cd20d4611bf8c3ce0c4bdc05a6f01b`

## 1. Before and after

Assignment 1 was one process. FastAPI in `app/main.py` served the API and the built page, and every table lived in one SQLite file, `data/app.db`. The two domains were already named, but they shared that file and that process. ADR-2 put `room_problems` and `submissions` on the catalog side of a future split.

```mermaid
flowchart LR
    browser["Browser"]
    api["One FastAPI process"]
    db["SQLite data/app.db"]
    lc["LeetCode"]
    browser --> api
    api --> db
    api --> lc
```

Assignment 2 runs the two domains as two services. Catalog owns problems and topics. Matches owns rooms, players, and solves. Each has its own database and its own container. The page is no longer served by either API. It is a static site and calls both.

```mermaid
flowchart LR
    browser["Browser: ui/"]
    cat["catalog"]
    mat["matches"]
    cdb["catalog database"]
    mdb["matches database"]
    lc["LeetCode"]
    browser -->|"GET /filters"| cat
    browser -->|"rooms, join, start"| mat
    mat -->|"POST /problems/pick, GET /problems"| cat
    cat --> cdb
    mat --> mdb
    cat --> lc
    mat --> lc
```

The seam moved. Scoring reads `rooms`, `room_players`, `room_problems`, and `submissions` together, so those tables stayed in matches. Catalog never hears about a room. Matches stores catalog problem ids as plain integers, with no foreign key across databases. Two calls cross the seam, both from matches: `POST /problems/pick` when a room is created, and `GET /problems?ids=` when a room is shown. The page calls catalog only for `GET /filters`. ADR-6 records that choice. ADR-2 is marked superseded.

If catalog does not answer, creating a room fails with 503 before matches writes anything. Opening a room still returns the players and scores, with `problems` empty and `problems_unavailable` true. Section 5 shows that on the running stack.

## 2. Deployment

```mermaid
flowchart LR
    git["GitHub main"]
    gha["GitHub Actions CD"]
    ghcr["ghcr.io/agarcia246"]
    ui["agarciaieu2024ui"]
    cat["agarcia-ieu2024-catalog"]
    mat["agarcia-ieu2024-matches"]
    sql["agarcia-ieu2024-sql2"]
    git --> gha
    gha --> ghcr
    ghcr --> cat
    ghcr --> mat
    gha --> ui
    cat --> sql
    mat --> sql
    ui -->|"browser calls both"| cat
    ui --> mat
```

Everything is in `rg-agarcia-ieu2024`.

| Resource | Name | Role |
|---|---|---|
| Storage static website | `agarciaieu2024ui` | The page. `spaincentral`. |
| Container Apps environment | `agarcia-ieu2024-env` | Both apps. `spaincentral`. |
| Log Analytics workspace | `workspace-rgagarciaieu2024pXM6` | Created with the environment. Pay per GB. |
| Container App | `agarcia-ieu2024-catalog` | 0.25 vCPU, 0.5 Gi, 0 to 1 replica. |
| Container App | `agarcia-ieu2024-matches` | Same shape. Calls catalog over public HTTPS. |
| SQL server | `agarcia-ieu2024-sql2` | `swedencentral`. |
| SQL database | `agarcia-ieu2024-catalog-db` | Serverless GP Gen5, 0.5–1 vCore, 32 GB, pause at 60 min, free offer. |
| SQL database | `agarcia-ieu2024-matches-db` | Same offer, separate database and login. |
| Managed identity | `agarcia-ieu2024-github` | OIDC for CD. Contributor on this group only. |

The public URL is the storage website: https://agarciaieu2024ui.z43.web.core.windows.net. Both apps have public ingress because the browser calls them. CORS is set in each service to that origin. CD is the only thing that changes images, env vars, secrets, and the files in `$web` after the initial setup. The commands for that setup are in `docs/README.md`.

## 3. Databases after migration 002

Catalog, from `services/catalog/migrations/001_init.sql`:

```mermaid
erDiagram
    topics ||--o{ problem_topics : has
    problems ||--o{ problem_topics : has
    topics {
        int id
        string topic_name
    }
    problems {
        int id
        string title
        string lc_id
        string lc_url
        string difficulty
    }
    problem_topics {
        int id
        int problem_id
        int topic_id
    }
```

Matches, from `001_init.sql` plus `002_rooms_add_problem_count.sql`. `problem_id` on `room_problems` and `submissions` is a catalog id, not a foreign key.

```mermaid
erDiagram
    players ||--o{ rooms : hosts
    rooms ||--o{ room_players : has
    players ||--o{ room_players : plays
    rooms ||--o{ room_problems : deals
    rooms ||--o{ submissions : records
    players ||--o{ submissions : sends
    rooms {
        int id
        string room_code
        int host_id
        string current_status
        int duration_min
        int problem_count
        string creation_time
    }
    room_problems {
        int id
        int room_id
        int problem_id
        int display_order
    }
```

`002` adds `rooms.problem_count`. The column is `INT NOT NULL` with default 0, then an `UPDATE` sets it to the number of rows already in `room_problems` for that room. Old rows stay. The file is not edited after it is applied. A later change would be `003_....sql`.

## 4. Migration evidence on Azure

Three rooms were created through the live site on 28 November while only `001_init.sql` was applied. Pull request [#8](https://github.com/agarcia246/leetcode_versus2/pull/8) was merged at 19:47 UTC. CD run [46182974131](https://github.com/agarcia246/leetcode_versus2/actions/runs/46182974131) succeeded and deployed `e0911c57`.

The matches container logged:

```text
2026-11-28 19:50:03,769 INFO app.migrations applied migration 002_rooms_add_problem_count.sql
```

Before the merge, `schema_migrations` contained only `001_init.sql` (applied 19:28:49 UTC). The rooms were DWIYPL, CEJGGL, and GXRYTW, status `Created`, with 2, 3, and 4 rows in `room_problems`. There was no `problem_count` column.

After the deploy, queried again on 29 November, the same three ids, codes, hosts, durations, and creation times are still there. `schema_migrations` also has `002_rooms_add_problem_count.sql` at 19:50:03 UTC. `problem_count` is 2, 3, and 4. Status is now `Inactive` because each lobby sat longer than its duration without being started. That is the lobby rule, not a dropped row.

![Rooms before and after migration 002](evidence/migration-002-evidence.png)

## 5. Partial failure

Local compose, http://localhost:8080.

With catalog stopped, creating a room shows the 503 from matches:

![Create room while catalog is stopped](evidence/catalog-down-create-error.png)

The same outage does not wipe a room that already exists. Room RNPMJT still shows both players and their scores. Problem titles are missing, and the page says so. Matches skips LeetCode polling on that round because it needs catalog's slugs.

![Room view while catalog is stopped](evidence/catalog-down-room-view.png)

With matches stopped and catalog running, `GET /filters` still returns the topic list. The form shows Easy and Array. Matches on port 8002 does not answer.

![Filters while matches is stopped](evidence/matches-down-filters.png)

## 6. Pipeline

CD on `main` runs CI on the same SHA, pushes the two images tagged with that SHA, deploys them, uploads the page, and waits for `/health`.

The failed run that was fixed is [46181008379](https://github.com/agarcia246/leetcode_versus2/actions/runs/46181008379). Attempt 1 died in `azure/login` with `AADSTS700213`. The federated credential was the name form `repo:agarcia246/leetcode_versus2:ref:refs/heads/main`. GitHub sent the numeric form `repo:agarcia246@57685766/leetcode_versus2@1460505550:ref:refs/heads/main`. A second credential was added for that subject and the deploy job was re-run. The later jobs passed, and both `/health` checks returned 200.

The migration deploy above is the successful run on `main` after that: [46182974131](https://github.com/agarcia246/leetcode_versus2/actions/runs/46182974131).

CI never connects to the Azure SQL databases. Tests run against a SQL Server container that the workflow starts and throws away. Live LeetCode calls, browser end-to-end tests, and the Azure resource creation itself are outside that gate. ADR-9 says why.

## 7. AI disclosure

I acknowledge the use of Nebula One, Claude Code, and Cursor to plan, draft, and check this project. The row-by-row log is `docs/AI_USAGE.md`.
