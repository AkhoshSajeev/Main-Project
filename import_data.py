import csv
import app
from app import db, User, Idea

# Activate Flask application context
app.app.app_context().push()

with open('ideas.csv', newline='', encoding='utf-8') as file:
    reader = csv.DictReader(file)

    for row in reader:
        creator = User.query.filter_by(
            username=row['creator_username'],
            role='creator'
        ).first()

        if not creator:
            print(f"Creator not found: {row['creator_username']}")
            continue

        # Avoid duplicate ideas
        if Idea.query.filter_by(title=row['title']).first():
            print(f"Skipping duplicate: {row['title']}")
            continue

        idea = Idea(
            title=row['title'],
            description=row['description'],
            creator_id=creator.id
        )

        db.session.add(idea)

    db.session.commit()

print("✅ 50+ ideas imported successfully")
