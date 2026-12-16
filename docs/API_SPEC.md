# API First 規格文件（RESTful API & WebSocket Events）

## 一、RESTful API 規格

### 1. 取得食材清單與快捷範本
- **Endpoint**: `GET /api/foods`
- **Response (`200 OK`)**:
```json
{
  "foods": [
    { "id": "beef", "name": "牛肉", "category": "肉類", "co2e_per_100g": 2.7, "alt": "板豆腐、毛豆或雞胸肉" }
  ],
  "presets": [
    { "id": "low_carbon_conv", "name": "超商低碳省錢餐", "tag": "低碳推薦", "items": [] }
  ]
}
```

### 2. 取得每日永續建議
- **Endpoint**: `GET /api/daily-tip?index={0..4}`
- **Response (`200 OK`)**: 回傳 `index`, `total`, `tip`（含 `title`, `detail`, `action`, `sdg`）。

### 3. 取得全站狀態與 SDG 分析儀表板資料
- **Endpoint**: `GET /api/state`
- **Response (`200 OK`)**: 回傳 `ecoPoints`, `rescueCount`, `mealLogs`, `analytics`（今日碳排、預算比例、五類合計、7 日趨勢、`sdgImpact`）, `dbMode`, `nosqlMode`。

### 4. 計算並儲存三餐碳排紀錄
- **Endpoint**: `POST /api/calculate`
- **Request Body**:
```json
{
  "mealType": "午餐",
  "datetime": "2026-12-17 12:15:00",
  "items": [{ "id": "rice", "grams": 150 }, { "id": "tofu", "grams": 100 }]
}
```
- **Response (`200 OK`)**: 回傳 `id`, `total_co2e`, `details`, `suggestions`；驗證失敗回傳 `400 Bad Request`。

### 5. 惜食打卡
- **Endpoint**: `POST /api/rescue`
- **效果**: `eco_points + 25`, `rescue_count + 1`，並透過 WebSocket 廣播 `state_updated`。

### 6. 刪除單筆／清空全部三餐紀錄
- `DELETE /api/logs/<int:log_id>`：刪除單筆（不存在回傳 `404`）
- `DELETE /api/logs`：清空所有紀錄

### 7. 取得靜宜／沙鹿超商惜食據點
- **Endpoint**: `GET /api/spots?type={全部|i珍食|友善食光}`
- **Response (`200 OK`)**: 回傳含即時優惠狀態（`is_active`, `status_label`）與 `google_maps_url` 的據點陣列。

### 8. 即時惜食情報室歷史／發送（REST 備援）
- `GET /api/chat/messages`：取得最近 50 則情報與目前 `nosqlMode`
- `POST /api/chat/messages`：寫入並廣播新情報（`201 Created`）

### 9. AI 低碳惜食顧問（RAG）
- `GET /api/ai/status`：查詢目前 AI 引擎模式（`langchain-ollama` / `ollama-api` / `offline-rag`）
- `POST /api/ai/chat`：傳入 `{ "question": "..." }`，回傳 `{ "reply": "...", "mode": "...", "sources": [...] }`

---

## 二、WebSocket 事件規格（Flask-SocketIO）

| 方向 | 事件名稱 | Payload 說明 |
| --- | --- | --- |
| Server → Client | `online_count` | `{ "count": 2 }` 即時在線人數 |
| Server → Client | `chat_history` | `{ "messages": [...], "nosqlMode": "jsonDB" }` 連線時同步歷史情報 |
| Client → Server | `send_chat_message` | `{ "nickname", "spot_name", "spot_type", "message" }` 送出即時門市情報 |
| Server → Client | `new_chat_message` | 廣播最新一則情報物件至所有在線分頁 |
| Server → Client | `state_updated` | `{ "reason", "ecoPoints", "rescueCount" }` 通知所有分頁即時同步小樹苗與紀錄 |
