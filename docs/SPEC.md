# 系統需求與規格書（SPEC Driven Development）

## 1. 專案目標
打造專為靜宜大學與沙鹿周邊學生設計的「食物碳足跡與剩食地圖」動態網頁系統，整合即時惜食據點導航、三餐飲食碳足跡量化、社群即時剩食情報與 AI 永續飲食顧問，具體實踐至少三項（實際涵蓋四項）聯合國永續發展目標（SDGs）。

## 2. SDGs 對應矩陣
- **SDG 2（消除飢餓）**：標示 7-ELEVEN i珍食（65 折）與全家友善食光（7 折）門市與即時優惠狀態，透過 WebSocket 即時分享架上即期品，減少可食糧食報廢。
- **SDG 12（負責任消費與生產）**：記錄每日三餐食材與克數，提供高碳食材替代建議與 CSV 匯出功能，強化消費意識。
- **SDG 13（氣候行動）**：設定個人每日碳預算（預設 3.0 kg CO₂e），繪製近 7 日碳排趨勢圖，並將減碳行動換算為汽車減駕公里數與樹木吸碳天數。
- **SDG 3（良好健康與福祉）**：透過五類別食材雷達圖計算當日飲食均衡度分數，提醒補充當季蔬果與植物性蛋白。

## 3. 系統架構（MVC + Services）
- **Model (`models/`)**：
  - `db.py` & `meal_model.py`：管理 `meal_logs` 與 `user_stats`，支援 SQLite（預設）與 PostgreSQL（設定 `DATABASE_URL` 時）。
  - `chat_model.py`：管理即時惜食情報室訊息，優先連線 MongoDB（設定 `MONGODB_URI` 時），否則自動降級至 `data/chat_messages.json`（jsonDB）。
- **Service (`services/`)**：
  - `carbon_service.py`：碳排公式計算、高碳警示（≥ 1.0 kg CO₂e/100g）、SDG 統計與 7 日趨勢聚合。
  - `spot_service.py`：超商優惠時段即時狀態計算與 Google Maps 導航 URL 產生。
  - `ai_service.py`：檢索 `data/sdg_knowledge.md` 與即時資料庫狀態（RAG），優先透過 LangChain + Ollama 或 Ollama REST API 回覆，本機未啟動 Ollama 時自動降級為離線 RAG 知識庫回應。
- **Controller (`routes/`)**：
  - 以 Flask Blueprint 切分頁面、三餐 API、據點／情報 API、AI 顧問 API 與 WebSocket 事件。
- **View (`templates/` + `static/`)**：
  - Jinja2 模板繼承 `base.html` 並將各區塊拆為 `partials/`；CSS 與 JS 依職責獨立分檔。

## 4. 容錯與展示穩定性設計
1. 未填入 `GOOGLE_MAPS_API_KEY` 時，自動以 Google Maps 內嵌地圖呈現並支援點擊門市切換定位與導航；填入 Key 後自動啟用 Google Maps JS API 多標記＋Places 即時搜尋。
2. 未安裝／未啟動 MongoDB 時，自動使用 `jsonDB` 持久化聊天室訊息。
3. 未啟動 Ollama 時，AI 顧問自動切換為離線 RAG 知識引擎，確保課堂展示過程零當機。
