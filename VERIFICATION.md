# Local acceptance matrix

| Path | Required evidence |
|---|---|
| Browser | Empty workspace → demo → results → filter → download → reload, mobile and desktop |
| Input | CSV/XLSX, invalid and oversized input, duplicate and missing records |
| Isolation | Separate sessions, same key replay, conflicting content |
| Worker | Concurrent claims, expiry, stale writes, retries, dead letter and requeue |
| Scaling | Calibrated and degraded predictions compared on identical traces |
| Packaging | Native process, Compose, infrastructure validation, original regression suite |

## Evidence · 2026-12-16

Tested the local working tree in cloudledger on macOS arm64, using Python 3.13, Docker Compose on Colima and Chrome. The app was served from the production Vite build by Gunicorn.

| Check | Result | Observation |
|---|---|---|
| Python unit and integration tests | PASS | 12 passed with .venv/bin/python -m pytest -q. Includes XLSX trailing blanks, account isolation, invalid data, duplicate submissions, 8 concurrent claimants, actual child process exit and recovery, late writes, retries and drift. |
| Previous offline experiment | PASS | 5 passed with python3 -m unittest discover -s ../portfolio |
| Browser | PASS | Playwright flow.spec.js passed against Docker on 8765 and native on 8766. Verified 120 groups, 24 exceptions, pagination, empty search, 121 CSV lines, reload, malformed and valid uploads, history, lab and logout. Screenshots in docs. |
| Mobile | PASS | Chrome 375px viewport, no document overflow. Records switch to labelled cards. No real phone tested. |
| Container restart | PASS | tests/compose_smoke.py sent an XLSX twice with one key, confirmed the same job ID and identical downloaded bytes before and after restart. |
| Mac scripts | PASS | Stop.command stopped both services. Start.command started them and /api/session responded. |
| Infrastructure syntax | PASS | terraform 1.12.2 init -backend=false, fmt -check and validate with AWS provider 6.75.0. |
| Continuous integration | [Run history](https://github.com/JAycCJ/CloudLedger/actions) | GitHub tests the local Docker build without AWS credentials. |

Use synthetic inputs only. Local sessions, SQLite storage and synthetic queue simulation have not been evaluated as a public deployment. The simulator provides no real AWS cost measurements.

## Sydney lab · 16 December 2026

- Terraform applied 16 resources. Recorded 270 first-attempt completions and 270 matching report digests. See [raw measurements and scope](docs/AWS.md).
- PASS on expired lease, duplicate delivery, single stored result and stale update rejection.
- PASS on the Chrome workflow against the native bridge with AWS workers. PASS on rebuilt local Compose UI including the recorded results table. Screenshot in docs/scaling.png.
- The AWS processing stack was ephemeral. The monthly budget is separate from that stack.
- Terraform teardown reported 16 destroyed and an empty resource list. AWS checks showed both instances terminated, no EBS volumes, no lab bucket, queues, table, Lambda, group or CloudWatch alarm remaining. The trial bucket held 282 temporary objects, all removed.
- Final local pytest run passed 13 tests including validation of the AWS chart against all three recorded traces.

## Interactive case study

The packaged version passed 15 Python tests and two Playwright scenarios. Checks include replay bounds, access to source rows by invoice owner, dialog keyboard dismissal, mobile layout and the interactive workload slider.
