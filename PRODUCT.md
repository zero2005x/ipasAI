# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary users:** 軟體／資料工程師及非理工背景轉職上班族，利用下班與週末自學備考經濟部 iPAS「AI 應用規劃師」初級（L11／L12）或中級（L21／L22／L23）能力鑑定。
- **Usage situations:**
  - 通勤與日常零碎時間：在手機或平板瀏覽線上響應式教科書、速查考點與練習模擬測驗、整理錯題。
  - 深度備考與考前衝刺：在桌機閱讀長篇系統化章節、對照官方公告試題索引反查盲點，或下載／列印 A4 課本風 PDF 進行紙本畫線筆記。

## Product Purpose

提供一套結構嚴謹、對齊最新官方考綱（經濟部 115.12 版）與最新命題趨勢（含 115 年第 4 次初級考題與 114-2～115-2 中級考題）的繁體中文開源備考教科書與模擬測驗系統。成功指標為：讀者能依考綱章節建立完整觀念、透過去著作權風險的雙向索引定位官方考題盲點、透過原創情境模擬題檢驗實戰判斷力，並在印刷 PDF 與多裝置網頁上皆享有長時間無負擔的閱讀體驗。

## Positioning

單一純文字 Markdown 真值來源（Single Source of Truth）同步編譯為 **A4 出版級課本風 PDF** 與 **純靜態 RWD 線上教科書＋互動模擬測驗網站**，並配備自動化考綱用語／公式／渲染完整性工程校驗管線；所有官方試題採零著作權爭議之雙向索引對位，搭配原創高擬真情境模擬題與逐項干擾項拆解。

## Operating Context

- **Source of truth:** `book/<VOL>/v0.3/*.md`（涵蓋初級 L11／L12 與中級 L21／L22／L23 五冊）與 `shared/book/` 跨冊共用前頁、模組與附錄。
- **Build & QA pipeline:** Python 工具鏈（`tools/recount_stats.py`、`tools/check_book.py <VOL> --strict、tools/check_v05.py --pdf`、`tools/test_code_blocks.py`、`tools/build_pdf.py`、`tools/build_site.py`、`tools/check_render_integrity.py`、`tools/scan_page_tails.py`），搭配 Chrome Headless 輸出 A4 PDF，並輸出純靜態站點供 GitHub Pages 部署。
- **Editorial ritual:** 嚴格遵守 `prompts/00_shared_spec.md` 之勘誤用語對照、去絕對化敘述、版本敏感查核日標記與自動統計注入（`{{stats.*}}`）。

## Capabilities and Constraints

- **Confirmed capabilities:**
  - 五冊完整考綱體系：初級篇（L11 人工智慧基礎概論 9 章、L12 生成式 AI 應用與規劃 7 章）與中級篇（L21 9 章、L22 13 章、L23 12 章）。
  - 雙軌交付：A4 課本風 PDF（含自動目錄、章末防透解答）與純靜態 RWD 網頁版（含全書即時搜尋、深淺色模式、字級切換、互動模擬測驗、錯題本、官方試題索引速查）。
- **Hard constraints:**
  - **著作權紅線：** 公開教材與網站嚴禁全文轉載官方公告試題題幹與四選項；僅收錄題目 ID、場次、官方答案、原卷頁次、考點摘述與本書對應節次，並以全新原創情境模擬題（`SIM-*`）提供作答練習。
  - **零外部執行期依賴：** 靜態網站不依賴後端伺服器或付費 API，所有測驗進度與錯題紀錄存於瀏覽器 `localStorage`，離線開啟或部署於 GitHub Pages 皆可完整運作。
  - **黑白列印相容性：** PDF 版面所有語意區塊、徽章與提示框在灰階列印下仍須保有清晰辨識度與 ≥ 4.5:1 文字對比。
  - **Git 分支流程：** 新功能於獨立分支開發與完整驗證，不主動合併回 `main` 或 push，交由維護者審閱後決行。

## Brand Commitments

- **Series identity:** 延續既有教科書深青（Deep Harbor Teal `#0F5C6E`）學術出版視覺錨點，以克制色調區分初級篇與中級篇，維持冷靜、精準、無商業行銷浮誇感的繁體中文專業技術教科書語氣。
- **Dual licensing:** 教科書內容與原創題庫採 CC BY-NC-SA 4.0，編譯工具與網站程式碼採 MIT License；明確標示非經濟部官方發行品之免責聲明。

## Evidence on Hand

- 既有中級三冊完整書稿與校驗基礎：`book/L21/v0.3/`、`book/L22/v0.3/`、`book/L23/v0.3/`（34 章、243 題原創模擬題、450 題 114-2～115-2 官方試題索引）。
- 官方考綱基準：`shared/scope_11512.tsv`（115.12 版初級 L11／L12 與中級 L21–L23 評鑑內容範圍）。
- 官方勘誤與語言規則：`shared/errata_1150410.json`、`shared/language_rules.json`、`audit/strict_allowlist.tsv`。
- 115 年第 4 次初級能力鑑定公告試題（考試日期 115.11.07，第一科 50 題＋第二科 50 題之官方答案、原卷頁次與考點對位事實）。
- **Absences not to fabricate:** 不虛構考生通過率、不捏造未經查證之官方修法日期或學員見證評論。

## Product Principles

1. **單一來源，雙軌同步：** 所有內容修訂皆源自 Markdown 書稿，PDF 與網頁版由同一管線自動生成，杜絕內容分叉。
2. **閱讀優先，操作隱身：** 教科書正文的專注閱讀體驗優先於介面裝飾；導覽、搜尋與刷題控制項清晰就手但不搶戲。
3. **對位精準，合規零風險：** 每筆官方試題皆可一鍵定位至具體三級教學節次，同時嚴守不轉載官方原題全文的著作權底線。
4. **工程級品質門檻：** 用語規範、公式語法、字元渲染完整性與多斷點 RWD 版面皆須經自動化與視覺雙重驗證方可交付。

## Accessibility & Inclusion

- 網頁與 PDF 文字對比度皆達 WCAG AA（正文 ≥ 4.5:1、大字 ≥ 3:1），且 PDF 支援黑白雷射列印可讀。
- 網頁版支援完整鍵盤導覽、清晰焦點外框（`:focus-visible`）、語意化地標與 ARIA 標籤、字級縮放、深淺色切換及 `prefers-reduced-motion` 減動偏好。
- 行動端觸控目標 ≥ 44×44px，並兼顧小螢幕（320px–390px）無水平捲動溢位。
