# Plant Care Reminder Application (Project #6)

A simple web app where users add their plants and care tasks (watering, fertilizing, pruning, other) and get email reminders when a task is due.

## Tech Stack (do not change or add anything else)

- Language: Python 3, JavaScript
- Backend: Flask, Flask-Login, Flask-SQLAlchemy
- Database: MySQL
- Frontend: HTML5, CSS3, Bootstrap 5, small vanilla JavaScript
- Reminders: APScheduler (daily job) + smtplib (Gmail SMTP)
- Tools: VS Code, Git + GitHub, MySQL Workbench

## Architecture

User -> Bootstrap UI (HTML/CSS/JS) -> Flask routes -> MySQL
                                          |
                                   APScheduler (daily 8 AM) -> Email reminder

## Folder Structure

plant_reminder/
  app.py              (routes + app setup)
  config.py           (DB url, secret key, email settings)
  models.py           (User, Plant, CareTask)
  reminder.py         (scheduler + email sending)
  schema.sql          (MySQL tables)
  requirements.txt
  README.md
  templates/          (base, home, register, login, dashboard, plant_form, task_form)
  static/css/style.css
  static/js/main.js

## Database Tables

1. users (id, name, email, password_hash)
2. plants (id, user_id FK, name, plant_type, location, notes)
3. care_tasks (id, plant_id FK, task_type [watering/fertilizing/pruning/other], interval_days, last_done, next_due)

## Features

1. Register, login, logout (hashed passwords)
2. Add, edit, delete plants (only the logged-in user's own plants)
3. Add care tasks to a plant with an interval in days
4. Dashboard: card per plant, tasks listed with next due date
   - Red "Overdue" badge if next_due < today
   - Yellow "Due Today" badge if next_due == today
   - "Mark Done" button: last_done = today, next_due = today + interval_days
5. Daily email reminder at 8 AM: one email per user listing due/overdue tasks
6. "Send test reminder" button on dashboard (for demo)

## Out of Scope (do NOT build)

Charts, REST API docs, mobile app, Firebase, Docker, deployment, AI/ML, image upload, payment.

## Code Style Rules (important)

- Write simple, beginner-level code like a 3rd-semester engineering student.
- Short comments explaining each part.
- Plain functions, no unnecessary classes, no design patterns, no over-engineering.
- Normal variable names (plant, task, user), no fancy abstractions.
- Keep each file small and easy to read.
- Green plant-themed Bootstrap UI, clean and responsive.

## Build Order

1. Setup + database
2. Register/login/logout
3. Plants and care tasks + dashboard
4. Email reminders with APScheduler
5. UI polish + README