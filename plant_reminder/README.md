# Plant Care Reminder Application

A simple Flask web app where users can add their plants, schedule recurring care tasks (`watering`, `fertilizing`, `pruning`, `other`), get smart care presets, weather watering alerts, rewards, a care calendar, a photo growth diary, rule-based plant diagnostics, and daily 8:00 AM email reminders.

## Tech Stack

- **Backend:** Python 3, Flask, Flask-Login, Flask-SQLAlchemy, `python-dotenv`
- **Database:** SQLite (temporary local default) or MySQL (`PyMySQL`)
- **Frontend:** HTML5, CSS3, Bootstrap 5, vanilla JavaScript
- **Weather & Reminders:** Open-Meteo API (`requests`), APScheduler + `smtplib` (Gmail SMTP)

## Folder Structure

```text
plant_reminder/
  app.py              # Flask setup and routes
  config.py           # Loads .env settings, database URL, uploads, and email settings
  guides.py           # Smart care presets, Open-Meteo weather, rewards, and Plant Doctor rules
  models.py           # User, Plant, CareTask, CareLog, and DiaryEntry models
  reminder.py         # APScheduler daily 8 AM job + Gmail SMTP sender
  schema.sql          # MySQL database and table definitions
  requirements.txt    # Python dependencies
  .env.example        # Example environment variables template
  README.md
  templates/          # base, home, register, login, dashboard, plant_form, task_form, calendar, diary, doctor
  static/
    css/style.css     # Green Bootstrap theme, task badges, dark mode, timeline
    js/main.js        # Smart guide autofill, live Done button, search/filter, toasts, dark mode
    uploads/          # Growth diary uploaded photos
```

## Features

- **Register, Login, Logout:** Hashed passwords with optional city for weather alerts.
- **Smart Care Guide:** Selecting a plant type (`Rose`, `Tulsi`, `Money Plant`, `Aloe Vera`, etc.) auto-fills watering, fertilizing, and pruning intervals and shows sunlight tips.
- **Weather Alert (Open-Meteo):** Checks today's forecast for your city (free, no API key required) and suggests skipping watering for outdoor plants if rain is expected.
- **Rewards & Growing Virtual Plant:** Earn +10 points per task completed (no double points for repeating the same task on the same day), track levels, daily streaks, badges, and watch your virtual plant grow from seed to full bloom.
- **Calendar View:** Monthly calendar showing both upcoming due tasks and completed task logs.
- **Growth Diary:** Upload plant photos with dates and notes displayed as a vertical timeline.
- **Plant Doctor:** Select plant symptoms (`yellow leaves`, `brown tips`, `drooping`, etc.) and soil condition to get likely causes and fixes using simple `if-else` rules.
- **Interactive UI:** Mark Done without page reload, progress bars, toast notifications, subtle animations, plant search & filters, and dark mode.
- **Daily Email Reminders:** APScheduler runs daily at 8:00 AM and sends one grouped email per user via Gmail SMTP, plus a **Send test reminder** button on the dashboard.

## Setup Steps

### 1. Install Dependencies

Open a terminal inside `plant_reminder/`:

```bash
python -m venv venv
```

Activate it:
- **Windows (PowerShell):** `venv\Scripts\Activate.ps1`
- **Windows (Command Prompt):** `venv\Scripts\activate.bat`
- **macOS / Linux:** `source venv/bin/activate`

Install packages:

```bash
pip install -r requirements.txt
```

### 2. Configure `.env`

Copy `.env.example` to `.env` (already created in `plant_reminder/`) and update any secrets/credentials:

```env
SECRET_KEY=change-this-secret-key
DATABASE_URL=sqlite:///plant_reminder.db
MAIL_USERNAME=your_gmail@gmail.com
MAIL_PASSWORD=your_16_char_gmail_app_password
```

- **Open-Meteo Weather:** Free and requires **no API key**.
- **Gmail Reminders:** Enable 2-Step Verification on your Google Account and generate a 16-character **App Password** for `MAIL_PASSWORD`.

### 3. Database Setup (SQLite Default or MySQL)

- **Default (SQLite):** No extra setup needed. The app creates and upgrades `instance/plant_reminder.db` automatically on startup.
- **Switching to MySQL later:**
  1. Open **MySQL Workbench** and run `schema.sql`.
  2. Set `DATABASE_URL=mysql+pymysql://root:your_password@localhost/plant_reminder` in `.env` (or uncomment the MySQL line in `config.py`).

### 4. Run the Application

From inside `plant_reminder/`:

```bash
python app.py
```

Open your browser and go to:

```text
http://127.0.0.1:5000
```

For deploying to an Oracle Cloud Ubuntu VM with Gunicorn, systemd, and Nginx, see [DEPLOY.md](DEPLOY.md).
