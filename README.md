# iPAS AI 應用規劃師（初級＋中級）考綱教科書

[![iPAS AI 初級與中級考綱教科書，116 年度備考版，五冊 v0.5.0](docs/banner.png)](https://github.com/zero2005x/ipasAI/releases/tag/v0.5.0)

[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/Content-CC%20BY--NC--SA%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
[![License: MIT](https://img.shields.io/badge/Code-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![v0.5.0 正式版](https://img.shields.io/badge/Release-v0.5.0-0F5C6E.svg)](https://github.com/zero2005x/ipasAI/releases/tag/v0.5.0)

**[線上閱讀與測驗](https://zero2005x.github.io/ipasAI/)　｜　[下載完整五冊 ZIP（42.2 MB）](https://github.com/zero2005x/ipasAI/releases/download/v0.5.0/ipasAI-v0.5.0-PDF.zip)　｜　[GitHub Release](https://github.com/zero2005x/ipasAI/releases/tag/v0.5.0)**

初級　[L11 PDF](https://github.com/zero2005x/ipasAI/releases/download/v0.5.0/L11_v0.5.0.pdf) · [L12 PDF](https://github.com/zero2005x/ipasAI/releases/download/v0.5.0/L12_v0.5.0.pdf)　｜　中級　[L21 PDF](https://github.com/zero2005x/ipasAI/releases/download/v0.5.0/L21_v0.5.0.pdf) · [L22 PDF](https://github.com/zero2005x/ipasAI/releases/download/v0.5.0/L22_v0.5.0.pdf) · [L23 PDF](https://github.com/zero2005x/ipasAI/releases/download/v0.5.0/L23_v0.5.0.pdf)

**v0.5.0｜116 年度備考版** 於 2026-12-31 正式發布。五冊 50 章，對應 49 個評鑑內容代碼，共 981 頁。內含 330 題原創模擬題、950 筆官方公告試題索引及 179 筆學習指引練習題對位。

本版以經濟部 iPAS [115.12 版評鑑內容範圍參考](https://ipd.nat.gov.tw/ipas/certification/AIAP/news/e37733dc98e846788374b32ed2bcdf26) 和 [116 年度簡章及中級科目抵免辦法](https://ipd.nat.gov.tw/ipas/certification/AIAP/news/02bea87fa0d648ee97b3a5df18e6b416) 為基準；116 年度各梯次日程、費用優惠、及格標準與新舊考綱對照詳見 [116 年度考試更新說明](docs/116年度考試更新說明.md)。命題方向供備考參考，實際考題不限於列舉項目。查核日為 2026-12-31。

### v0.5.0 改版內容

- 初級 L11 共 8 碼，原第 5 章資料隱私與安全保留為 L11102 專題。L12 更名為「生成式／代理式 AI 應用與規劃」，依新考綱安排研讀順序。章號、歷史試題 ID 及原有測驗 ID 保留。
- [新舊代碼對照](shared/scope_11512.tsv) 記錄每章主碼，跨章主題詳見 [L11 地圖](book/L11/v0.3/front/考綱地圖.md) 和 [L12 地圖](book/L12/v0.3/front/考綱地圖.md)。網站官方索引可輸入 L12203 查新碼，輸入「舊L12303」查舊碼。題目歸類由編者對位。
- [附錄 A.6～A.10](shared/book/apxA.md) 彙整六組政府實務文件及效力區別。新增 30 題含逐項解析、回讀節次的情境題，題號尾碼為 9xx。
- [驗收報告與接手說明](audit/v0.5.0-handoff.md) 記錄查核範圍、驗證結果與重建命令。五冊 PDF 可單獨下載，完整 ZIP 的 SHA-256 列在發行說明中。

## 全系列五冊總覽與雙軌閱讀

### 1. 線上互動教科書與模擬測驗（[線上直接閱讀](https://zero2005x.github.io/ipasAI/) · GitHub Pages）

`docs/index.html` 為純靜態、零執行期依賴的響應式網頁應用，支援：
- **全套五冊線上閱讀**：雙色系辨識（初級深學院靛藍／中級深海青）、深淺色切換、字級調整（`A-`/`A+`）、右側章節大綱與本機研讀進度追蹤。
- **互動模擬測驗引擎**：內建 **330 題** 原創情境題，支援「練習模式（即時解析）」與「計時模擬考模式（70 分門檻＋自動錯題本）」。
- **950 題官方公告試題雙向索引**：嚴守著作權不轉載原題幹，支援依場次（初級 `114-4`～`115-4`、中級 `114-2`／`115-1`／`115-2`）、科目與關鍵字反查官方答案、原卷頁次，並一鍵跳至對應教材節次。
- **官方免費學習資源直連**：首頁與附錄同步整合 [iPAS 官方學習資源頁](https://ipd.nat.gov.tw/ipas/certification/AIAP/learning-resources)、經濟部產發署《[製造業 AI 升級引擎](https://eii.nat.gov.tw/aimfg/ai_learning)》與《[中小企業網路大學校 AI 專區](https://www.smelearning.org.tw/classes_zone.php?zid=45)》。
- **全書離線搜尋**：支援快捷鍵 `/` 或 `Ctrl+K` 瞬時檢索五冊核心概念。

> **線上閱讀**：直接開啟 **[https://zero2005x.github.io/ipasAI/](https://zero2005x.github.io/ipasAI/)** 即可使用；**本地預覽**：於專案根目錄執行 `python -m http.server 8000 -d docs`，再以瀏覽器開啟 `http://localhost:8000/`。

### 2. A4 印刷級課本風 PDF（`tools/build_pdf.py`）

| 級別／冊別 | 考科代碼 | 科目與路線定位 | 章節數 | v0.5.0 PDF 頁數 | 官方公告試題對位 | 學習指引練習題對位 | 原創模擬題 |
|:---:|:---:|:---|:---:|:---:|:---:|:---:|:---:|
| **初級第 I 冊** | **L11** | 人工智慧基礎概論（75 分鐘／永久有效） | 9 章 | 198 頁 | 250 題（114-4～115-4） | 40 題（含勘誤更正） | 40 題 |
| **初級第 II 冊** | **L12** | 生成式／代理式 AI 應用與規劃（75 分鐘／永久有效） | 7 章 | 195 頁 | 250 題（114-4～115-4） | 29 題 | 47 題 |
| **中級第 I 冊** | **L21** | 人工智慧技術應用與規劃（90 分鐘／共通必考） | 9 章 | 189 頁 | 150 題（114-2、115-1、115-2） | 30 題 | 73 題 |
| **中級第 II 冊** | **L22** | 大數據處理分析與應用（90 分鐘／數據分析路線） | 13 章 | 204 頁 | 150 題（114-2、115-1、115-2） | 40 題 | 89 題（含程式判讀 30 題） |
| **中級第 III 冊** | **L23** | 機器學習技術與應用（90 分鐘／機器學習路線） | 12 章 | 195 頁 | 150 題（114-2、115-1、115-2） | 40 題 | 81 題（含程式判讀 24 題） |
| **全系列總計** | **5 冊** | **初級＋中級完整備考體系** | **50 章** | **981 頁** | **950 題（19 份全覆蓋）** | **179 題** | **330 題** |

> 在專案根目錄執行 `python -B tools/build_pdf.py --all`，PDF 會輸出至 `build/<VOL>/<VOL>_v0.5.0.pdf`。頁數依本次 Chrome 排版記錄，字型與列印引擎可能影響分頁。

## v0.5.0 閱讀與測驗畫面

[![116 年度備考版首頁，可下載五冊 ZIP 與單冊 PDF](docs/screenshots/sample-home.png)](https://zero2005x.github.io/ipasAI/)

| 章節閱讀 | 互動測驗 |
|---|---|
| ![L12 生成式與代理式 AI 教材內頁](docs/screenshots/sample-page.png) | ![L12 模擬測驗的題目與選項](docs/screenshots/sample-quiz.png) |

---

## 2026-12-27 著作權指引更新

- **納入智慧局《[生成式人工智慧著作權指引 1.0 版](https://www.tipo.gov.tw/tw/tipo1/891-105843.html)》（115.12.24 公告）**：新增 L21 7.1.12（訓練資料、RAG 與業者措施）與 L12 7.1.6（生成內容保護與使用者自保），補充 L11 第 3 章、L22 第 12 章、附錄 A 與法制時間軸，並新增 3 題自編模擬題。對位明細見[對位報告](audit/智慧局生成式AI著作權指引1.0版_對位報告_1151227.md)。
- **移除官方文件全文**：官方學習指引與中級公告試題的全文擷取不再收錄於專案，只保留官方答案與頁次。
- **修正著作權聲明並揭露 AI 協作**：見[授權條款與免責聲明](#授權條款與免責聲明)。

---

## v0.4.0 版本紀錄（2026-11-30）

本版收錄初級 L11、L12 與中級 L21、L22、L23，共五冊。115 年第二次中級公告試題共 150 題，已逐題對應至中級三冊的考綱章節。[版本標籤](https://github.com/zero2005x/ipasAI/tree/v0.4.0) · [試題對位報告](audit/115-2中級公告試題對位報告_1151130.md)

- **新增初級兩冊完整書稿（L11、L12）與 115-4 試題深度整合**：
  - 全數 100 題 **115 年第 4 次初級公告試題（115.11.07）** 皆已精準對位至對應三級章節，並補齊最新實務與法制考點：《人工智慧基本法》高風險標示警語、遞迴語言模型（RLM）、Model Collapse、Context Rot、MCP（Resources／Prompts／Tools 與共用 Server）、`SKILL.md` 排除條件、Vibe Coding、LLM-as-a-Judge、Agentic AI 風險分級、3 年平均年 TCO 試算、反事實公平性測試與間接提示注入防禦。
  - 中級三冊（L21、L22、L23）同步補齊上述 115-4 新興考點補丁與原創情境題。
- **新增 115 年第二次中級公告試題（115.11.14 考試、115.11.30 公告）對位**：三科共 150 題全數對位至三級章節，並新增 27 節考點補丁（另擴充 1 節），涵蓋 DPO 偏好對齊與長度偏誤、GQA／KV 快取、混合檢索與嵌入微調、Agent Skills 檔案分工與命名、MCP stdio 訊息格式、模型供應鏈安全（safetensors）、Champion-Challenger、映像摘要值部署、不劣性檢定、自願回覆偏差、CDC、LDA 監督式降維、WAPE、偵測框配對、DP-SGD 雜訊倍率與梯度累積等考點；對位明細見 `audit/115-2中級公告試題對位報告_1151130.md`。
- **編輯部級 A4 PDF 排版重構（v0.4）**：
  - 修正舊版 `<ol>` 樣式誤染問題，改以顯式 `.learning-goals` 語意類別精準控制學習目標盒。
  - 全面以 Crisp Inline SVG 取代系統 Emoji 圖示，消除跨作業系統字體差異，並兼顧黑白雷射列印辨識度。
  - 新增結構化書封、自動生成「目錄」與 Chrome Headless 原生頁眉頁碼（`@top-left`／`@top-right`／`@bottom-center`），全五冊達成 **0 個頁尾孤立標題**。
- **建立設計系統文件（`PRODUCT.md` + `DESIGN.md` + `.impeccable/design.json`）**：
  - 完整記錄目標讀者、色彩角色、中英雙字體排印階梯、響應式斷點與元件規範，且線上站通過 `impeccable detect` 零反模式警告與 `390px` 真實行動裝置零橫向捲軸驗證。
- **自動化工程校驗管線**：
  - 全部 5 冊皆通過 `check_book.py --strict`（0 錯誤、0 未審警告）、`test_code_blocks.py`（0 語法錯誤）、`check_render_integrity.py`（中文多重集合 100% 精準一致、PDF 識別碼完整）與 `scan_page_tails.py`（0 頁尾孤立標題）。

---

## 全系列五冊章節大綱

### 初級第 I 冊　人工智慧基礎概論（L11）

- L11101 [人工智慧基本概念與應用](book/L11/v0.3/ch01.md)（第 1 章）
- L11102 [AI倫理、安全與治理概念](book/L11/v0.3/ch02.md)（第 2 章）
- L11102 [資料隱私與安全（治理專題）](book/L11/v0.3/ch05.md)（第 5 章）
- L11201 [資料基本概念與處理](book/L11/v0.3/ch03.md)（第 3 章）
- L11202 [資料分析與應用](book/L11/v0.3/ch04.md)（第 4 章）
- L11301 [機器學習基本原理與類型](book/L11/v0.3/ch06.md)（第 6 章）
- L11302 [機器學習模型與評估概念](book/L11/v0.3/ch07.md)（第 7 章）
- L11401 [鑑別式AI與生成式AI基本原理與特性](book/L11/v0.3/ch08.md)（第 8 章）
- L11402 [鑑別式AI與生成式AI相關技術與應用](book/L11/v0.3/ch09.md)（第 9 章）

### 初級第 II 冊　生成式／代理式 AI 應用與規劃（L12）

- L12101 [生成式/代理式AI應用開發基本概念](book/L12/v0.3/ch01.md)（第 1 章）
- L12102 [生成式/代理式AI工作流程規劃與應用基本概念](book/L12/v0.3/ch02.md)（第 2 章）
- L12201 [生成式/代理式AI導入評估](book/L12/v0.3/ch05.md)（第 5 章）
- L12202 [生成式/代理式AI導入規劃](book/L12/v0.3/ch06.md)（第 6 章）
- L12203 [生成式/代理式AI風險管理](book/L12/v0.3/ch07.md)（第 7 章）
- L12301 [生成式/代理式AI工具與協作環境](book/L12/v0.3/ch03.md)（第 3 章）
- L12302 [生成式/代理式AI操作與應用](book/L12/v0.3/ch04.md)（第 4 章）

### 中級三冊（L21 9 章／L22 13 章／L23 12 章）
- **第 I 冊 L21 人工智慧技術應用與規劃（共通必考）**：NLP（Ch 1）、CV（Ch 2）、生成式 AI 與 LLM（Ch 3，含 115-4 新補丁）、多模態（Ch 4）、導入評估（Ch 5，含 TCO 補丁）、專案管理（Ch 6）、風險與法規（Ch 7，含基本法／Skill／注入補丁）、跨領域規劃（Ch 8）、MLOps 與系統部署（Ch 9，含本地 SLM＋多代理補丁）。
- **第 II 冊 L22 大數據處理分析與應用（數據分析路線）**：統計描述與推論（Ch 1–2）、假設檢定與 A/B 測試（Ch 3，含資料捕撈補丁）、資料清理與特徵工程（Ch 4–5）、Spark／PySpark 分散式管線（Ch 6）、關聯分析與分群（Ch 7–8）、視覺化與儲存架構（Ch 9–10）、資料品質、指標與隱私合規（Ch 11–13）。
- **第 III 冊 L23 機器學習技術與應用（機器學習路線）**：數學基礎、經典 ML 與 Boosting（Ch 1–3）、深度學習、CNN 與序列／Transformer（Ch 4–6）、訓練最佳化、模型壓縮與評估調優（Ch 7–10）、聯邦學習與安全防護（Ch 11，含投毒／記憶／Guardrails 補丁）、偏誤診斷與可解釋性（Ch 12，含 Saliency／PDP／反事實補丁）。

---

## 專案目錄結構

```text
├── book/                       # 全系列五冊教科書 Markdown 原始檔
│   ├── L11/v0.3/               # 初級第 I 冊 (front, ch01–ch09, apxB)
│   ├── L12/v0.3/               # 初級第 II 冊 (front, ch01–ch07, apxB)
│   ├── L21/v0.3/               # 中級第 I 冊 (front, ch01–ch09, apxB)
│   ├── L22/v0.3/               # 中級第 II 冊 (front, ch01–ch13, apxB)
│   └── L23/v0.3/               # 中級第 III 冊 (front, ch01–ch12, apxB)
├── shared/                     # 跨冊共用前頁、模組、附錄 A 與檢查規則
├── sources_extracted/          # 考綱文字與著作權安全官方答案索引 JSON
├── audit/                      # 歷次查核日誌與嚴格白名單
├── tools/                      # 自動化查核、統計同步、PDF 與靜態網站編譯工具鏈
│   ├── recount_stats.py        # 自動統計 5 冊題數與分層比例
│   ├── check_book.py           # 考綱規範、用語、絕對詞與官方答案精準查核
│   ├── test_code_blocks.py     # Python 程式碼區塊語法與嚴格執行驗證
│   ├── build_pdf.py            # Markdown → v0.5.0 編輯部級 HTML → Chrome Headless PDF
│   ├── build_site.py           # Markdown → 靜態 RWD 互動教科書與測驗網站 (docs/)
│   ├── check_render_integrity.py  # HTML/PDF 字元多重集合與識別碼完整性驗證
│   ├── check_v05.py            # 考綱、試題、PDF 與三處發行連結的回歸檢查
│   └── scan_page_tails.py      # PDF 頁尾孤立標題掃描器
├── docs/                       # 靜態互動線上教科書（GitHub Pages 根目錄）與截圖資產
├── PRODUCT.md                  # 產品定位與目標讀者規範
├── DESIGN.md                   # 視覺設計系統與 Stitch Token 規格
├── .impeccable/design.json     # 設計系統元件與色階擴充 Sidecar
├── LICENSE                     # 雙重授權條款 (CC BY-NC-SA 4.0 + MIT)
└── README.md                   # 專案主說明文件
```

---

## 本地開發與編譯指南

### 環境需求
- Python 3.10+
- Google Chrome 或 Microsoft Edge（用於 Headless PDF 輸出）
- NumPy、pandas、SciPy、Matplotlib、Seaborn、PyTorch（程式片段驗證）及 Node.js（網站語法檢查）
- poppler-utils（PDF 校驗需要，提供 `pdftotext` 與 `pdfinfo` 驗證功能）

### 常用指令

```bash
# 1. 重新計算全五冊統計資料（寫入 book/<VOL>/stats.json）
python -B tools/recount_stats.py L11 L12 L21 L22 L23

# 2. 執行全五冊官方考綱嚴格檢查（0 錯誤、0 未審警告關卡）
for v in L11 L12 L21 L22 L23; do python -B tools/check_book.py "$v" --strict; done

# 3. 執行全書程式碼區塊語法與執行驗證
python -B tools/test_code_blocks.py

# 4. 編譯全五冊 A4 編輯部級 PDF（輸出至 build/<VOL>/<VOL>_v0.5.0.pdf）
python -B tools/build_pdf.py --all

# 5. 驗證五冊渲染字元完整性、PDF 識別碼與零頁尾孤立標題
python -B tools/check_render_integrity.py L11 L12 L21 L22 L23
for v in L11 L12 L21 L22 L23; do python -B tools/scan_page_tails.py "build/$v/${v}_v0.5.0.pdf"; done

# 6. 建置並本地預覽靜態互動線上教科書網站（docs/）
python -B tools/build_site.py
python -B tools/check_v05.py --pdf
node --check docs/assets/site.js
python -m http.server 8000 -d docs
```

---

## 貢獻指南

歡迎社群夥伴共同完善這套開放教材！您可以透過以下方式參與：
- **回報勘誤**：若發現教材內容、程式碼、公式或試題解析有誤，歡迎提交 [Issue](https://github.com/zero2005x/ipasAI/issues)。
- **提供改進建議**：歡迎提交 Pull Request 協助修正文字、補強考點說明或優化編譯工具。
- **分享學習心得**：歡迎在 GitHub Discussions 或社群分享備考筆記與學習心得。

---

## 相關專案 (Related Projects)

以下是 GitHub 上其他與 iPAS AI 應用規劃師考試相關的開源專案，歡迎互相參考學習：

| 專案 | 範圍 | 內容特色 |
|---|---|---|
| [yazelin/ipas-ai-quiz](https://github.com/yazelin/ipas-ai-quiz) | 全級 | 611 題歷屆考古題線上模擬考（純前端 + Cloudflare 同步） |
| [thc1006/ipas-net-zero-quiz](https://github.com/thc1006/ipas-net-zero-quiz) | iPAS 淨零碳 | 781 題題庫 + AI 輔助解析（同屬 iPAS 系列，可參考其 React + TS 技術棧） |
| [andrew54068/ipas-quiz](https://github.com/andrew54068/ipas-quiz) | 中級 | 195 題已驗證 MCQ + 解析 + study-guide deep links |
| [alvinlin/iPAS-AIAP-Exam-Site](https://github.com/alvinlin/iPAS-AIAP-Exam-Site) | 全級 | 600 題線上模擬考 + HTML 教材 |
| [HongWeiRu/ipas-study](https://github.com/HongWeiRu/ipas-study) | 中級 | 互動式學習教材 |
| [ccwu0918/ipas-ai-overview](https://github.com/ccwu0918/ipas-ai-overview) | 中級 | 總覽互動簡報 |
| [polarbear0827/ipas-ai-middle-quiz](https://github.com/polarbear0827/ipas-ai-middle-quiz) | 中級 | 中級刷題 GitHub Pages app |
| [TEA-CARSON/ai-application-planner-middle-exam](https://github.com/TEA-CARSON/ai-application-planner-middle-exam) | 中級 | 歷屆試題 + JSON/CSV/Excel 題庫 |
| [lulumi7788/ipas-aiap-toolkit](https://github.com/lulumi7788/ipas-aiap-toolkit) | 初級 | 把官方 PDF 試題轉成可刷題庫的工具箱 |
| [LinSingYu/AI_Application_Planner_Quiz](https://github.com/LinSingYu/AI_Application_Planner_Quiz) | 全級 | 用 Gemini AI 生成題目與解析 |
| [HeyMrSalt/iPAS-Specialist-Notes](https://github.com/HeyMrSalt/iPAS-Specialist-Notes) | iPAS 資安工程師中級 | 同屬 iPAS 系列的資安工程師備考筆記 |

> 如果你也有 iPAS AI 相關的開源專案，歡迎開 issue 或 PR 加入此清單。

---

## 授權條款與免責聲明

- **教科書內容與題庫**：採用 [創用 CC 姓名標示-非商業性-相同方式分享 4.0 國際 (CC BY-NC-SA 4.0)](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hant) 授權。歡迎自由非商業轉載與分享，轉載時請註明出處並以相同方式分享。
- **編譯工具與程式碼**：採用 [MIT License](https://opensource.org/licenses/MIT) 授權。
- **免責聲明**：本教材為社群備考自學之開放教材，非經濟部 iPAS 官方發行品。試題對位與考綱索引僅為教學輔助。官方試題是否屬《著作權法》第 9 條「依法令舉行之各類考試試題」，尚無明確認定；本專案採審慎作法，不轉載官方題幹與選項全文。官方學習指引等文件之權利歸原權利人所有。
- **AI 協作揭露**：部分內容由生成式 AI 協助撰寫與查核，並經編者審訂。CC 授權僅及於編者享有著作權之部分；純由 AI 生成而無人類創作投入之部分，可能不受著作權保護。
