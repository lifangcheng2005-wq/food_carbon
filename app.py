"""碳尋食光：惜食減碳筆記｜Flask MVC + 多用戶隔離 + WebSocket + AI RAG 主程式入口"""

from flask import Flask
from config import Config
from extensions import HAS_SOCKETIO, socketio
from models.db import init_db
from routes.api_ai import api_ai_bp
from routes.api_auth import api_auth_bp
from routes.api_meals import api_meals_bp
from routes.api_spots import api_spots_bp
from routes.pages import pages_bp
from routes.socket_events import register_socket_events


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    # 初始化關聯式資料庫表結構（多用戶 users + 隔離式 meal_logs）
    init_db()

    # 註冊 MVC 各模組 Blueprint
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_auth_bp)
    app.register_blueprint(api_meals_bp)
    app.register_blueprint(api_spots_bp)
    app.register_blueprint(api_ai_bp)

    # 綁定 WebSocket 即時事件
    if HAS_SOCKETIO and socketio is not None:
        socketio.init_app(app)
        register_socket_events(socketio)

    return app


app = create_app()


if __name__ == "__main__":
    if HAS_SOCKETIO and socketio is not None:
        socketio.run(
            app,
            host=Config.HOST,
            port=Config.PORT,
            debug=Config.DEBUG,
            allow_unsafe_werkzeug=True,
        )
    else:
        app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
