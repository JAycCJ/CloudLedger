import datetime as dt
import json
import time
import uuid
from pathlib import Path
import boto3

conf = json.loads(Path('.venv/lab.json').read_text())
session = boto3.Session(region_name='ap-southeast-2')
s3 = session.client('s3')
asg = session.client('autoscaling')
sqs = session.client('sqs')
table = session.resource('dynamodb').Table(conf['table'])
group = dict(AutoScalingGroupName=conf['asg'])


def start():
    s3.upload_file('.venv/bundle.zip',conf['bucket'],'bundle.zip')
    end = dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=25)
    asg.put_scheduled_update_group_action(**group,ScheduledActionName='lab-expiry',
        StartTime=end,MinSize=0,MaxSize=0,DesiredCapacity=0)
    asg.set_desired_capacity(**group,DesiredCapacity=1)
    print('Expiry UTC',end)


def source(data, name):
    s3.put_object(Bucket=conf['bucket'],Key='input/'+name,Body=data)
    return 'input/'+name


def submit(src,job=None):
    job = job or uuid.uuid4().hex
    table.put_item(Item=dict(job_id=job, source=src, filename=src.split('/')[-1],
        status='Queued',created=str(time.time())),ConditionExpression='attribute_not_exists(job_id)')
    return job


def get(job):
    return table.get_item(Key={'job_id':job},ConsistentRead=True)['Item']


def report(item):
    return json.loads(s3.get_object(Bucket=conf['bucket'],Key=item['report_key'])['Body'].read())


def status():
    fleet=asg.describe_auto_scaling_groups(AutoScalingGroupNames=[conf['asg']])['AutoScalingGroups'][0]
    print([(i['InstanceId'],i['LifecycleState']) for i in fleet['Instances']])
    for q in ['queue','dlq']:
        print(q,sqs.get_queue_attributes(QueueUrl=conf[q],AttributeNames=['ApproximateNumberOfMessages','ApproximateNumberOfMessagesNotVisible'])['Attributes'])
