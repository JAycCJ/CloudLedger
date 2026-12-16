import json
import os
import boto3

sqs = boto3.client('sqs')


def handler(event, context):
    for record in event['Records']:
        row = record['dynamodb'].get('NewImage', {})
        if row.get('status', {}).get('S') == 'Queued':
            sqs.send_message(QueueUrl=os.environ['QUEUE'], MessageBody=json.dumps({
                'job_id': row['job_id']['S']}))
