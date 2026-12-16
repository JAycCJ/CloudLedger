import csv
import io
import json
import re
import secrets
import sqlite3
from pathlib import Path
from flask import Flask, Response, abort, request, session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException
import queue_store as store
from engine import sample, parse

store.init()
secret = store.DATA / 'session.key'
if not secret.exists():
    try:
        with secret.open('xb') as file:
            file.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
app = Flask(__name__, static_folder='ui/dist', static_url_path='')
app.config.update(SECRET_KEY=secret.read_bytes(), MAX_CONTENT_LENGTH=5*1024*1024,
                  SESSION_COOKIE_SAMESITE='Strict')


@app.errorhandler(HTTPException)
def error(exc):
    return {'error': exc.description}, exc.code


@app.before_request
def guard():
    if request.method == 'POST' and request.headers.get('X-Ledger') != 'local':
        abort(403)
    if request.path.startswith('/api/jobs') and 'user' not in session:
        abort(401)


@app.get('/')
def index():
    return app.send_static_file('index.html')


@app.get('/api/template')
def template():
    return download(sample(), 'ledger.csv')


def download(data, name):
    return Response(data, mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment; filename="{name}"'})


@app.route('/api/session', methods=['GET', 'POST'])
def account():
    if request.method == 'POST':
        data = request.get_json()
        action = data.get('action')
        if action == 'logout':
            session.clear()
        elif action == 'demo':
            session['user'] = 'demo-' + secrets.token_hex(12)
        else:
            user = data.get('user', '').strip().lower()
            password = data.get('password', '')
            if not re.fullmatch('[a-z0-9_]{3,30}', user) or not 8 <= len(password) <= 128:
                abort(400, 'Use 3–30 letters, digits or underscores and an 8–128 character password.')
            with store.db() as c:
                if action == 'register':
                    try:
                        c.execute('INSERT INTO users VALUES(?,?)', (user, generate_password_hash(password)))
                    except sqlite3.IntegrityError:
                        abort(409, 'Username taken.')
                else:
                    row = c.execute('SELECT password FROM users WHERE name=?', (user,)).fetchone()
                    if not row or not check_password_hash(row[0], password):
                        abort(401, 'Invalid credentials.')
            session['user'] = user
    return {'user': session.get('user')}


@app.post('/api/jobs')
def submit():
    token = request.headers.get('Idempotency-Key', '')
    if not 1 <= len(token) <= 100:
        abort(400, 'Missing or invalid idempotency key.')
    if request.form.get('sample'):
        name, data = 'Quarterly ledger.csv', sample()
    else:
        upload = request.files.get('file')
        if not upload or not upload.filename.lower().endswith(('.csv', '.xlsx')):
            abort(400, 'Choose a CSV or XLSX file.')
        name, data = Path(upload.filename).name[:240], upload.read()
        if not data:
            abort(400, 'File is empty.')
    job = store.enqueue(session['user'], token, name, data)
    if not job:
        abort(409, 'This submission key already identifies different content.')
    return {'id': job}, 202


@app.get('/api/jobs')
def history():
    with store.db() as c:
        rows = c.execute("""SELECT id,name,status,created,started,finished,attempt,error,total,issues
            FROM jobs WHERE owner=? ORDER BY created DESC""", (session['user'],))
        return {'jobs': [dict(row) for row in rows]}


@app.post('/api/jobs/<job>/retry')
def retry(job):
    with store.db() as c:
        if not c.execute("""UPDATE jobs SET status='Queued',lease=0,attempt=0,error=NULL
            WHERE id=? AND owner=? AND status='Failed'""", (job, session['user'])).rowcount:
            abort(409, 'No failed job to replay.')
    return {'id': job}


@app.get('/api/jobs/<job>')
@app.get('/api/jobs/<job>/report.csv')
def details(job):
    with store.db() as c:
        row = c.execute('SELECT status,result,error FROM jobs WHERE id=? AND owner=?',
                        (job, session['user'])).fetchone()
    if not row:
        abort(404)
    result = json.loads(row['result'] or '[]')
    if not request.path.endswith('.csv'):
        return {'rows': result, 'status': row['status'], 'error': row['error']}
    if not result:
        abort(409, 'No report yet.')
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['invoice_id', 'vendor_id', 'currency', 'expected_cents', 'paid_cents',
                     'delta_cents', 'status'])
    writer.writerows(r.values() for r in result)
    return download(buf.getvalue(), job+'.csv')


@app.get('/api/lab')
def lab():
    return json.loads(Path('benchmark.json').read_text())


@app.get('/api/jobs/<job>/evidence')
def evidence(job):
    with store.db() as c:
        row = c.execute('''SELECT input,name FROM jobs WHERE id=? AND owner=?
            AND status='Completed' ''', (job, session['user'])).fetchone()
    if not row:
        abort(404)
    key = tuple(request.args.get(k) for k in ('invoice', 'vendor', 'currency'))
    records = {}
    parse(row['input'], row['name'], records)
    if key not in records:
        abort(404)
    return {'lines': records[key]}
