# CloudLedger · One invoice, two payments?

[![Build and test](https://github.com/JAycCJ/CloudLedger/actions/workflows/cloudledger.yml/badge.svg)](https://github.com/JAycCJ/CloudLedger/actions/workflows/cloudledger.yml)

**[One-page case study](docs/CloudLedger.pdf) · [90-second demo](docs/CloudLedger-Demo.mp4) · [AWS measurements](docs/AWS.md)**

A reviewer sees AUD 996.09 invoiced and AUD 1,992.18 paid. Two lines carry the same payment reference. CloudLedger shows both source rows so the reviewer can investigate before acting.

**[Download the interactive case study](https://github.com/JAycCJ/CloudLedger/raw/refs/heads/main/ui/public/story.html)** and open it locally in a browser. Choose an invoice, inspect the payment evidence and adjust when a second worker becomes available. No account, network or build is needed for the case study.

<img src="docs/case.png" width="680" alt="Invoice evidence, AWS processing timelines and an interactive delay simulation">

## Three experiments to inspect

| Question | Evidence |
|---|---|
| Can an old worker overwrite the recovered result? | [Four SQS sends, one stored report and a rejected stale write](cloud/recovery.py) |
| Did scaling help this burst? | [One warm worker took 30.55 s, scale-out took 37.50 s and two warm workers took 28.31 s](docs/AWS.md) |
| What if the extra capacity arrived sooner? | [Replay the traces with fixed job durations](showcase/build.py). At a 27-second delay, modelled time savings range from 0.6% to 23.9%. |

The Sydney backend produced 270 reports matching the local reference on synthetic data. Each configuration ran once. The replay is an offline sensitivity test. Regenerate it with `python -m showcase.build`.

## Reproduce the timing analysis with SQL

Run `python -m cloud.performance` from the repository root with Python 3.10+. The [SQLite query](cloud/performance.sql) reads data loaded from the three archived CSVs. No cloud account or packages are required.

| Capacity | Verified reports | Batch time | P95 queue wait | Second worker's first job |
|---|---:|---:|---:|---:|
| One warm worker | 90/90 | 30.55 s | 24.74 s | — |
| Scale from one to two | 90/90 | 37.50 s | 36.47 s | 26.54 s |
| Two warm workers | 90/90 | 28.31 s | 24.99 s | 0.68 s |

Two warm workers finished the batch 2.24 seconds sooner than one, but the 95th percentile queue wait was 0.25 seconds longer. For a queue-time target, I would repeat the trials before paying for more capacity. The [regression test](tests/test_performance.py) checks the SQL results against a separate Python calculation.

## Try it

With Docker Compose installed, run the following commands. The local demo needs no AWS credentials.

```sh
git clone https://github.com/JAycCJ/CloudLedger.git
cd CloudLedger
docker compose up --build -d
```

Open http://127.0.0.1:8765. Run `docker compose stop` to pause and keep the database. On macOS with Colima, the included Start.command and Stop.command scripts provide shortcuts.

1. Choose **Explore demo → Run sample**. Expect 120 invoice groups, 96 matched and 24 exceptions. A demo session is anonymous and loses access on sign-out. Create a local account to revisit reports after signing out.
2. Filter **Exceptions** and search for **INV-4011**. Select the invoice ID to inspect rows 20–22. Two payment entries share a reference. The report counts both payments and flags the reference and amount for review. Click **Export CSV** to download all rows, including those hidden by filters.
3. Use **Upload ledger** with [the example](examples/ledger.csv) or a single-sheet XLSX containing the same columns. Open **History** to switch runs.
4. Select **Scaling lab → Reversed predictions** to see how bad estimates affect queue latency. Change the illustrative hourly rate to compare compute spending.

## Data contract

Use only synthetic data on a trusted local computer. Inputs, outputs and local credentials persist in the Docker volume. Demo records persist after sign-out too. No automatic retention or production identity provider is configured.

Use UTF-8 CSV or a single worksheet with the exact header below. Maximum request size including multipart overhead is 5 MiB. The workbook expansion limit is 16 MB. Maximum 50,000 data rows.

```csv
kind,invoice_id,vendor_id,currency,amount_cents,payment_ref
invoice,INV-1,VEN-1,AUD,12500,
payment,INV-1,VEN-1,AUD,12500,TX-1
```

Use nonnegative integer cents up to ten digits, three uppercase currency letters, and identifiers of up to 64 characters starting with an ASCII letter or digit. Subsequent characters may also include dots, hyphens and underscores. Use text identifiers to preserve leading zeros. Do not use formulas. Payment references are required for payments and empty for invoices.

The matching key includes vendor, invoice ID and currency. Multiple payments can settle one invoice. Multiple invoices on a key and repeated payment references within a vendor and currency are review flags. Difference equals paid minus expected. The algorithm preserves duplicates in the totals. It does not infer fraud, convert currencies or support refunds.

## Local architecture

```mermaid
flowchart LR
  React --> Flask
  Flask --> DB[(SQLite WAL)]
  DB --> Worker
  Worker --> Engine[CSV and XLSX reconciliation]
  Engine --> DB
  Bench[Offline replay] --> JSON[benchmark.json]
  JSON --> Flask
```

The Flask API stores input and queue state in one transaction. A worker claims a job using a 20-second lease and renews it every third of that period. After expiry, another worker can reclaim it. Only the current unexpired epoch may commit a result. Computation may repeat. A manual retry resets the attempt budget while preserving the epoch counter. Invalid files fail immediately. Unexpected processing failures retry up to three total attempts with exponential delays. Failed rows remain in History for inspection and replay.

### HTTP interface

All POST requests require the custom header `X-Ledger: local` and session cookies. Use POST /api/session with JSON action demo, register, login or logout. Register and login also take user and password. GET /api/session returns the current account.

| Endpoint | Purpose |
|---|---|
| GET /api/template | Sample input |
| POST /api/jobs | Multipart file or sample=1 with Idempotency-Key. Reuse the key for transport retries. Different bytes with the same key return 409. A new button click creates a new key. |
| GET /api/jobs | Account history and status |
| GET /api/jobs/{id} | Status and report records |
| GET /api/jobs/{id}/evidence | Source entries filtered by invoice, vendor and currency for a completed job owned by this session |
| GET /api/jobs/{id}/report.csv | Complete report in integer cents |
| POST /api/jobs/{id}/retry | Replay a failed job |
| GET /api/lab | Precomputed simulation results |

## Offline scaling experiment

Run `python3 bench.py` to regenerate [the table](benchmark.json). Rebuild the Docker images to load new results. The simulation does not control local replicas or AWS resources.

Each seed fits a least-squares runtime estimator to 200 synthetic size/runtime examples independent of the evaluation trace. Six bursts of 60 jobs arrive five minutes apart. Each worker has one slot. Dynamic policies start at two workers and cap at twelve, with 60-second startup and decisions every 30 seconds. Each trial spans at least 30 minutes including final drain. Worker hours include startup and idle time. Reported waits are means of 30 within-run nearest-rank P95 values.

| Mixed bursts | P95 wait (s) | Wait over 120s | Worker hours per 1,000 jobs |
|---|---:|---:|---:|
| Fixed 12 workers | 126.23 | 6.81% | 16.67 |
| Queue length | 221.00 | 28.79% | 8.56 |
| Estimated work | 176.53 | 22.98% | 7.92 |
| Adaptive | 176.53 | 22.98% | 7.92 |

The count policy estimates 18 seconds per job. The work policy sums predicted queued seconds. Both divide by a 120-second target, round up and clamp to capacity bounds. The adaptive policy compares absolute errors on up to 60 recent completions, falling back to counts after at least ten observations when the constant baseline is more accurate.

Mixed bursts alternate short and long jobs. Reversing the size signal raises the unguarded work policy's P95 to 620.97s. Adaptive recovers to 221s at 8.77 worker hours per thousand jobs, above the count baseline's 8.56. No mixed policy achieves the 120s P95 target. These synthetic observations do not measure AWS latency, monetary savings or actual reconciliation throughput.

## Development and verification

From this directory, with Python 3.13 and Node 24 or compatible versions:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
(cd ui && npm ci && npm run build)
gunicorn -b 127.0.0.1:8766 app:app
```

Start `.venv/bin/python worker.py` in a second terminal in this directory. Run `cd ui && BASE_URL=http://127.0.0.1:8766 npm test` with local Chrome. For the Compose version use the default port 8765. Run `DOCKER_CONTEXT=colima .venv/bin/python tests/compose_smoke.py` only on a disposable test run as it restarts both services.

See [verification](VERIFICATION.md) and the [CI workflow](.github/workflows/cloudledger.yml).

## AWS deployment evidence

The Sydney lab ran 270 verified jobs across three EC2 capacity configurations. A private worker fleet processed S3 inputs through DynamoDB Streams, Lambda and SQS. The UI ran locally and connected through a separate test bridge. The cloud lab was temporary. Local Docker requires no AWS account.

See the [architecture, measured results, caveats, résumé bullets and reproduction steps](docs/AWS.md). Scaling lab displays recorded values alongside the separate simulation.
