-- FitTrack MySQL schema (InnoDB, utf8mb4). Idempotent: safe to run repeatedly.

CREATE TABLE IF NOT EXISTS users (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(190) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('member','admin') NOT NULL DEFAULT 'member',
  height_cm DECIMAL(5,1) NULL,
  goal_weight_kg DECIMAL(5,1) NULL,
  calorie_goal INT NOT NULL DEFAULT 2400,
  protein_goal INT NOT NULL DEFAULT 160,
  carbs_goal INT NOT NULL DEFAULT 260,
  fat_goal INT NOT NULL DEFAULT 70,
  weekly_workout_goal TINYINT UNSIGNED NOT NULL DEFAULT 4,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_users_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS body_weights (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  weight_kg DECIMAL(5,1) NOT NULL,
  logged_on DATE NOT NULL,
  UNIQUE KEY uq_weight_day (user_id, logged_on),
  CONSTRAINT fk_weights_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS exercises (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  muscle_group VARCHAR(40) NOT NULL,
  equipment VARCHAR(40) NOT NULL,
  difficulty ENUM('beginner','intermediate','advanced') NOT NULL DEFAULT 'beginner',
  description VARCHAR(500) NOT NULL DEFAULT '',
  instructions TEXT NULL,
  created_by INT UNSIGNED NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_exercise_name (name),
  KEY idx_exercise_muscle (muscle_group),
  CONSTRAINT fk_exercises_user FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS workouts (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  name VARCHAR(120) NOT NULL,
  workout_type VARCHAR(40) NOT NULL DEFAULT 'Strength',
  performed_on DATE NOT NULL,
  duration_min SMALLINT UNSIGNED NOT NULL,
  calories_burned SMALLINT UNSIGNED NULL,
  notes VARCHAR(500) NULL,
  KEY idx_workouts_user_day (user_id, performed_on),
  CONSTRAINT fk_workouts_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Every logged lift. is_pr marks lifts that set a new estimated-1RM best at the time.
CREATE TABLE IF NOT EXISTS lifts (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  exercise_id INT UNSIGNED NOT NULL,
  weight_kg DECIMAL(6,2) NOT NULL,
  reps SMALLINT UNSIGNED NOT NULL,
  est_1rm DECIMAL(6,2) NOT NULL,
  achieved_on DATE NOT NULL,
  is_pr TINYINT(1) NOT NULL DEFAULT 0,
  notes VARCHAR(300) NULL,
  KEY idx_lifts_user_ex (user_id, exercise_id, achieved_on),
  KEY idx_lifts_user_day (user_id, achieved_on),
  CONSTRAINT fk_lifts_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_lifts_exercise FOREIGN KEY (exercise_id) REFERENCES exercises(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS foods (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  serving_label VARCHAR(60) NOT NULL,
  calories INT UNSIGNED NOT NULL,
  protein DECIMAL(6,1) NOT NULL DEFAULT 0,
  carbs DECIMAL(6,1) NOT NULL DEFAULT 0,
  fat DECIMAL(6,1) NOT NULL DEFAULT 0,
  UNIQUE KEY uq_food_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Macros are stored already multiplied by servings (a snapshot of what was eaten).
CREATE TABLE IF NOT EXISTS meals (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  meal_type ENUM('breakfast','lunch','dinner','snack') NOT NULL,
  name VARCHAR(120) NOT NULL,
  servings DECIMAL(5,2) NOT NULL DEFAULT 1,
  calories INT UNSIGNED NOT NULL,
  protein DECIMAL(6,1) NOT NULL DEFAULT 0,
  carbs DECIMAL(6,1) NOT NULL DEFAULT 0,
  fat DECIMAL(6,1) NOT NULL DEFAULT 0,
  logged_on DATE NOT NULL,
  KEY idx_meals_user_day (user_id, logged_on),
  CONSTRAINT fk_meals_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Gym clock-in / clock-out sessions. Times are stored in UTC.
CREATE TABLE IF NOT EXISTS checkins (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  checked_in_at DATETIME NOT NULL,
  checked_out_at DATETIME NULL,
  auto_closed TINYINT(1) NOT NULL DEFAULT 0,
  KEY idx_checkins_user (user_id, checked_in_at),
  KEY idx_checkins_open (checked_out_at),
  CONSTRAINT fk_checkins_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
