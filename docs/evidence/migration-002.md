# Migration 002 evidence

Live matches database: `agarcia-ieu2024-matches-db` on `agarcia-ieu2024-sql2`.

Pull request: https://github.com/agarcia246/leetcode_versus2/pull/8
Merged: 2026-11-28 19:47:09 UTC, merge commit `e0911c57b9cd20d4611bf8c3ce0c4bdc05a6f01b`.
CD run (success): https://github.com/agarcia246/leetcode_versus2/actions/runs/46182974131

Startup log, container app `agarcia-ieu2024-matches`, revision `agarcia-ieu2024-matches--latest`:

```text
2026-11-28 19:50:03,769 INFO app.migrations applied migration 002_rooms_add_problem_count.sql
```

## Before (queried 2026-11-28, before the merge)

`SELECT version, applied_at FROM schema_migrations ORDER BY version;`

| version | applied_at |
|---|---|
| 001_init.sql | 2026-11-28 19:28:49.018776 |

`SELECT id, room_code, host_id, current_status, duration_min, creation_time FROM rooms ORDER BY id;`

| id | room_code | host_id | current_status | duration_min | creation_time |
|---|---|---|---|---|---|
| 1 | DWIYPL | 1 | Created | 30 | 2026-11-28T19:30:52.104118+00:00 |
| 2 | CEJGGL | 2 | Created | 45 | 2026-11-28T19:31:48.255776+00:00 |
| 3 | GXRYTW | 1 | Created | 60 | 2026-11-28T19:32:10.151061+00:00 |

`SELECT room_id, COUNT(*) AS dealt_problems FROM room_problems GROUP BY room_id ORDER BY room_id;`

| room_id | dealt_problems |
|---|---|
| 1 | 2 |
| 2 | 3 |
| 3 | 4 |

There was no `problem_count` column yet.

## After (queried 2026-11-29)

`SELECT version, CONVERT(varchar(30), applied_at, 121) AS applied_at FROM schema_migrations ORDER BY version;`

| version | applied_at |
|---|---|
| 001_init.sql | 2026-11-28 19:28:49.0187762 |
| 002_rooms_add_problem_count.sql | 2026-11-28 19:50:03.5600811 |

`SELECT id, room_code, host_id, current_status, duration_min, problem_count, creation_time FROM rooms ORDER BY id;`

| id | room_code | host_id | current_status | duration_min | problem_count | creation_time |
|---|---|---|---|---|---|---|
| 1 | DWIYPL | 1 | Inactive | 30 | 2 | 2026-11-28T19:30:52.104118+00:00 |
| 2 | CEJGGL | 2 | Inactive | 45 | 3 | 2026-11-28T19:31:48.255776+00:00 |
| 3 | GXRYTW | 1 | Inactive | 60 | 4 | 2026-11-28T19:32:10.151061+00:00 |

`SELECT room_id, COUNT(*) AS n FROM room_problems GROUP BY room_id ORDER BY room_id;`

| room_id | n |
|---|---|
| 1 | 2 |
| 2 | 3 |
| 3 | 4 |

Same three rows, same ids, codes, hosts, durations, and creation times. `problem_count` matches the existing `room_problems` counts. Status changed from `Created` to `Inactive` because each lobby sat longer than its duration without being started. That is the lobby expiry rule, not the migration.
