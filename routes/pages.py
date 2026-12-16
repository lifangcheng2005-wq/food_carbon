"""頁面視圖路由 Blueprint"""

from flask import Blueprint, render_template, session
from config import Config
from models.chat_model import get_nosql_mode
from models.meal_model import get_db_mode
from routes.api_auth import get_current_user

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def index():
    # 預設每次重新進入或刷新皆清除暫時登入，讓新訪客或換人操作時彈出暱稱＋密碼視窗；
    # 若使用者勾選「重新整理保持登入」，則保留 session 直到手動登出或關閉瀏覽器。
    if not session.get("remember_login"):
        session.pop("user_id", None)

    current_user = get_current_user()
    safe_user = (
        {
            "id": current_user["id"],
            "nickname": current_user["nickname"],
            "authorId": f"user_{current_user['id']}",
        }
        if current_user
        else None
    )

    return render_template(
        "index.html",
        google_maps_api_key=Config.GOOGLE_MAPS_API_KEY,
        campus_center=Config.CAMPUS_CENTER,
        daily_budget=Config.DAILY_CARBON_BUDGET,
        db_mode=get_db_mode(),
        nosql_mode=get_nosql_mode(),
        current_user=safe_user,
    )
