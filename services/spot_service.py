"""惜食據點服務（全沙鹿區真實 7-11／全家座標＋即時優惠時段判斷＋Google Maps 精準地址導航）"""

from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List
from urllib.parse import quote
from config import DATA_DIR

TW_TZ = timezone(timedelta(hours=8))


def is_discount_active(spot_type: str, now: datetime | None = None) -> Dict[str, Any]:
    """依目前台灣時間（UTC+8）判斷 7-11 i珍食 / 全家友善食光是否正處於折扣時段"""
    current = now or datetime.now(TW_TZ)
    hour = current.hour

    if spot_type == "i珍食":
        active = (10 <= hour < 17) or (hour >= 20) or (hour < 3)
        if active:
            label = "i珍食 65折優惠中"
        elif 3 <= hour < 10:
            label = "下個時段 10:00 開始"
        else:
            label = "下個時段 20:00 開始"
        return {"active": active, "status_label": label}

    if spot_type == "友善食光":
        active = 17 <= hour <= 23
        label = "友善食光 7折優惠中" if active else "每日 17:00 開始優惠"
        return {"active": active, "status_label": label}

    return {"active": False, "status_label": "依門市公告為準"}


def load_spots(spot_type: str = "全部", area: str = "全部") -> List[Dict[str, Any]]:
    file_path = DATA_DIR / "spots.json"
    with file_path.open("r", encoding="utf-8") as f:
        spots = json.load(f)

    if spot_type and spot_type != "全部":
        spots = [s for s in spots if s.get("type") == spot_type]

    if area and area != "全部":
        spots = [s for s in spots if s.get("area") == area]

    enriched: List[Dict[str, Any]] = []
    now = datetime.now(TW_TZ)
    for spot in spots:
        item = dict(spot)
        status = is_discount_active(item.get("type", ""), now)
        item["is_active"] = status["active"]
        item["status_label"] = status["status_label"]

        # 使用門市名稱＋完整官方門牌地址，讓 Google Maps 精準定位到實際店面
        place_query = f"{item['name']} {item.get('address', '')}".strip()
        encoded_query = quote(place_query)
        item["google_maps_url"] = (
            f"https://www.google.com/maps/dir/?api=1&destination={encoded_query}"
        )
        item["google_search_url"] = f"https://www.google.com/maps/search/?api=1&query={encoded_query}"
        enriched.append(item)

    return enriched
