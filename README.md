# 碳尋食光：惜食減碳筆記（沙鹿全區永續飲食與惜食地圖）

> 動態網頁設計期末專題｜減碳追蹤小組  
> 對應聯合國永續發展目標：**SDG 2 消除飢餓** × **SDG 3 良好健康與福祉** × **SDG 12 負責任消費與生產** × **SDG 13 氣候行動**

---

## 一、專案特色與課程技術整合

| 功能模組 | 對應課程技術 | 對應 SDGs |
| --- | --- | --- |
| **Google Maps 惜食地圖** | Google Maps JS API / Places API（未設定 Key 時自動切換內嵌互動模式）＋即時優惠時段判斷 | SDG 2、SDG 12 |
| **即時惜食情報室** | Flask-SocketIO WebSocket 雙向即時廣播、在線人數統計與跨視窗狀態同步（ch5） | SDG 2、SDG 12 |
| **雙資料庫架構** | SQLite / PostgreSQL（三餐紀錄與減碳值）＋ MongoDB / jsonDB（即時聊天情報，ch6） | 全系統持久化 |
| **三餐碳排計算＆歷史表** | RESTful API、即時碳排試算、常見學生餐點一鍵套用、CSV 報表匯出 | SDG 12、SDG 13 |
| **SDG 儀表板＆小樹苗** | Chart.js 五類別雷達圖、近 7 日碳排趨勢圖、動態 SVG 小樹苗成長、4 大 SDG 成果卡 | SDG 3、SDG 13 |
| **AI 低碳惜食顧問** | LangChain + Ollama 本地 LLM 結合 RAG 知識檢索（無 Ollama 時自動啟用離線 RAG 備援，ch7 & ch8） | SDG 2、3、12、13 |
| **MVC 分層與文件** | Flask Blueprint（`models/`、`services/`、`routes/`、`templates/`、`static/`）＋ Markdown 規格文件（ch2、ch10） | 軟體工程規範 |

---

## 二、專案目錄結構

```text
food carbon_map/
├── app.py                  # Flask + SocketIO 啟動入口
├── config.py               # 環境設定與 .env 載入器
├── extensions.py           # SocketIO 擴充物件管理
├── requirements.txt        # Python 套件清單
├── .env.example            # 環境變數設定範本
├── docs/
│   ├── SPEC.md             # 系統規格書（Spec Driven Development）
│   └── API_SPEC.md         # REST API & WebSocket 事件規格（API First）
├── models/                 # 【M】資料存取層（SQLite/PostgreSQL、MongoDB/jsonDB）
├── services/               # 商業邏輯與 AI RAG 服務層
├── routes/                 # 【C】Flask Blueprint 與 WebSocket 事件
├── data/                   # 食材係數、靜宜／沙鹿超商座標、RAG 知識庫、jsonDB
├── templates/              # 【V】Jinja2 模板繼承與 partials 元件
└── static/
    ├── css/                # variables.css, base.css, layout.css, components.css
    └── js/                 # utils, api, map, charts, calculator, realtime, ai_chat, main
```

---

## 三、快速啟動步驟

```powershell
# 1. 複製設定範本（選填 Google Maps API Key、MongoDB、Ollama）
copy .env.example .env

# 2. 安裝相依套件（若已安裝 flask 與 flask-socketio 可直接啟動）
pip install -r requirements.txt

# 3. 啟動伺服器
python app.py
```

開啟瀏覽器前往：`http://127.0.0.1:5000`
