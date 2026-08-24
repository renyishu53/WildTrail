-- 山野智行 MySQL 建表脚本
CREATE DATABASE IF NOT EXISTS shanye_zhixing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE shanye_zhixing;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    role ENUM('USER','ADMIN') NOT NULL DEFAULT 'USER',
    identity ENUM('SENIOR','BEGINNER') NOT NULL DEFAULT 'BEGINNER',
    avatar VARCHAR(500) DEFAULT '',
    contact VARCHAR(200) DEFAULT '',
    status ENUM('ACTIVE','BANNED') NOT NULL DEFAULT 'ACTIVE',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS routes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    category ENUM('SHORT','DAY_HIKE','HEAVY','CAMPING') NOT NULL,
    region VARCHAR(100) NOT NULL,
    distance FLOAT NOT NULL,
    elevation INT NOT NULL,
    difficulty ENUM('EASY','MEDIUM','HARD') NOT NULL,
    season VARCHAR(50) DEFAULT '全年',
    description TEXT NOT NULL,
    supplies TEXT,
    risk_tips TEXT,
    cover_image VARCHAR(500) DEFAULT '',
    status ENUM('PENDING','PUBLISHED','REJECTED','OFFLINE') NOT NULL DEFAULT 'PENDING',
    publisher_id INT NOT NULL,
    audit_reason VARCHAR(500) DEFAULT '',
    views INT DEFAULT 0,
    likes INT DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_category (category),
    INDEX idx_status (status),
    FOREIGN KEY (publisher_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS route_waypoints (
    id INT AUTO_INCREMENT PRIMARY KEY,
    route_id INT NOT NULL,
    sequence INT NOT NULL DEFAULT 1,
    name VARCHAR(120) NOT NULL,
    latitude DOUBLE NULL,
    longitude DOUBLE NULL,
    distance_from_start DOUBLE NULL,
    elevation INT NULL,
    note TEXT,
    INDEX idx_route_waypoints_route (route_id, sequence),
    CONSTRAINT fk_route_waypoints_route FOREIGN KEY (route_id)
        REFERENCES routes(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    category ENUM('CLOTHING','PROTECTION','CAMPING','FOOD') NOT NULL,
    price FLOAT NOT NULL,
    stock INT DEFAULT 1,
    images TEXT,
    description TEXT,
    is_secondhand TINYINT(1) DEFAULT 0,
    `condition` ENUM('NEW','LIKE_NEW','GOOD','FAIR') NULL,
    seller_id INT NOT NULL,
    status ENUM('PENDING','LISTED','DELISTED','REJECTED','SOLD') NOT NULL DEFAULT 'LISTED',
    audit_reason VARCHAR(500) DEFAULT '',
    is_bundle TINYINT(1) DEFAULT 0,
    bundle_items TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_status (status),
    INDEX idx_is_secondhand (is_secondhand),
    FOREIGN KEY (seller_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS orders (
    id VARCHAR(20) PRIMARY KEY,
    user_id INT NOT NULL,
    total_amount FLOAT NOT NULL,
    status ENUM('PENDING_PAY','PAID','CANCELLED','TIMEOUT') NOT NULL DEFAULT 'PENDING_PAY',
    payment_time DATETIME NULL,
    alipay_trade_no VARCHAR(100) DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_status (status),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(20) NOT NULL,
    product_id INT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    product_image VARCHAR(500) DEFAULT '',
    price FLOAT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS hiking_buddies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    route_id INT NULL,
    custom_route VARCHAR(200) DEFAULT '',
    departure_date DATE NOT NULL,
    fitness_level ENUM('BEGINNER','MEDIUM','INTENSE') NOT NULL,
    recruit_count INT DEFAULT 2,
    description TEXT,
    publisher_id INT NOT NULL,
    status ENUM('PENDING','RECRUITING','FULL','COMPLETED','CANCELLED') NOT NULL DEFAULT 'RECRUITING',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_status (status),
    FOREIGN KEY (route_id) REFERENCES routes(id),
    FOREIGN KEY (publisher_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS buddy_applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    buddy_id INT NOT NULL,
    applicant_id INT NOT NULL,
    intro TEXT,
    status ENUM('PENDING','APPROVED','REJECTED') NOT NULL DEFAULT 'PENDING',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (buddy_id) REFERENCES hiking_buddies(id) ON DELETE CASCADE,
    FOREIGN KEY (applicant_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS qa (
    id INT AUTO_INCREMENT PRIMARY KEY,
    type ENUM('EXPERIENCE','QUESTION','ANSWER') NOT NULL,
    category ENUM('RISK','BEGINNER','CLOTHING','MAINTENANCE','EMERGENCY','TEAM') NOT NULL,
    title VARCHAR(300) NOT NULL,
    content TEXT NOT NULL,
    parent_id INT NULL,
    status ENUM('PENDING','PUBLISHED','REJECTED','OFFLINE') NOT NULL DEFAULT 'PENDING',
    author_id INT NOT NULL,
    audit_reason VARCHAR(500) DEFAULT '',
    likes INT DEFAULT 0,
    views INT DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_type (type),
    INDEX idx_status (status),
    FOREIGN KEY (parent_id) REFERENCES qa(id),
    FOREIGN KEY (author_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS favorites (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    target_type ENUM('ROUTE','PRODUCT','QA') NOT NULL,
    target_id INT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS comments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    target_type ENUM('ROUTE','QA','BUDDY') NOT NULL,
    target_id INT NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_target (target_type, target_id),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 初始管理员 (密码: admin123)
INSERT INTO users (username, password_hash, phone, role, identity) VALUES
('admin', '$2b$12$DseCl3/rmHsrqcymgNgDtuVIMtDjGmiOaEbsX5KMYCZrToiuuixc2', '13800000000', 'ADMIN', 'SENIOR');

CREATE TABLE IF NOT EXISTS ai_conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(120) NOT NULL DEFAULT '新的对话',
    dify_conversation_id VARCHAR(120) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_dify_conversation_id (dify_conversation_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ai_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    user_id INT NOT NULL,
    role ENUM('USER','ASSISTANT') NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_conversation_id (conversation_id),
    INDEX idx_user_id (user_id),
    FOREIGN KEY (conversation_id) REFERENCES ai_conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
