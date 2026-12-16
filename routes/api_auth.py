"""多用戶認證與帳號管理 API（每個瀏覽器分頁獨立 X-Auth-Token 驗證，避免同瀏覽器多分頁 Cookie 互相覆蓋）"""

from flask import Blueprint, jsonify, request, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from config import Config
from extensions import socketio
from models.chat_model import delete_messages_by_author
from models.user_model import (
    delete_user_completely,
    find_or_create_user,
    get_user_by_id,
)

api_auth_bp = Blueprint("api_auth", __name__, url_prefix="/api/auth")
_TOKEN_MAX_AGE = 60 * 60 * 24 * 7  # 7 天


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(Config.SECRET_KEY, salt="eco-food-auth-v1")


def create_auth_token(user_id: int) -> str:
    return _get_serializer().dumps({"uid": int(user_id)})


def parse_auth_token(token: str):
    if not token:
        return None
    try:
        data = _get_serializer().loads(token, max_age=_TOKEN_MAX_AGE)
        uid = data.get("uid")
        return int(uid) if uid is not None else None
    except (BadSignature, SignatureExpired, TypeError, ValueError):
        return None


def get_current_user():
    """優先讀取各分頁獨立的 X-Auth-Token；若無表頭再相容讀取 Flask session"""
    token = (request.headers.get("X-Auth-Token") or "").strip()
    if token:
        uid = parse_auth_token(token)
        if not uid:
            return None
        return get_user_by_id(uid)

    user_id = session.get("user_id")
    if not user_id:
        return None
    user = get_user_by_id(int(user_id))
    if not user:
        session.clear()
        return None
    return user


def _public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "nickname": user["nickname"],
        "authorId": f"user_{user['id']}",
        "rescuedToday": bool(user.get("rescued_today", False)),
        "createdAt": user["created_at"],
    }


@api_auth_bp.route("/me", methods=["GET"])
def api_auth_me():
    user = get_current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None})
    return jsonify({
        "authenticated": True,
        "user": _public_user(user),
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
    token = create_auth_token(user["id"])

    # 同時保留 session 相容性（前端一律以分頁獨立的 X-Auth-Token 為主，避免多分頁衝突）
    session.clear()
    session["user_id"] = user["id"]
    session["remember_login"] = remember

    return jsonify({
        "ok": True,
        "isNew": is_new,
        "token": token,
        "user": _public_user(user),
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
