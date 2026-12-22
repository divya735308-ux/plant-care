from datetime import date
from email.message import EmailMessage
import smtplib

from apscheduler.schedulers.background import BackgroundScheduler

from models import CareTask, Plant


def build_email_body(user, tasks, today):
    # Create a plain-text summary of all due and overdue care tasks
    lines = [
        f"Hi {user.name},",
        "",
        "Here are your plant care reminders:",
        "",
    ]

    for task in tasks:
        status = "Overdue" if task.next_due < today else "Due Today"
        due_text = task.next_due.strftime("%b %d, %Y")
        lines.append(
            f"- {task.plant.name}: {task.task_type.capitalize()} "
            f"(Due: {due_text} - {status})"
        )

    lines.extend(["", "Take care of your plants!", "Plant Care Reminder App"])
    return "\n".join(lines)


def send_email(app, to_email, subject, body):
    # Send one email using Gmail SMTP settings from config
    mail_server = app.config.get("MAIL_SERVER", "smtp.gmail.com")
    mail_port = app.config.get("MAIL_PORT", 587)
    mail_user = app.config.get("MAIL_USERNAME", "")
    mail_password = app.config.get("MAIL_PASSWORD", "")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = mail_user
    msg["To"] = to_email
    msg.set_content(body)

    with smtplib.SMTP(mail_server, mail_port, timeout=15) as smtp:
        smtp.starttls()
        smtp.login(mail_user, mail_password)
        smtp.send_message(msg)


def send_due_reminders(app, user_id=None):
    # Find all tasks due today or earlier, group by user, and email each user
    mail_user = app.config.get("MAIL_USERNAME", "")
    mail_password = app.config.get("MAIL_PASSWORD", "")
    if not mail_user or not mail_password:
        return 0, "Email settings are not configured in config.py."

    today = date.today()
    sent_count = 0

    with app.app_context():
        query = (
            CareTask.query.join(Plant)
            .filter(CareTask.next_due <= today)
            .order_by(CareTask.next_due.asc())
        )
        if user_id is not None:
            query = query.filter(Plant.user_id == user_id)

        due_tasks = query.all()
        if not due_tasks:
            return 0, "No due or overdue tasks found for today."

        # Group tasks by user so each user receives only one email
        tasks_by_user = {}
        users_by_id = {}
        for task in due_tasks:
            user = task.plant.user
            users_by_id[user.id] = user
            if user.id not in tasks_by_user:
                tasks_by_user[user.id] = []
            tasks_by_user[user.id].append(task)

        last_error = ""
        for uid, user_tasks in tasks_by_user.items():
            user = users_by_id[uid]
            body = build_email_body(user, user_tasks, today)
            try:
                send_email(app, user.email, "Plant Care Reminder", body)
                sent_count += 1
            except Exception as err:
                last_error = str(err)
                print(f"Failed to send reminder to {user.email}: {err}")

    if sent_count == 0 and last_error:
        return 0, f"Could not send email: {last_error}"

    return sent_count, f"Sent {sent_count} reminder email(s)."


_scheduler = None


def start_scheduler(app):
    # Start one daily 8:00 AM background scheduler per worker process (for Gunicorn -w 1)
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(
        func=send_due_reminders,
        trigger="cron",
        hour=8,
        minute=0,
        args=[app],
        id="daily_plant_reminder",
        replace_existing=True,
    )
    _scheduler.start()
    return _scheduler
