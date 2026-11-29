# Partial-failure evidence (local compose)

Stack: `docker compose` at http://localhost:8080. Catalog is port 8001, matches is port 8002.

## Catalog stopped

`docker compose stop catalog`

Creating a room returns 503 from matches:

```text
{"detail":"The problem catalog is unavailable right now. Try again in a moment."}
```

The page shows that sentence in red. Screenshot: `catalog-down-create-error.png`.

An existing room still loads. `GET /rooms/RNPMJT` returned 200:

```text
{"room_code":"RNPMJT","status":"Created","problem_count":1,
 "players":[{"username":"lee215","score":0},{"username":"votrubac","score":0}],
 "problems":[],"problems_unavailable":true}
```

The page keeps the scoreboard and says problem details are unavailable. Screenshot: `catalog-down-room-view.png`.

## Matches stopped

`docker compose start catalog` then `docker compose stop matches`.

`GET http://127.0.0.1:8001/filters` returned 200 with 75 topics. `GET http://127.0.0.1:8002/health` could not connect.

The page still fills Difficulty and Topic from catalog (Array is selected). Screenshot: `matches-down-filters.png`.
