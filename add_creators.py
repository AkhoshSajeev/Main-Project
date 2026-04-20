import app
app.app.app_context().push()

from app import db, User
from werkzeug.security import generate_password_hash

creator_names = [
    'akho@gmail.com','alex@gmail.com','priya@gmail.com','rahul@gmail.com','sneha@gmail.com',
    'arjun@gmail.com','neha@gmail.com','rohit@gmail.com','kiran@gmail.com','meera@gmail.com'
]

for name in creator_names:

    # ✅ Avoid duplicates
    existing = User.query.filter_by(username=name).first()
    if not existing:
        user = User(
            username=name,
            password=generate_password_hash("Test@123", method="pbkdf2:sha256"),
            role="creator"
        )
        db.session.add(user)

db.session.commit()

print("✅ 10 Creators Added Successfully!")
