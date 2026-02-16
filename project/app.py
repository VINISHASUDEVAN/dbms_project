from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = 'change_this_secret_in_prod'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///db.sqlite'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(120))
    phone = db.Column(db.String(30))
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='user')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def check_password(self, pwd):
        return check_password_hash(self.password_hash, pwd)

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    event_type = db.Column(db.String(100))
    date = db.Column(db.String(50))
    location = db.Column(db.String(200))
    status = db.Column(db.String(50), default='Pending')
    priority = db.Column(db.String(20), default='Low')
    risk_level = db.Column(db.String(20), default='Low')
    budget = db.Column(db.Float, default=0.0)
    participants = db.Column(db.Integer, default=0)
    duration = db.Column(db.String(50), default='')
    published = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class EventUpdate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    action = db.Column(db.String(200))
    remarks = db.Column(db.String(500))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    message = db.Column(db.String(400))
    is_read = db.Column(db.Boolean, default=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# Helpers
def init_db():
    db.create_all()
    # seed admin+user if none
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', email='admin@example.com', name='Admin', password_hash=generate_password_hash('adminpass'), role='admin')
        user = User(username='user', email='user@example.com', name='Demo User', password_hash=generate_password_hash('userpass'), role='user')
        db.session.add(admin)
        db.session.add(user)
        db.session.commit()
        # demo notification for seeded user
        try:
            notif = Notification(user_id=user.id, message='Welcome to Event Management Portal')
            db.session.add(notif)
            db.session.commit()
        except Exception:
            db.session.rollback()

@app.before_first_request
def setup():
    init_db()

# Auth
def login_user(u):
    session['user_id'] = u.id
    session['username'] = u.username
    session['role'] = u.role

def logout_user():
    session.clear()

def current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    return User.query.get(uid)

def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                flash('Access denied')
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return wrapper
    return decorator

# Routes
@app.route('/', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

# User routes
@app.route('/user/dashboard')
@login_required(role='user')
def user_dashboard():
    user = current_user()
    unread = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    return render_template('user/dashboard.html', user=user, unread=unread)

@app.route('/user/profile', methods=['GET','POST'])
@login_required(role='user')
def user_profile():
    user = current_user()
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        old_pwd = request.form.get('old_password')
        new_pwd = request.form.get('new_password')
        if name: user.name = name
        if phone: user.phone = phone
        if old_pwd and new_pwd:
            if user.check_password(old_pwd):
                user.password_hash = generate_password_hash(new_pwd)
            else:
                flash('Old password incorrect')
                return redirect(url_for('user_profile'))
        db.session.commit()
        flash('Profile updated')
    return render_template('user/profile.html', user=user)

@app.route('/user/event_login', methods=['GET','POST'])
@login_required(role='user')
def user_event_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('user_events'))
        flash('Invalid credentials')
    return render_template('user/event_login.html')

@app.route('/user/events')
@login_required(role='user')
def user_events():
    user = current_user()
    events = Event.query.filter_by(user_id=user.id).all()
    return render_template('user/events.html', events=events, user=user)

@app.route('/user/status/<int:event_id>')
@login_required(role='user')
def user_status(event_id):
    updates = EventUpdate.query.filter_by(event_id=event_id).order_by(EventUpdate.timestamp.desc()).all()
    return render_template('user/status.html', updates=updates)

@app.route('/user/rank')
@login_required(role='user')
def user_rank():
    # ranking by computed score: priority + risk + budget + participants
    events = Event.query.filter_by(published=True).all()
    def score(e):
        p = {'Low':1,'Medium':2,'High':3}.get(e.priority,1)
        r = {'Low':1,'Medium':2,'High':3}.get(e.risk_level,1)
        return p*3 + r*2 + (e.budget/1000.0) + (e.participants/10.0)
    events_sorted = sorted(events, key=score, reverse=True)
    return render_template('user/rank.html', events=events_sorted)

# Admin routes
@app.route('/admin/dashboard')
@login_required(role='admin')
def admin_dashboard():
    user = current_user()
    events = Event.query.all()
    return render_template('admin/dashboard.html', user=user, events=events)

@app.route('/admin/event_entry')
@login_required(role='admin')
def admin_event_entry():
    return render_template('admin/event_entry.html')

@app.route('/admin/verify_event', methods=['POST'])
@login_required(role='admin')
def admin_verify_event():
    eid = request.form.get('event_id')
    event = Event.query.get(eid)
    if not event:
        return jsonify({'error':'Event not found'}), 404
    user = User.query.get(event.user_id)
    return jsonify({
        'id': event.id,
        'title': event.title,
        'user': user.username if user else '',
        'date': event.date,
        'location': event.location,
        'status': event.status
    })

@app.route('/admin/update_event', methods=['POST'])
@login_required(role='admin')
def admin_update_event():
    eid = request.form.get('event_id')
    status = request.form.get('status')
    remarks = request.form.get('remarks')
    priority = request.form.get('priority')
    risk = request.form.get('risk')
    publish = request.form.get('publish') == 'true'
    event = Event.query.get(eid)
    if not event:
        return jsonify({'error':'Event not found'}), 404
    changed = []
    if status and status != event.status:
        event.status = status
        changed.append('status')
    if priority and priority != event.priority:
        event.priority = priority
        changed.append('priority')
    if risk and risk != event.risk_level:
        event.risk_level = risk
        changed.append('risk')
    if publish is True and not event.published:
        event.published = True
        changed.append('published')
    # auto calculate duration if date provided (simple placeholder)
    if event.date and not event.duration:
        event.duration = 'Full day'
    db.session.add(event)
    # create event update audit
    admin = current_user()
    upd = EventUpdate(event_id=event.id, user_id=admin.id, action=','.join(changed) or 'updated', remarks=remarks)
    db.session.add(upd)
    # create notification for event owner
    if event.user_id:
        msg = f'Event "{event.title}" updated: {", ".join(changed)}' if changed else f'Event "{event.title}" updated'
        notif = Notification(user_id=event.user_id, message=msg)
        db.session.add(notif)
    db.session.commit()
    return jsonify({'ok':True})

@app.route('/admin/rank')
@login_required(role='admin')
def admin_rank():
    events = Event.query.all()
    def score(e):
        p = {'Low':1,'Medium':2,'High':3}.get(e.priority,1)
        r = {'Low':1,'Medium':2,'High':3}.get(e.risk_level,1)
        return p*3 + r*2 + (e.budget/1000.0) + (e.participants/10.0)
    events_sorted = sorted(events, key=score, reverse=True)
    return render_template('admin/rank.html', events=events_sorted)

@app.route('/admin/records')
@login_required(role='admin')
def admin_records():
    users = User.query.all()
    events = Event.query.all()
    return render_template('admin/records.html', users=users, events=events)

@app.route('/admin/edit_event/<int:event_id>', methods=['POST'])
@login_required(role='admin')
def admin_edit_event(event_id):
    event = Event.query.get(event_id)
    if not event:
        return redirect(url_for('admin_records'))
    title = request.form.get('title')
    if title:
        event.title = title
    db.session.add(event)
    upd = EventUpdate(event_id=event.id, user_id=current_user().id, action='edit', remarks='Edited via records')
    db.session.add(upd)
    db.session.commit()
    return redirect(url_for('admin_records'))

@app.route('/admin/profile', methods=['GET','POST'])
@login_required(role='admin')
def admin_profile():
    user = current_user()
    if request.method == 'POST':
        name = request.form.get('name')
        old_pwd = request.form.get('old_password')
        new_pwd = request.form.get('new_password')
        if name: user.name = name
        if old_pwd and new_pwd:
            if user.check_password(old_pwd):
                user.password_hash = generate_password_hash(new_pwd)
            else:
                flash('Old password incorrect')
                return redirect(url_for('admin_profile'))
        db.session.commit()
        flash('Profile updated')
    return render_template('admin/profile.html', user=user)

# Notifications
@app.route('/notifications')
@login_required()
def notifications():
    user = current_user()
    notes = Notification.query.filter_by(user_id=user.id).order_by(Notification.timestamp.desc()).all()
    return render_template('user/notifications.html', notes=notes)

@app.route('/notifications/mark_read/<int:nid>', methods=['POST'])
@login_required()
def mark_read(nid):
    n = Notification.query.get(nid)
    if n and n.user_id == session.get('user_id'):
        n.is_read = True
        db.session.commit()
        return jsonify({'ok':True})
    return jsonify({'error':'Not found'}), 404


@app.route('/api/unread_count')
@login_required()
def api_unread_count():
    user = current_user()
    c = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    return jsonify({'unread': c})

# Simple API for creating events (for demo/testing) - accessible to logged-in users
@app.route('/user/create_event', methods=['POST'])
@login_required(role='user')
def user_create_event():
    title = request.form.get('title')
    event_type = request.form.get('event_type')
    date = request.form.get('date')
    location = request.form.get('location')
    budget = float(request.form.get('budget') or 0)
    participants = int(request.form.get('participants') or 0)
    user = current_user()
    ev = Event(title=title, event_type=event_type, date=date, location=location, budget=budget, participants=participants, user_id=user.id)
    db.session.add(ev)
    db.session.commit()
    return redirect(url_for('user_events'))

if __name__ == '__main__':
    app.run(debug=True)
