-- MySQL initialization script for rdfz backend
-- Adjust database name / user / password as needed before execution.

USE rdfz_md;

-- 2. Table: users
-- Note: using VARCHAR(36) for UUID (generated at application level)
--       timestamps stored as DATETIME(6) in UTC; application ensures timezone awareness.
CREATE TABLE IF NOT EXISTS users (
  id              VARCHAR(36)  NOT NULL PRIMARY KEY,
  created_at      DATETIME(6)  NOT NULL,
  updated_at      DATETIME(6)  NOT NULL,
  deleted_at      DATETIME(6)  NULL,
  username        VARCHAR(32)  NOT NULL,
  email           VARCHAR(255) NOT NULL,
  nickname        VARCHAR(64)  NULL,
  grade           VARCHAR(32)  NULL,
  class_name      VARCHAR(32)  NULL,
  minecraft_id    VARCHAR(64)  NULL,
  avatar          VARCHAR(255) NULL,
  bio             VARCHAR(255) NULL,
  role            VARCHAR(16)  NOT NULL DEFAULT 'member',
  is_verified     TINYINT(1)   NOT NULL DEFAULT 0,
  password_hash   VARCHAR(255) NOT NULL,
  last_login_at   DATETIME(6)  NULL,
  CONSTRAINT uq_users_username UNIQUE (username),
  CONSTRAINT uq_users_email UNIQUE (email),
  INDEX idx_users_username (username),
  INDEX idx_users_email (email),
  INDEX idx_users_role (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Table: points_vouchers
CREATE TABLE IF NOT EXISTS points_vouchers (
  id              VARCHAR(36)  NOT NULL PRIMARY KEY,
  created_at      DATETIME(6)  NOT NULL,
  updated_at      DATETIME(6)  NOT NULL,
  deleted_at      DATETIME(6)  NULL,
  code            VARCHAR(64)  NOT NULL,
  value           INT          NOT NULL,
  status          VARCHAR(16)  NOT NULL DEFAULT 'active',
  batch_id        VARCHAR(36)  NULL,
  qr_code_image   LONGTEXT     NULL,
  expires_at      DATETIME(6)  NULL,
  created_by      VARCHAR(36)  NULL,
  redeemed_by     VARCHAR(36)  NULL,
  redeemed_at     DATETIME(6)  NULL,
  CONSTRAINT uq_points_vouchers_code UNIQUE (code),
  INDEX idx_points_vouchers_code (code),
  INDEX idx_points_vouchers_batch (batch_id),
  INDEX idx_points_vouchers_status (status),
  CONSTRAINT fk_points_vouchers_created_user FOREIGN KEY (created_by) REFERENCES users(id),
  CONSTRAINT fk_points_vouchers_redeemed_user FOREIGN KEY (redeemed_by) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Seed admin user (only if not exists)
-- Password: Admin@123 (bcrypt hashed)
INSERT INTO users (
  id, created_at, updated_at, deleted_at, username, email, nickname, grade, class_name,
  minecraft_id, avatar, bio, role, is_verified, password_hash, last_login_at
)
SELECT
  '00000000-0000-0000-0000-000000000001', NOW(6), NOW(6), NULL,
  'admin', 'admin@example.com', 'Administrator', NULL, NULL,
  NULL, NULL, NULL, 'admin', 1, '$2b$12$o2hdBq4qmPIQcgpe08LN4u/ZyVQr0Hq4zl5GOXTwvArhPO1fLPocG', NULL
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username='admin');

-- 4. Verification
SELECT COUNT(*) AS user_count FROM users;
