"""惜食地圖據點與即期品情報板（以登入用戶 user_id 嚴格管控留言刪除權限）"""

from flask import Blueprint, jsonify, request
from config import Config
from extensions import socketio
from models.chat_model import (
    add_chat_message,
    delete_chat_message,
    get_nosql_mode,
    list_chat_messages,
    update_chat_message_status,
)
from models.user_model import add_user_points, deduct_user_points
from routes.api_auth import get_current_user
from services.spot_service import load_spots

api_spots_bp = Blueprint("api_spots", __name__, url_prefix="/api")


@api_spots_bp.route("/spots", methods=["GET"])
def api_get_spots():
    spot_type = request.args.get("type", "全部").strip() or "全部"
    area = request.args.get("area", "全部").strip() or "全部"
    spots = load_spots(spot_type, area)
    return jsonify({
        "spots": spots,
        "center": Config.CAMPUS_CENTER,
        "googleMapsConfigured": bool(Config.GOOGLE_MAPS_API_KEY),
    })


@api_spots_bp.route("/chat/messages", methods=["GET"])
def api_get_chat_messages():
    return jsonify({
        "messages": list_chat_messages(limit=50),
        "nosqlMode": get_nosql_mode(),
    })


@api_spots_bp.route("/chat/messages", methods=["POST"])
def api_post_chat_message():
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()
    if not message:
        return jsonify({"error": "請填寫現場即期品說明"}), 400

    user_id = user["id"]
    author_id = f"user_{user_id}"

    entry = add_chat_message(
        nickname=user["nickname"],
        message=message,
        spot_name=str(payload.get("spot_name", "全家 沙鹿靜宜店（校內至善樓）")),
        spot_type=str(payload.get("spot_type", "友善食光")),
        item_category=str(payload.get("item_category", "便當／主食")),
        stock_level=str(payload.get("stock_level", "少量")),
        author_id=author_id,
    )

    add_user_points(user_id, 10)
    if socketio is not None:
        socketio.emit("new_chat_message", entry)
        socketio.emit("state_updated", {"userId": user_id, "reason": "spot_reported"})

    return jsonify({"ok": True, "entry": entry}), 201


@api_spots_bp.route("/chat/messages/<string:msg_id>", methods=["DELETE"])
def api_delete_chat_message(msg_id: str):
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    author_id = f"user_{user['id']}"
    ok, reason = delete_chat_message(msg_id, author_id)
    if not ok:
        status_code = 404 if "找不到" in reason else 403
        return jsonify({"ok": False, "error": reason}), status_code

    # 刪除自己發佈的即期情報時同步收回 10 點成長值
    deduct_user_points(user["id"], 10)

    if socketio is not None:
        socketio.emit("chat_message_deleted", {"id": msg_id})
        socketio.emit("state_updated", {"userId": user["id"], "reason": "spot_deleted"})
    return jsonify({"ok": True, "id": msg_id, "pointsDeducted": 10})


@api_spots_bp.route("/chat/messages/<string:msg_id>/status", methods=["POST"])
def api_update_chat_status(msg_id: str):
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action", "")).strip()
    updated = update_chat_message_status(msg_id, action)
    if not updated:
        return jsonify({"ok": False, "error": "找不到該筆情報或操作無效"}), 404

    if socketio is not None:
        socketio.emit("chat_message_updated", updated)
    return jsonify({"ok": True, "entry": updated})
