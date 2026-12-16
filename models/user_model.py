"""多用戶帳號資料模型（暱稱＋雜湊密碼辨識，同暱稱可並存不同密碼，支援徹底刪除帳號）"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
from werkzeug.security import check_password_hash, generate_password_hash
from models.db import get_db_connection, get_placeholder, is_postgres

TW_TZ = timezone(timedelta(hours=8))


def _today_str() -> str:
    return datetime.now(TW_TZ).strftime("%Y-%m-%d")


def _serialize_user(row) -> Dict[str, Any]:
    last_date = str(row["last_rescue_date"] or "")
    return {
        "id": int(row["id"]),
        "nickname": str(row["nickname"]),
        "eco_points": int(row["eco_points"]),
        "rescue_count": int(row["rescue_count"]),
        "last_rescue_date": last_date,
        "rescued_today": last_date == _today_str(),
        "created_at": str(row["created_at"]),
    }


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()
    cur.execute(
        f"SELECT id, nickname, eco_points, rescue_count, last_rescue_date, created_at "
        f"FROM users WHERE id = {placeholder}",
        (user_id,),
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    return _serialize_user(row) if row else None


def find_or_create_user(nickname: str, password: str) -> Tuple[Dict[str, Any], bool]:
    """
    依 (nickname, password) 辨識使用者：
    - 若資料庫已有同暱稱且密碼吻合者 → 回傳 (該使用者資料, is_new=False)
    - 否則（無此暱稱，或同暱稱但密碼不同）→ 建立全新獨立用戶並回傳 (新使用者資料, is_new=True)
    """
    clean_nick = (nickname or "").strip()
    clean_pwd = (password or "").strip()

    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()

    cur.execute(
        f"SELECT id, nickname, password_hash, eco_points, rescue_count, last_rescue_date, created_at "
        f"FROM users WHERE nickname = {placeholder} ORDER BY id ASC",
        (clean_nick,),
    )
    candidates = cur.fetchall()

    for row in candidates:
        if check_password_hash(row["password_hash"], clean_pwd):
            user = _serialize_user(row)
            cur.close()
            conn.close()
            return user, False

    # 無完全吻合之 (暱稱, 密碼) → 建立全新使用者
    pwd_hash = generate_password_hash(clean_pwd)
    now_str = datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S")

    if is_postgres():
        cur.execute(
            f"INSERT INTO users (nickname, password_hash, eco_points, rescue_count, last_rescue_date, created_at) "
            f"VALUES ({placeholder}, {placeholder}, 0, 0, '', {placeholder}) RETURNING id",
            (clean_nick, pwd_hash, now_str),
        )
        new_id = int(cur.fetchone()["id"])
    else:
        cur.execute(
            f"INSERT INTO users (nickname, password_hash, eco_points, rescue_count, last_rescue_date, created_at) "
            f"VALUES ({placeholder}, {placeholder}, 0, 0, '', {placeholder})",
            (clean_nick, pwd_hash, now_str),
        )
        new_id = int(cur.lastrowid)

    conn.commit()
    cur.close()
    conn.close()

    return {
        "id": new_id,
        "nickname": clean_nick,
        "eco_points": 0,
        "rescue_count": 0,
        "last_rescue_date": "",
        "rescued_today": False,
        "created_at": now_str,
    }, True


def delete_user_completely(user_id: int) -> bool:
    """徹底刪除該使用者的三餐紀錄、暱稱、密碼與統計資料"""
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()

    cur.execute(f"DELETE FROM meal_logs WHERE user_id = {placeholder}", (user_id,))
    cur.execute(f"DELETE FROM users WHERE id = {placeholder}", (user_id,))
    deleted = cur.rowcount > 0

    conn.commit()
    cur.close()
    conn.close()
    return deleted


def add_user_points(user_id: int, points: int) -> None:
    if points <= 0:
        return
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()
    cur.execute(
        f"UPDATE users SET eco_points = eco_points + {placeholder} WHERE id = {placeholder}",
        (points, user_id),
    )
    conn.commit()
    cur.close()
    conn.close()


def deduct_user_points(user_id: int, points: int) -> None:
    """收回點數（最低扣至 0，不會變成負數）"""
    if points <= 0:
        return
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()
    fn = "GREATEST" if is_postgres() else "MAX"
    cur.execute(
        f"UPDATE users SET eco_points = {fn}(0, eco_points - {placeholder}) WHERE id = {placeholder}",
        (points, user_id),
    )
    conn.commit()
    cur.close()
    conn.close()
