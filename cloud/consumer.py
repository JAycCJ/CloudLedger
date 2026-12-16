"""EC2 worker. Never acknowledge a task before the conditional result commit."""
import json
import os
import socket
import threading
import time
import traceback
import uuid
import boto3
from engine import parse, reconcile

queue = boto3.client('sqs')
s3 = boto3.client('s3')
db = boto3.client('dynamodb')
url, bucket, table = (os.environ[k] for k in ('QUEUE', 'BUCKET', 'TABLE'))
host = socket.gethostname()


def process(message):
    job = json.loads(message['Body'])['job_id']
    key = {'job_id': {'S': job}}
    receipt = dict(QueueUrl=url, ReceiptHandle=message['ReceiptHandle'])
    epoch = uuid.uuid4().hex
    start = time.time()
    try:
        item = db.update_item(
            TableName=table, Key=key, ReturnValues='ALL_NEW',
            ConditionExpression='#s=:q OR (#s=:r AND lease_until<:now)',
            UpdateExpression='SET #s=:r, lease_until=:end, epoch=:e, started=:now, worker=:host ADD attempts :one',
            ExpressionAttributeNames={'#s':'status'},
            ExpressionAttributeValues={':q':{'S':'Queued'},':r':{'S':'Running'},':e':{'S':epoch},
                ':end':{'N':str(start+45)},':now':{'N':str(start)},':one':{'N':'1'},':host':{'S':host}}
        )['Attributes']
    except db.exceptions.ConditionalCheckFailedException:
        item = db.get_item(TableName=table, Key=key, ConsistentRead=True).get('Item', {})
        if item.get('status',{}).get('S') in ('Completed','Failed'):
            queue.delete_message(**receipt)
        return

    def update(extra, values):
        db.update_item(TableName=table, Key=key, UpdateExpression='SET '+extra,
            ConditionExpression='epoch=:e AND lease_until>:now AND #s=:r',
            ExpressionAttributeNames={'#s':'status'},
            ExpressionAttributeValues={':now':{'N':str(time.time())},':e':{'S':epoch},
                                       ':r':{'S':'Running'},**values})

    stop = threading.Event()

    def extend():
        while not stop.wait(15):
            queue.change_message_visibility(**receipt,VisibilityTimeout=60)
            update('lease_until=:end',{':end':{'N':str(time.time()+45)}})

    thread = threading.Thread(target=extend,daemon=True)
    thread.start()
    try:
        data = s3.get_object(Bucket=bucket, Key=item['source']['S'])['Body'].read()
        try:
            result = reconcile(parse(data,item['filename']['S']))
        except (ValueError, UnicodeError):
            update('#s=:f, finished=:now',{':f':{'S':'Failed'}})
        else:
            dst = 'output/'+job+'/'+epoch+'.json'
            s3.put_object(Bucket=bucket, Key=dst, Body=json.dumps(result).encode())
            update('#s=:done, finished=:now, report_key=:dst',
                   {':done':{'S':'Completed'},':dst':{'S':dst}})
        queue.delete_message(**receipt)
    finally:
        stop.set()
        thread.join()


if __name__ == '__main__':
    print('CloudLedger worker ready',flush=True)
    while True:
        try:
            for message in queue.receive_message(QueueUrl=url,WaitTimeSeconds=15).get('Messages',[]):
                process(message)
        except Exception:
            traceback.print_exc()
            time.sleep(2)
