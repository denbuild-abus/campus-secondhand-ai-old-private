-- ============================================================
-- 基于多模态大模型的二手闲置交易系统 —— 建表脚本（MySQL 8.0）
-- 数据库：secondhand_ai  字符集：utf8mb4 / utf8mb4_unicode_ci
-- 可被 Spring Boot 启动时自动执行（幂等），也可手动 mysql -u root -p < sql/init.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS `secondhand_ai`
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE `secondhand_ai`;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS `users` (
    `id`            BIGINT       NOT NULL AUTO_INCREMENT COMMENT '用户ID',
    `username`      VARCHAR(50)  NOT NULL COMMENT '登录用户名',
    `password_hash` VARCHAR(100) NOT NULL COMMENT 'BCrypt 密码哈希',
    `nickname`      VARCHAR(50)  NOT NULL COMMENT '昵称',
    `avatar_url`    VARCHAR(255) NULL COMMENT '头像地址',
    `phone`         VARCHAR(20)  NULL COMMENT '手机号',
    `role`          VARCHAR(20)  NOT NULL DEFAULT 'USER' COMMENT 'USER / ADMIN',
    `status`        TINYINT      NOT NULL DEFAULT 1 COMMENT '1 正常，0 禁用',
    `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_users_username` (`username`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci COMMENT = '用户表';

-- 2. 商品分类表
CREATE TABLE IF NOT EXISTS `categories` (
    `id`         BIGINT      NOT NULL AUTO_INCREMENT COMMENT '分类ID',
    `name`       VARCHAR(50) NOT NULL COMMENT '分类名称',
    `sort_order` INT         NOT NULL DEFAULT 0 COMMENT '排序值（升序）',
    `created_at` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_categories_name` (`name`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci COMMENT = '商品分类表';

-- 3. 商品表
CREATE TABLE IF NOT EXISTS `products` (
    `id`                       BIGINT        NOT NULL AUTO_INCREMENT COMMENT '商品ID',
    `seller_id`                BIGINT        NOT NULL COMMENT '卖家ID -> users.id',
    `category_id`              BIGINT        NOT NULL COMMENT '分类ID -> categories.id',
    `title`                    VARCHAR(120)  NOT NULL COMMENT '用户最终发布的标题',
    `description`              TEXT          NOT NULL COMMENT '用户最终发布的描述',
    `ai_generated_title`       VARCHAR(120)  NULL COMMENT 'AI 原始生成标题',
    `ai_generated_description` TEXT          NULL COMMENT 'AI 原始生成描述',
    `price`                    DECIMAL(10,2) NOT NULL COMMENT '价格',
    `condition_level`          VARCHAR(20)   NOT NULL COMMENT '全新/99新/95新/9成新/8成新及以下',
    `brand`                    VARCHAR(60)   NULL COMMENT '品牌',
    `cover_image_url`          VARCHAR(255)  NOT NULL COMMENT '封面图 URL',
    `image_urls`               JSON          NOT NULL COMMENT '图片 URL 数组',
    `status`                   VARCHAR(20)   NOT NULL DEFAULT 'ON_SALE' COMMENT 'ON_SALE/SOLD/OFF_SHELF/DELETED',
    `view_count`               INT           NOT NULL DEFAULT 0 COMMENT '浏览量',
    `favorite_count`           INT           NOT NULL DEFAULT 0 COMMENT '收藏数',
    `message_count`            INT           NOT NULL DEFAULT 0 COMMENT '留言数',
    `vector_synced`            TINYINT       NOT NULL DEFAULT 0 COMMENT '0 未同步 1 已同步至向量库',
    `created_at`               DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`               DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_category_status` (`category_id`, `status`),
    KEY `idx_seller` (`seller_id`),
    KEY `idx_status_created` (`status`, `created_at`),
    CONSTRAINT `fk_products_seller` FOREIGN KEY (`seller_id`) REFERENCES `users` (`id`),
    CONSTRAINT `fk_products_category` FOREIGN KEY (`category_id`) REFERENCES `categories` (`id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci COMMENT = '商品表';

-- 4. 收藏表
CREATE TABLE IF NOT EXISTS `favorites` (
    `id`         BIGINT   NOT NULL AUTO_INCREMENT,
    `user_id`    BIGINT   NOT NULL COMMENT '用户ID',
    `product_id` BIGINT   NOT NULL COMMENT '商品ID',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_user_product` (`user_id`, `product_id`),
    KEY `idx_favorites_product` (`product_id`),
    CONSTRAINT `fk_favorites_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`),
    CONSTRAINT `fk_favorites_product` FOREIGN KEY (`product_id`) REFERENCES `products` (`id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci COMMENT = '收藏表';

-- 5. 站内留言表
CREATE TABLE IF NOT EXISTS `messages` (
    `id`          BIGINT       NOT NULL AUTO_INCREMENT,
    `product_id`  BIGINT       NOT NULL COMMENT '商品ID',
    `sender_id`   BIGINT       NOT NULL COMMENT '发送者ID',
    `receiver_id` BIGINT       NOT NULL COMMENT '接收者ID',
    `parent_id`   BIGINT       NULL COMMENT '回复的父留言ID',
    `content`     VARCHAR(500) NOT NULL COMMENT '留言内容',
    `is_read`     TINYINT      NOT NULL DEFAULT 0 COMMENT '0 未读 1 已读',
    `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_product_time` (`product_id`, `created_at`),
    KEY `idx_receiver_read` (`receiver_id`, `is_read`),
    CONSTRAINT `fk_messages_product` FOREIGN KEY (`product_id`) REFERENCES `products` (`id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci COMMENT = '站内留言表';

-- 6. 用户行为日志表
CREATE TABLE IF NOT EXISTS `user_behaviors` (
    `id`             BIGINT       NOT NULL AUTO_INCREMENT,
    `user_id`        BIGINT       NULL COMMENT '未登录为 NULL',
    `session_id`     VARCHAR(64)  NOT NULL DEFAULT 'anonymous' COMMENT '匿名会话ID',
    `product_id`     BIGINT       NULL COMMENT '商品ID',
    `event_type`     VARCHAR(20)  NOT NULL COMMENT 'EXPOSE/CLICK/VIEW/SEARCH/FAVORITE/UNFAVORITE/MESSAGE/PUBLISH',
    `source_page`    VARCHAR(20)  NOT NULL DEFAULT 'home' COMMENT 'home/detail/search/category/profile',
    `search_keyword` VARCHAR(100) NULL COMMENT '搜索关键词',
    `request_id`     VARCHAR(64)  NULL COMMENT '推荐请求批次ID',
    `duration_ms`    INT          NULL COMMENT '详情页停留时长(ms)',
    `event_time`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_user_time` (`user_id`, `event_time`),
    KEY `idx_session_time` (`session_id`, `event_time`),
    KEY `idx_product_event` (`product_id`, `event_type`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci COMMENT = '用户行为日志表';