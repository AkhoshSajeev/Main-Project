from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from werkzeug.utils import secure_filename
from flask import request
import os


app = Flask(__name__)
app.secret_key = 'secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hub.db'
db = SQLAlchemy(app)

UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

ROLE_CREATOR = 'creator'
ROLE_COMPANY = 'company'

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False)

    # Profile fields
    bio = db.Column(db.Text, default='')
    academic = db.Column(db.String(200), default='')
    skills = db.Column(db.Text, default='')
    experience = db.Column(db.Text, default='')
    profile_pic = db.Column(db.String(200), default='')
    interest = db.Column(db.Text, default='')
    resume = db.Column(db.String(200))

    # ⭐ NEW FIELD (for admin deactivate/activate)
    is_active = db.Column(db.Boolean, default=True)

    ideas = db.relationship('Idea', backref='creator', lazy=True)



class Idea(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class CollaborationRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    idea_id = db.Column(db.Integer, db.ForeignKey('idea.id'))
    company_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    accepted = db.Column(db.Boolean, default=False)
    idea = db.relationship('Idea', backref='collab_requests')
    company = db.relationship('User', foreign_keys=[company_id])


class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

    sender = db.relationship('User', foreign_keys=[sender_id], backref='sent_messages')
    receiver = db.relationship('User', foreign_keys=[receiver_id], backref='received_messages')


class SavedIdea(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    idea_id = db.Column(db.Integer, db.ForeignKey('idea.id'))

from datetime import datetime

class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    user_role = db.Column(db.String(20), nullable=False)  # creator/company
    message = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Follow(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    company_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    company = db.relationship('User', foreign_keys=[company_id])
    creator = db.relationship('User', foreign_keys=[creator_id])


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='notifications')

from datetime import timedelta

app.permanent_session_lifetime = timedelta(days=30)


def create_notification(user_id, message):
    notif = Notification(
        user_id=user_id,
        message=message
    )
    db.session.add(notif)
    db.session.commit()

@app.route('/notifications/read')
def mark_notifications_read():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    Notification.query.filter_by(
        user_id=session['user_id'],
        is_read=False
    ).update({'is_read': True})

    db.session.commit()

    return ('', 204)  # No content response

@app.route('/save_idea/<int:idea_id>')
def save_idea(idea_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    existing = SavedIdea.query.filter_by(
        user_id=session['user_id'],
        idea_id=idea_id
    ).first()

    if not existing:
        save = SavedIdea(
            user_id=session['user_id'],
            idea_id=idea_id
        )

        db.session.add(save)
        db.session.commit()

    return redirect(request.referrer)

@app.route('/saved_ideas')
def saved_ideas():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    saved = SavedIdea.query.filter_by(user_id=session['user_id']).all()

    ideas = []
    for s in saved:
        idea = Idea.query.get(s.idea_id)
        ideas.append(idea)

    return render_template("saved_ideas.html", ideas=ideas)

@app.route('/unsave_idea/<int:idea_id>')
def unsave_idea(idea_id):

    saved = SavedIdea.query.filter_by(
        user_id=session['user_id'],
        idea_id=idea_id
    ).first()

    if saved:
        db.session.delete(saved)
        db.session.commit()

    return redirect(request.referrer)

@app.route('/idea/<int:idea_id>')
def view_idea(idea_id):
    idea = Idea.query.get_or_404(idea_id)
    return render_template("view_idea.html", idea=idea)



@app.route('/company/follow/<int:creator_id>')
def follow_creator(creator_id):
    if session.get('role') != ROLE_COMPANY:
        return redirect(url_for('login'))

    company_id = session['user_id']

    existing = Follow.query.filter_by(
        company_id=company_id,
        creator_id=creator_id
    ).first()

    if not existing:
        follow = Follow(company_id=company_id, creator_id=creator_id)
        db.session.add(follow)
        db.session.commit()

        create_notification(
            user_id=creator_id,
            message="A company started following you."
        )

    return redirect(url_for('company_dashboard'))


@app.route('/company/unfollow/<int:creator_id>')
def unfollow_creator(creator_id):
    if session.get('role') != ROLE_COMPANY:
        return redirect(url_for('login'))

    company_id = session.get('user_id')

    follow = Follow.query.filter_by(
        company_id=company_id,
        creator_id=creator_id
    ).first()

    if follow:
        db.session.delete(follow)
        db.session.commit()

    return redirect(url_for('company_dashboard'))



@app.route('/admin/feedback')
def admin_feedback():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    feedbacks = Feedback.query.order_by(Feedback.created_at.desc()).all()
    return render_template('admin_feedback.html', feedbacks=feedbacks)


@app.route('/feedback', methods=['GET', 'POST'])
def feedback():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        fb = Feedback(
            user_id=session['user_id'],
            user_role=session['role'],
            message=request.form['message'],
            rating=request.form.get('rating')
        )
        db.session.add(fb)
        db.session.commit()

        flash('Feedback submitted successfully')

        if session['role'] == 'creator':
            return redirect(url_for('creator_dashboard'))
        elif session['role'] == 'company':
            return redirect(url_for('company_dashboard'))

    return render_template('feedback.html')




@app.route('/company/update_interest', methods=['POST'])
def update_interest():
    if session.get('role') != ROLE_COMPANY:
        return redirect(url_for('login'))

    interest = request.form['interest']
    company = User.query.get(session['user_id'])
    company.interest = interest
    db.session.commit()

    return redirect(url_for('company_dashboard'))


@app.route('/chat/<int:user_id>', methods=['GET', 'POST'])
def chat(user_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    current_user_id = session['user_id']
    other_user = User.query.get_or_404(user_id)

    if request.method == 'POST':
        msg = request.form['message']
        if msg.strip():
            new_msg = ChatMessage(sender_id=current_user_id, receiver_id=other_user.id, message=msg)
            db.session.add(new_msg)
            db.session.commit()
        return redirect(url_for('chat', user_id=user_id))

    # Get all messages between current user & other user
    messages = ChatMessage.query.filter(
        ((ChatMessage.sender_id == current_user_id) & (ChatMessage.receiver_id == other_user.id)) |
        ((ChatMessage.sender_id == other_user.id) & (ChatMessage.receiver_id == current_user_id))
    ).order_by(ChatMessage.timestamp.asc()).all()

    return render_template('chat.html', messages=messages, other_user=other_user)



@app.route('/')
def home():
    return render_template('home.html')

import re

def is_strong_password(password):
    # Minimum 8 characters
    if len(password) < 8:
        return False

    # At least one uppercase
    if not re.search(r"[A-Z]", password):
        return False

    # At least one lowercase
    if not re.search(r"[a-z]", password):
        return False

    # At least one digit
    if not re.search(r"[0-9]", password):
        return False

    # At least one special character
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        return False

    return True

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']   # ✅ ADD THIS
        role = request.form['role']

        # ✅ Empty field check
        if not email or not password or not confirm_password:
            flash("All fields are required.")
            return redirect(url_for('register'))

        # ✅ Confirm password check (VERY IMPORTANT)
        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for('register'))

        # ✅ Gmail validation
        if role in [ROLE_CREATOR, ROLE_COMPANY] and not email.endswith("@gmail.com"):
            flash("Only Gmail addresses are allowed for Creator and Company accounts.")
            return redirect(url_for('register'))

        # ✅ Password strength check
        if not is_strong_password(password):
            flash("Password must be at least 8 characters and include uppercase, lowercase, number, and special character.")
            return redirect(url_for('register'))

        # ✅ Check existing user
        existing_user = User.query.filter_by(username=email).first()
        if existing_user:
            flash('Email already exists.')
            return redirect(url_for('register'))

        # ✅ Hash password
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')

        # ✅ Create user
        user = User(username=email, password=hashed_password, role=role)
        db.session.add(user)
        db.session.commit()

        flash('Registration successful!')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['username']
        password = request.form['password']
        role = request.form['role']
        remember = request.form.get('remember')  # ✅ NEW

        if not email or not password:
            flash("All fields are required.")
            return redirect(url_for('login'))

        if role in [ROLE_CREATOR, ROLE_COMPANY] and not email.endswith("@gmail.com"):
            flash("Only Gmail addresses are allowed.")
            return redirect(url_for('login'))

        user = User.query.filter_by(username=email, role=role).first()

        if not user or not check_password_hash(user.password, password):
            flash("Invalid email or password.")
            return redirect(url_for('login'))

        if not user.is_active:
            flash("Your account has been deactivated.")
            return redirect(url_for('login'))

        # ✅ SESSION SETTINGS
        session.clear()

        if remember:
            session.permanent = True   # stays for 30 days
        else:
            session.permanent = False  # expires on browser close

        session['user_id'] = user.id
        session['role'] = user.role

        return redirect(url_for(f"{role}_dashboard"))

    return render_template('login.html')


@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username == 'admin' and password == 'admin':
            session['user_id'] = 'admin'
            session['role'] = 'admin'
            return redirect(url_for('admin_dashboard'))
        
        flash('Invalid admin credentials.')  # Show flash message

    # ✅ This line ensures there is always a return
    return render_template('admin_login.html')

@app.route('/admin/deactivate_creator/<int:id>', methods=['POST'])
def deactivate_creator(id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    user = User.query.get_or_404(id)

    if user.role == 'creator':
        user.is_active = False
        db.session.commit()
        flash('Creator account deactivated.')

    return redirect(url_for('admin_dashboard'))

@app.route('/admin/deactivate_company/<int:id>', methods=['POST'])
def deactivate_company(id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    user = User.query.get_or_404(id)

    if user.role == 'company':
        user.is_active = False
        db.session.commit()
        flash('Company account deactivated.')

    return redirect(url_for('admin_dashboard'))

@app.route('/admin/activate_user/<int:id>', methods=['POST'])
def activate_user(id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    user = User.query.get_or_404(id)

    user.is_active = True
    db.session.commit()

    flash('User account activated.')
    return redirect(url_for('admin_dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


@app.route('/creator/dashboard', methods=['GET', 'POST'])
def creator_dashboard():
    if 'user_id' not in session or session.get('role') != ROLE_CREATOR:
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        idea = Idea(
            title=title,
            description=description,
            creator_id=session['user_id']
        )
        db.session.add(idea)
        db.session.commit()

    ideas = Idea.query.filter_by(
        creator_id=session['user_id']
    ).all()

    requests = CollaborationRequest.query.join(Idea).filter(
        Idea.creator_id == session['user_id']
    ).all()

    notifications = Notification.query.filter_by(
        user_id=session['user_id']
    ).order_by(Notification.created_at.desc()).all()

    return render_template(
        'creator_dashboard.html',
        ideas=ideas,
        requests=requests,
        notifications=notifications
    )


@app.route('/creator/accept/<int:req_id>')
def accept_request(req_id):
    if 'user_id' not in session or session.get('role') != ROLE_CREATOR:
        return redirect(url_for('login'))

    collab = CollaborationRequest.query.get(req_id)
    if collab:
        collab.accepted = True
        db.session.commit()

        create_notification(
            user_id=collab.company_id,
            message="Your collaboration request was accepted."
        )

    return redirect(url_for('creator_dashboard'))







from ml.recommender import recommend_ideas

@app.route('/company/dashboard')
def company_dashboard():
    if 'user_id' not in session or session.get('role') != ROLE_COMPANY:
        return redirect(url_for('login'))

    company = User.query.get(session.get('user_id'))

    # SAFETY GUARD
    if company is None:
        return redirect(url_for('login'))

    # ⭐ Only ideas from ACTIVE creators
    all_ideas = (
    Idea.query
    .join(User, Idea.creator_id == User.id)
    .filter(User.is_active == True)
    .limit(4) 
    .all()
)

    
    creators = User.query.filter_by(role=ROLE_CREATOR, is_active=True).all()

    ideas = []
    idea_scores = {}

    if company.interest and company.interest.strip():
        results = recommend_ideas(all_ideas, company.interest)
        ideas = [idea for idea, _ in results]
        for idea, score in results:
            idea_scores[idea.id] = score

    requests = CollaborationRequest.query.filter_by(
        company_id=company.id
    ).all()

    followed_creator_ids = [
        f.creator_id
        for f in Follow.query.filter_by(company_id=company.id).all()
    ]

    # ⭐ Followed ideas only from active creators
    followed_ideas = (
    Idea.query
    .join(User, Idea.creator_id == User.id)
    .filter(Idea.creator_id.in_(followed_creator_ids), User.is_active == True)
    .all()
    if followed_creator_ids else []
)

    notifications = Notification.query.filter_by(
        user_id=company.id
    ).order_by(Notification.created_at.desc()).all()

    saved_ideas = SavedIdea.query.filter_by(user_id=company.id).all()
    saved_idea_ids = [s.idea_id for s in saved_ideas]
    
    from sqlalchemy import func
    bookmark_counts = db.session.query(
    SavedIdea.idea_id,
    func.count(SavedIdea.id).label("bookmark_count")
).group_by(SavedIdea.idea_id).subquery()
    
    request_counts = db.session.query(
    CollaborationRequest.idea_id,
    func.count(CollaborationRequest.id).label("request_count")
).group_by(CollaborationRequest.idea_id).subquery()


    trending = db.session.query(
    Idea,
    (
        func.coalesce(bookmark_counts.c.bookmark_count, 0) * 2 +
        func.coalesce(request_counts.c.request_count, 0) * 3
    ).label("trend_score")
).outerjoin(
    bookmark_counts, Idea.id == bookmark_counts.c.idea_id
).outerjoin(
    request_counts, Idea.id == request_counts.c.idea_id
).order_by(
    (
        func.coalesce(bookmark_counts.c.bookmark_count, 0) * 2 +
        func.coalesce(request_counts.c.request_count, 0) * 3
    ).desc()
).limit(4).all()

    return render_template(
        'company_dashboard.html',
        ideas=ideas,
        all_ideas=all_ideas,
        idea_scores=idea_scores,
        requests=requests,
        company_interest=company.interest or "",
        creators=creators,
        followed_creator_ids=followed_creator_ids,
        followed_ideas=followed_ideas,
        notifications=notifications,
        saved_idea_ids=saved_idea_ids,
        trending_ideas=trending  
)


@app.route('/load_more_ideas')
def load_more_ideas():
    offset = int(request.args.get('offset', 0))
    limit = 4

    ideas = (
        Idea.query
        .join(User, Idea.creator_id == User.id)
        .filter(User.is_active == True)
        .order_by(Idea.id.desc())   # ⭐ IMPORTANT FIX
        .offset(offset)
        .limit(limit)
        .all()
    )

    data = []
    for idea in ideas:
        data.append({
            "id": idea.id,
            "title": idea.title,
            "description": idea.description,
            "creator": idea.creator.username,
            "creator_id": idea.creator_id
        })

    return {"ideas": data}


@app.route('/company/request/<int:idea_id>')
def send_request(idea_id):
    if session.get('role') != ROLE_COMPANY:
        return redirect(url_for('login'))

    idea = Idea.query.get_or_404(idea_id)

    # ⭐ BLOCK request if creator is deactivated
    if not idea.creator.is_active:
        flash("This creator is currently unavailable.")
        return redirect(url_for('company_dashboard'))

    exists = CollaborationRequest.query.filter_by(
        idea_id=idea_id,
        company_id=session['user_id']
    ).first()

    if not exists:
        req = CollaborationRequest(
            idea_id=idea_id,
            company_id=session['user_id']
        )
        db.session.add(req)
        db.session.commit()

        create_notification(
            user_id=idea.creator_id,
            message=f"A company sent a collaboration request for your idea '{idea.title}'."
        )

    return redirect(url_for('company_dashboard'))



@app.route('/admin')
def admin_dashboard():
    if session.get('user_id') != 'admin':
        return redirect(url_for('admin_login'))

    users = User.query.all()
    ideas = Idea.query.all()
    requests = CollaborationRequest.query.all()

    # Statistics
    total_users = User.query.count()
    active_creators = User.query.filter_by(role=ROLE_CREATOR, is_active=True).count()
    active_companies = User.query.filter_by(role=ROLE_COMPANY, is_active=True).count()
    total_ideas = Idea.query.count()

    # ⭐ Recent activity
    recent_users = User.query.order_by(User.id.desc()).limit(5).all()
    recent_ideas = Idea.query.order_by(Idea.id.desc()).limit(5).all()

    return render_template(
        'admin_dashboard.html',
        users=users,
        ideas=ideas,
        requests=requests,
        total_users=total_users,
        active_creators=active_creators,
        active_companies=active_companies,
        total_ideas=total_ideas,
        recent_users=recent_users,
        recent_ideas=recent_ideas
    )


@app.route('/creator/profile/<int:creator_id>')
def creator_profile(creator_id):
    profile = User.query.filter_by(id=creator_id, role=ROLE_CREATOR).first_or_404()
    return render_template('creator_profile.html', profile=profile)



@app.route('/creator/edit_profile', methods=['GET', 'POST'])
def edit_profile():
    if session.get('role') != ROLE_CREATOR:
        return redirect(url_for('login'))

    creator = User.query.get(session['user_id'])

    if request.method == 'POST':
        creator.bio = request.form['bio']
        creator.academic = request.form['academic']
        creator.skills = request.form['skills']
        creator.experience = request.form['experience']

        # PROFILE PICTURE
        profile_file = request.files.get('profile_pic')

        if profile_file and profile_file.filename != '':
            if allowed_file(profile_file.filename):
                import uuid

                unique_name = str(uuid.uuid4()) + "_" + secure_filename(profile_file.filename)
                profile_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
                profile_file.save(profile_path)

                creator.profile_pic = unique_name

        # RESUME
        resume_file = request.files.get('resume')

        if resume_file and allowed_file(resume_file.filename):
            filename = secure_filename(resume_file.filename)
            resume_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            creator.resume = filename

        db.session.commit()
        return redirect(url_for('creator_profile', creator_id=creator.id))

    return render_template('edit_creator_profile.html', creator=creator)



@app.route('/creator/post', methods=['GET', 'POST'])
def post_idea():
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        creator_id = session['user_id']  # Important

        idea = Idea(title=title, description=description, creator_id=creator_id)
        db.session.add(idea)
        db.session.commit()
        return redirect('/creator/dashboard')

    return render_template('post_idea.html')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)

