# AI Purchase Order Reconciliation Agent

![CI](https://github.com/HardikPaghdar/ai-purchase-order-reconciliation-agent/actions/workflows/ci.yml/badge.svg)

Compare purchase orders, goods receipts and invoices, find discrepancies, and suggest SKU corrections for review.

**Interactive local case study** · Python · FastAPI · SQLite · responsive browser dashboard · no API key

## Live application screenshots

Captured from the running FastAPI dashboard in a real Chromium browser via the [successful GitHub Actions workflow](https://github.com/HardikPaghdar/ai-purchase-order-reconciliation-agent/actions/runs/52232561373). All displayed data is synthetic.

### Workflow result

![Actual dashboard after running the sample](docs/images/browser-workflow.png)

### Human review recorded

![Actual dashboard after confirmation](docs/images/browser-confirmed.png)

[Mobile screenshot](docs/images/browser-mobile.png) · [API execution report](docs/images/workflow.png) · [API review report](docs/images/confirmed.png)

The API reports are generated from executed API responses, not mock application screenshots.

## Case study
An accounts-payable team wants to reduce manual work checking a purchase order against the goods receipt and vendor invoice while keeping approval under explicit human control.

### Reconciliation behavior
- Exact match: all three references agree, SKU sets and quantities match, invoice prices match PO prices. A reviewer can record local match approval.
- Quantity, price, missing SKU or reference mismatch: exceptions block approval. A reviewer records a local escalation.
- Similar SKU: character-bigram TF-IDF ranks candidate corrections. Similarity is not permission to auto-match.
- Duplicate invoice: synthetic registry and previously approved local history prevent another approval. Transactional locking rechecks concurrent pending approvals.

All amounts use integer cents; input is manually entered CSV lines without headings. The rules intentionally require a full match (no partial delivery, tax, freight, discounts, currency conversion, tolerance or ERP integration). No invoice is paid.

## Workflow
```mermaid
flowchart LR
    A[Enter fictional sample] --> B[Validate]
    B --> C[Analyze and explain]
    C --> D{Human review}
    D --> E[Record local disposition]
    E --> F[SQLite audit and JSON export]
```

## Quick start

```bash
git clone https://github.com/HardikPaghdar/ai-purchase-order-reconciliation-agent.git
cd ai-purchase-order-reconciliation-agent
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Open [http://localhost:8000](http://localhost:8000), click **Load sample**, then **Run workflow**. Inspect the result, record the available review action, and export JSON. Run history persists locally in SQLite. Use `DEMO_DB` to select a separate database; this demo has no authentication and is for trusted local use only.

## API and sample data

```bash
curl -X POST http://localhost:8000/api/runs \
  -H 'Content-Type: application/json' \
  --data @examples/sample.json
```

Try [clean sample](examples/clean.json) as a second scenario. Visit [Swagger UI](http://localhost:8000/docs) while running. See [API reference](docs/API.md) and [Postman collection](docs/postman_collection.json).

## Tests and screenshots

```bash
python -m unittest discover -s tests -v
pip install playwright
python -m playwright install chromium
python scripts/capture_browser.py
```

The browser script verifies the real workflow, reviewer action, history persistence, download, and mobile layout, and records screenshots. The CI workflow runs backend and Chromium checks.

## Docker

```bash
docker build -t ai-purchase-order-reconciliation-agent .
docker run --rm -p 127.0.0.1:8000:8000 ai-purchase-order-reconciliation-agent
```

The container uses ephemeral local storage by default. See `.env.example` for the optional database path (set explicitly in the environment). 

## Project structure

- `app.py` — FastAPI routes, SQLite activity history, review actions
- `engine.py` — analysis and workflow logic
- `static/` — browser dashboard
- `demo.json` and `examples/` — configuration and fixtures
- `tests/` and `scripts/` — backend and browser checks
- `docs/` — API and demo artifacts

## Scope
This is a self-contained portfolio demonstration using synthetic data. There are no external API calls, production integrations, live credentials, or automated real-world decisions. Do not submit sensitive data. The code and screenshots illustrate a reproducible workflow, not measured production outcomes.
