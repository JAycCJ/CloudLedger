"""Optional native worker for a separate, synthetic-data-only local workspace."""
import logging
import os
import threading
from cloud.client import *
import queue_store as store


def forward(job):
    job_id = job['id']
    extension = '.xlsx' if job['name'].lower().endswith('.xlsx') else '.csv'
    existing = table.get_item(Key={'job_id':job_id},ConsistentRead=True).get('Item')
    if not existing:
        submit(source(job['input'], job_id+extension),job_id)
    for _ in range(180):
        if not store.renew(job):
            return
        row = get(job_id)
        if row['status']=='Completed':
            store.complete(job,report(row))
            return
        if row['status']=='Failed':
            store.fail(job,'Incorrect header or invalid data. Check the CSV template.',True)
            return
        time.sleep(.5)
    store.fail(job,'Remote job timed out')


if __name__=='__main__':
    if not os.environ.get('LEDGER_DATA') or store.DATA.resolve()==Path('data').resolve():
        raise SystemExit('Set LEDGER_DATA to a separate synthetic test workspace.')
    store.init()
    while True:
        job = store.claim()
        if job is None:
            time.sleep(.3)
            continue
        try:
            forward(job)
        except Exception:
            logging.exception('Cloud job failed')
            store.fail(job,'Remote job failed')
