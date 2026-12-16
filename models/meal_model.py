"""多用戶隔離三餐紀錄（meal_logs）與個人減碳狀態操作"""

from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Tuple
from models.db import get_db_connection, get_placeholder, is_postgres
from models.user_model import get_user_by_id

TW_TZ = timezone(timedelta(hours=8))


def _today_str() -> str:
    return datetime.now(TW_TZ).strftime("%Y-%m-%d")


def get_user_stats(user_id: int) -> Dict[str, Any]:
    user = get_user_by_id(user_id)
    if not user:
        return {
            "eco_points": 0,
            "rescue_count": 0,
            "last_rescue_date": "",
            "rescued_today": False,
        }
    return user


def list_meal_logs(user_id: int, limit: int = 200) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()
    cur.execute(
        f"SELECT id, record_time, meal_type, details_json, total_co2e "
        f"FROM meal_logs WHERE user_id = {placeholder} ORDER BY id DESC LIMIT {placeholder}",
        (user_id, limit),
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    logs = []
    for r in rows:
        try:
            details = json.loads(r["details_json"])
        except (TypeError, ValueError):
            details = []
        logs.append({
            "id": int(r["id"]),
            "datetime": r["record_time"],
            "mealType": r["meal_type"],
            "details": details,
            "total_co2e": float(r["total_co2e"]),
        })
    return logs


def insert_meal_log(
    user_id: int,
    record_time: str,
    meal_type: str,
    details: List[Dict[str, Any]],
    total_co2e: float,
    eco_points_gain: int = 0,
) -> int:
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()
    details_str = json.dumps(details, ensure_ascii=False)

    if is_postgres():
        cur.execute(
            f"INSERT INTO meal_logs (user_id, record_time, meal_type, details_json, total_co2e) "
            f"VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}) RETURNING id",
            (user_id, record_time, meal_type, details_str, total_co2e),
        )
        new_id = int(cur.fetchone()["id"])
    else:
        cur.execute(
            f"INSERT INTO meal_logs (user_id, record_time, meal_type, details_json, total_co2e) "
            f"VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})",
            (user_id, record_time, meal_type, details_str, total_co2e),
        )
        new_id = int(cur.lastrowid)

    if eco_points_gain > 0:
        cur.execute(
            f"UPDATE users SET eco_points = eco_points + {placeholder} WHERE id = {placeholder}",
            (eco_points_gain, user_id),
        )

    conn.commit()
    cur.close()
    conn.close()
    return new_id


def add_rescue_checkin(user_id: int, points_gain: int = 25) -> Tuple[bool, Dict[str, Any]]:
    """每個使用者每日僅限打卡一次；互不影響"""
    today = _today_str()
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()

    cur.execute(
        f"SELECT last_rescue_date FROM users WHERE id = {placeholder}",
        (user_id,),
    )
    row = cur.fetchone()
    last_date = str((row["last_rescue_date"] if row else "") or "")

    if last_date == today:
        cur.close()
        conn.close()
        return False, get_user_stats(user_id)

    cur.execute(
        f"UPDATE users "
        f"SET eco_points = eco_points + {placeholder}, "
        f"rescue_count = rescue_count + 1, "
        f"last_rescue_date = {placeholder} "
        f"WHERE id = {placeholder}",
        (points_gain, today, user_id),
    )
    conn.commit()
    cur.close()
    conn.close()
    return True, get_user_stats(user_id)


def delete_meal_log(user_id: int, log_id: int) -> Tuple[bool, int]:
    """僅能刪除自己的三餐紀錄；若該筆為低碳餐（≤ 0.8 kg）則同步收回 15 點"""
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()

    cur.execute(
        f"SELECT total_co2e FROM meal_logs WHERE id = {placeholder} AND user_id = {placeholder}",
        (log_id, user_id),
    )
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return False, 0

    points_deducted = 15 if float(row["total_co2e"]) <= 0.8 else 0
    cur.execute(
        f"DELETE FROM meal_logs WHERE id = {placeholder} AND user_id = {placeholder}",
        (log_id, user_id),
    )

    if points_deducted > 0:
        fn = "GREATEST" if is_postgres() else "MAX"
        cur.execute(
            f"UPDATE users SET eco_points = {fn}(0, eco_points - {placeholder}) WHERE id = {placeholder}",
            (points_deducted, user_id),
        )

    conn.commit()
    cur.close()
    conn.close()
    return True, points_deducted


def clear_all_meal_logs(user_id: int) -> Tuple[int, int]:
    """僅清空當前登入使用者的三餐紀錄，並同步收回所有低碳餐累計的點數"""
    conn = get_db_connection()
    cur = conn.cursor()
    placeholder = get_placeholder()

    cur.execute(
        f"SELECT COUNT(*) AS low_cnt FROM meal_logs WHERE user_id = {placeholder} AND total_co2e <= 0.8",
        (user_id,),
    )
    row = cur.fetchone()
    low_count = int(row["low_cnt"] if row else 0)
    points_deducted = low_count * 15

    cur.execute(f"DELETE FROM meal_logs WHERE user_id = {placeholder}", (user_id,))
    count = cur.rowcount

    if points_deducted > 0:
        fn = "GREATEST" if is_postgres() else "MAX"
        cur.execute(
            f"UPDATE users SET eco_points = {fn}(0, eco_points - {placeholder}) WHERE id = {placeholder}",
            (points_deducted, user_id),
        )

    conn.commit()
    cur.close()
    conn.close()
    return count, points_deducted


def get_db_mode() -> str:
    return "PostgreSQL" if is_postgres() else "SQLite"
