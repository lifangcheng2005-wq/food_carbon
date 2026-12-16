"""多用戶認證與帳號管理 API（暱稱＋密碼辨識、自動建立新用戶、登出、徹底刪除帳號）"""

from flask import Blueprint, jsonify, request, session
from extensions import socketio
from models.chat_model import delete_messages_by_author
from models.user_model import (
    delete_user_completely,
    find_or_create_user,
    get_user_by_id,
)

api_auth_bp = Blueprint("api_auth", __name__, url_prefix="/api/auth")


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = get_user_by_id(int(user_id))
    if not user:
        session.clear()
        return None
    return user


@api_auth_bp.route("/me", methods=["GET"])
def api_auth_me():
    user = get_current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None})
    return jsonify({
        "authenticated": True,
        "user": {
            "id": user["id"],
            "nickname": user["nickname"],
            "authorId": f"user_{user['id']}",
            "createdAt": user["created_at"],
        },
    })


@api_auth_bp.route("/enter", methods=["POST"])
def api_auth_enter():
    """輸入暱稱與密碼進入系統：同暱稱＋同密碼載入舊資料，否則建立全新獨立用戶"""
    payload = request.get_json(silent=True) or {}
    nickname = str(payload.get("nickname", "")).strip()
    password = str(payload.get("password", "")).strip()
    remember = bool(payload.get("remember", False))

    if not nickname or len(nickname) > 24:
        return jsonify({"error": "請輸入 1～24 字以內的暱稱"}), 400
    if len(password) < 4 or len(password) > 64:
        return jsonify({"error": "密碼長度需介於 4～64 字元，用來分辨不同使用者"}), 400

    user, is_new = find_or_create_user(nickname, password)
    session.clear()
    session["user_id"] = user["id"]
    session["remember_login"] = remember

    return jsonify({
        "ok": True,
        "isNew": is_new,
        "user": {
            "id": user["id"],
            "nickname": user["nickname"],
            "authorId": f"user_{user['id']}",
            "createdAt": user["created_at"],
        },
    })


@api_auth_bp.route("/logout", methods=["POST"])
def api_auth_logout():
    session.clear()
    return jsonify({"ok": True})


@api_auth_bp.route("/account", methods=["DELETE"])
def api_delete_account():
    """徹底刪除目前登入用戶的暱稱、密碼、三餐紀錄與發佈過的情報"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入"}), 401

    user_id = user["id"]
    author_id = f"user_{user_id}"

    deleted_msg_ids = delete_messages_by_author(author_id)
    delete_user_completely(user_id)
    session.clear()

    if socketio is not None:
        for mid in deleted_msg_ids:
            socketio.emit("chat_message_deleted", {"id": mid})

    return jsonify({
        "ok": True,
        "deletedMessages": len(deleted_msg_ids),
    })
