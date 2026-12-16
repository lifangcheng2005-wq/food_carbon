"""三餐碳排計算、每日建議與個人儀表板狀態 RESTful API Blueprint（多用戶嚴格隔離）"""

from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request
from extensions import socketio

TW_TZ = timezone(timedelta(hours=8))
from models.chat_model import get_nosql_mode, list_chat_messages
from models.meal_model import (
    add_rescue_checkin,
    clear_all_meal_logs,
    delete_meal_log,
    get_db_mode,
    get_user_stats,
    insert_meal_log,
    list_meal_logs,
)
from routes.api_auth import get_current_user
from services.carbon_service import (
    build_dashboard_analytics,
    calculate_meal_items,
    get_daily_tip,
    load_foods,
)

api_meals_bp = Blueprint("api_meals", __name__, url_prefix="/api")


def _broadcast_state_update(user_id: int, reason: str) -> None:
    if socketio is not None:
        socketio.emit("state_updated", {"userId": user_id, "reason": reason})


@api_meals_bp.route("/foods", methods=["GET"])
def api_get_foods():
    return jsonify({"foods": load_foods()})


@api_meals_bp.route("/daily-tip", methods=["GET"])
def api_get_daily_tip():
    raw_index = request.args.get("index")
    return jsonify(get_daily_tip(raw_index))


@api_meals_bp.route("/state", methods=["GET"])
def api_get_state():
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    user_id = user["id"]
    author_id = f"user_{user_id}"
    logs = list_meal_logs(user_id)

    today_str = datetime.now(TW_TZ).strftime("%Y-%m-%d")
    today_reports = [
        m for m in list_chat_messages(limit=100)
        if m.get("author_id") == author_id and str(m.get("created_at", "")).startswith(today_str)
    ]

    analytics = build_dashboard_analytics(
        logs,
        user["eco_points"],
        user["rescue_count"],
        user["rescued_today"],
        len(today_reports),
    )

    return jsonify({
        "user": {
            "id": user_id,
            "nickname": user["nickname"],
            "authorId": author_id,
        },
        "ecoPoints": user["eco_points"],
        "rescueCount": user["rescue_count"],
        "lastRescueDate": user["last_rescue_date"],
        "rescuedToday": user["rescued_today"],
        "mealLogs": logs,
        "analytics": analytics,
        "dbMode": get_db_mode(),
        "nosqlMode": get_nosql_mode(),
    })


@api_meals_bp.route("/rescue", methods=["POST"])
def api_rescue_checkin():
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    user_id = user["id"]
    ok, stats = add_rescue_checkin(user_id, points_gain=25)
    if not ok:
        return jsonify({
            "ok": False,
            "alreadyCheckedIn": True,
            "error": "您今日已完成惜食打卡，明天 00:00 後才會恢復可打卡狀態喔！",
            "ecoPoints": stats["eco_points"],
            "rescueCount": stats["rescue_count"],
            "rescuedToday": True,
        }), 409

    _broadcast_state_update(user_id, "rescue_checkin")
    return jsonify({
        "ok": True,
        "alreadyCheckedIn": False,
        "ecoPoints": stats["eco_points"],
        "rescueCount": stats["rescue_count"],
        "rescuedToday": True,
    })


@api_meals_bp.route("/calculate", methods=["POST"])
def api_calculate_carbon():
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    payload = request.get_json(silent=True) or {}
    items = payload.get("items", [])
    if not isinstance(items, list) or len(items) == 0:
        return jsonify({"error": "請至少勾選一項有效食材並輸入大於 0g 的克數"}), 400

    meal_type = str(payload.get("mealType", "午餐")).strip() or "午餐"
    record_time = str(payload.get("datetime", "")).strip()
    if not record_time:
        record_time = datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S")

    total_co2e, details, suggestions = calculate_meal_items(items)
    if not details:
        return jsonify({"error": "找不到有效食材或克數超出範圍（需介於 1～5000g）"}), 400

    # 僅低碳餐（≤ 0.8 kg CO₂e）加 +15 成長值，中／高碳不加分
    points_gain = 15 if total_co2e <= 0.8 else 0

    user_id = user["id"]
    log_id = insert_meal_log(
        user_id=user_id,
        record_time=record_time,
        meal_type=meal_type,
        details=details,
        total_co2e=total_co2e,
        eco_points_gain=points_gain,
    )
    _broadcast_state_update(user_id, "meal_logged")

    return jsonify({
        "id": log_id,
        "total_co2e": total_co2e,
        "points_gain": points_gain,
        "details": details,
        "suggestions": suggestions,
    })


@api_meals_bp.route("/logs/<int:log_id>", methods=["DELETE"])
def api_delete_meal_log(log_id: int):
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    deleted, points_deducted = delete_meal_log(user["id"], log_id)
    if not deleted:
        return jsonify({"ok": False, "error": "找不到指定紀錄或無權刪除"}), 404
    _broadcast_state_update(user["id"], "meal_deleted")
    return jsonify({"ok": True, "pointsDeducted": points_deducted})


@api_meals_bp.route("/logs", methods=["DELETE"])
def api_clear_all_logs():
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    removed, points_deducted = clear_all_meal_logs(user["id"])
    _broadcast_state_update(user["id"], "meals_cleared")
    return jsonify({"ok": True, "removed": removed, "pointsDeducted": points_deducted})
