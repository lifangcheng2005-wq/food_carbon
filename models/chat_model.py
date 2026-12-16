"""NoSQL 即期品即時情報板資料模型（MongoDB 優先，自動降級 jsonDB；支援本人刪除與現場庫存狀態更新）"""

from datetime import datetime, timedelta, timezone
import json
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple
import uuid
from config import Config

TW_TZ = timezone(timedelta(hours=8))

try:
    from pymongo import MongoClient
except ImportError:
    MongoClient = None

_JSON_LOCK = Lock()
_MONGO_COLLECTION = None
_MONGO_CHECKED = False
_NOSQL_MODE = "jsonDB"

VALID_STOCK_LEVELS = {"大量", "少量", "快沒了", "已售完"}
VALID_CATEGORIES = {"便當／主食", "飯糰／三明治", "麵包／甜點", "沙拉／蔬果", "飲品／其他"}


def _get_mongo_collection():
    global _MONGO_COLLECTION, _MONGO_CHECKED, _NOSQL_MODE
    if _MONGO_CHECKED:
        return _MONGO_COLLECTION

    _MONGO_CHECKED = True
    if not Config.MONGODB_URI or MongoClient is None:
        _NOSQL_MODE = "jsonDB"
        return None

    try:
        client = MongoClient(Config.MONGODB_URI, serverSelectionTimeoutMS=2000)
        client.admin.command("ping")
        db = client[Config.MONGODB_DB_NAME]
        _MONGO_COLLECTION = db["rescue_chat"]
        _NOSQL_MODE = "MongoDB"
        return _MONGO_COLLECTION
    except Exception:
        _MONGO_COLLECTION = None
        _NOSQL_MODE = "jsonDB"
        return None


def get_nosql_mode() -> str:
    _get_mongo_collection()
    return _NOSQL_MODE


def _read_json_messages() -> List[Dict[str, Any]]:
    path = Config.CHAT_JSON_PATH
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _write_json_messages(messages: List[Dict[str, Any]]) -> None:
    path = Config.CHAT_JSON_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(messages[-100:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _normalize_entry(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": str(doc.get("id", "")),
        "author_id": str(doc.get("author_id", "")),
        "nickname": str(doc.get("nickname", "靜宜同學")),
        "spot_name": str(doc.get("spot_name", "靜宜周邊超商")),
        "spot_type": str(doc.get("spot_type", "情報")),
        "item_category": str(doc.get("item_category", "便當／主食")),
        "stock_level": str(doc.get("stock_level", "少量")),
        "message": str(doc.get("message", "")),
        "confirm_count": int(doc.get("confirm_count", 0)),
        "sold_out": bool(doc.get("sold_out", False) or doc.get("stock_level") == "已售完"),
        "created_at": str(doc.get("created_at", "")),
    }


def list_chat_messages(limit: int = 50) -> List[Dict[str, Any]]:
    collection = _get_mongo_collection()
    if collection is not None:
        docs = list(collection.find({}, {"_id": 0}).sort("created_at", -1).limit(limit))
        return [_normalize_entry(d) for d in docs]

    with _JSON_LOCK:
        msgs = _read_json_messages()
        # 最新情報排在最上面，方便第一時間看到最新庫存
        return [_normalize_entry(m) for m in reversed(msgs[-limit:])]


def add_chat_message(
    nickname: str,
    message: str,
    spot_name: Optional[str] = None,
    spot_type: Optional[str] = None,
    item_category: Optional[str] = None,
    stock_level: Optional[str] = None,
    author_id: Optional[str] = None,
) -> Dict[str, Any]:
    clean_nick = (nickname or "靜宜同學").strip()[:24] or "靜宜同學"
    clean_msg = (message or "").strip()[:300]
    clean_spot = (spot_name or "全家 沙鹿靜宜店（校內至善樓）").strip()[:60]
    clean_type = (spot_type or "友善食光").strip()[:16]
    clean_cat = item_category if item_category in VALID_CATEGORIES else "便當／主食"
    clean_stock = stock_level if stock_level in VALID_STOCK_LEVELS else "少量"
    clean_author = (author_id or "").strip()[:64]

    entry = {
        "id": str(uuid.uuid4())[:8],
        "author_id": clean_author,
        "nickname": clean_nick,
        "spot_name": clean_spot,
        "spot_type": clean_type,
        "item_category": clean_cat,
        "stock_level": clean_stock,
        "message": clean_msg,
        "confirm_count": 0,
        "sold_out": clean_stock == "已售完",
        "created_at": datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S"),
    }

    collection = _get_mongo_collection()
    if collection is not None:
        collection.insert_one(dict(entry))
        return entry

    with _JSON_LOCK:
        msgs = _read_json_messages()
        msgs.append(entry)
        _write_json_messages(msgs)

    return entry


def delete_chat_message(msg_id: str, author_id: str) -> Tuple[bool, str]:
    """僅允許原發佈者本人（比對 author_id）刪除自己的情報"""
    clean_id = (msg_id or "").strip()
    clean_author = (author_id or "").strip()
    if not clean_id or not clean_author:
        return False, "缺少驗證資訊，無法刪除"

    collection = _get_mongo_collection()
    if collection is not None:
        doc = collection.find_one({"id": clean_id})
        if not doc:
            return False, "找不到該筆情報"
        if not doc.get("author_id") or doc.get("author_id") != clean_author:
            return False, "僅能刪除自己發佈的情報"
        collection.delete_one({"id": clean_id})
        return True, "ok"

    with _JSON_LOCK:
        msgs = _read_json_messages()
        target = next((m for m in msgs if str(m.get("id")) == clean_id), None)
        if not target:
            return False, "找不到該筆情報"
        if not target.get("author_id") or target.get("author_id") != clean_author:
            return False, "僅能刪除自己發佈的情報"
        remaining = [m for m in msgs if str(m.get("id")) != clean_id]
        _write_json_messages(remaining)
        return True, "ok"


def delete_messages_by_author(author_id: str) -> List[str]:
    """刪除指定使用者發佈的所有情報（用於徹底刪除帳號時一併清除）"""
    clean_author = (author_id or "").strip()
    if not clean_author:
        return []

    collection = _get_mongo_collection()
    if collection is not None:
        docs = list(collection.find({"author_id": clean_author}, {"id": 1, "_id": 0}))
        deleted_ids = [str(d.get("id", "")) for d in docs if d.get("id")]
        collection.delete_many({"author_id": clean_author})
        return deleted_ids

    with _JSON_LOCK:
        msgs = _read_json_messages()
        deleted_ids = [str(m.get("id", "")) for m in msgs if m.get("author_id") == clean_author]
        if deleted_ids:
            remaining = [m for m in msgs if m.get("author_id") != clean_author]
            _write_json_messages(remaining)
        return deleted_ids


def update_chat_message_status(msg_id: str, action: str) -> Optional[Dict[str, Any]]:
    """支援現場同學一鍵「確認還有 (+1)」或「標記已售完」"""
    clean_id = (msg_id or "").strip()
    if not clean_id or action not in ("confirm", "sold_out"):
        return None

    collection = _get_mongo_collection()
    if collection is not None:
        doc = collection.find_one({"id": clean_id}, {"_id": 0})
        if not doc:
            return None
        if action == "confirm":
            new_count = int(doc.get("confirm_count", 0)) + 1
            collection.update_one(
                {"id": clean_id},
                {"$set": {"confirm_count": new_count, "sold_out": False}},
            )
            doc["confirm_count"] = new_count
            doc["sold_out"] = False
        else:
            collection.update_one(
                {"id": clean_id},
                {"$set": {"sold_out": True, "stock_level": "已售完"}},
            )
            doc["sold_out"] = True
            doc["stock_level"] = "已售完"
        return _normalize_entry(doc)

    with _JSON_LOCK:
        msgs = _read_json_messages()
        updated_entry = None
        for m in msgs:
            if str(m.get("id")) == clean_id:
                if action == "confirm":
                    m["confirm_count"] = int(m.get("confirm_count", 0)) + 1
                    m["sold_out"] = False
                else:
                    m["sold_out"] = True
                    m["stock_level"] = "已售完"
                updated_entry = _normalize_entry(m)
                break
        if updated_entry is not None:
            _write_json_messages(msgs)
        return updated_entry
