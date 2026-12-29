# iPAS AI 應用規劃師（初級＋中級）考綱教科書

![iPAS AI 應用規劃師考綱教科書](docs/banner.png)

[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/Content-CC%20BY--NC--SA%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
[![License: MIT](https://img.shields.io/badge/Code-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Version: v0.4.0](https://img.shields.io/badge/Version-v0.4.0-0F5C6E.svg)](https://github.com/zero2005x/ipasAI/tree/v0.4.0)
[![Online Textbook](https://img.shields.io/badge/Online%20Textbook-GitHub%20Pages-233F6B.svg)](https://zero2005x.github.io/ipasAI/)
[![PDF Engine](https://img.shields.io/badge/PDF%20Engine-Chrome%20Headless%20%7C%20WeasyPrint-success.svg)](tools/build_pdf.py)
[![Language: 繁體中文](https://img.shields.io/badge/Language-%E7%B9%81%E9%AB%94%E4%B8%AD%E6%96%87-red.svg)](https://github.com/zero2005x/ipasAI)

> iPAS AI 應用規劃師考綱教科書 **v0.4** 開源版 — **初級（L11、L12）＋ 中級（L21、L22、L23）全套五冊 50 章 961 頁** + **300 題原創情境模擬題** + **950 題官方公告試題雙向索引（初級 114-4～115-4 全五場＋中級 114-2～115-2 全三場）** + **179 題官方學習指引練習題對位** + **雙軌輸出（A4 印刷級 PDF ＆ 零依賴互動線上閱讀站）**

本專案為經濟部產業人才能力鑑定 **「iPAS 人工智慧應用規劃師（初級＋中級）」** 完整開源備考教科書與題庫體系（對應考綱規範：**經濟部 115.06 版**，完整對齊[官網學習資源頁](https://ipd.nat.gov.tw/ipas/certification/AIAP/learning-resources)全部 5 冊官方學習指引、2 份官方勘誤表〔初級 114.04 版 7 條＋中級 115.04.10 版 19 條〕、最新《115 年度能力鑑定簡章 115.04 版》與全部 19 份歷屆公告試題）。**116 年度簡章（115.12 版）已公告**，116 年度日程、費用優惠、及格標準與考綱代碼差異整理見[116 年度考試更新說明](docs/116年度考試更新說明.md)。全系列 5 冊共 50 章、961 頁，採用單一 Markdown 真值來源，配備自動化工程稽核管線、v0.4 編輯部級 A4 PDF 排版系統與可直接部署 GitHub Pages 的靜態互動教科書網站（`docs/`）。

---

## 全系列五冊總覽與雙軌閱讀

### 1. 線上互動教科書與模擬測驗（[線上直接閱讀](https://zero2005x.github.io/ipasAI/) · GitHub Pages）

`docs/index.html` 為純靜態、零執行期依賴的響應式網頁應用，支援：
- **全套五冊線上閱讀**：雙色系辨識（初級深學院靛藍／中級深海青）、深淺色切換、字級調整（`A-`/`A+`）、右側章節大綱與本機研讀進度追蹤。
- **互動模擬測驗引擎**：內建 **300 題** 原創情境題，支援「練習模式（即時解析）」與「計時模擬考模式（70 分門檻＋自動錯題本）」。
- **950 題官方公告試題雙向索引**：嚴守著作權不轉載原題幹，支援依場次（初級 `114-4`～`115-4`、中級 `114-2`／`115-1`／`115-2`）、科目與關鍵字反查官方答案、原卷頁次，並一鍵跳至對應教材節次。
- **官方免費學習資源直連**：首頁與附錄同步整合 [iPAS 官方學習資源頁](https://ipd.nat.gov.tw/ipas/certification/AIAP/learning-resources)、經濟部產發署《[製造業 AI 升級引擎](https://eii.nat.gov.tw/aimfg/ai_learning)》與《[中小企業網路大學校 AI 專區](https://www.smelearning.org.tw/classes_zone.php?zid=45)》。
- **全書離線搜尋**：支援快捷鍵 `/` 或 `Ctrl+K` 瞬時檢索五冊核心概念。

> **線上閱讀**：直接開啟 **[https://zero2005x.github.io/ipasAI/](https://zero2005x.github.io/ipasAI/)** 即可使用；**本地預覽**：於專案根目錄執行 `python -m http.server 8000 -d docs`，再以瀏覽器開啟 `http://localhost:8000/`。

### 2. A4 印刷級課本風 PDF（`tools/build_pdf.py`）

| 級別／冊別 | 考科代碼 | 科目與路線定位 | 章節數 | v0.4 PDF 頁數 | 官方公告試題對位 | 學習指引練習題對位 | 原創模擬題 |
|:---:|:---:|:---|:---:|:---:|:---:|:---:|:---:|
| **初級第 I 冊** | **L11** | 人工智慧基礎概論（75 分鐘／永久有效） | 9 章 | 194 頁 | 250 題（114-4～115-4） | 40 題（含勘誤更正） | 35 題 |
| **初級第 II 冊** | **L12** | 生成式 AI 應用與規劃（75 分鐘／永久有效） | 7 章 | 190 頁 | 250 題（114-4～115-4） | 29 題 | 35 題 |
| **中級第 I 冊** | **L21** | 人工智慧技術應用與規劃（90 分鐘／共通必考） | 9 章 | 181 頁 | 150 題（114-2、115-1、115-2） | 30 題 | 65 題 |
| **中級第 II 冊** | **L22** | 大數據處理分析與應用（90 分鐘／數據分析路線） | 13 章 | 203 頁 | 150 題（114-2、115-1、115-2） | 40 題 | 87 題（含程式判讀 30 題） |
| **中級第 III 冊** | **L23** | 機器學習技術與應用（90 分鐘／機器學習路線） | 12 章 | 193 頁 | 150 題（114-2、115-1、115-2） | 40 題 | 78 題（含程式判讀 24 題） |
| **全系列總計** | **5 冊** | **初級＋中級完整備考體系** | **50 章** | **961 頁** | **950 題（19 份全覆蓋）** | **179 題** | **300 題** |

> 如需 v0.4.0 的五冊 PDF，請在[此標籤的原始碼](https://github.com/zero2005x/ipasAI/tree/v0.4.0)根目錄執行 `python -B tools/build_pdf.py --all`。各冊會輸出至 `build/<VOL>/<VOL>_v0.4.pdf`。

---

## v0.4 專案截圖

| 教材章節內頁排版（初級靛藍 v0.4） | 題目卡片與答案防透設計（中級深青 v0.4） | 自動化 PDF 編譯管線 |
|:---:|:---:|:---:|
| ![教材內頁範例](docs/screenshots/sample-page.png)<br>*(內嵌 SVG 圖示呼告框、分層標籤、對比表與速記框)* | ![題目卡片範例](docs/screenshots/sample-quiz.png)<br>*(平實細線題目卡、懸掛縮排選項、解析置於章末)* | ![編譯工具範例](docs/screenshots/sample-build.png)<br>*(單一真值來源自動編譯與驗證)* |

---

## v0.4.0 之後的更新（2026-12-27，未發布新版）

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

### 初級第 I 冊：人工智慧基礎概論（L11，9 章）
- `L11101` Ch 1 AI 的定義與分類（混合式 AI、四大任務、抽樣分布落差）
- `L11102` Ch 2 AI 治理概念（透明度、《人工智慧基本法》高風險標示、HITL／HOTL／HOOTL、不對稱成本人力分流）
- `L11201` Ch 3 資料基本概念與來源（標準化欄位設計、資料尺度判別、四層次資料分析）
- `L11202` Ch 4 資料整理與分析流程（高基數 One-Hot、離群值交叉比對、特徵選擇 vs 擷取、資料捕撈、對數轉換、時序切分）
- `L11203` Ch 5 資料隱私與安全（差分隱私、非結構化對話遮罩與代碼表分離、資料最小化、個資法告知義務）
- `L11301` Ch 6 機器學習基本原理（三集分工、Adam、型態變遷混合重訓、混淆矩陣與多任務加權驗收）
- `L11302` Ch 7 常見的機器學習模型（RL、迴歸 vs 分類、SVM、決策樹剪枝、LSTM、LIME／Saliency Map／PDP）
- `L11401` Ch 8 鑑別式 AI 與生成式 AI 的基本原理（量化、RLM、詞元算術限制、GAN／VAE／Diffusion、模型崩潰／上下文腐化／引用幻覺、PEFT／ICL）
- `L11402` Ch 9 鑑別式 AI 與生成式 AI 的整合應用（雲端 LLM＋本地 SLM 混合、生成＋鑑別協作、AI Agent 控管、跨模態整合）

### 初級第 II 冊：生成式 AI 應用與規劃（L12，7 章）
- `L12101` Ch 1 No Code / Low Code 的基本概念（安全閘門、No-Code＋RPA 舊系統整合、RBAC 與稽核選型）
- `L12102` Ch 2 No Code / Low Code 的優勢與限制（高併發限制、80/20 混合擴充、尖峰壓測與用量成本）
- `L12201` Ch 3 生成式 AI 應用領域與常見工具（多模態理解、嘈雜語音巡檢確認、跨模態評測、AI 編碼工具選用）
- `L12202` Ch 4 如何善用生成式 AI 工具（單一核准事實源、Prompt Chaining、Vibe Coding 變更邊界、RAG 中繼資料預篩選、Token 視窗與最大輸出診斷、Tool Calling＋MCP、`SKILL.md`）
- `L12301` Ch 5 生成式 AI 導入評估（Token 成本結構、RAG 四大指標、回應一致性、LLM-as-a-Judge、Agentic AI 適用性、3 年平均年 TCO 計算、供應商評估）
- `L12302` Ch 6 生成式 AI 導入規劃（分級自主權、多代理共享狀態回退、資料相依性、跨據點降級應變、跨部門額度配置、風險分級審核）
- `L12303` Ch 7 生成式 AI 風險管理（反事實公平性、差分隱私權衡、資料投毒 vs 訓練記憶重現、Guardrails 工具層最小權限、第三方 Skill 沙箱測試、間接提示注入、委外生命週期）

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
│   ├── test_code_blocks.py     # Python 程式碼區塊語法檢測
│   ├── build_pdf.py            # Markdown → v0.4 編輯部級 HTML → Chrome Headless PDF
│   ├── build_site.py           # Markdown → 靜態 RWD 互動教科書與測驗網站 (docs/)
│   ├── check_render_integrity.py  # HTML/PDF 字元多重集合與識別碼完整性驗證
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
- poppler-utils（可選，提供 `pdftotext` 與 `pdfinfo` 驗證功能）

### 常用指令

```bash
# 1. 重新計算全五冊統計資料（寫入 book/<VOL>/stats.json）
python -B tools/recount_stats.py L11 L12 L21 L22 L23

# 2. 執行全五冊官方考綱嚴格檢查（0 錯誤、0 未審警告關卡）
for v in L11 L12 L21 L22 L23; do python -B tools/check_book.py "$v" --strict; done

# 3. 執行全書程式碼區塊語法檢查
python -B tools/test_code_blocks.py

# 4. 編譯全五冊 A4 編輯部級 PDF（輸出至 build/<VOL>/<VOL>_v0.4.pdf）
python -B tools/build_pdf.py --all

# 5. 驗證五冊渲染字元完整性、PDF 識別碼與零頁尾孤立標題
python -B tools/check_render_integrity.py L11 L12 L21 L22 L23
for v in L11 L12 L21 L22 L23; do python -B tools/scan_page_tails.py "build/$v/${v}_v0.4.pdf"; done

# 6. 建置並本地預覽靜態互動線上教科書網站（docs/）
python -B tools/build_site.py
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
