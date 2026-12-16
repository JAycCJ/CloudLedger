"""Run against the isolated, short-lived Sydney lab only."""
import csv
import hashlib
import math
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from cloud.client import *
from engine import sample, parse, reconcile


def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).digest()


def run(mode, count=90):
    sizes = [12000, 1200]
    inputs, truth = {}, {}
    for size in sizes:
        data = sample(size)
        inputs[size] = source(data,str(size)+'.csv')
        truth[size] = digest(reconcile(parse(data,'ledger.csv')))
    trace = [sizes[i%2] for i in range(count)]
    begin = time.time()
    with ThreadPoolExecutor(8) as pool:
        ids = list(pool.map(lambda size: submit(inputs[size]),trace))
    print('submitted',mode,len(ids),flush=True)
    scaled = False
    while time.time()-begin < 180:
        response=table.scan(ConsistentRead=True)
        rows=response['Items']
        while 'LastEvaluatedKey' in response:
            response=table.scan(ConsistentRead=True,ExclusiveStartKey=response['LastEvaluatedKey'])
            rows.extend(response['Items'])
        lookup = {r['job_id']:r for r in rows}
        result = [lookup[j] for j in ids]
        done = [r for r in result if r['status']=='Completed']
        if len(done)==count:
            break
        if mode=='adaptive' and not scaled:
            # Estimate queued seconds from the preceding single-worker calibration.
            means = json.loads(Path('.venv/runtime.json').read_text())
            work = sum(means[r['filename']] for r in result if r['status']=='Queued')
            if work > 12:
                asg.set_desired_capacity(**group,DesiredCapacity=2)
                scaled = True
                print('scale-up request, queued seconds',round(work,2),flush=True)
        time.sleep(1)
    else:
        raise TimeoutError(len(done))
    if mode=='one':
        means={str(s)+'.csv':statistics.mean(float(r['finished'])-float(r['started'])
               for r in result if r['source']==inputs[s]) for s in sizes}
        Path('.venv/runtime.json').write_text(json.dumps(means))
    def verify(pair):
        r,size=pair
        return digest(report(r))==truth[size]
    with ThreadPoolExecutor(6) as pool:
        verified=list(pool.map(verify,zip(result,trace)))
    assert all(verified)
    hosts={}
    path = Path('docs') / ('aws-'+mode+'.csv')
    with path.open('w') as f:
        writer=csv.writer(f)
        writer.writerow(['sequence','groups','worker','attempts','submitted_s','wait_s','run_s','total_s','verified'])
        for i,(row,size) in enumerate(zip(result,trace)):
            host=hosts.setdefault(row['worker'],len(hosts)+1)
            created,start,end=[float(row[k]) for k in ['created','started','finished']]
            writer.writerow([i,size,host,row['attempts'],round(created-begin,5),round(start-created,5),
                             round(end-start,5),round(end-created,5),verified[i]])
    duration=max(float(r['finished']) for r in result)-begin
    print(mode, len(hosts), 'workers',duration,'s', count*60/duration,'jobs/min',flush=True)
    for k in ['started','finished']:
        print(k,sorted(float(r[k])-float(r['created']) for r in result)[math.ceil(.95*count)-1])


if __name__=='__main__':
    for mode in sys.argv[1:]:
        run(mode)
