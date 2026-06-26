"""
数据库迁移脚本 - 添加 notifications 表
"""
import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import engine
from sqlalchemy import text

def migrate():
    with engine.connect() as conn:
        # 检查表是否存在
        result = conn.execute(text(
            "SHOW TABLES LIKE 'notifications'"
        ))
        table_exists = result.fetchone() is not None

        if not table_exists:
            print("Creating notifications table...")
            conn.execute(text("""
                CREATE TABLE notifications (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    type VARCHAR(50) NOT NULL,
                    recipient_id INT NOT NULL,
                    recipient_role VARCHAR(20) NOT NULL,
                    title VARCHAR(200) NOT NULL,
                    content TEXT NOT NULL,
                    target_type VARCHAR(50),
                    target_id INT,
                    is_read TINYINT(1) DEFAULT 0,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME,
                    INDEX idx_type (type),
                    INDEX idx_recipient_id (recipient_id),
                    INDEX idx_recipient_role (recipient_role),
                    INDEX idx_target_type (target_type),
                    INDEX idx_target_id (target_id),
                    INDEX idx_is_read (is_read),
                    FOREIGN KEY (recipient_id) REFERENCES users(id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """))
            conn.commit()
            print("notifications table created successfully!")
        else:
            print("notifications table already exists.")
            
            # 检查并添加缺失的列
            columns = [col[0] for col in conn.execute(text(
                "SHOW COLUMNS FROM notifications"
            )).fetchall()]
            
            columns_to_add = {
                'recipient_id': 'ALTER TABLE notifications ADD COLUMN recipient_id INT NOT NULL AFTER type',
                'recipient_role': 'ALTER TABLE notifications ADD COLUMN recipient_role VARCHAR(20) NOT NULL AFTER recipient_id',
                'title': 'ALTER TABLE notifications ADD COLUMN title VARCHAR(200) NOT NULL AFTER recipient_role',
                'content': 'ALTER TABLE notifications ADD COLUMN content TEXT NOT NULL AFTER title',
                'target_type': 'ALTER TABLE notifications ADD COLUMN target_type VARCHAR(50) AFTER content',
                'target_id': 'ALTER TABLE notifications ADD COLUMN target_id INT AFTER target_type',
                'is_read': 'ALTER TABLE notifications ADD COLUMN is_read TINYINT(1) DEFAULT 0 AFTER target_id',
                'created_at': 'ALTER TABLE notifications ADD COLUMN created_at DATETIME NOT NULL AFTER is_read',
                'updated_at': 'ALTER TABLE notifications ADD COLUMN updated_at DATETIME AFTER created_at',
            }
            
            for col_name, alter_sql in columns_to_add.items():
                if col_name not in columns:
                    print(f"Adding column: {col_name}")
                    conn.execute(text(alter_sql))
                    conn.commit()
            
            # 检查并添加缺失的索引
            indexes = [idx[0] for idx in conn.execute(text(
                "SHOW INDEX FROM notifications WHERE Key_name LIKE 'idx_%'"
            )).fetchall()]
            
            indexes_to_add = {
                'idx_type': 'CREATE INDEX idx_type ON notifications (type)',
                'idx_recipient_id': 'CREATE INDEX idx_recipient_id ON notifications (recipient_id)',
                'idx_recipient_role': 'CREATE INDEX idx_recipient_role ON notifications (recipient_role)',
                'idx_target_type': 'CREATE INDEX idx_target_type ON notifications (target_type)',
                'idx_target_id': 'CREATE INDEX idx_target_id ON notifications (target_id)',
                'idx_is_read': 'CREATE INDEX idx_is_read ON notifications (is_read)',
            }
            
            for idx_name, create_sql in indexes_to_add.items():
                if idx_name not in indexes:
                    print(f"Adding index: {idx_name}")
                    try:
                        conn.execute(text(create_sql))
                        conn.commit()
                    except Exception as e:
                        print(f"Warning: Failed to add index {idx_name}: {e}")
            
            print("Migration completed!")

if __name__ == "__main__":
    migrate()