"""Empty only the disposable lab bucket, refusing unexpected keys."""
from cloud.client import *

bucket = conf['bucket']
assert bucket.startswith('cloudledger-lab-')
assert conf['asg']=='cloudledger-lab-workers'
asg.update_auto_scaling_group(**group,MinSize=0,DesiredCapacity=0,MaxSize=0)
objects = [entry['Key'] for page in s3.get_paginator('list_objects_v2').paginate(Bucket=bucket)
           for entry in page.get('Contents',[])]
if any(key!='bundle.zip' and not key.startswith(('input/','output/')) for key in objects):
    raise ValueError('Unexpected object in lab bucket')
for i in range(0,len(objects),1000):
    result=s3.delete_objects(Bucket=bucket,Delete={'Objects':[dict(Key=k) for k in objects[i:i+1000]]})
    assert not result.get('Errors')
print('Lab objects removed',len(objects))
