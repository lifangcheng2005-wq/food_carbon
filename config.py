"""專案集中設定檔（支援 .env 環境變數，無須額外套件即可讀取）"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def _load_dotenv(env_path: Path) -> None:
    """輕量級 .env 載入器，不覆蓋已存在於系統中的環境變數"""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "eco-food-carbon-map-pu-shalu-2026")
    DEBUG = os.environ.get("FLASK_DEBUG", "true").lower() in ("1", "true", "yes")
    HOST = os.environ.get("FLASK_HOST", "0.0.0.0")
    PORT = int(os.environ.get("PORT", "5000"))

    # 關聯式資料庫（雲端優先 PostgreSQL，本機預設 SQLite）
    DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
    SQLITE_PATH = BASE_DIR / "eco_food.db"

    # NoSQL 資料庫（MongoDB 優先，未設定或無法連線時自動切換為 jsonDB）
    MONGODB_URI = os.environ.get("MONGODB_URI", "").strip()
    MONGODB_DB_NAME = os.environ.get("MONGODB_DB_NAME", "food_carbon_map")
    CHAT_JSON_PATH = DATA_DIR / "chat_messages.json"

    # Google Maps JavaScript API Key（填入後啟用 Places 即時搜尋與多標記模式）
    GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()

    # Ollama 本地 LLM 與 LangChain RAG 設定
    OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2").strip()
    OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "25"))

    # 沙鹿區中心座標（涵蓋全沙鹿區與靜宜大學）
    CAMPUS_CENTER = {"lat": 24.2345, "lng": 120.5680}
    DAILY_CARBON_BUDGET = float(os.environ.get("DAILY_CARBON_BUDGET", "3.0"))
