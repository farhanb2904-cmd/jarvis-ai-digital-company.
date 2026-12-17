import sqlite3
from datetime import datetime, timezone
from .config import DATABASE_PATH

def connect():
    con = sqlite3.connect(DATABASE_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            department TEXT NOT NULL DEFAULT 'General',
            status TEXT NOT NULL DEFAULT 'queued', created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS social_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, platforms TEXT NOT NULL,
            caption TEXT NOT NULL, media_url TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending_approval', created_at TEXT NOT NULL, decided_at TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS approvals (
            id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL,
            details TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL, decided_at TEXT)""")

def create_task(title, department):
    with connect() as con:
        cur = con.execute("INSERT INTO tasks(title,department,status,created_at) VALUES(?,?,?,?)",
            (title, department, "queued", datetime.now(timezone.utc).isoformat()))
        return dict(con.execute("SELECT * FROM tasks WHERE id=?", (cur.lastrowid,)).fetchone())

def list_tasks():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM tasks ORDER BY id DESC LIMIT 100")]

def create_approval(action, details):
    with connect() as con:
        cur = con.execute("INSERT INTO approvals(action,details,status,created_at) VALUES(?,?,?,?)",
            (action, details, "pending", datetime.now(timezone.utc).isoformat()))
        return dict(con.execute("SELECT * FROM approvals WHERE id=?", (cur.lastrowid,)).fetchone())

def list_approvals():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM approvals ORDER BY id DESC LIMIT 100")]

def decide_approval(approval_id, decision):
    with connect() as con:
        cur = con.execute("UPDATE approvals SET status=?,decided_at=? WHERE id=? AND status='pending'",
            (decision, datetime.now(timezone.utc).isoformat(), approval_id))
        if cur.rowcount == 0:
            return None
        row = con.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
        return dict(row) if row else None

def create_social_post(platforms, caption, media_url=''):
    import json
    with connect() as con:
        cur = con.execute('INSERT INTO social_posts(platforms,caption,media_url,status,created_at) VALUES(?,?,?,?,?)',
            (json.dumps(platforms), caption, media_url, 'pending_approval', datetime.now(timezone.utc).isoformat()))
        return dict(con.execute('SELECT * FROM social_posts WHERE id=?', (cur.lastrowid,)).fetchone())

def list_social_posts():
    import json
    with connect() as con:
        rows = con.execute('SELECT * FROM social_posts ORDER BY id DESC LIMIT 100').fetchall()
        result = []
        for row in rows:
            item = dict(row); item['platforms'] = json.loads(item['platforms']); result.append(item)
        return result

def decide_social_post(post_id, decision):
    status = 'approved_ready' if decision == 'approved' else 'rejected'
    with connect() as con:
        cur = con.execute("UPDATE social_posts SET status=?,decided_at=? WHERE id=? AND status='pending_approval'",
            (status, datetime.now(timezone.utc).isoformat(), post_id))
        if cur.rowcount == 0: return None
        return dict(con.execute('SELECT * FROM social_posts WHERE id=?', (post_id,)).fetchone())