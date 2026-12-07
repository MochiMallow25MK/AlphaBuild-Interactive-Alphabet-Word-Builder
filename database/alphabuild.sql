-- =====================================================================
-- AlphaBuild database (MySQL 8 or MariaDB)
-- How to run: open this file in MySQL Workbench and run it
-- (File > Open SQL Script, then the lightning bolt button).
-- WARNING: running it again deletes the old tables and recreates them
-- with the fake demo data.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS alphabuild CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE alphabuild;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS feedback;
DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS gaze_hits;
DROP TABLE IF EXISTS mood_samples;
DROP TABLE IF EXISTS answers;
DROP TABLE IF EXISTS rounds;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS words;
DROP TABLE IF EXISTS letters;
DROP TABLE IF EXISTS children;
DROP TABLE IF EXISTS admins;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- People
-- ---------------------------------------------------------------------
CREATE TABLE admins (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  full_name VARCHAR(100) NOT NULL,
  pin_hash VARCHAR(200) NOT NULL,            -- PIN is stored hashed, never as plain text
  photo_path VARCHAR(255) NULL,              -- path of the picture file, not the picture itself
  face_embeddings LONGTEXT NULL,             -- numbers describing the face (JSON text), not a picture
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE children (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(100) NOT NULL,
  date_of_birth DATE NOT NULL,
  gender ENUM('male','female') NOT NULL,
  favorite_color VARCHAR(20) NOT NULL DEFAULT '#3B82F6',
  hobby VARCHAR(100) NULL,
  parent_email VARCHAR(120) NULL,
  parent_phone VARCHAR(30) NULL,
  school_name VARCHAR(120) NULL,             -- daycare or kindergarten name
  photo_path VARCHAR(255) NULL,
  face_embeddings LONGTEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Learning content (edited by the admin: Create, Read, Update, Delete)
-- ---------------------------------------------------------------------
CREATE TABLE letters (
  letter CHAR(1) NOT NULL PRIMARY KEY,
  example_word VARCHAR(40) NOT NULL,
  sentence VARCHAR(200) NOT NULL,
  image_path VARCHAR(255) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE words (
  id INT AUTO_INCREMENT PRIMARY KEY,
  word VARCHAR(20) NOT NULL UNIQUE,          -- each letter may appear only once in a word
  image_path VARCHAR(255) NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Session records (the logging layer writes these)
-- ---------------------------------------------------------------------
CREATE TABLE sessions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  role ENUM('child','admin') NOT NULL,
  user_id INT NOT NULL,
  login_method ENUM('face','pin','teacher') NOT NULL,
  started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  ended_at DATETIME NULL,
  INDEX idx_sessions_user (role, user_id)
) ENGINE=InnoDB;

CREATE TABLE rounds (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_id INT NOT NULL,
  child_id INT NOT NULL,
  started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  ended_at DATETIME NULL,
  correct_count INT NOT NULL DEFAULT 0,
  total_words INT NOT NULL DEFAULT 0,
  tries INT NOT NULL DEFAULT 0,
  percent DECIMAL(5,2) NOT NULL DEFAULT 0,   -- the grade of the round
  FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
  FOREIGN KEY (child_id) REFERENCES children(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE answers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  round_id INT NOT NULL,
  word VARCHAR(20) NOT NULL,
  submitted VARCHAR(30) NOT NULL,
  is_correct TINYINT(1) NOT NULL,
  seconds_taken DECIMAL(6,1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE mood_samples (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_id INT NOT NULL,
  mood ENUM('happy','neutral','sad') NOT NULL,
  confidence DECIMAL(4,2) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE gaze_hits (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_id INT NOT NULL,
  zone VARCHAR(40) NOT NULL,
  hits INT NOT NULL DEFAULT 0,
  UNIQUE KEY uq_gaze (session_id, zone),
  FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE events (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_id INT NULL,
  user_role ENUM('child','admin') NULL,
  user_id INT NULL,
  event_type VARCHAR(40) NOT NULL,
  detail TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_events_type (event_type),
  FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Evaluation feedback (notes from the test with the child or teacher)
-- ---------------------------------------------------------------------
CREATE TABLE feedback (
  id INT AUTO_INCREMENT PRIMARY KEY,
  child_id INT NULL,
  tester_name VARCHAR(100) NOT NULL,
  tester_role ENUM('child','teacher','parent','other') NOT NULL DEFAULT 'child',
  rating TINYINT NOT NULL,                   -- 1 (bad) to 5 (great)
  comment TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (child_id) REFERENCES children(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- =====================================================================
-- FAKE DEMO DATA
-- =====================================================================

-- Admin account. Username: admin   PIN: 1234  (change it in the admin page)
INSERT INTO admins (username, full_name, pin_hash, photo_path) VALUES
  ('admin', 'Admin Teacher', 'pbkdf2_sha256$200000$616c7068616275696c642d736565642d73616c74$e50a99c99d6638a599f31500f194ebc76f82f15fb25247b1b8eb916b04b296a6', 'images/avatars/admin.png');

-- Fake children (replace the pictures from the admin page)
INSERT INTO children (full_name, date_of_birth, gender, favorite_color, hobby, parent_email, parent_phone, school_name, photo_path) VALUES
  ('Adam Hassan', '2019-03-14', 'male', '#3B82F6', 'Drawing cars', 'hassan.family@example.com', '+20 100 000 0001', 'Little Stars Kindergarten', 'images/avatars/boy.png'),
  ('Layla Samir', '2018-11-02', 'female', '#EC4899', 'Dancing', 'samir.family@example.com', '+20 100 000 0002', 'Sunshine Daycare', 'images/avatars/girl.png'),
  ('Omar Khaled', '2019-07-21', 'male', '#10B981', 'Playing football', 'khaled.family@example.com', '+20 100 000 0003', 'Little Stars Kindergarten', 'images/avatars/boy2.png');

-- One example word, sentence and picture for each letter
INSERT INTO letters (letter, example_word, sentence, image_path) VALUES
  ('A', 'Apple', 'The apple is red and sweet.', 'images/letters/apple.png'),
  ('B', 'Ball', 'I kick the ball to my friend.', 'images/letters/ball.png'),
  ('C', 'Cat', 'The cat drinks warm milk.', 'images/letters/cat.png'),
  ('D', 'Dog', 'The dog runs in the garden.', 'images/letters/dog.png'),
  ('E', 'Egg', 'An egg is in the little nest.', 'images/letters/egg.png'),
  ('F', 'Fish', 'The fish swims in the water.', 'images/letters/fish.png'),
  ('G', 'Grapes', 'I eat sweet grapes for lunch.', 'images/letters/grapes.png'),
  ('H', 'Hat', 'I wear a hat in the sun.', 'images/letters/hat.png'),
  ('I', 'Ice cream', 'I love cold ice cream.', 'images/letters/icecream.png'),
  ('J', 'Jam', 'I put jam on my bread.', 'images/letters/jam.png'),
  ('K', 'Kite', 'The kite flies high in the sky.', 'images/letters/kite.png'),
  ('L', 'Leaf', 'A green leaf falls from the tree.', 'images/letters/leaf.png'),
  ('M', 'Moon', 'The moon shines at night.', 'images/letters/moon.png'),
  ('N', 'Nut', 'A squirrel eats a nut.', 'images/letters/nut.png'),
  ('O', 'Orange', 'The orange is round and juicy.', 'images/letters/orange.png'),
  ('P', 'Pig', 'The pink pig plays in the mud.', 'images/letters/pig.png'),
  ('Q', 'Queen', 'The queen wears a golden crown.', 'images/letters/queen.png'),
  ('R', 'Rainbow', 'A rainbow has many colors.', 'images/letters/rainbow.png'),
  ('S', 'Sun', 'The sun is big and hot.', 'images/letters/sun.png'),
  ('T', 'Tree', 'The tree is tall and green.', 'images/letters/tree.png'),
  ('U', 'Umbrella', 'I hold an umbrella when it rains.', 'images/letters/umbrella.png'),
  ('V', 'Van', 'The van drives down the road.', 'images/letters/van.png'),
  ('W', 'Watch', 'My watch tells me the time.', 'images/letters/watch.png'),
  ('X', 'Xylophone', 'I play music on the xylophone.', 'images/letters/xylophone.png'),
  ('Y', 'Yo-yo', 'I spin my yo-yo up and down.', 'images/letters/yoyo.png'),
  ('Z', 'Zipper', 'I close my coat with the zipper.', 'images/letters/zipper.png');

-- Challenge words for Word Building (no letter appears twice in a word)
INSERT INTO words (word, image_path, is_active) VALUES
  ('CAT', 'images/words/cat.png', 1),
  ('DOG', 'images/words/dog.png', 1),
  ('SUN', 'images/words/sun.png', 1),
  ('PIG', 'images/words/pig.png', 1),
  ('HAT', 'images/words/hat.png', 1),
  ('JAM', 'images/words/jam.png', 1),
  ('NUT', 'images/words/nut.png', 1),
  ('VAN', 'images/words/van.png', 1),
  ('BUS', 'images/words/bus.png', 1),
  ('CUP', 'images/words/cup.png', 1),
  ('CAR', 'images/words/car.png', 1),
  ('KEY', 'images/words/key.png', 1),
  ('BED', 'images/words/bed.png', 1),
  ('PEN', 'images/words/pen.png', 1),
  ('FOX', 'images/words/fox.png', 1),
  ('FISH', 'images/words/fish.png', 1),
  ('KITE', 'images/words/kite.png', 1),
  ('LEAF', 'images/words/leaf.png', 1),
  ('STAR', 'images/words/star.png', 1),
  ('FROG', 'images/words/frog.png', 1),
  ('DUCK', 'images/words/duck.png', 1),
  ('LAMP', 'images/words/lamp.png', 1),
  ('BOAT', 'images/words/boat.png', 1),
  ('CAKE', 'images/words/cake.png', 1),
  ('SOCK', 'images/words/sock.png', 1),
  ('BIRD', 'images/words/bird.png', 1),
  ('WATCH', 'images/words/watch.png', 1),
  ('GRAPES', 'images/words/grapes.png', 1),
  ('ORANGE', 'images/words/orange.png', 1),
  ('RAINBOW', 'images/words/rainbow.png', 1);

-- Fake history so the admin page has something to show
INSERT INTO sessions (id, role, user_id, login_method, started_at, ended_at) VALUES
  (1, 'child', 1, 'face', DATE_SUB(NOW(), INTERVAL 6 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 6 DAY), INTERVAL -12 MINUTE)),
  (2, 'child', 1, 'face', DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 3 DAY), INTERVAL -12 MINUTE)),
  (3, 'child', 1, 'face', DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 1 DAY), INTERVAL -12 MINUTE)),
  (4, 'child', 2, 'face', DATE_SUB(NOW(), INTERVAL 5 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 5 DAY), INTERVAL -12 MINUTE)),
  (5, 'child', 2, 'face', DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 2 DAY), INTERVAL -12 MINUTE)),
  (6, 'child', 3, 'face', DATE_SUB(NOW(), INTERVAL 4 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 4 DAY), INTERVAL -12 MINUTE));
INSERT INTO rounds (id, session_id, child_id, started_at, ended_at, correct_count, total_words, tries, percent) VALUES
  (1, 1, 1, DATE_SUB(NOW(), INTERVAL 6 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 6 DAY), INTERVAL -10 MINUTE), 3, 6, 9, 50.00),
  (2, 2, 1, DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 3 DAY), INTERVAL -10 MINUTE), 4, 6, 11, 67.00),
  (3, 3, 1, DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 1 DAY), INTERVAL -10 MINUTE), 5, 6, 10, 83.00),
  (4, 4, 2, DATE_SUB(NOW(), INTERVAL 5 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 5 DAY), INTERVAL -10 MINUTE), 5, 6, 10, 83.00),
  (5, 5, 2, DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 2 DAY), INTERVAL -10 MINUTE), 6, 6, 12, 100.00),
  (6, 6, 3, DATE_SUB(NOW(), INTERVAL 4 DAY), DATE_SUB(DATE_SUB(NOW(), INTERVAL 4 DAY), INTERVAL -10 MINUTE), 2, 6, 11, 33.00);
INSERT INTO answers (round_id, word, submitted, is_correct, seconds_taken, created_at) VALUES
  (1, 'CUP', 'CUP', 1, 17.6, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'HAT', 'HAT', 1, 14.7, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'KEY', 'KEY', 1, 6.7, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'JAM', 'MAJ', 0, 11.6, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'JAM', 'MAJ', 0, 9.0, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'CAR', 'RAC', 0, 12.5, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'CAR', 'RAC', 0, 12.9, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'BUS', 'SUB', 0, 6.2, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'BUS', 'SUB', 0, 8.6, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (2, 'JAM', 'MAJ', 0, 9.6, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'JAM', 'JAM', 1, 14.0, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'NUT', 'NUT', 1, 13.9, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'SUN', 'NUS', 0, 6.8, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'SUN', 'SUN', 1, 10.3, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'BED', 'DEB', 0, 11.8, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'BED', 'BED', 1, 9.7, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'HAT', 'TAH', 0, 11.8, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'HAT', 'TAH', 0, 14.5, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'DOG', 'GOD', 0, 6.7, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'DOG', 'GOD', 0, 17.7, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (3, 'CAT', 'TAC', 0, 17.0, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'CAT', 'CAT', 1, 10.1, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'NUT', 'NUT', 1, 9.7, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'DOG', 'GOD', 0, 9.7, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'DOG', 'DOG', 1, 17.0, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'PIG', 'PIG', 1, 15.8, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'JAM', 'MAJ', 0, 18.0, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'JAM', 'JAM', 1, 7.4, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'BUS', 'SUB', 0, 6.6, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'BUS', 'SUB', 0, 17.8, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (4, 'CAT', 'CAT', 1, 19.6, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'PEN', 'NEP', 0, 17.5, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'PEN', 'NEP', 0, 14.3, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'PEN', 'PEN', 1, 9.8, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'NUT', 'TUN', 0, 9.5, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'NUT', 'NUT', 1, 11.1, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'HAT', 'HAT', 1, 6.7, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'SUN', 'SUN', 1, 14.4, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'VAN', 'NAV', 0, 12.0, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'VAN', 'NAV', 0, 10.1, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (5, 'JAM', 'MAJ', 0, 10.2, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'JAM', 'JAM', 1, 14.7, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'CAR', 'RAC', 0, 10.2, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'CAR', 'RAC', 0, 16.1, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'CAR', 'CAR', 1, 18.0, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'HAT', 'TAH', 0, 17.7, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'HAT', 'TAH', 0, 17.5, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'HAT', 'HAT', 1, 12.8, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'VAN', 'VAN', 1, 8.0, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'BED', 'DEB', 0, 17.2, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'BED', 'BED', 1, 12.2, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'BUS', 'BUS', 1, 15.8, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (6, 'DOG', 'DOG', 1, 11.2, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'JAM', 'MAJ', 0, 10.6, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'JAM', 'JAM', 1, 14.2, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'SUN', 'NUS', 0, 13.1, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'SUN', 'NUS', 0, 8.9, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'VAN', 'NAV', 0, 16.8, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'VAN', 'NAV', 0, 6.0, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'PIG', 'GIP', 0, 10.9, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'PIG', 'GIP', 0, 9.3, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'BUS', 'SUB', 0, 10.9, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'BUS', 'SUB', 0, 7.4, DATE_SUB(NOW(), INTERVAL 4 DAY));
INSERT INTO mood_samples (session_id, mood, confidence, created_at) VALUES
  (1, 'happy', 0.50, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'sad', 0.89, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'neutral', 0.59, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'happy', 0.60, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'neutral', 0.94, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'happy', 0.89, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'neutral', 0.63, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (1, 'happy', 0.93, DATE_SUB(NOW(), INTERVAL 6 DAY)),
  (2, 'happy', 0.52, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'neutral', 0.58, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'neutral', 0.93, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'happy', 0.59, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'neutral', 0.84, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'happy', 0.92, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'neutral', 0.92, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (2, 'happy', 0.65, DATE_SUB(NOW(), INTERVAL 3 DAY)),
  (3, 'neutral', 0.91, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'happy', 0.51, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'happy', 0.72, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'neutral', 0.88, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'neutral', 0.56, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'happy', 0.83, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'happy', 0.93, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (3, 'happy', 0.78, DATE_SUB(NOW(), INTERVAL 1 DAY)),
  (4, 'happy', 0.80, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'happy', 0.84, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'neutral', 0.66, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'neutral', 0.82, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'happy', 0.63, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'neutral', 0.72, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'neutral', 0.85, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (4, 'neutral', 0.81, DATE_SUB(NOW(), INTERVAL 5 DAY)),
  (5, 'neutral', 0.79, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'happy', 0.82, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'neutral', 0.51, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'neutral', 0.57, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'neutral', 0.70, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'happy', 0.79, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'neutral', 0.60, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (5, 'neutral', 0.81, DATE_SUB(NOW(), INTERVAL 2 DAY)),
  (6, 'sad', 0.93, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'neutral', 0.87, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'happy', 0.69, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'sad', 0.87, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'happy', 0.79, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'neutral', 0.67, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'neutral', 0.56, DATE_SUB(NOW(), INTERVAL 4 DAY)),
  (6, 'neutral', 0.77, DATE_SUB(NOW(), INTERVAL 4 DAY));
INSERT INTO gaze_hits (session_id, zone, hits) VALUES
  (1, 'picture', 46),
  (1, 'word_slots', 40),
  (1, 'feedback', 18),
  (1, 'ar_table', 32),
  (1, 'header', 13),
  (1, 'other', 9),
  (2, 'picture', 51),
  (2, 'word_slots', 43),
  (2, 'feedback', 26),
  (2, 'ar_table', 23),
  (2, 'header', 15),
  (2, 'other', 18),
  (3, 'picture', 53),
  (3, 'word_slots', 38),
  (3, 'feedback', 17),
  (3, 'ar_table', 33),
  (3, 'header', 15),
  (3, 'other', 13),
  (4, 'picture', 49),
  (4, 'word_slots', 45),
  (4, 'feedback', 17),
  (4, 'ar_table', 20),
  (4, 'header', 19),
  (4, 'other', 17),
  (5, 'picture', 41),
  (5, 'word_slots', 50),
  (5, 'feedback', 19),
  (5, 'ar_table', 25),
  (5, 'header', 5),
  (5, 'other', 13),
  (6, 'picture', 55),
  (6, 'word_slots', 41),
  (6, 'feedback', 16),
  (6, 'ar_table', 22),
  (6, 'header', 15),
  (6, 'other', 9);

INSERT INTO feedback (child_id, tester_name, tester_role, rating, comment) VALUES
  (1, 'Teacher Mariam', 'teacher', 4, 'Children enjoyed turning the letters. Needs bigger pictures.');

-- Done. Check with:  SELECT COUNT(*) FROM letters;  (should be 26)
