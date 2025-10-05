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

-- 4. Table: image_categories
CREATE TABLE IF NOT EXISTS image_categories (
  id            VARCHAR(36) NOT NULL PRIMARY KEY,
  created_at    DATETIME(6) NOT NULL,
  updated_at    DATETIME(6) NOT NULL,
  deleted_at    DATETIME(6) NULL,
  name          VARCHAR(64) NOT NULL,
  description   VARCHAR(255) NULL,
  sort_order    INT NULL,
  is_active     TINYINT(1) NOT NULL DEFAULT 1,
  CONSTRAINT uq_image_categories_name UNIQUE (name),
  INDEX idx_image_categories_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Table: image_tags
CREATE TABLE IF NOT EXISTS image_tags (
  id            VARCHAR(36) NOT NULL PRIMARY KEY,
  created_at    DATETIME(6) NOT NULL,
  updated_at    DATETIME(6) NOT NULL,
  deleted_at    DATETIME(6) NULL,
  name          VARCHAR(64) NOT NULL,
  description   VARCHAR(255) NULL,
  slug          VARCHAR(64) NULL,
  CONSTRAINT uq_image_tags_name UNIQUE (name),
  CONSTRAINT uq_image_tags_slug UNIQUE (slug),
  INDEX idx_image_tags_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Table: images
CREATE TABLE IF NOT EXISTS images (
  id                   VARCHAR(36)  NOT NULL PRIMARY KEY,
  created_at           DATETIME(6)  NOT NULL,
  updated_at           DATETIME(6)  NOT NULL,
  deleted_at           DATETIME(6)  NULL,
  uploader_id          VARCHAR(36)  NOT NULL,
  category_id          VARCHAR(36)  NULL,
  title                VARCHAR(200) NOT NULL,
  description          TEXT         NULL,
  url                  VARCHAR(512) NOT NULL,
  thumbnail_url        VARCHAR(512) NULL,
  storage_path         VARCHAR(512) NULL,
  mime_type            VARCHAR(64)  NULL,
  file_size            INT          NULL,
  width                INT          NULL,
  height               INT          NULL,
  status               ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  is_featured          TINYINT(1)   NOT NULL DEFAULT 0,
  is_comments_enabled  TINYINT(1)   NOT NULL DEFAULT 1,
  views                INT          NOT NULL DEFAULT 0,
  like_count           INT          NOT NULL DEFAULT 0,
  comment_count        INT          NOT NULL DEFAULT 0,
  approved_at          DATETIME(6)  NULL,
  approved_by_id       VARCHAR(36)  NULL,
  review_notes         TEXT         NULL,
  featured_at          DATETIME(6)  NULL,
  featured_by_id       VARCHAR(36)  NULL,
  CONSTRAINT fk_images_uploader FOREIGN KEY (uploader_id) REFERENCES users(id),
  CONSTRAINT fk_images_approver FOREIGN KEY (approved_by_id) REFERENCES users(id),
  CONSTRAINT fk_images_featured_by FOREIGN KEY (featured_by_id) REFERENCES users(id),
  CONSTRAINT fk_images_category FOREIGN KEY (category_id) REFERENCES image_categories(id),
  INDEX idx_images_uploader (uploader_id),
  INDEX idx_images_category (category_id),
  INDEX idx_images_status (status),
  INDEX idx_images_featured (is_featured),
  INDEX idx_images_approved_by (approved_by_id),
  INDEX idx_images_featured_by (featured_by_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Table: image_tag_map
CREATE TABLE IF NOT EXISTS image_tag_map (
  image_id      VARCHAR(36) NOT NULL,
  tag_id        VARCHAR(36) NOT NULL,
  created_at    DATETIME(6) NOT NULL,
  PRIMARY KEY (image_id, tag_id),
  CONSTRAINT fk_image_tag_map_image FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE,
  CONSTRAINT fk_image_tag_map_tag FOREIGN KEY (tag_id) REFERENCES image_tags(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Table: image_comments
CREATE TABLE IF NOT EXISTS image_comments (
  id            VARCHAR(36) NOT NULL PRIMARY KEY,
  created_at    DATETIME(6) NOT NULL,
  updated_at    DATETIME(6) NOT NULL,
  deleted_at    DATETIME(6) NULL,
  image_id      VARCHAR(36) NOT NULL,
  user_id       VARCHAR(36) NOT NULL,
  parent_id     VARCHAR(36) NULL,
  content       TEXT        NOT NULL,
  like_count    INT         NOT NULL DEFAULT 0,
  CONSTRAINT fk_image_comments_image FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE,
  CONSTRAINT fk_image_comments_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_image_comments_parent FOREIGN KEY (parent_id) REFERENCES image_comments(id) ON DELETE SET NULL,
  INDEX idx_image_comments_image (image_id),
  INDEX idx_image_comments_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Table: content_likes
CREATE TABLE IF NOT EXISTS content_likes (
  id            VARCHAR(36) NOT NULL PRIMARY KEY,
  created_at    DATETIME(6) NOT NULL,
  updated_at    DATETIME(6) NOT NULL,
  user_id       VARCHAR(36) NOT NULL,
  content_type  ENUM('post','image','topic','event') NOT NULL,
  content_id    VARCHAR(36) NOT NULL,
  CONSTRAINT uq_content_likes_user_content UNIQUE (user_id, content_type, content_id),
  CONSTRAINT fk_content_likes_user FOREIGN KEY (user_id) REFERENCES users(id),
  INDEX idx_content_likes_user (user_id),
  INDEX idx_content_likes_content (content_type, content_id)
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
