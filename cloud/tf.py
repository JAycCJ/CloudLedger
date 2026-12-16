#!/usr/bin/env python3
import os,json,subprocess,sys
cred=json.loads(subprocess.check_output(['aws','configure','export-credentials','--format','process']))
os.environ.update(AWS_ACCESS_KEY_ID=cred['AccessKeyId'],AWS_SECRET_ACCESS_KEY=cred['SecretAccessKey'],AWS_SESSION_TOKEN=cred['SessionToken'])
os.environ.pop('AWS_PROFILE',None)
os.execvp('terraform',['terraform','-chdir=infra',*sys.argv[1:]])
