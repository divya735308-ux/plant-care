import calendar
from datetime import date, timedelta
import os
import uuid

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from sqlalchemy import inspect, text
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

import config
from guides import (
    PLANT_GUIDES,
    diagnose_plant,
    get_plant_guide,
    get_rewards_summary,
    get_weather_for_city,
)
from models import CareLog, CareTask, DiaryEntry, Plant, User, db
from reminder import send_due_reminders, start_scheduler

# Create the Flask app and load settings from config.py
app = Flask(__name__)
app.config.from_object(config)

# Trust proxy headers passed by Nginx on port 80
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Make sure the uploads directory exists for Growth Diary photos
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# Connect the database to the app
db.init_app(app)


def upgrade_existing_tables():
    # Safely add new columns to existing SQLite/MySQL tables without losing saved data
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    if "users" in tables:
        user_cols = {col["name"] for col in inspector.get_columns("users")}
        with db.engine.begin() as conn:
            if "city" not in user_cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN city VARCHAR(100)"))
            if "points" not in user_cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN points INTEGER NOT NULL DEFAULT 0"))
            if "streak_days" not in user_cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN streak_days INTEGER NOT NULL DEFAULT 0"))
            if "last_care_date" not in user_cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN last_care_date DATE"))

    if "plants" in tables:
        plant_cols = {col["name"] for col in inspector.get_columns("plants")}
        with db.engine.begin() as conn:
            if "is_outdoor" not in plant_cols:
                conn.execute(text("ALTER TABLE plants ADD COLUMN is_outdoor BOOLEAN NOT NULL DEFAULT 0"))


# Create new tables and upgrade existing tables automatically on startup
with app.app_context():
    db.create_all()
    upgrade_existing_tables()

# Set up Flask-Login to manage user sessions
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"

# Make plant care guide lookup available inside templates
app.jinja_env.globals["get_plant_guide"] = get_plant_guide

# Allowed care task types and diary photo extensions
TASK_TYPES = ("watering", "fertilizing", "pruning", "other")
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}


@login_manager.user_loader
def load_user(user_id):
    # Load the logged-in user by their ID stored in the session
    try:
        return db.session.get(User, int(user_id))
    except ValueError:
        return None


def get_user_plant(plant_id):
    # Find a plant and verify that it belongs to the current user
    plant = db.session.get(Plant, plant_id)
    if plant is None or plant.user_id != current_user.id:
        abort(404)
    return plant


def get_user_task(task_id):
    # Find a care task and verify that its plant belongs to the current user
    task = db.session.get(CareTask, task_id)
    if task is None or task.plant.user_id != current_user.id:
        abort(404)
    return task


def allowed_image(filename):
    # Check that an uploaded image has a supported extension
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_IMAGE_EXTENSIONS


def delete_upload_file(filename):
    # Remove a Growth Diary image file from disk if it exists
    if not filename:
        return
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    if os.path.isfile(file_path):
        os.remove(file_path)


def read_plant_form():
    # Read and clean plant details from the submitted form
    is_outdoor_val = request.form.get("is_outdoor", "").lower()
    return {
        "name": request.form.get("name", "").strip(),
        "plant_type": request.form.get("plant_type", "").strip() or None,
        "location": request.form.get("location", "").strip() or None,
        "notes": request.form.get("notes", "").strip() or None,
        "is_outdoor": is_outdoor_val in ("on", "true", "1", "yes"),
    }


def read_task_form():
    # Validate care task fields and compute next_due; returns (data_dict, error_msg)
    task_type = request.form.get("task_type", "").strip().lower()
    interval_raw = request.form.get("interval_days", "").strip()
    last_done_raw = request.form.get("last_done", "").strip()

    if task_type not in TASK_TYPES:
        return None, "Please choose a valid task type."

    try:
        interval_days = int(interval_raw)
    except ValueError:
        interval_days = 0

    if interval_days < 1 or interval_days > 3650:
        return None, "Interval days must be between 1 and 3650."

    # Calculate next_due from last_done, or default to today if left blank
    if last_done_raw:
        try:
            last_done = date.fromisoformat(last_done_raw)
        except ValueError:
            return None, "Please enter a valid date."
        next_due = last_done + timedelta(days=interval_days)
    else:
        last_done = None
        next_due = date.today()

    return {
        "task_type": task_type,
        "interval_days": interval_days,
        "last_done": last_done,
        "next_due": next_due,
    }, None


def get_dashboard_stats(plants, today):
    # Compute task counts and daily progress percentage for the dashboard
    overdue_count = 0
    due_today_count = 0
    total_tasks = 0
    done_or_upcoming = 0

    for plant in plants:
        for task in plant.tasks:
            total_tasks += 1
            if task.next_due < today:
                overdue_count += 1
            elif task.next_due == today:
                due_today_count += 1
            else:
                done_or_upcoming += 1

    progress_percent = 100 if total_tasks == 0 else int((done_or_upcoming / total_tasks) * 100)
    return {
        "overdue_count": overdue_count,
        "due_today_count": due_today_count,
        "total_tasks": total_tasks,
        "up_to_date_tasks": done_or_upcoming,
        "progress_percent": progress_percent,
    }


def complete_task_and_award_points(task, today):
    # Mark task done and award +10 points only once per task per day
    already_logged = CareLog.query.filter_by(task_id=task.id, completed_date=today).first()
    already_done_today = task.last_done == today or already_logged is not None

    task.last_done = today
    task.next_due = today + timedelta(days=task.interval_days)

    if already_done_today:
        db.session.commit()
        return 0

    points_gained = 10
    current_user.points = (current_user.points or 0) + points_gained

    # Update daily care streak
    if current_user.last_care_date == today:
        pass
    elif current_user.last_care_date == today - timedelta(days=1):
        current_user.streak_days = (current_user.streak_days or 0) + 1
    else:
        current_user.streak_days = 1
    current_user.last_care_date = today

    log = CareLog(
        user_id=current_user.id,
        plant_id=task.plant.id,
        task_id=task.id,
        plant_name=task.plant.name,
        task_type=task.task_type,
        completed_date=today,
        points_awarded=points_gained,
    )
    db.session.add(log)
    db.session.commit()
    return points_gained


# Home page
@app.route("/")
def home():
    return render_template("home.html")


# Register a new user account
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        city = request.form.get("city", "").strip() or None
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password")

        # Validate required fields, email format, and password length
        if not name or not email or not password:
            flash("Please fill in all required fields.", "danger")
            return render_template("register.html", name=name, email=email, city=city or "")

        if "@" not in email or "." not in email:
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html", name=name, email=email, city=city or "")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", name=name, email=email, city=city or "")

        # Check password confirmation if the form field was submitted
        if confirm_password is not None and password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", name=name, email=email, city=city or "")

        # Check if this email is already registered
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("An account with that email already exists.", "danger")
            return render_template("register.html", name=name, email=email, city=city or "")

        # Create and save the new user with a hashed password
        user = User(name=name, email=email, city=city)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Account created! You can now log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


# Log in an existing user
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return render_template("login.html", email=email)

        user = User.query.filter_by(email=email).first()

        # Verify that the user exists and the password matches
        if user and user.check_password(password):
            login_user(user)
            flash("Welcome back, " + user.name + "!", "success")

            # Redirect to the page the user tried to visit, or to dashboard
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")
        return render_template("login.html", email=email)

    return render_template("login.html")


# Log out the current user
@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# Dashboard showing plants, weather alerts, rewards, and care tasks
@app.route("/dashboard")
@login_required
def dashboard():
    plants = (
        Plant.query.filter_by(user_id=current_user.id)
        .order_by(Plant.id.desc())
        .all()
    )
    today = date.today()
    stats = get_dashboard_stats(plants, today)

    log_count = CareLog.query.filter_by(user_id=current_user.id).count()
    rewards = get_rewards_summary(current_user, len(plants), log_count)
    weather = get_weather_for_city(current_user.city) if current_user.city else None

    return render_template(
        "dashboard.html",
        plants=plants,
        today=today,
        stats=stats,
        overdue_count=stats["overdue_count"],
        due_today_count=stats["due_today_count"],
        rewards=rewards,
        weather=weather,
    )


# Save the user's city for Open-Meteo weather alerts
@app.route("/dashboard/city", methods=["POST"])
@login_required
def update_city():
    city = request.form.get("city", "").strip()
    current_user.city = city or None
    db.session.commit()

    if city:
        flash("Weather city updated to " + city + ".", "success")
    else:
        flash("City cleared.", "info")
    return redirect(url_for("dashboard"))


# Trigger a reminder email right away for the logged-in user
@app.route("/send-test-reminder", methods=["POST"])
@login_required
def send_test_reminder():
    sent_count, message = send_due_reminders(app, user_id=current_user.id)
    if sent_count > 0:
        flash("Test reminder sent to " + current_user.email + "!", "success")
    elif "not configured" in message or "Could not send" in message:
        flash(message, "danger")
    else:
        flash(message, "info")
    return redirect(url_for("dashboard"))


# Add a new plant (with optional auto-filled care tasks from Smart Care Guide)
@app.route("/plants/add", methods=["GET", "POST"])
@login_required
def add_plant():
    if request.method == "POST":
        form_data = read_plant_form()
        if not form_data["name"]:
            flash("Plant name is required.", "danger")
            return render_template("plant_form.html", plant=None, plant_guides=PLANT_GUIDES)

        plant = Plant(user_id=current_user.id, **form_data)
        db.session.add(plant)
        db.session.flush()

        # If auto-fill tasks checkbox is checked, create watering/fertilizing/pruning tasks
        auto_add_tasks = request.form.get("auto_add_tasks") in ("on", "true", "1")
        if auto_add_tasks:
            today = date.today()
            preset_fields = (
                ("watering", "watering_days", today),
                ("fertilizing", "fertilizing_days", None),
                ("pruning", "pruning_days", None),
            )
            for task_type, field_name, default_due in preset_fields:
                raw_days = request.form.get(field_name, "").strip()
                if not raw_days:
                    continue
                try:
                    days = int(raw_days)
                except ValueError:
                    continue
                if 1 <= days <= 3650:
                    next_due = default_due if default_due else today + timedelta(days=days)
                    db.session.add(
                        CareTask(
                            plant_id=plant.id,
                            task_type=task_type,
                            interval_days=days,
                            last_done=None,
                            next_due=next_due,
                        )
                    )

        db.session.commit()
        flash("Plant added successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("plant_form.html", plant=None, plant_guides=PLANT_GUIDES)


# Edit an existing plant
@app.route("/plants/<int:plant_id>/edit", methods=["GET", "POST"])
@login_required
def edit_plant(plant_id):
    plant = get_user_plant(plant_id)

    if request.method == "POST":
        form_data = read_plant_form()
        if not form_data["name"]:
            flash("Plant name is required.", "danger")
            return render_template("plant_form.html", plant=plant, plant_guides=PLANT_GUIDES)

        plant.name = form_data["name"]
        plant.plant_type = form_data["plant_type"]
        plant.location = form_data["location"]
        plant.notes = form_data["notes"]
        plant.is_outdoor = form_data["is_outdoor"]
        db.session.commit()

        flash("Plant updated!", "success")
        return redirect(url_for("dashboard"))

    return render_template("plant_form.html", plant=plant, plant_guides=PLANT_GUIDES)


# Delete a plant, its care tasks, and any diary photos
@app.route("/plants/<int:plant_id>/delete", methods=["POST"])
@login_required
def delete_plant(plant_id):
    plant = get_user_plant(plant_id)

    # Keep historical calendar logs readable even after the plant is deleted
    CareLog.query.filter_by(plant_id=plant.id).update({"plant_id": None, "task_id": None})

    for entry in plant.diary_entries:
        delete_upload_file(entry.image_filename)

    db.session.delete(plant)
    db.session.commit()

    flash("Plant deleted.", "info")
    return redirect(url_for("dashboard"))


# Add a new care task to a plant
@app.route("/plants/<int:plant_id>/tasks/add", methods=["GET", "POST"])
@login_required
def add_task(plant_id):
    plant = get_user_plant(plant_id)
    guide = get_plant_guide(plant.plant_type)

    if request.method == "POST":
        task_data, error = read_task_form()
        if error:
            flash(error, "danger")
            return render_template("task_form.html", plant=plant, task=None, guide=guide)

        task = CareTask(plant_id=plant.id, **task_data)
        db.session.add(task)
        db.session.commit()

        flash("Care task added!", "success")
        return redirect(url_for("dashboard"))

    return render_template("task_form.html", plant=plant, task=None, guide=guide)


# Edit an existing care task
@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    task = get_user_task(task_id)
    guide = get_plant_guide(task.plant.plant_type)

    if request.method == "POST":
        task_data, error = read_task_form()
        if error:
            flash(error, "danger")
            return render_template("task_form.html", plant=task.plant, task=task, guide=guide)

        task.task_type = task_data["task_type"]
        task.interval_days = task_data["interval_days"]
        task.last_done = task_data["last_done"]
        task.next_due = task_data["next_due"]
        db.session.commit()

        flash("Care task updated!", "success")
        return redirect(url_for("dashboard"))

    return render_template("task_form.html", plant=task.plant, task=task, guide=guide)


# Mark a care task as done today (supports both AJAX JSON and normal form POST)
@app.route("/tasks/<int:task_id>/done", methods=["POST"])
@login_required
def mark_task_done(task_id):
    task = get_user_task(task_id)
    today = date.today()
    points_gained = complete_task_and_award_points(task, today)

    if points_gained > 0:
        msg = f"Marked done! +{points_gained} pts. Next due: {task.next_due.strftime('%b %d, %Y')}"
    else:
        msg = f"Already completed today! Next due: {task.next_due.strftime('%b %d, %Y')} (no double points)."

    # If triggered from JavaScript fetch(), return JSON so the page doesn't reload
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        plants = Plant.query.filter_by(user_id=current_user.id).all()
        stats = get_dashboard_stats(plants, today)
        log_count = CareLog.query.filter_by(user_id=current_user.id).count()
        rewards = get_rewards_summary(current_user, len(plants), log_count)
        return jsonify(
            {
                "ok": True,
                "task_id": task.id,
                "next_due": task.next_due.strftime("%b %d, %Y"),
                "last_done": task.last_done.strftime("%b %d, %Y"),
                "points_gained": points_gained,
                "message": msg,
                "stats": stats,
                "rewards": rewards,
            }
        )

    flash(msg, "success" if points_gained > 0 else "info")
    return redirect(url_for("dashboard"))


# Delete a care task
@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    task = get_user_task(task_id)
    CareLog.query.filter_by(task_id=task.id).update({"task_id": None})
    db.session.delete(task)
    db.session.commit()

    flash("Care task removed.", "info")
    return redirect(url_for("dashboard"))


# Calendar view of upcoming and completed tasks
@app.route("/calendar")
@login_required
def calendar_view():
    today = date.today()
    try:
        year = int(request.args.get("year", today.year))
        month = int(request.args.get("month", today.month))
        if month < 1 or month > 12 or year < 2000 or year > 2100:
            raise ValueError
    except ValueError:
        year, month = today.year, today.month

    # Build Sunday-first month weeks using Python's built-in calendar module
    cal = calendar.Calendar(firstweekday=6)
    weeks = cal.monthdatescalendar(year, month)

    month_start = date(year, month, 1)
    if month == 12:
        month_end = date(year, 12, 31)
        next_year, next_month = year + 1, 1
    else:
        month_end = date(year, month + 1, 1) - timedelta(days=1)
        next_year, next_month = year, month + 1

    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1

    upcoming_tasks = (
        CareTask.query.join(Plant)
        .filter(
            Plant.user_id == current_user.id,
            CareTask.next_due >= month_start,
            CareTask.next_due <= month_end,
        )
        .order_by(CareTask.next_due.asc())
        .all()
    )

    completed_logs = (
        CareLog.query.filter(
            CareLog.user_id == current_user.id,
            CareLog.completed_date >= month_start,
            CareLog.completed_date <= month_end,
        )
        .order_by(CareLog.completed_date.desc())
        .all()
    )

    # Group events by date for rendering inside the calendar grid
    upcoming_by_day = {}
    for task in upcoming_tasks:
        upcoming_by_day.setdefault(task.next_due, []).append(task)

    completed_by_day = {}
    for log in completed_logs:
        completed_by_day.setdefault(log.completed_date, []).append(log)

    return render_template(
        "calendar.html",
        year=year,
        month=month,
        month_name=calendar.month_name[month],
        today=today,
        weeks=weeks,
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
        upcoming_by_day=upcoming_by_day,
        completed_by_day=completed_by_day,
        upcoming_tasks=upcoming_tasks,
        completed_logs=completed_logs,
    )


# Growth diary: photo uploads with date and note shown as a timeline
@app.route("/diary", methods=["GET", "POST"])
@login_required
def diary():
    plants = (
        Plant.query.filter_by(user_id=current_user.id)
        .order_by(Plant.name.asc())
        .all()
    )
    today = date.today()

    if request.method == "POST":
        plant_id_raw = request.form.get("plant_id", "").strip()
        entry_date_raw = request.form.get("entry_date", "").strip()
        note = request.form.get("note", "").strip()
        photo = request.files.get("photo")

        try:
            plant_id = int(plant_id_raw)
        except ValueError:
            plant_id = 0

        plant = db.session.get(Plant, plant_id)
        if plant is None or plant.user_id != current_user.id:
            flash("Please select one of your plants.", "danger")
            return redirect(url_for("diary"))

        if not note:
            flash("Please write a short diary note.", "danger")
            return redirect(url_for("diary"))

        if entry_date_raw:
            try:
                entry_date = date.fromisoformat(entry_date_raw)
            except ValueError:
                flash("Please choose a valid date.", "danger")
                return redirect(url_for("diary"))
        else:
            entry_date = today

        filename = None
        if photo and photo.filename:
            if not allowed_image(photo.filename):
                flash("Please upload a PNG, JPG, GIF, or WEBP image.", "danger")
                return redirect(url_for("diary"))
            safe_name = secure_filename(photo.filename)
            filename = f"{uuid.uuid4().hex[:8]}_{safe_name}"
            photo.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        entry = DiaryEntry(
            user_id=current_user.id,
            plant_id=plant.id,
            entry_date=entry_date,
            note=note,
            image_filename=filename,
        )
        db.session.add(entry)
        db.session.commit()

        flash("Growth diary entry added!", "success")
        return redirect(url_for("diary"))

    selected_plant_id = request.args.get("plant_id", type=int)
    query = DiaryEntry.query.filter_by(user_id=current_user.id)
    if selected_plant_id:
        query = query.filter_by(plant_id=selected_plant_id)

    entries = query.order_by(DiaryEntry.entry_date.desc(), DiaryEntry.id.desc()).all()
    return render_template(
        "diary.html",
        plants=plants,
        entries=entries,
        today=today,
        selected_plant_id=selected_plant_id,
    )


# Delete a growth diary entry
@app.route("/diary/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete_diary_entry(entry_id):
    entry = db.session.get(DiaryEntry, entry_id)
    if entry is None or entry.user_id != current_user.id:
        abort(404)

    delete_upload_file(entry.image_filename)
    db.session.delete(entry)
    db.session.commit()

    flash("Diary entry deleted.", "info")
    return redirect(url_for("diary"))


# Plant doctor: rule-based symptom checker
@app.route("/doctor", methods=["GET", "POST"])
@login_required
def doctor():
    selected_symptoms = []
    soil_state = "unsure"
    diagnoses = None

    if request.method == "POST":
        selected_symptoms = request.form.getlist("symptoms")
        soil_state = request.form.get("soil_state", "unsure")
        diagnoses = diagnose_plant(selected_symptoms, soil_state)

    return render_template(
        "doctor.html",
        selected_symptoms=selected_symptoms,
        soil_state=soil_state,
        diagnoses=diagnoses,
    )


# Start the daily 8 AM scheduler when the app module loads (works under Gunicorn -w 1)
if not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
    start_scheduler(app)

if __name__ == "__main__":
    app.run(debug=False)
