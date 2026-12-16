"""WebSocket 即時互動事件處理（在線人數統計與情報即時推播；所有寫入皆經由已驗證 REST API 廣播）"""

from flask import request
from models.chat_model import get_nosql_mode, list_chat_messages

_CONNECTED_SIDS = set()


def register_socket_events(socketio) -> None:
    if socketio is None:
        return

    @socketio.on("connect")
    def handle_connect():
        _CONNECTED_SIDS.add(request.sid)
        socketio.emit("online_count", {"count": len(_CONNECTED_SIDS)})
        socketio.emit(
            "chat_history",
            {
                "messages": list_chat_messages(limit=50),
                "nosqlMode": get_nosql_mode(),
            },
            to=request.sid,
        )

    @socketio.on("disconnect")
    def handle_disconnect():
        _CONNECTED_SIDS.discard(request.sid)
        socketio.emit("online_count", {"count": len(_CONNECTED_SIDS)})
