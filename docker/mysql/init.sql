CREATE DATABASE IF NOT EXISTS elderly_care_db 
CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

GRANT ALL PRIVILEGES ON elderly_care_db.* TO 'elderly_care'@'%';
FLUSH PRIVILEGES;
