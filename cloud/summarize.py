"""Compute display metrics from de-identified AWS trial records."""
import csv
import json
import math
from pathlib import Path


def summarize():
    report = []
    for name, label in [('one','One warm worker'), ('adaptive','Scale from 1 to 2'), ('two','Two warm workers')]:
        with Path(f'docs/aws-{name}.csv').open() as f:
            rows = list(csv.DictReader(f))
        assert len(rows)==90 and all(r['verified']=='True' for r in rows)
        assert [int(r['groups']) for r in rows]==[12000,1200]*45
        def p95(key):
            return round(sorted(float(r[key]) for r in rows)[math.ceil(.95*len(rows))-1],2)
        duration=max(float(r['submitted_s'])+float(r['total_s']) for r in rows)
        report.append(dict(label=label,jobs=len(rows),groups=sum(int(r['groups']) for r in rows),
                           wait=p95('wait_s'),total=p95('total_s'),seconds=round(duration,2),
                           perMinute=round(len(rows)*60/duration,1),
                           workerJobs=[sum(r['worker']==str(i) for r in rows) for i in (1,2)]))
    return report


if __name__=='__main__':
    Path('ui/aws-results.json').write_text(json.dumps(summarize(),indent=2)+'\n')
