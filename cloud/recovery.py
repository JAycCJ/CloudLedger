"""Inject a synthetic abandoned lease and redeliver its SQS message."""
from cloud.client import *
from engine import sample, reconcile, parse

payload = sample()
src = source(payload,'recovery.csv')
job = uuid.uuid4().hex
table.put_item(Item=dict(job_id=job, source=src, filename='recovery.csv',status='Running',
    created=str(time.time()),epoch='expired',attempts=1,lease_until=int(time.time())-30),
    ConditionExpression='attribute_not_exists(job_id)')
for _ in range(4):
    sqs.send_message(QueueUrl=conf['queue'],MessageBody=json.dumps(dict(job_id=job)))
for _ in range(45):
    item = get(job)
    if item['status']=='Completed':
        break
    time.sleep(1)
assert item['status']=='Completed' and item['attempts']==2
assert report(item)==reconcile(parse(payload,'recovery.csv'))
try:
    table.update_item(Key={'job_id':job},UpdateExpression='SET stale=:x',
                      ConditionExpression='epoch=:e',ExpressionAttributeValues={':x':1,':e':'expired'})
except table.meta.client.exceptions.ConditionalCheckFailedException:
    pass
else:
    raise AssertionError('stale writer accepted')
time.sleep(2)
assert s3.list_objects_v2(Bucket=conf['bucket'],Prefix='output/'+job+'/')['KeyCount']==1
print('Expired lease recovered, four SQS sends, one stored report, stale epoch rejected.')
