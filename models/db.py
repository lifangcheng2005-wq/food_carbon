"""關聯式資料庫連線管理（支援 PostgreSQL 與本機 SQLite，含多用戶 users 與隔離式 meal_logs）"""

import sqlite3
from config import Config

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:
    psycopg2 = None
    RealDictCursor = None


def is_postgres() -> bool:
    return bool(Config.DATABASE_URL and psycopg2 is not None)


def get_placeholder() -> str:
    return "%s" if is_postgres() else "?"


def get_db_connection():
    """取得資料庫連線：雲端有 DATABASE_URL 用 PostgreSQL，本機沒設定則用 SQLite"""
    if is_postgres():
        db_url = Config.DATABASE_URL
        if db_url.startswith("postgres://"):
            db_url = db_url.replace("postgres://", "postgresql://", 1)
        return psycopg2.connect(db_url, cursor_factory=RealDictCursor)

    conn = sqlite3.connect(Config.SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """初始化多用戶 users 表與帶 user_id 隔離之 meal_logs 表"""
    conn = get_db_connection()
    cur = conn.cursor()

    if is_postgres():
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                nickname TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                eco_points INTEGER NOT NULL DEFAULT 0,
                rescue_count INTEGER NOT NULL DEFAULT 0,
                last_rescue_date TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS meal_logs (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                record_time TEXT NOT NULL,
                meal_type TEXT NOT NULL,
                details_json TEXT NOT NULL,
                total_co2e DOUBLE PRECISION NOT NULL
            );
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_users_nickname ON users(nickname);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_meal_logs_user_id ON meal_logs(user_id);")
    else:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nickname TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                eco_points INTEGER NOT NULL DEFAULT 0,
                rescue_count INTEGER NOT NULL DEFAULT 0,
                last_rescue_date TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS meal_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                record_time TEXT NOT NULL,
                meal_type TEXT NOT NULL,
                details_json TEXT NOT NULL,
                total_co2e REAL NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
        """)
        # 若為舊版未含 user_id 之 meal_logs，補齊欄位以避免衝突
        cur.execute("PRAGMA table_info(meal_logs)")
        cols = {row["name"] for row in cur.fetchall()}
        if "user_id" not in cols:
            cur.execute("ALTER TABLE meal_logs ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0")

        cur.execute("CREATE INDEX IF NOT EXISTS idx_users_nickname ON users(nickname);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_meal_logs_user_id ON meal_logs(user_id);")

    conn.commit()
    cur.close()
    conn.close()
