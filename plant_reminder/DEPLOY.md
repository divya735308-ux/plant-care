# Deploying Plant Care Reminder on an Oracle Cloud Ubuntu VM

This guide deploys the Flask app on **Ubuntu 22.04 / 24.04 (Oracle Cloud Free Tier VM)** using **Gunicorn (1 worker)** behind **Nginx on port 80**, managed by **systemd**.

> **Important:** Run Gunicorn with **`-w 1`** (1 worker) so APScheduler runs inside a single process and does not send duplicate daily 8:00 AM reminder emails.

---

## 1. Update Ubuntu and Install System Packages

SSH into your Oracle Cloud Ubuntu VM and install Python, venv, Git, and Nginx:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git nginx
```

Optional (recommended so the 8:00 AM daily email reminder matches your local time instead of UTC):

```bash
sudo timedatectl set-timezone Asia/Kolkata
```

---

## 2. Clone the Repository and Install Python Packages

Replace `<YOUR_GITHUB_REPO_URL>` and adjust the folder path if `plant_reminder` is at your repo root or inside a subfolder:

```bash
cd /home/ubuntu
git clone <YOUR_GITHUB_REPO_URL> plant-care
cd /home/ubuntu/plant-care/plant_reminder
```

Create a virtual environment and install dependencies (including `gunicorn`):

```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
deactivate
```

---

## 3. Configure `.env`

Generate a strong Flask `SECRET_KEY`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Create `/home/ubuntu/plant-care/plant_reminder/.env`:

```bash
cat << 'EOF' > /home/ubuntu/plant-care/plant_reminder/.env
SECRET_KEY=<PASTE_GENERATED_SECRET_KEY>
DATABASE_URL=sqlite:///plant_reminder.db
MAIL_USERNAME=your_gmail@gmail.com
MAIL_PASSWORD=your_16_char_gmail_app_password
EOF
```

Restrict permissions on `.env` so only your user can read it:

```bash
chmod 600 /home/ubuntu/plant-care/plant_reminder/.env
```

*(To use MySQL later instead of SQLite, install/configure MySQL, run `schema.sql`, and change `DATABASE_URL` to `mysql+pymysql://root:your_password@localhost/plant_reminder`.)*

Quick test that Gunicorn starts cleanly with 1 worker:

```bash
cd /home/ubuntu/plant-care/plant_reminder
/home/ubuntu/plant-care/plant_reminder/venv/bin/gunicorn -w 1 -b 127.0.0.1:8000 app:app
```

Press `Ctrl+C` once you see Gunicorn boot without errors.

---

## 4. Create the `systemd` Service

Create `/etc/systemd/system/plant_reminder.service`:

```bash
sudo tee /etc/systemd/system/plant_reminder.service > /dev/null << 'EOF'
[Unit]
Description=Plant Care Reminder Flask App (Gunicorn)
After=network.target

[Service]
User=ubuntu
Group=www-data
WorkingDirectory=/home/ubuntu/plant-care/plant_reminder
EnvironmentFile=/home/ubuntu/plant-care/plant_reminder/.env
ExecStart=/home/ubuntu/plant-care/plant_reminder/venv/bin/gunicorn -w 1 --threads 4 -b 127.0.0.1:8000 app:app
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
```

Enable and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable plant_reminder
sudo systemctl start plant_reminder
sudo systemctl status plant_reminder
```

To inspect app logs later:

```bash
sudo journalctl -u plant_reminder -f
```

---

## 5. Configure Nginx on Port 80

Create `/etc/nginx/sites-available/plant_reminder` (`client_max_body_size 10M` allows Growth Diary photo uploads up to 5 MB):

```bash
sudo tee /etc/nginx/sites-available/plant_reminder > /dev/null << 'EOF'
server {
    listen 80;
    server_name _;

    client_max_body_size 10M;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF
```

Enable the site, remove the default Nginx welcome site, test syntax, and restart Nginx:

```bash
sudo ln -sf /etc/nginx/sites-available/plant_reminder /etc/nginx/sites-enabled/plant_reminder
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
```

---

## 6. Firewall Rules (Oracle Cloud Console + Ubuntu VM)

Both the **Oracle Cloud VCN** and the **Ubuntu VM OS firewall** must allow incoming TCP traffic on port **80**.

### A. Oracle Cloud Console (VCN Security List)
1. Open **Oracle Cloud Console** -> **Networking** -> **Virtual Cloud Networks** -> select your VCN.
2. Open your public subnet -> click its **Security List** -> **Add Ingress Rules**.
3. Set:
   - **Source CIDR:** `0.0.0.0/0`
   - **IP Protocol:** `TCP`
   - **Destination Port Range:** `80`
4. Click **Add Ingress Rules**.

### B. Ubuntu OS Firewall (`ufw` and Oracle `iptables`)
Oracle Cloud Ubuntu images include default `iptables` rules that block port 80 even if `ufw` is disabled. Open port 80 cleanly:

```bash
# If using UFW:
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw --force enable
sudo ufw status

# Also allow port 80 in Oracle Ubuntu's default iptables rules (if present):
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo netfilter-persistent save
```

*(Note: if `netfilter-persistent` is not installed, run `sudo apt install -y iptables-persistent` or check `sudo iptables -L INPUT --line-numbers`.)*

---

## 7. Verify Live Deployment

From your browser, open your VM's public IP address:

```text
http://<YOUR_VM_PUBLIC_IP>
```

After pushing updates to GitHub later, redeploy with:

```bash
cd /home/ubuntu/plant-care
git pull
cd plant_reminder
source venv/bin/activate
pip install -r requirements.txt
deactivate
sudo systemctl restart plant_reminder
```
