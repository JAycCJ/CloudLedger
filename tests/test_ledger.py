import os
import io
import tempfile
from concurrent.futures import ThreadPoolExecutor
import time

import pytest
import openpyxl

tmp = tempfile.TemporaryDirectory()
os.environ['LEDGER_DATA'] = tmp.name
from app import app
import queue_store as store
from engine import parse, sample, reconcile, FIELDS
from worker import process
from bench import workload, replay


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DATA', tmp_path)
    store.init()


def client():
    c = app.test_client()
    c.environ_base['HTTP_X_LEDGER'] = 'local'
    assert c.post('/api/session', json={'action':'demo'}).status_code == 200
    return c


def post(c, data=None, key='key'):
    return c.post('/api/jobs', data=data or {'sample':'1'}, headers={'Idempotency-Key':key})


def test_authorization_and_replay():
    c, other = client(), client()
    assert app.test_client().get('/api/jobs').status_code == 401
    job = post(c).json['id']
    assert post(c).json['id'] == job
    assert post(c, {'file':(io.BytesIO(b'x'),'test.csv')}).status_code == 409
    assert len(c.get('/api/jobs').json['jobs']) == 1
    url = '/api/jobs/'+job
    assert c.get(url+'/report.csv').status_code == 409
    process(store.claim())
    assert other.get(url).status_code == 404
    assert other.get(url+'/report.csv').status_code == 404
    assert store.claim() is None
    rows = c.get(url).json['rows']
    assert len(rows)==120 and sum(r['status']=='Matched' for r in rows)==96
    assert rows[1]['status']=='Unpaid'
    assert rows[4]['delta']==-3600
    assert rows[7]['status']=='Missing invoice'
    assert 'Repeated reference' in rows[10]['status']
    assert len(c.get(url+'/report.csv').data.splitlines()) == 121


def test_password_login():
    c = client()
    def auth(action, password='testname123'):
        return c.post('/api/session',json=dict(action=action,user='testuser',password=password))
    assert auth('register').status_code==200
    post(c)
    auth('logout')
    assert auth('login','wrongpassword').status_code==401
    assert auth('login').status_code==200
    assert len(c.get('/api/jobs').json['jobs'])==1


def test_xlsx():
    file = io.BytesIO()
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(FIELDS)
    sheet.append(['invoice','A','B','USD',250,None])
    sheet.append(['payment','A','B','USD',100,'1'])
    sheet.append(['payment','A','B','USD',150,'2'])
    sheet.append(['payment','A','B','AUD',250,'2'])
    book.save(file)
    file.seek(0)
    c = client()
    job = post(c, {'file':(file,'a.xlsx')}).json['id']
    process(store.claim())
    rows = c.get('/api/jobs/'+job).json['rows']
    assert [r['status'] for r in rows]==['Matched','Missing invoice']


@pytest.mark.parametrize('data',[b'wrong',sample(0),sample(1).replace(b'AUD',b'aud'),
                                  sample(1).replace(b'INV-',b'=sum')])
def test_invalid(data):
    with pytest.raises(ValueError):
        parse(data,'a.csv')


def test_size():
    assert post(client(), {'file':(io.BytesIO(b'x'*5300000),'a.csv')}).status_code==413


def test_lease_and_fence(monkeypatch):
    post(client())
    now = time.time()
    monkeypatch.setattr(time, 'time', lambda: now)
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = list(pool.map(lambda _: store.claim(),range(8)))
    old, = [j for j in jobs if j]
    now += 15
    assert store.renew(old)
    now += 10
    assert store.claim() is None
    now += 11
    assert not store.complete(old,[])
    fresh = store.claim()
    assert fresh['attempt']==2
    assert not store.fail(old,'stale')
    process(fresh)
    assert not store.complete(old,[])
    assert store.claim() is None


def test_dead_letter(monkeypatch):
    c = client()
    job = post(c).json['id']
    now = time.time()
    monkeypatch.setattr(time,'time',lambda:now)
    for i in range(3):
        task = store.claim()
        assert store.fail(task,'transient')
        assert store.claim() is None
        now += 10
    url = '/api/jobs/'+job
    assert c.get(url).json['status']=='Failed'
    assert client().post(url+'/retry').status_code==409
    assert c.post(url+'/retry').status_code==200
    process(store.claim())
    assert c.get(url).json['status']=='Completed'


def test_scaling():
    for scenario in ('mixed','reversed','blind'):
        jobs = workload(1,scenario)
        adaptive = replay(jobs,'adaptive',60)
        base = replay(jobs,'queue-count',60)
        if scenario=='reversed':
            assert adaptive[3]>0
            assert adaptive[0]<replay(jobs,'estimated-work',60)[0]
        elif scenario=='blind':
            assert adaptive[:3]==base[:3]
        else:
            assert adaptive[0]<base[0]


def test_child_exit_after_claim():
    import subprocess
    import sys
    c = client()
    job = post(c).json['id']
    script = "import queue_store as s,os; s.LEASE=.3; assert s.claim(); os._exit(17)"
    exited = subprocess.run([sys.executable,'-c',script],
                            env={**os.environ,'LEDGER_DATA':str(store.DATA)})
    assert exited.returncode==17
    assert c.get('/api/jobs/'+job).json['status']=='Running'
    time.sleep(.4)
    recovered = store.claim()
    assert recovered['attempt']==2
    process(recovered)
    assert c.get('/api/jobs/'+job).json['status']=='Completed'


def test_source_evidence():
    c=client()
    job=post(c).json['id']
    url=f'/api/jobs/{job}/evidence?invoice=INV-4011&vendor=VEN-109&currency=AUD'
    assert c.get(url).status_code==404
    process(store.claim())
    lines=c.get(url).json['lines']
    assert [x['row'] for x in lines]==[20,21,22]
    assert [x['reference'] for x in lines]==['','TX-11','TX-11']
    assert lines[1]['cents']==lines[2]['cents']==99609
    assert client().get(url).status_code==404
    assert c.get(url.replace('AUD','USD')).status_code==404
