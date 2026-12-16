# CloudLedger on AWS · Sydney, 16 December 2026

A temporary AWS processing backend was provisioned with Terraform. The browser and Flask API ran on localhost. No public application endpoint was exposed. The normal Docker version is independent of AWS and displays the recorded results.

![Measured and simulated results](scaling.png)

## Architecture tested

```mermaid
flowchart LR
  A[Local Flask API] --> B[Isolated bridge]
  B --> S[Private S3 inputs]
  B --> D[DynamoDB jobs]
  D -->|Stream| L[Lambda dispatcher]
  L --> Q[SQS]
  Q --> E[EC2 Auto Scaling group]
  Q -->|Redrive| F[Dead-letter queue]
  F --> M[CloudWatch alarm]
  S --> E
  E --> R[S3 attempt reports]
  E -->|Conditional commit| D
  R --> B
```

The browser workflow ran through the bridge in an isolated synthetic workspace. Playwright verified sample processing, exception filtering, report download, reload, malformed input handling, a second valid upload and history. The separate load generator submitted directly to DynamoDB with staged S3 objects to isolate the backend.

## Measured results

| Configuration | Jobs by worker | Batch duration | P95 wait | P95 submission to commit | Effective jobs/min |
|---|---:|---:|---:|---:|---:|
| [One warm worker](aws-one.csv) | 90 | 30.55 s | 24.74 s | 24.92 s | 176.8 |
| [Scale from one to two](aws-adaptive.csv) | 56 + 34 | 37.50 s | 36.47 s | 36.71 s | 144.0 |
| [Two warm workers](aws-two.csv) | 47 + 43 | 28.31 s | 24.99 s | 25.97 s | 190.8 |

- One burst per configuration, 90 jobs each, eight submission threads. Alternating 1,200 and 12,000 invoice groups, 594,000 groups per burst. Inputs were reused. Counts represent repeated processing of synthetic records.
- All 270 jobs completed on their first recorded attempt. Every stored JSON report matched the digest of the same engine's local output. This checks transport and processing consistency. Separate unit tests check the business rules.
- The timer starts just before submission and ends at the last worker's completion timestamp immediately before the conditional database write. Input staging, client-side validation and report downloads are outside the interval. Client and worker timestamps come from different clocks. P95 uses nearest rank. Rates extrapolate short bursts to a minute.
- The local controller used mean processing times measured in the first burst by file class. It requested a second t3.micro when estimated queued work exceeded 12 seconds. The second worker first claimed work 26.54 seconds into the burst. Scaling during this burst finished later than keeping one worker. Two prewarmed workers gave the best batch time, while one worker had the lowest P95. One trial per setup cannot isolate startup latency from instance variability or establish sustained throughput.
- The offline linear regression and error-based fallback remain simulation experiments. The live controller was a bounded scale-out test, with no continuous predictive service.
- A separate recovery test inserted an expired lease, sent four SQS messages for that job, checked one S3 report, verified its contents and confirmed a stale epoch was denied a DynamoDB write. This deliberately injected a state, without killing a production worker. The browser's invalid input produced an expected failed job outside the 270-job benchmark.
- The worker group had a maximum of two t3.micro instances, no inbound security group rules and a one-off 25-minute scale-to-zero schedule. The queue alarm had no external action. Budget alerts are independent of Terraform. No billed cost savings are claimed.

## Reproduce the report locally without AWS

From cloudledger run `python -m cloud.summarize` to regenerate ui/aws-results.json from the three CSV traces. Run `python bench.py` separately for the offline benchmark. Rebuild the local container to display changes.

## Reproduce the cloud lab only with a budget and a disposable workspace

This creates billable resources. Use a fresh Terraform state, an empty lab namespace, AWS CLI v2 temporary credentials, Terraform 1.12.2 and a default Sydney VPC with public subnets. Keep the local terminal active for cleanup. Use only the synthetic fixture. The budget is intentionally outside the stack.

```sh
source .venv/bin/activate
pip install 'boto3==1.45.1' 'botocore[crt]'
export AWS_REGION=ap-southeast-2 AWS_PROFILE=cloudledger
aws login --profile cloudledger --region ap-southeast-2
aws sts get-caller-identity
bash cloud/pack.sh
terraform -chdir=infra init
python cloud/tf.py plan
python cloud/tf.py apply
terraform -chdir=infra output -json lab > .venv/lab.json
python -c 'from cloud.client import start; start()'
python -c 'from cloud.client import *; from engine import sample; print(submit(source(sample(),"sample.csv")))'
```

Wait for the sample to complete before collecting measurements. Check the ASG, queue and DynamoDB job status with cloud.client.status() and cloud.client.get(job_id). The commands below overwrite local traces, so run in a separate copy to preserve the recorded evidence.

```sh
python -m cloud.trial one adaptive
# Verify two workers are in service and have processed work.
python -m cloud.trial two
python -m cloud.recovery
```

Optional browser verification uses the native Flask build and a separate test database. In two terminals with the same virtual environment and AWS profile, set LEDGER_DATA to the same new test directory, run `gunicorn -b 127.0.0.1:8767 app:app` and `python -m cloud.bridge`. Stop both before teardown. The bridge deliberately polls one uploaded job at a time.

Always clean up after the run, including if a test fails. Confirm the output file belongs to this disposable lab. The cleanup script scales down the group and removes the lab input, report and bundle objects. Terraform then removes the temporary stack. The shutdown schedule alone does not destroy other resources.

```sh
python -m cloud.cleanup
python cloud/tf.py plan -destroy
python cloud/tf.py destroy
terraform -chdir=infra state list
aws logout --profile cloudledger
```
