import sys
sys.path.insert(0, r'D:\event_manage_db\event_management_portal')
import app
from app import Event

evs = Event.query.all()
if not evs:
    print('No events')
else:
    for e in evs:
        print(f"{e.id}: {e.title or '(no title)'}")
