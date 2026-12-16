"""AI 永續飲食顧問（Ollama / LangChain RAG，嚴格限定僅存取當前登入用戶紀錄）"""

from flask import Blueprint, jsonify, request
from routes.api_auth import get_current_user
from services.ai_service import ask_eco_advisor, get_ai_status

api_ai_bp = Blueprint("api_ai", __name__, url_prefix="/api/ai")


@api_ai_bp.route("/status", methods=["GET"])
def api_ai_status():
    return jsonify(get_ai_status())


@api_ai_bp.route("/chat", methods=["POST"])
def api_ai_chat():
    user = get_current_user()
    if not user:
        return jsonify({"error": "請先輸入暱稱與密碼登入後再使用 AI 顧問"}), 401

    payload = request.get_json(silent=True) or {}
    question = str(payload.get("question", "")).strip()
    if not question:
        return jsonify({"error": "請輸入問題內容"}), 400

    result = ask_eco_advisor(question, user_id=user["id"])
    return jsonify(result)
