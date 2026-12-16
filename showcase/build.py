"""Compile a standalone interactive study from the committed receipts and traces."""
import csv
import json
from pathlib import Path
from cloud.summarize import summarize
from engine import parse, reconcile


def replay(rows, ready):
    # Fixed durations. No second arrival means one worker. No preemption.
    free = [0.0, ready]
    for row in sorted(rows, key=lambda r: r['submitted_s']):
        w = min(range(2), key=lambda i: free[i])
        free[w] = max(free[w], row['submitted_s']) + row['run_s']
    return max(free[0], free[1] if free[1] > ready else 0)


def build():
    runs = []
    for mode, summary in zip(('one','adaptive','two'),summarize()):
        with Path(f'docs/aws-{mode}.csv').open() as file:
            rows = [{k:float(r[k]) for k in ('worker','submitted_s','run_s','wait_s','total_s')}
                    for r in csv.DictReader(file)]
        work = sum(r['run_s'] for r in rows)
        first = min((r['submitted_s']+r['wait_s'] for r in rows if r['worker']==2),default=None)
        solo = replay(rows, 1000)
        curve = [round(100*(1-replay(rows,delay)/solo), 2) for delay in range(61)]
        runs.append(dict(**summary,work=round(work,2),first=round(first,2) if first else None,
                         curve=curve,solo=round(solo,2),rows=rows))
    evidence = {}
    results = reconcile(parse(Path('examples/ledger.csv').read_bytes(),'ledger.csv',evidence))
    cases = [dict(r, lines=evidence[r['invoice'],r['vendor'],r['currency']])
             for r in results if r['invoice'] in ('INV-4011','INV-4005','INV-4002','INV-4001')]
    return dict(runs=runs,cases=sorted(cases,key=lambda r:r['invoice'],reverse=True))


if __name__=='__main__':
    html = Path('showcase/template.html').read_text()
    Path('ui/public/story.html').write_text(html.replace('__DATA__',json.dumps(build(),separators=(',',':')).replace('<',r'\u003c')))
