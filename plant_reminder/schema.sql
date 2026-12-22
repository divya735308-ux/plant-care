-- Create the database and switch to it
CREATE DATABASE IF NOT EXISTS plant_reminder;
USE plant_reminder;

-- 1. Users table for login, city weather, rewards, and email reminders
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    city VARCHAR(100),
    points INT NOT NULL DEFAULT 0,
    streak_days INT NOT NULL DEFAULT 0,
    last_care_date DATE
);

-- 2. Plants table linked to each user
CREATE TABLE IF NOT EXISTS plants (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    plant_type VARCHAR(100),
    location VARCHAR(100),
    notes TEXT,
    is_outdoor BOOLEAN NOT NULL DEFAULT FALSE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 3. Care tasks table linked to each plant
CREATE TABLE IF NOT EXISTS care_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plant_id INT NOT NULL,
    task_type ENUM('watering', 'fertilizing', 'pruning', 'other') NOT NULL,
    interval_days INT NOT NULL,
    last_done DATE,
    next_due DATE NOT NULL,
    FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
);

-- 4. Care logs table for completed task history (calendar and rewards)
CREATE TABLE IF NOT EXISTS care_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    plant_id INT,
    task_id INT,
    plant_name VARCHAR(100) NOT NULL,
    task_type VARCHAR(20) NOT NULL,
    completed_date DATE NOT NULL,
    points_awarded INT NOT NULL DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE SET NULL,
    FOREIGN KEY (task_id) REFERENCES care_tasks(id) ON DELETE SET NULL
);

-- 5. Growth diary table for plant photos and notes
CREATE TABLE IF NOT EXISTS diary_entries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    plant_id INT NOT NULL,
    entry_date DATE NOT NULL,
    note TEXT NOT NULL,
    image_filename VARCHAR(255),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
);
