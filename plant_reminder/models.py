from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

# Create the SQLAlchemy database object (connected to the app in app.py)
db = SQLAlchemy()


# User table: stores registered users, city for weather, and reward stats
class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(100))
    points = db.Column(db.Integer, default=0, nullable=False)
    streak_days = db.Column(db.Integer, default=0, nullable=False)
    last_care_date = db.Column(db.Date)

    # A user can have many plants, care logs, and diary entries
    plants = db.relationship(
        "Plant",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan",
    )
    care_logs = db.relationship(
        "CareLog",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan",
    )
    diary_entries = db.relationship(
        "DiaryEntry",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan",
    )

    def set_password(self, password):
        # Save a hashed password instead of plain text
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        # Check if the entered password matches the saved hash
        return check_password_hash(self.password_hash, password)


# Plant table: stores plants added by each user
class Plant(db.Model):
    __tablename__ = "plants"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name = db.Column(db.String(100), nullable=False)
    plant_type = db.Column(db.String(100))
    location = db.Column(db.String(100))
    notes = db.Column(db.Text)
    is_outdoor = db.Column(db.Boolean, default=False, nullable=False)

    # A plant can have many care tasks and diary entries
    tasks = db.relationship(
        "CareTask",
        backref="plant",
        lazy=True,
        cascade="all, delete-orphan",
    )
    diary_entries = db.relationship(
        "DiaryEntry",
        backref="plant",
        lazy=True,
        cascade="all, delete-orphan",
    )


# CareTask table: stores recurring care tasks for each plant
class CareTask(db.Model):
    __tablename__ = "care_tasks"

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(
        db.Integer,
        db.ForeignKey("plants.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_type = db.Column(db.String(20), nullable=False)
    interval_days = db.Column(db.Integer, nullable=False)
    last_done = db.Column(db.Date)
    next_due = db.Column(db.Date, nullable=False)


# CareLog table: stores completed task history for calendar and double-point checks
class CareLog(db.Model):
    __tablename__ = "care_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    plant_id = db.Column(
        db.Integer,
        db.ForeignKey("plants.id", ondelete="SET NULL"),
    )
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("care_tasks.id", ondelete="SET NULL"),
    )
    plant_name = db.Column(db.String(100), nullable=False)
    task_type = db.Column(db.String(20), nullable=False)
    completed_date = db.Column(db.Date, nullable=False)
    points_awarded = db.Column(db.Integer, default=0, nullable=False)


# DiaryEntry table: stores plant growth diary photos and notes
class DiaryEntry(db.Model):
    __tablename__ = "diary_entries"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    plant_id = db.Column(
        db.Integer,
        db.ForeignKey("plants.id", ondelete="CASCADE"),
        nullable=False,
    )
    entry_date = db.Column(db.Date, nullable=False)
    note = db.Column(db.Text, nullable=False)
    image_filename = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
