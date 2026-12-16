"""食材碳排計算、SDG 13 氣候等效換算、SDG 3 均衡度、循環種樹成長與每日建議服務"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Tuple
from config import Config, DATA_DIR

TW_TZ = timezone(timedelta(hours=8))
CATEGORIES = ["肉類", "主食", "蔬果", "乳製品", "豆蛋類"]
POINTS_PER_TREE = 100

DAILY_TIPS = [
    {
        "title": "傍晚 17:00（全家）與 20:00（7-11）是靜宜即期鮮食黃金時段",
        "detail": "先看即時情報板再出門，搶 65～7 折鮮食省荷包又減廢。",
        "action": "前往惜食地圖與即時情報查看門市剩餘庫存",
        "sdg": "SDG 2 · 12",
    },
    {
        "title": "把一餐牛肉換成板豆腐或雞肉，單餐直接減碳超過 2 kg CO₂e",
        "detail": "每 100g 牛肉碳排是板豆腐的 13.5 倍，植物性蛋白最友善氣候。",
        "action": "在碳排計算輸入克數比較不同蛋白質碳足跡",
        "sdg": "SDG 13",
    },
    {
        "title": "每餐湊滿「主食＋蔬果＋豆蛋」，低碳同時顧健康",
        "detail": "在地葉菜、地瓜與非基改豆漿既低脂又能將每日碳排控制在 3.0 kg 內。",
        "action": "查看永續儀表板的五類別分布與均衡度分數",
        "sdg": "SDG 3 · 12",
    },
    {
        "title": "單餐低於 0.8 kg CO₂e 才能獲得 +15 樹苗成長值（中／高碳不加分）",
        "detail": "每累積 100 點成長值即可在永續森林種成 1 棵成熟大樹，並自動開始培育下一棵。",
        "action": "記錄今日低碳餐點加速種下你的第一棵樹",
        "sdg": "SDG 12 · 13",
    },
    {
        "title": "經過超商順手回報架上即期品，可幫同學省錢也拿 +10 成長值",
        "detail": "標記品項與數量狀態（大量／少量／快沒了），讓校園惜食更有效率。",
        "action": "到即時情報發送一則門市庫存回報",
        "sdg": "SDG 2",
    },
]


def load_foods() -> List[Dict[str, Any]]:
    file_path = DATA_DIR / "foods.json"
    with file_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_daily_tip(raw_index=None) -> Dict[str, Any]:
    if raw_index is not None and str(raw_index).isdigit():
        idx = int(raw_index) % len(DAILY_TIPS)
    else:
        day_of_year = datetime.now(TW_TZ).timetuple().tm_yday
        idx = day_of_year % len(DAILY_TIPS)
    return {"index": idx, "total": len(DAILY_TIPS), "tip": DAILY_TIPS[idx]}


def calculate_meal_items(items: List[Dict[str, Any]]) -> Tuple[float, List[Dict[str, Any]], List[str]]:
    foods = load_foods()
    foods_map = {f["id"]: f for f in foods}

    total_co2e = 0.0
    details: List[Dict[str, Any]] = []
    suggestions: List[str] = []
    categories_present = set()

    for item in items:
        if not isinstance(item, dict):
            continue
        food_id = item.get("id")
        try:
            grams = float(item.get("grams", 0))
        except (TypeError, ValueError):
            continue

        food = foods_map.get(food_id)
        if not food or grams <= 0 or grams > 5000:
            continue

        co2e = round((grams / 100.0) * float(food["co2e_per_100g"]), 3)
        total_co2e = round(total_co2e + co2e, 3)
        categories_present.add(food["category"])

        details.append({
            "id": food_id,
            "name": food["name"],
            "category": food["category"],
            "grams": grams,
            "co2e": co2e,
        })

        if float(food["co2e_per_100g"]) >= 1.0 and food.get("alt"):
            suggestions.append(
                f"【SDG 13】{food['name']}碳排較高，建議改為「{food['alt']}」。"
            )

    if details and "蔬果" not in categories_present:
        suggestions.append("【SDG 3】本餐尚未包含蔬果類，建議補充當季葉菜或水果更均衡。")

    if details and total_co2e <= 0.8 and not suggestions:
        suggestions.append("本餐達成低碳均衡標準（≤ 0.8 kg CO₂e），獲得 +15 樹苗成長值！")
    elif details and total_co2e > 0.8:
        suggestions.append("本餐屬於中／高碳餐（＞ 0.8 kg CO₂e），不計入樹苗成長值；下一餐試試植物性蛋白與蔬果搭配！")

    return total_co2e, details, suggestions


def build_forest_progress(
    eco_points: int,
    rescued_today: bool,
    today_low_carbon_count: int,
    today_report_count: int = 0,
) -> Dict[str, Any]:
    """循環種樹系統：每累積 100 成長值就種成 1 棵成熟樹，進度自動進入下一棵培育"""
    pts = max(0, int(eco_points))
    trees_grown = pts // POINTS_PER_TREE
    current_tree_pts = pts % POINTS_PER_TREE
    remaining_for_next = POINTS_PER_TREE - current_tree_pts

    if current_tree_pts >= 75:
        stage = "枝葉茂密（即將成樹）"
    elif current_tree_pts >= 40:
        stage = "嫩芽抽高"
    elif current_tree_pts >= 15:
        stage = "破土發芽"
    else:
        stage = "剛播下種子"

    if trees_grown >= 5:
        rank_title = "沙鹿森林守護者"
    elif trees_grown >= 2:
        rank_title = "校園減碳達人"
    elif trees_grown >= 1:
        rank_title = "綠芽實踐家"
    else:
        rank_title = "惜食新手"

    return {
        "totalPoints": pts,
        "pointsPerTree": POINTS_PER_TREE,
        "treesGrown": trees_grown,
        "currentTreePoints": current_tree_pts,
        "remainingForNext": remaining_for_next,
        "stage": stage,
        "rankTitle": rank_title,
        "tasks": [
            {
                "label": "每日惜食打卡",
                "reward": "+25",
                "done": rescued_today,
            },
            {
                "label": "低碳餐（≤ 0.8 kg）",
                "reward": "+15",
                "done": today_low_carbon_count > 0,
            },
            {
                "label": "回報即期品情報",
                "reward": "+10",
                "done": today_report_count > 0,
            },
        ],
    }


def build_dashboard_analytics(
    meal_logs: List[Dict[str, Any]],
    eco_points: int,
    rescue_count: int,
    rescued_today: bool = False,
    today_report_count: int = 0,
) -> Dict[str, Any]:
    """彙整 SDG 2 / 3 / 12 / 13 視覺化統計資料與 7 日碳排趨勢"""
    today_str = datetime.now(TW_TZ).strftime("%Y-%m-%d")
    daily_totals: Dict[str, float] = defaultdict(float)
    category_totals: Dict[str, float] = {cat: 0.0 for cat in CATEGORIES}
    today_categories = set()
    today_low_carbon_count = 0

    total_history_co2e = 0.0
    for log in meal_logs:
        co2 = float(log.get("total_co2e", 0.0))
        total_history_co2e = round(total_history_co2e + co2, 3)

        dt_str = str(log.get("datetime", ""))
        date_part = dt_str[:10] if len(dt_str) >= 10 else today_str
        daily_totals[date_part] = round(daily_totals[date_part] + co2, 3)
        if date_part == today_str and co2 <= 0.8:
            today_low_carbon_count += 1

        for d in log.get("details", []):
            cat = d.get("category")
            if cat in category_totals:
                category_totals[cat] = round(category_totals[cat] + float(d.get("co2e", 0.0)), 3)
                if date_part == today_str:
                    today_categories.add(cat)

    today_co2e = round(daily_totals.get(today_str, 0.0), 3)
    budget = Config.DAILY_CARBON_BUDGET

    trend_labels: List[str] = []
    trend_values: List[float] = []
    for offset in range(6, -1, -1):
        day = (datetime.now(TW_TZ) - timedelta(days=offset)).strftime("%Y-%m-%d")
        trend_labels.append(day[5:])
        trend_values.append(round(daily_totals.get(day, 0.0), 3))

    estimated_saved_co2e = round(rescue_count * 0.85 + len(meal_logs) * 0.35, 2)
    car_km_saved = round(estimated_saved_co2e / 0.21, 1)
    tree_days = round(estimated_saved_co2e / 0.033, 1)

    balance_score = min(100, int(len(today_categories) * 20))
    if "蔬果" in today_categories and "豆蛋類" in today_categories:
        balance_score = min(100, balance_score + 15)

    forest = build_forest_progress(
        eco_points,
        rescued_today,
        today_low_carbon_count,
        today_report_count,
    )

    return {
        "todayCo2e": today_co2e,
        "dailyBudget": budget,
        "budgetPercent": min(100, round((today_co2e / budget) * 100, 1)) if budget > 0 else 0,
        "historyTotalCo2e": total_history_co2e,
        "categoryTotals": category_totals,
        "trend": {
            "labels": trend_labels,
            "values": trend_values,
            "budget": budget,
        },
        "forest": forest,
        "sdgImpact": {
            "sdg2MealsRescued": rescue_count,
            "sdg12RecordsCount": len(meal_logs),
            "sdg13SavedCo2e": estimated_saved_co2e,
            "sdg13CarKmSaved": car_km_saved,
            "sdg13TreeDays": tree_days,
            "sdg3BalanceScore": balance_score,
            "ecoPoints": eco_points,
        },
    }
