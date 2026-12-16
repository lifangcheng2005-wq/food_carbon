"""Flask 擴充套件集中管理（避免循環匯入）"""

try:
    from flask_socketio import SocketIO
    socketio = SocketIO(cors_allowed_origins="*", async_mode="threading")
    HAS_SOCKETIO = True
except ImportError:
    socketio = None
    HAS_SOCKETIO = False
