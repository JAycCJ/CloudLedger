"""Keep the local chart in sync with anonymized per-job measurements."""
import json
from pathlib import Path
from cloud.summarize import summarize


def test_aws_traces():
    records = summarize()
    assert records == json.loads(Path('ui/aws-results.json').read_text())
    assert sum(row['jobs'] for row in records) == 270
    assert sum(row['groups'] for row in records) == 1_782_000
    assert all(sum(row['workerJobs']) == row['jobs'] for row in records)
    assert all(row['total'] >= row['wait'] > 0 for row in records)


def test_replay_limits_and_arrivals():
    from showcase.build import build,replay
    rows=[dict(submitted_s=t,run_s=5) for t in [0,0,11,11]]
    assert replay(rows,0)==16
    assert replay(rows,30)==21
    runs=build()['runs']
    assert [r['work'] for r in runs]==[27.42,45.29,51.99]
    assert runs[1]['first']==26.54
    assert all(r['curve'][60]==0 for r in runs)
    assert all(49<r['curve'][0]<=50 for r in runs)
    assert sum(r['curve'][27]>=10 for r in runs)==2
