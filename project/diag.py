import sqlite3, os

DB = 'db.sqlite'
print('DB file:', os.path.abspath(DB))
if not os.path.exists(DB):
    print('ERROR: DB file not found')
    raise SystemExit(1)

conn = sqlite3.connect(DB)
cur = conn.cursor()

print('\nTables in DB:')
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cur.fetchall()]
for t in tables:
    try:
        cur.execute(f"SELECT count(*) FROM {t}")
        print(f"{t}:", cur.fetchone()[0])
    except Exception as e:
        print(f"{t}: ERROR ->", e)

if 'user' in tables:
    cur.execute("SELECT id, username, role, email FROM user")
    rows = cur.fetchall()
    print('users rows:')
    for r in rows:
        print(' ', r)

conn.close()
