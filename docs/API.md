# API reference — AI Purchase Order Reconciliation Agent

Base: `http://localhost:8000`. Start the local server first.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /health | Simulation health |
| GET | /api/config | Sample, UI field metadata |
| POST | /api/runs | Validate and analyze request JSON; returns 201 with run ID |
| GET | /api/runs | Last 20 local runs |
| POST | /api/runs/:id/action | Record one allowed review action; JSON action field |
| GET | /api/runs/:id/download | Download run JSON |

Example request: [sample.json](../examples/sample.json). Response includes `id`, `created`, `status`, `metrics`, `rows`, `table`, `stages`, `model`, `actions`. Reconciliation adds exact cents, invoice reference, exception list, and candidate suggestions.

To record a review, copy the returned ID and an exact string from the returned actions list.

```bash
curl -X POST http://localhost:8000/api/runs/RUN_ID/action \
  -H 'Content-Type: application/json' \
  -d '{"action":"Record exception escalation"}'
```

422: invalid input; 404: run not found; 409: stale or unavailable action or duplicate approval. No external action or real-world disposition is performed. The local app is not designed for public access.
