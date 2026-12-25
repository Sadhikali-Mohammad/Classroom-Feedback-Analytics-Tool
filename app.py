import os
from datetime import datetime

from bson.objectid import ObjectId
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()  # reads the .env file

app = Flask(__name__)
app.secret_key = os.environ['SECRET_KEY']

client = MongoClient(os.environ['MONGO_URI'])
db = client['feedback_analytics']


def find_form(form_id):
    """Return the feedback form, or None if the ID is invalid or unknown."""
    if not ObjectId.is_valid(form_id):
        return None
    return db.feedback_forms.find_one({'_id': ObjectId(form_id)})


@app.route('/')
def home():
    return render_template('home.html')

# -------------------- STUDENT ROUTES --------------------
@app.route('/student/signup', methods=['GET', 'POST'])
def student_signup():
    if request.method == 'POST':
        name = request.form['name']
        roll = request.form['roll']
        year = request.form['year']
        branch = request.form['branch']
        password = request.form['password']
        if db.users.find_one({'roll': roll}):
            flash('Roll number already registered.', 'error')
            return redirect(url_for('student_signup'))
        db.users.insert_one({
            'name': name,
            'roll': roll,
            'year': year,
            'branch': branch,
            'password': generate_password_hash(password)
        })
        flash('Signup successful! Please login.', 'success')
        return redirect(url_for('student_login'))
    return render_template('student_signup.html')

@app.route('/student/login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        roll = request.form['roll']
        password = request.form['password']
        user = db.users.find_one({'roll': roll})
        if user and check_password_hash(user['password'], password):
            session['student'] = user['roll']
            return redirect(url_for('student_dashboard'))
        flash('Invalid credentials.', 'error')
        return redirect(url_for('student_login'))
    return render_template('student_login.html')

@app.route('/student/dashboard')
def student_dashboard():
    if 'student' not in session:
        return redirect(url_for('student_login'))
    forms = list(db.feedback_forms.find({'deadline': {'$gt': datetime.now()}}))
    # Mark if already submitted
    for f in forms:
        submitted = db.feedback_responses.find_one({
            'form_id': str(f['_id']),
            'roll': session['student']
        })
        f['submitted'] = bool(submitted)
    user = db.users.find_one({'roll': session['student']})
    return render_template('student_dashboard.html', forms=forms, user=user)

@app.route('/feedback/<form_id>', methods=['GET', 'POST'])
def feedback_form(form_id):
    if 'student' not in session:
        return redirect(url_for('student_login'))
    form = find_form(form_id)
    if not form:
        flash('Feedback form not found.', 'error')
        return redirect(url_for('student_dashboard'))
    if form['deadline'] < datetime.now():
        flash('Feedback session closed.', 'error')
        return redirect(url_for('student_dashboard'))
    already = db.feedback_responses.find_one({'form_id': form_id, 'roll': session['student']})
    if already:
        flash('You have already submitted feedback for this session.', 'info')
        return redirect(url_for('student_dashboard'))
    if request.method == 'POST':
        score = request.form.get('score', '')
        if score not in ('1', '2', '3', '4', '5'):
            flash('Please choose a score from 1 to 5.', 'error')
            return redirect(url_for('feedback_form', form_id=form_id))
        db.feedback_responses.insert_one({
            'form_id': form_id,
            'roll': session['student'],
            'score': int(score),
            'comment': request.form.get('comment', '').strip(),
            'timestamp': datetime.now()
        })
        flash('Feedback submitted successfully!', 'success')
        return redirect(url_for('student_dashboard'))
    return render_template('feedback_form.html', form=form)

@app.route('/student/logout')
def student_logout():
    session.pop('student', None)
    return redirect(url_for('home'))

@app.route('/student/feedbacks')
def student_feedbacks():
    if 'student' not in session:
        return redirect(url_for('student_login'))
    feedbacks = list(db.feedback_responses.find({'roll': session['student']}))
    # Get feedback form details for each feedback
    feedback_forms = {str(f['_id']): f for f in db.feedback_forms.find()}
    return render_template('student_feedbacks.html', feedbacks=feedbacks, feedback_forms=feedback_forms)

# -------------------- ADMIN ROUTES --------------------
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if (username == os.environ['ADMIN_USERNAME']
                and password == os.environ['ADMIN_PASSWORD']):
            session['admin'] = True
            return redirect(url_for('admin_dashboard'))
        flash('Invalid admin credentials.', 'error')
        return redirect(url_for('admin_login'))
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    if 'admin' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin_dashboard.html')

@app.route('/admin/new_feedback', methods=['GET', 'POST'])
def new_feedback():
    if 'admin' not in session:
        return redirect(url_for('admin_login'))
    if request.method == 'POST':
        subject = request.form['subject']
        faculty = request.form['faculty']
        try:
            deadline = datetime.strptime(request.form['deadline'], '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('Invalid deadline format.', 'error')
            return redirect(url_for('new_feedback'))
        db.feedback_forms.insert_one({
            'subject': subject,
            'faculty': faculty,
            'deadline': deadline
        })
        flash('Feedback session created!', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('new_feedback_session.html')

@app.route('/admin/view_feedbacks')
def view_feedbacks():
    if 'admin' not in session:
        return redirect(url_for('admin_login'))
    now = datetime.now()
    forms = list(db.feedback_forms.find())
    for f in forms:
        f['status'] = 'Open' if f['deadline'] > now else 'Closed'
    return render_template('view_all_feedbacks.html', forms=forms)

@app.route('/admin/analytics/<form_id>')
def analytics(form_id):
    if 'admin' not in session:
        return redirect(url_for('admin_login'))
    form = find_form(form_id)
    if not form:
        flash('Feedback form not found.', 'error')
        return redirect(url_for('view_feedbacks'))
    responses = list(db.feedback_responses.find({'form_id': form_id}))
    scores = [r['score'] for r in responses]
    comments = [{'roll': r['roll'], 'comment': r['comment']} for r in responses if r['comment']]
    # Count scores for pie chart
    score_counts = [scores.count(i) for i in range(1, 6)]
    closed = form['deadline'] < datetime.now()
    return render_template('analytics.html', form=form, score_counts=score_counts, comments=comments, closed=closed)

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin', None)
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')