from openpyxl import Workbook
from urllib.request import build_opener,HTTPCookieProcessor,Request
import json,time,subprocess,io,uuid
from pathlib import Path
import csv
client=build_opener(HTTPCookieProcessor())
def req(path,body=None,content='application/json',key='run'):
    with client.open(Request('http://127.0.0.1:8765/api/'+path,body,{'Content-Type':content,'X-Ledger':'local','Idempotency-Key':key}),timeout=5) as r:
        return r.read()
for _ in range(40):
    try:
        req('session')
        break
    except OSError:
        time.sleep(.25)
req('session',b'{"action":"demo"}')
book=Workbook()
for row in csv.reader(Path('examples/ledger.csv').open()):
    book.active.append(row)
buf=io.BytesIO()
book.save(buf)
data=b'--demo\r\nContent-Disposition: form-data; name="file"; filename="sample.xlsx"\r\nContent-Type: application/octet-stream\r\n\r\n'+buf.getvalue()+b'\r\n--demo--\r\n'
def send():
    return json.loads(req('jobs',data,'multipart/form-data; boundary=demo'))['id']
job=send()
assert job==send()
for i in range(30):
    state=json.loads(req('jobs/'+job))
    if state['status']=='Completed':
        break
    time.sleep(.2)
assert len(state['rows'])==120,state['error']
report=req('jobs/'+job+'/report.csv')
assert len(report.splitlines())==121
subprocess.run(['docker','compose','restart','-t','2'],check=True)
for _ in range(40):
    try:
        assert req('jobs/'+job+'/report.csv')==report
        print('Excel, idempotency, restart persistence passed')
        break
    except OSError:
        time.sleep(.25)
else:
    raise RuntimeError('restart failed')
