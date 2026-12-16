"""AI 低碳惜食顧問服務（LangChain + Ollama RAG ＋ 全方位離線智慧知識引擎）"""

import json
import re
import time
from typing import Any, Dict, List, Tuple
from urllib import error as url_error
from urllib import request as url_request

from config import Config, DATA_DIR
from models.chat_model import list_chat_messages
from models.meal_model import get_user_stats, list_meal_logs
from services.carbon_service import build_dashboard_analytics, load_foods
from services.spot_service import load_spots

try:
    from langchain_ollama import ChatOllama
    from langchain_core.messages import HumanMessage, SystemMessage
    HAS_LANGCHAIN_OLLAMA = True
except ImportError:
    ChatOllama = None
    HumanMessage = None
    SystemMessage = None
    HAS_LANGCHAIN_OLLAMA = False

# 食材別名對照，支援更自然的口語提問
FOOD_ALIASES: Dict[str, List[str]] = {
    "beef": ["牛肉", "牛排", "牛丼", "牛五花", "紅肉"],
    "lamb": ["羊肉", "羊排", "羊肉爐"],
    "pork": ["豬肉", "排骨", "控肉", "三層肉", "培根", "貢丸"],
    "chicken": ["雞肉", "雞胸", "雞腿", "鹹水雞", "炸雞"],
    "fish": ["魚肉", "鯖魚", "吳郭魚", "鮭魚", "海鮮", "魚排"],
    "rice": ["白米飯", "白飯", "米飯", "飯"],
    "noodles": ["麵條", "義大利麵", "麵", "冬粉", "烏龍麵"],
    "bread": ["吐司", "麵包", "饅頭", "貝果"],
    "sweet_potato": ["地瓜", "番薯", "馬鈴薯", "薯條"],
    "oats": ["燕麥", "五穀", "雜糧", "糙米"],
    "leafy_veg": ["葉菜", "高麗菜", "青江菜", "青菜", "蔬菜", "沙拉", "生菜"],
    "tomato": ["番茄", "瓜果", "小黃瓜", "玉米"],
    "banana": ["香蕉", "芭樂", "水果", "蘋果"],
    "mushroom": ["菇類", "杏鮑菇", "金針菇", "香菇", "鴻喜菇"],
    "cheese": ["起司", "乳酪", "芝士", "起士"],
    "milk": ["鮮乳", "牛奶", "鮮奶", "優格", "乳製品"],
    "egg": ["雞蛋", "茶葉蛋", "水煮蛋", "荷包蛋", "蛋"],
    "tofu": ["板豆腐", "豆腐", "豆干", "豆包", "豆製品"],
    "soymilk": ["豆漿", "無糖豆漿", "毛豆"],
}

DINING_OUT_GUIDE = [
    (["牛肉麵", "牛丼", "牛排"], "一碗牛肉麵碳排約 3.8–4.5 kg CO₂e（紅肉佔比極高）。若想減碳又省錢，建議改點陽春麵／麻醬麵＋滷蛋＋豆干＋燙青菜，碳排可降到約 0.65 kg（直接達標低碳餐 +15 分）！"),
    (["火鍋", "涮涮鍋", "小火鍋"], "火鍋減碳秘訣：湯底選昆布／番茄（避開起司牛奶鍋），主餐改選雞肉、魚片或豆腐菇類盤（約 0.9–1.3 kg），比牛肉鍋（4.5+ kg）少排超過 3 kg CO₂e！"),
    (["便當", "排骨", "雞腿", "控肉", "自助餐"], "便當點餐建議：排骨／控肉便當約 1.5–1.9 kg；若改選「半飯或地瓜＋板豆腐／蒸蛋＋三樣在地葉菜＋少量雞肉或魚」，就能控制在 0.7–0.9 kg，既飽足又容易達標低碳餐！"),
    (["漢堡", "速食", "麥當勞", "肯德基", "炸雞", "鹽酥雞"], "速食牛肉漢堡套餐碳排常達 2.8–3.5 kg；改選嫩煎雞腿堡、蛋吐司、烤雞或生菜沙拉，並把飲料從鮮奶茶換成無糖紅茶／無糖豆漿，可瞬間減少一半以上碳排。"),
    (["義大利麵", "燉飯", "焗烤", "披薩", "pizza"], "義式料理最大碳排來源是「牛肉＋大量起司白醬」（可達 3.0+ kg）。改點清炒蒜香菇類、番茄雞肉或野菇義大利麵且不加焗烤，碳排約 0.7–1.1 kg！"),
    (["奶茶", "珍奶", "手搖", "咖啡", "拿鐵", "飲料"], "乳製品碳排高於植物奶：一杯大杯鮮奶茶／拿鐵約 0.6–0.9 kg CO₂e；改喝無糖原茶、黑咖啡或換燕麥奶／無糖豆漿（約 0.1–0.25 kg），每天一杯一年就能省下超過 150 kg CO₂e！"),
    (["滷味", "關東煮", "鹹水雞"], "滷味與關東煮超適合搭出低碳餐！推薦「高麗菜＋金針菇／杏鮑菇＋板豆腐／豆干＋冬粉或科學麵＋茶葉蛋」，總碳排大約落在 0.45–0.70 kg CO₂e，輕鬆拿到 +15 成長值！"),
]


def _load_knowledge_chunks() -> List[Dict[str, str]]:
    kb_path = DATA_DIR / "sdg_knowledge.md"
    if not kb_path.exists():
        return []
    text = kb_path.read_text(encoding="utf-8")
    sections = re.split(r"\n(?=##+ )", text)
    chunks: List[Dict[str, str]] = []
    for sec in sections:
        cleaned = sec.strip()
        if not cleaned:
            continue
        first_line = cleaned.splitlines()[0].lstrip("# ").strip()
        chunks.append({"title": first_line, "content": cleaned})
    return chunks


def _retrieve_relevant_context(question: str, top_k: int = 3) -> Tuple[str, List[str], List[Dict[str, str]]]:
    chunks = _load_knowledge_chunks()
    q_lower = question.lower()
    tokens = set(re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]{2}", q_lower))
    domain_keywords = [
        "sdg", "sdg2", "sdg3", "sdg12", "sdg13", "飢餓", "氣候", "健康", "消費",
        "牛肉", "羊肉", "豬肉", "雞肉", "豆腐", "豆漿", "地瓜", "蔬果", "碳排",
        "i珍食", "友善食光", "7-11", "全家", "靜宜", "沙鹿", "晚餐", "午餐", "早餐",
        "宵夜", "健身", "素食", "省錢", "樹苗", "森林", "打卡", "火鍋", "便當", "奶茶",
    ]
    for kw in domain_keywords:
        if kw in q_lower:
            tokens.add(kw)

    scored = []
    for ch in chunks:
        haystack = (ch["title"] + " " + ch["content"]).lower()
        score = sum(2 if kw in ch["title"].lower() else 1 for kw in tokens if kw in haystack)
        scored.append((score, ch))

    scored.sort(key=lambda x: x[0], reverse=True)
    selected = [ch for score, ch in scored[:top_k] if score > 0] or chunks[:2]
    sources = [ch["title"] for ch in selected]
    rag_text = "\n\n".join(ch["content"] for ch in selected)
    return rag_text, sources, selected


def _build_live_user_context(user_id: int) -> str:
    stats = get_user_stats(user_id)
    logs = list_meal_logs(user_id, limit=10)
    analytics = build_dashboard_analytics(logs, stats["eco_points"], stats["rescue_count"], stats["rescued_today"])
    spots = load_spots("全部")
    active_spots = [s["name"] for s in spots if s.get("is_active")][:5]
    live_deals = [m for m in list_chat_messages(limit=20) if not m.get("sold_out")][:3]

    deals_text = "\n".join(
        f"- {m['spot_name']}（{m['item_category']}·{m['stock_level']}）：{m['message']}"
        for m in live_deals
    ) or "- 目前尚無最新回報"

    foods_brief = "、".join(f"{f['name']}({f['co2e_per_100g']})" for f in load_foods())
    forest = analytics["forest"]

    return (
        f"【即時系統狀態】\n"
        f"- 今日累積碳排：{analytics['todayCo2e']:.3f} / {analytics['dailyBudget']} kg CO₂e（歷史累計 {analytics['historyTotalCo2e']:.3f} kg）\n"
        f"- 永續森林：已種成 {forest['treesGrown']} 棵樹（稱號：{forest['rankTitle']}），本棵進度 {forest['currentTreePoints']}/100，總計 {forest['totalPoints']} 點\n"
        f"- 今日打卡：{'已完成' if stats['rescued_today'] else '尚未打卡'}（累計 {stats['rescue_count']} 次）\n"
        f"- 目前優惠中門市範例：{'、'.join(active_spots) if active_spots else '非主要折扣尖峰'}\n"
        f"- 即期品回報板最新有貨情報：\n{deals_text}\n"
        f"- 食材係數 (kg CO₂e/100g)：{foods_brief}"
    )


_OLLAMA_CACHE = {"checked_at": 0.0, "online": False}


def check_ollama_available() -> bool:
    now = time.monotonic()
    if now - _OLLAMA_CACHE["checked_at"] < 30.0:
        return bool(_OLLAMA_CACHE["online"])
    try:
        req = url_request.Request(f"{Config.OLLAMA_BASE_URL}/api/tags", method="GET")
        with url_request.urlopen(req, timeout=1.0) as resp:
            online = resp.status == 200
    except Exception:
        online = False
    _OLLAMA_CACHE["checked_at"] = now
    _OLLAMA_CACHE["online"] = online
    return online


def get_ai_status() -> Dict[str, Any]:
    ollama_online = check_ollama_available()
    if ollama_online and HAS_LANGCHAIN_OLLAMA:
        mode = "langchain-ollama"
        label = f"LangChain + Ollama ({Config.OLLAMA_MODEL})"
    elif ollama_online:
        mode = "ollama-api"
        label = f"Ollama 本地 LLM ({Config.OLLAMA_MODEL})"
    else:
        mode = "offline-rag"
        label = "智慧 RAG 知識庫引擎"

    return {
        "mode": mode,
        "label": label,
        "ollamaOnline": ollama_online,
        "langchainInstalled": HAS_LANGCHAIN_OLLAMA,
        "model": Config.OLLAMA_MODEL,
    }


def _ask_via_langchain_ollama(system_prompt: str, user_prompt: str) -> str:
    llm = ChatOllama(
        model=Config.OLLAMA_MODEL,
        base_url=Config.OLLAMA_BASE_URL,
        temperature=0.4,
    )
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ])
    return str(response.content).strip()


def _ask_via_ollama_rest(system_prompt: str, user_prompt: str) -> str:
    payload = json.dumps({
        "model": Config.OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }).encode("utf-8")

    req = url_request.Request(
        f"{Config.OLLAMA_BASE_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with url_request.urlopen(req, timeout=Config.OLLAMA_TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return str(data.get("message", {}).get("content", "")).strip()


def _match_foods_in_text(question: str, foods: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    q_lower = question.lower()
    matched = []
    seen = set()
    for f in foods:
        fid = f["id"]
        aliases = FOOD_ALIASES.get(fid, [f["name"].split("（")[0]])
        if any(a in question for a in aliases) or fid in q_lower:
            if fid not in seen:
                seen.add(fid)
                matched.append(f)
    return matched


def _try_inline_gram_calculation(question: str, foods: List[Dict[str, Any]]) -> str | None:
    """解析類似「200g 牛肉加 150g 白飯碳排多少」或「牛肉 150 克」的即時試算"""
    found_pairs: List[Tuple[Dict[str, Any], float]] = []
    used_ids = set()

    for f in foods:
        aliases = sorted(FOOD_ALIASES.get(f["id"], [f["name"].split("（")[0]]), key=len, reverse=True)
        pattern_names = "|".join(re.escape(a) for a in aliases)
        # 支援「200g牛肉」「200克 牛肉」「牛肉200g」「牛肉 200 克」
        m1 = re.search(rf"(\d+(?:\.\d+)?)\s*(?:g|G|克|公克)\s*(?:的)?(?:{pattern_names})", question)
        m2 = re.search(rf"(?:{pattern_names})\s*(\d+(?:\.\d+)?)\s*(?:g|G|克|公克)", question)
        match = m1 or m2
        if match and f["id"] not in used_ids:
            grams = float(match.group(1))
            if 0 < grams <= 5000:
                used_ids.add(f["id"])
                found_pairs.append((f, grams))

    if not found_pairs:
        return None

    total = 0.0
    lines = ["已為您即時試算這組搭配的碳排放量："]
    for f, g in found_pairs:
        co2 = round((g / 100.0) * float(f["co2e_per_100g"]), 3)
        total = round(total + co2, 3)
        lines.append(f"• {f['name']} {g:g}g：{co2:.3f} kg CO₂e")

    km = total / 0.21
    if total <= 0.8:
        verdict = "屬於【低碳餐（≤ 0.8 kg）】，存檔可獲得 +15 樹苗成長值！"
    elif total <= 1.8:
        verdict = "屬於【中碳餐（0.81–1.8 kg）】，不計入樹苗加分；減少肉量或換豆腐即可變低碳餐。"
    else:
        verdict = "屬於【高碳餐（＞ 1.8 kg）】，不計入樹苗加分；強烈建議將紅肉替換為植物性蛋白或禽肉。"

    lines.append(f"合計：**{total:.3f} kg CO₂e**（約等同開車 {km:.1f} 公里）— {verdict}")
    return "\n".join(lines)


def _build_offline_rag_reply(question: str, user_id: int, sources: List[str], selected_chunks: List[Dict[str, str]]) -> str:
    q = question.strip()
    q_lower = q.lower()
    stats = get_user_stats(user_id)
    logs = list_meal_logs(user_id, limit=100)
    analytics = build_dashboard_analytics(logs, stats["eco_points"], stats["rescue_count"], stats["rescued_today"])
    foods = load_foods()
    spots = load_spots("全部")
    forest = analytics["forest"]

    # 1. 即時克數試算（只要問題裡帶食材＋克數，優先精準計算！）
    calc_reply = _try_inline_gram_calculation(q, foods)
    if calc_reply:
        return calc_reply

    # 2. 靜宜校內有沒有 7-11 的常見疑問
    if "靜宜" in q and ("7-11" in q_lower or "7-eleven" in q_lower or "校內" in q):
        return (
            "靜宜大學校內目前僅有 **全家 沙鹿靜宜店（至善樓）**，校內並沒有 7-ELEVEN 喔！\n"
            "• 離校門最近的 7-ELEVEN：中棲門市（台灣大道七段 259 號）、北勢東門市（北勢東路 507 之 8 號）、鹿維門市（北勢東路 330 號）與靜大門市（晉文路 45 號）。\n"
            "• 校外的「7-ELEVEN 靜宜門市」位於鎮南路二段 293 號。您可至「惜食地圖」直接點選導航！"
        )

    # 3. 查詢同學最新回報的即時即期品庫存
    if any(k in q for k in ("情報", "庫存", "還有貨", "剛回報", "架上", "誰回報", "打折便當")):
        live_deals = [m for m in list_chat_messages(limit=30) if not m.get("sold_out")]
        if live_deals:
            lines = [f"目前即期品回報板共有 {len(live_deals)} 則尚有庫存的最新消息："]
            for m in live_deals[:4]:
                lines.append(
                    f"• {m['spot_name']}【{m['item_category']}｜{m['stock_level']}】：{m['message']}（👍 {m['confirm_count']} 人確認）"
                )
            lines.append("建議前往「即時情報」分頁直接點選導航出發！")
            return "\n".join(lines)
        return "目前回報板暫時沒有標記為尚有庫存的新情報；您可以先到「惜食地圖」查看正處於折扣時段的沙鹿門市，買完順手回報還能拿 +10 樹苗成長值！"

    # 4. 查詢沙鹿特定路名或分區的超商門市
    shalu_areas = ["光華", "北勢", "鎮南", "中山", "鹿寮", "沙田", "車站", "清泉", "中清", "向上", "屏西", "正英", "興安", "成功東", "台灣大道", "弘光", "晉文", "自強"]
    matched_area_kw = [kw for kw in shalu_areas if kw in q]
    if matched_area_kw:
        kw = matched_area_kw[0]
        hits = [s for s in spots if kw in s["name"] or kw in s.get("address", "") or kw in s.get("area", "")]
        if hits:
            lines = [f"沙鹿「{kw}」周邊共找到 {len(hits)} 間超商門市："]
            for s in hits[:6]:
                lines.append(f"• {s['name']}（{s['type']} {s['discount_rate']}）— {s['address']}｜{s['status_label']}")
            if len(hits) > 6:
                lines.append(f"（其餘 {len(hits) - 6} 間可於「惜食地圖」搜尋「{kw}」檢視完整清單）")
            return "\n".join(lines)

    # 5. 碳排排行榜（最高／最低／完整列表）
    if any(k in q for k in ("最高", "最低", "排行", "前幾名", "所有食材", "全部食材", "係數表")):
        if "最高" in q:
            top = sorted(foods, key=lambda x: x["co2e_per_100g"], reverse=True)[:5]
            lines = ["系統中碳排最高的 5 種食材（每 100g）："]
            for idx, f in enumerate(top, 1):
                lines.append(f"{idx}. {f['name']}：{f['co2e_per_100g']:.2f} kg CO₂e（建議改吃：{f['alt']}）")
            return "\n".join(lines)
        if "最低" in q or "最推薦" in q:
            low = sorted(foods, key=lambda x: x["co2e_per_100g"])[:6]
            lines = ["系統中最低碳的 6 種食材（每 100g）："]
            for idx, f in enumerate(low, 1):
                lines.append(f"{idx}. {f['name']}：{f['co2e_per_100g']:.2f} kg CO₂e（{f['category']}）")
            return "\n".join(lines)
        lines = ["系統收錄的 19 項食材碳排係數（kg CO₂e / 100g）："]
        for f in foods:
            lines.append(f"• {f['name']}：{f['co2e_per_100g']:.2f}（{f['category']}）")
        return "\n".join(lines)

    # 6. 多種食材對比或單項查詢
    matched_foods = _match_foods_in_text(q, foods)
    if matched_foods:
        if len(matched_foods) >= 2:
            ordered = sorted(matched_foods, key=lambda x: x["co2e_per_100g"], reverse=True)
            high_f, low_f = ordered[0], ordered[-1]
            ratio = high_f["co2e_per_100g"] / max(low_f["co2e_per_100g"], 0.01)
            lines = ["食材碳排比較結果（每 100g）："]
            for f in ordered[:4]:
                lines.append(f"• {f['name']}：{f['co2e_per_100g']:.2f} kg CO₂e（{f['category']}）")
            lines.append(
                f"📊 結論：{high_f['name']}的碳排約為{low_f['name']}的 **{ratio:.1f} 倍**！每替換 100g 可直接減碳 {high_f['co2e_per_100g'] - low_f['co2e_per_100g']:.2f} kg CO₂e。"
            )
            return "\n".join(lines)
        f = matched_foods[0]
        lv = "高碳排" if f["co2e_per_100g"] >= 1.0 else ("中碳排" if f["co2e_per_100g"] >= 0.4 else "低碳排")
        return (
            f"【{f['name']}】（{f['category']}）\n"
            f"• 每 100g 碳排：**{f['co2e_per_100g']:.2f} kg CO₂e**（{lv}）\n"
            f"• 低碳替代建議：{f['alt']}\n"
            f"• 提示：您也可以直接問我「吃 150g {f['name'].split('（')[0]} 配 150g 白飯碳排多少？」讓我幫您即時試算！"
        )

    # 7. 台灣常見外食建議
    for keywords, advice in DINING_OUT_GUIDE:
        if any(kw in q_lower for kw in keywords):
            return advice

    # 8. 永續森林／小樹苗／加分規則／為什麼中碳不加分
    if any(k in q for k in ("樹", "森林", "加分", "成長值", "積分", "稱號", "任務", "中碳", "高碳")):
        return (
            f"🌱 您的永續森林現況：已種成 **{forest['treesGrown']} 棵樹**（稱號：{forest['rankTitle']}），目前這棵進度 {forest['currentTreePoints']}/100（再 {forest['remainingForNext']} 點種成下一棵）。\n"
            "如何累積成長值（每滿 100 點種成 1 棵樹，可無限循環）：\n"
            "• 每日惜食打卡：+25（每日限一次，隔日 00:00 重置）\n"
            "• 記錄低碳餐（≤ 0.8 kg CO₂e）：+15（中碳與高碳餐點不加分，藉此鼓勵實際減碳！）\n"
            "• 回報超商即期品庫存情報：+10"
        )

    # 9. 個人飲食紀錄與數據分析
    if any(k in q for k in ("我的紀錄", "今天吃", "歷史", "總碳排", "分析", "均衡", "超標", "我的數據", "統計")):
        cat_totals = analytics["categoryTotals"]
        top_cat = max(cat_totals.items(), key=lambda x: x[1])
        top_cat_note = f"目前累積碳排最高的類別是「{top_cat[0]}」（{top_cat[1]:.2f} kg）。" if top_cat[1] > 0 else "目前尚未有飲食紀錄，歡迎先記下一餐！"
        return (
            f"📊 您的個人永續飲食報告：\n"
            f"• 今日碳排：**{analytics['todayCo2e']:.3f} / {analytics['dailyBudget']} kg CO₂e**\n"
            f"• 歷史累計：{len(logs)} 筆紀錄，總碳排 {analytics['historyTotalCo2e']:.3f} kg CO₂e\n"
            f"• 今日營養均衡度：**{analytics['sdgImpact']['sdg3BalanceScore']} / 100**（SDG 3）\n"
            f"• {top_cat_note}\n"
            f"• 累計惜食與減碳已相當於減少汽車行駛 **{analytics['sdgImpact']['sdg13CarKmSaved']} 公里**！"
        )

    # 10. 健身 / 素食 / 早餐 / 宵夜 / 省錢 / 晚餐推薦
    if any(k in q for k in ("健身", "增肌", "減脂", "高蛋白", "蛋白質")):
        return (
            "💪 健身增肌＋低碳高蛋白推薦（總碳排僅約 0.65 kg，可拿 +15 成長值）：\n"
            "• 方案 A（植物蛋白滿分）：板豆腐 150g + 無糖豆漿 300g + 毛豆 80g + 烤地瓜 150g（約 0.56 kg）\n"
            "• 方案 B（超商健身組）：茶葉蛋 2 顆 + 無糖豆漿 300g + 雞胸肉 70g + 生菜沙拉（約 0.78 kg）\n"
            "盡量用雞胸、毛豆、豆腐取代牛排，蛋白質量一樣高但碳排少 75%！"
        )

    if any(k in q for k in ("素食", "蔬食", "吃素", "不吃肉")):
        return (
            "🥗 蔬食／素食均衡低碳菜單（約 0.45–0.65 kg CO₂e）：\n"
            "• 主食：地瓜 150g 或燕麥五穀飯 150g\n"
            "• 蛋白質：板豆腐／滷豆干 120g ＋ 無糖豆漿 250g（補足植物蛋白）\n"
            "• 蔬果：兩樣當季葉菜 150g ＋ 菇類（杏鮑菇／金針菇）80g\n"
            "既能讓 SDG 3 均衡度拉高，又能輕鬆達標低碳餐！"
        )

    if any(k in q for k in ("早餐", "早點")):
        return (
            "☀️ 低碳早餐推薦（皆 ≤ 0.60 kg，輕鬆達標 +15 成長值）：\n"
            "• 超商組：烤地瓜 150g + 無糖豆漿 300g + 茶葉蛋 1 顆（約 0.52 kg）\n"
            "• 早餐店組：蔬菜蛋餅或全麥吐司夾蛋 + 無糖豆漿（約 0.48 kg，避開培根／牛肉漢堡與鮮奶茶）"
        )

    if any(k in q for k in ("宵夜", "點心", "餓")):
        return (
            "🌙 沙鹿大學生低碳宵夜推薦：\n"
            "• 20:00 後先看「即時情報」搶北勢東路 7-11 65 折 i珍食（飯糰、涼麵或關東煮蔬菜）\n"
            "• 或選毛豆＋茶葉蛋＋無糖豆漿／滷味燙青菜配豆干，總碳排約 0.35–0.55 kg，不怕發胖也不超標！"
        )

    if any(k in q for k in ("晚餐", "午餐", "吃什麼", "省錢", "月底", "推薦", "菜單")):
        today_co2 = analytics["todayCo2e"]
        budget = analytics["dailyBudget"]
        remain = round(max(0.0, budget - today_co2), 3)
        return (
            f"您今日已累積 {today_co2:.3f} kg CO₂e（距離上限 {budget:.1f} kg 還剩 {remain:.3f} kg）：\n"
            "• 省錢惜食方案：17:00 先搶全家友善食光（7折），20:00 搶 7-11 i珍食（65折）\n"
            "• 低碳飽足組合（約 0.62 kg，可拿 +15 分）：白米飯 150g + 板豆腐 100g + 葉菜 150g + 菇類 80g + 芭樂\n"
            "• 換換口味：清炒野菇麵條或自助餐豆蛋雙菜配魚肉，美味又友善地球！"
        )

    # 11. 超商惜食時段 / 規則
    if any(k in q_lower for k in ("超商", "i珍食", "友善", "7-11", "全家", "便宜", "剩食", "即期", "幾點", "幾折")):
        active_spots = [s for s in spots if s.get("is_active")]
        active_text = (
            f"目前正處於折扣時段！沙鹿全區有 {len(active_spots)} 間門市優惠中（如 {active_spots[0]['name']}、{active_spots[1]['name']}）。"
            if len(active_spots) >= 2
            else "目前非主要折扣尖峰，可留意下一個時段開始時間。"
        )
        return (
            f"{active_text}\n"
            "• 7-ELEVEN i珍食：10:00–17:00 及 20:00–03:00（到期前 8 小時享 **65 折**）\n"
            "• 全家友善食光：17:00–24:00（到期前 7 小時享 **7 折**，傍晚比 7-11 早 3 小時開始！）\n"
            "您可以在「惜食地圖」依沙鹿分區篩選所有 46+ 間門市並直接 Google 導航。"
        )

    # 12. 氣候原理 / 換算知識
    if any(k in q for k in ("為什麼", "原理", "甲烷", "開車", "公里", "吸碳", "氣候", "暖化", "浪費")):
        return (
            "🌍 飲食與氣候行動小知識（SDG 13）：\n"
            "• 牛肉、羊肉屬於反芻動物，消化會排放大量甲烷（暖化效應為 CO₂ 的 28 倍以上），加上飼料種植與牧地開發，每 100g 牛肉碳排達 2.70 kg，是豆製品的 13 倍以上。\n"
            "• 實用換算：減少 **1 kg CO₂e** ≈ 少開汽油車 **4.76 公里**；1 棵成熟樹一年約吸碳 **12 kg CO₂e**。\n"
            "• 購買超商即期品避免食物報廢，同時省下栽種、冷鏈與掩埋焚化產生的隱形碳排！"
        )

    # 13. SDGs 專題知識
    if any(k in q_lower for k in ("sdg", "永續", "目標", "聯合國", "報告")):
        return (
            "本平台整合實踐 4 項聯合國永續發展目標（SDGs）：\n"
            "• **SDG 2 消除飢餓**：沙鹿全區 46+ 間超商惜食地圖與即期品庫存回報板，減少浪費並省餐費。\n"
            "• **SDG 12 負責任消費**：三餐碳足跡量化、高碳替代建議與 CSV 歷史追蹤。\n"
            "• **SDG 13 氣候行動**：每日 3.0 kg 碳預算、7 日趨勢圖、僅低碳餐加分的循環種樹激勵與減駕里程換算。\n"
            "• **SDG 3 良好健康**：五類別雷達圖與營養均衡度分析，鼓勵蔬果與植物性蛋白。"
        )

    # 14. 通用 RAG 檢索摘要回應（不設限死板問句，直接根據最相關知識段回答！）
    best_chunk = selected_chunks[0]["content"] if selected_chunks else ""
    clean_lines = [ln.lstrip("#- ").strip() for ln in best_chunk.splitlines() if ln.strip() and not ln.startswith("#")]
    snippet = "\n".join(f"• {ln}" for ln in clean_lines[:4])
    return (
        f"根據知識庫與系統即時資料整理重點如下：\n{snippet}\n\n"
        f"（您也可以直接輸入具體食材克數如「150g 豬肉配 200g 白飯多少碳排」、詢問沙鹿某路段超商、外食點餐技巧或您的個人紀錄分析！）"
    )


def ask_eco_advisor(question: str, user_id: int) -> Dict[str, Any]:
    clean_q = (question or "").strip()
    if not clean_q:
        return {
            "reply": "請輸入您想詢問的任何低碳飲食、食材克數試算、外食搭配、沙鹿超商或 SDGs 問題！",
            "mode": "validation",
            "sources": [],
        }

    rag_context, sources, selected_chunks = _retrieve_relevant_context(clean_q)
    user_context = _build_live_user_context(user_id)

    system_prompt = (
        "你是「沙鹿全區食物碳足跡與剩食地圖」的專業 AI 永續飲食顧問。"
        "請一律使用繁體中文、自然且具實用性地回答（適度條列，控制在 280 字內），"
        "優先運用以下檢索到的 RAG 知識庫與即時資料庫數據回答，切勿捏造不存在的門市（注意靜宜校內只有全家，沒有 7-11）。\n\n"
        f"【RAG 檢索知識】\n{rag_context}\n\n{user_context}"
    )

    ollama_online = check_ollama_available()
    if ollama_online and HAS_LANGCHAIN_OLLAMA:
        try:
            reply = _ask_via_langchain_ollama(system_prompt, clean_q)
            if reply:
                return {"reply": reply, "mode": "langchain-ollama", "sources": sources}
        except Exception:
            pass

    if ollama_online:
        try:
            reply = _ask_via_ollama_rest(system_prompt, clean_q)
            if reply:
                return {"reply": reply, "mode": "ollama-api", "sources": sources}
        except (url_error.URLError, TimeoutError, ValueError, OSError):
            pass

    reply = _build_offline_rag_reply(clean_q, user_id, sources, selected_chunks)
    return {"reply": reply, "mode": "offline-rag", "sources": sources}
