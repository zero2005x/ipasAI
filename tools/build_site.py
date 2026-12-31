#!/usr/bin/env python3
"""Build the pure-static RWD Online Textbook & Interactive Quiz Web App into docs/.

    python3 tools/build_site.py

Single Source of Truth:
- Reads book/<VOL>/v0.3/*.md + shared/book/ (L11, L12, L21, L22, L23)
- Emits docs/index.html, docs/assets/site.css, docs/assets/site.js, and docs/data/*.json
- Zero external runtime dependencies; ready for GitHub Pages (from /docs) or local HTTP preview.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_files import read_expanded, render_stats, volume_dir, volume_files  # noqa: E402
from build_pdf import BOOK_VERSION, REVIEW_DATE, VOLUME_META, extract_sim_questions, inline, md_to_html  # noqa: E402
from recount_stats import recount  # noqa: E402

ALL_VOLUMES = ("L11", "L12", "L21", "L22", "L23")
OUT_DIR = ROOT / "docs"
ASSETS_DIR = OUT_DIR / "assets"
DATA_DIR = OUT_DIR / "data"


def slugify_heading(text: str, idx: int) -> str:
    m = re.match(r"^(\d+\.\d+(?:\.\d+)?)", text.strip())
    if m:
        return "sec-" + m.group(1).replace(".", "-")
    return f"sec-h-{idx}"


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def parse_sim_bank(vol: str, ch_id: str, ch_title: str, raw_md: str) -> list[dict]:
    """Parse all original SIM-* questions from chapter Markdown into interactive JSON records."""
    items = []
    lines = raw_md.splitlines()
    current_set = None
    set_context: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(("## ", "### ")):
            current_set = None
            set_context = []
        m_set = re.match(r"^####\s*題組\s*(SET-[^\n]+)", line)
        if m_set:
            current_set = m_set.group(1).strip()
            set_context = []
            i += 1
            while i < len(lines) and not lines[i].startswith(("#### 模擬題", "### ", "## ")):
                set_context.append(lines[i])
                i += 1
            continue

        m_sim = re.match(r"^####\s*模擬題\s*(SIM-[^\s\n]+)", line)
        if m_sim:
            sim_id = m_sim.group(1).strip()
            i += 1
            q_type, difficulty, code = "情境題", "中級", ""
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines) and lines[i].strip().startswith("模擬題 SIM-"):
                parts = [p.strip() for p in re.split(r"[｜|]", lines[i].strip())]
                if len(parts) >= 2:
                    q_type = parts[1]
                for p in parts[2:]:
                    if p.startswith("難度"):
                        difficulty = re.sub(r"^難度[：:]\s*", "", p)
                    elif p.startswith("對應"):
                        code = re.sub(r"^對應\s*", "", p)
                i += 1

            stem_lines = []
            while i < len(lines):
                if re.match(r"^\s*\([A-D]\)", lines[i]) or lines[i].startswith(("#### 模擬題", "#### 題組", "### ", "## ")) or lines[i].strip() == "答案與逐項解析":
                    break
                stem_lines.append(lines[i])
                i += 1

            options = {}
            while i < len(lines):
                m_opt = re.match(r"^\s*\(([A-D])\)\s*(.*)$", lines[i])
                if m_opt:
                    options[m_opt.group(1)] = m_opt.group(2).strip()
                    i += 1
                else:
                    break

            ans_letter = ""
            exp_lines = []
            in_ans = False
            while i < len(lines):
                if lines[i].startswith(("#### 模擬題", "#### 題組", "### ", "## ")):
                    break
                if lines[i].strip() == "答案與逐項解析":
                    in_ans = True
                    i += 1
                    continue
                if in_ans:
                    m_ans = re.match(r"^答案[：:]\s*([A-D])", lines[i].strip())
                    if m_ans and not ans_letter:
                        ans_letter = m_ans.group(1)
                        i += 1
                        continue
                    if lines[i].strip():
                        exp_lines.append(lines[i].strip())
                i += 1

            full_stem_md = ("\n".join(set_context) + "\n\n" if current_set and set_context else "") + "\n".join(stem_lines)
            items.append({
                "id": sim_id,
                "volume": vol,
                "level": VOLUME_META[vol]["level"],
                "chapter": ch_id,
                "chapterTitle": ch_title,
                "code": code,
                "type": q_type,
                "difficulty": difficulty,
                "setTitle": current_set or "",
                "stemHtml": md_to_html(full_stem_md.strip()),
                "stemText": strip_tags(md_to_html(full_stem_md.strip())),
                "options": options,
                "optionsHtml": {k: inline(v) for k, v in options.items()},
                "answer": ans_letter,
                "explanationHtml": md_to_html("\n\n".join(exp_lines)),
            })
            continue
        i += 1
    return items


def parse_official_index(vol: str, ch_id: str, ch_title: str, raw_md: str) -> list[dict]:
    """Extract copyright-safe OFFICIAL-* alignment rows from a chapter."""
    rows = []
    m_head = re.search(r"^###\s*\d+\.\d+\s*正式公告試題索引", raw_md, re.M)
    if not m_head:
        return rows
    m_next = re.search(r"^###\s*\d+\.\d+\s", raw_md[m_head.end():], re.M)
    block = raw_md[m_head.end(): m_head.end() + m_next.start()] if m_next else raw_md[m_head.end():]
    for ln in block.splitlines():
        s = ln.strip()
        if not s.startswith("| OFFICIAL"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 6:
            continue
        oid, exam, ans, page, col5, sec = cells[0], cells[1], cells[2], cells[3], cells[4], cells[-1]
        m_sec = re.search(r"(\d+\.\d+\.\d+)", sec)
        sec_num = m_sec.group(1) if m_sec else sec
        rows.append({
            "id": oid,
            "exam": exam,
            "volume": vol,
            "level": VOLUME_META[vol]["level"],
            "answer": ans,
            "page": page,
            "summary": "" if col5 in ("—", "-") else col5,
            "chapter": ch_id,
            "chapterTitle": ch_title,
            "section": sec_num,
            "anchor": "sec-" + sec_num.replace(".", "-") if re.match(r"^\d+\.\d+\.\d+$", sec_num) else "",
        })
    return rows


def enhance_web_html(html_str: str) -> tuple[str, list[dict]]:
    """Add stable anchor IDs to h3/h4 headings, wrap wide tables in scroll containers, return TOC."""
    toc: list[dict] = []
    h_idx = 0

    def repl_heading(m: re.Match) -> str:
        nonlocal h_idx
        tag, attrs, inner = m.group(1), m.group(2), m.group(3)
        if "sim-title" in attrs or "ans-" in attrs:
            return m.group(0)
        h_idx += 1
        plain = re.sub(r"\s*(核心必考|官方補充|產業延伸|版本敏感)\s*$", "", strip_tags(inner)).strip()
        hid = slugify_heading(plain, h_idx)
        toc.append({"level": int(tag[1]), "id": hid, "text": plain})
        return f'<{tag}{attrs} id="{hid}">{inner}</{tag}>'

    out = re.sub(r"<(h[34])([^>]*)>(.*?)</\1>", repl_heading, html_str, flags=re.S)
    out = re.sub(r"(<table\b[^>]*>.*?</table>)", r'<div class="table-scroll">\1</div>', out, flags=re.S)
    # Remove print-only empty keep wrappers? Keep them harmlessly or unwrap for web cleanliness
    return out, toc


def section_code(section: str, fallback: str) -> str:
    """L12 sections split across the new workflow, tool and operation topics."""
    if section.startswith(("2.1.", "2.2.")) and section not in ("2.1.0", "2.2.5"):
        return "L12101"
    return {"4.1.3": "L12101", "4.1.6": "L12101", "4.1.7": "L12301",
            "4.1.10": "L12102"}.get(section, fallback)


def build_data() -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    import csv
    with (ROOT / "shared/scope_11512.tsv").open(encoding="utf-8") as src:
        scope = {(r["volume"], r["chapter"]): r for r in csv.DictReader(src, delimiter="\t")}
    volumes_meta = []
    quiz_bank: list[dict] = []
    official_index: list[dict] = []
    search_index: list[dict] = []

    for vol in ALL_VOLUMES:
        if not volume_dir(vol).exists():
            continue
        meta = VOLUME_META[vol]
        stats = recount(vol)
        files = volume_files(vol)
        vol_chapters = []
        manifest_chapters = []
        vol_officials: list[dict] = []
        vol_anchor_map: dict[str, tuple[str, str]] = {}

        for f in files:
            raw_md = render_stats(read_expanded(f), stats)
            m_h2 = re.search(r"^##\s+(.+)$", raw_md, re.M)
            title = m_h2.group(1).strip() if m_h2 else f.stem
            m_code = re.search(r"^\|\s*官方代碼\s*\|\s*(L\d{5})\s*\|", raw_md, re.M)
            code = m_code.group(1) if m_code else ""

            if f.parent.name == "front":
                kind = "front"
                doc_id = f"front-{f.stem}"
            elif f.name.startswith("ch"):
                kind = "chapter"
                doc_id = f.stem
            else:
                kind = "appendix"
                doc_id = f.stem

            # Parse quiz items & official index before HTML transformation
            ch_sims = parse_sim_bank(vol, doc_id, title, raw_md) if kind == "chapter" else []
            ch_officials = parse_official_index(vol, doc_id, title, raw_md) if kind == "chapter" else []
            quiz_bank.extend(ch_sims)
            vol_officials.extend(ch_officials)

            # Render chapter HTML (strip inline SIM answers & replace with interactive placeholder for web)
            card_md, _ = extract_sim_questions(raw_md)
            raw_html = md_to_html(card_md, is_apx_a=(f.name == "apxA.md"))
            # Add data-sim-id hook on each sim-card for interactive web self-check
            raw_html = re.sub(
                r'<div class="sim-card">\s*<div class="sim-header-band">\s*<div class="sim-header">\s*<h4 class="sim-title">模擬題 (SIM-[^<]+)</h4>',
                r'<div class="sim-card" data-sim-id="\1"><div class="sim-header-band"><div class="sim-header"><h4 class="sim-title">模擬題 \1</h4>',
                raw_html,
            )
            web_html, toc = enhance_web_html(raw_html)
            for t_item in toc:
                vol_anchor_map[t_item["id"]] = (doc_id, title)

            vol_chapters.append({
                "id": doc_id,
                "kind": kind,
                "code": code,
                "title": title,
                "toc": toc,
                "simIds": [q["id"] for q in ch_sims],
                "officialCount": len(ch_officials),
                "html": web_html,
            })
            manifest_chapters.append({
                "id": doc_id,
                "kind": kind,
                "code": code,
                "title": title,
                "simCount": len(ch_sims),
                "officialCount": len(ch_officials),
            })

            # Populate lightweight search index (document + every h3/h4 heading + concise plain excerpt)
            plain_doc = re.sub(r"\s+", " ", strip_tags(web_html))
            search_index.append({
                "v": vol,
                "c": doc_id,
                "k": kind,
                "code": code,
                "t": title,
                "a": "",
                "s": plain_doc[:260],
                "body": plain_doc[:2200],
            })
            for t_item in toc:
                if t_item["level"] == 4:
                    search_index.append({
                        "v": vol,
                        "c": doc_id,
                        "k": "section",
                        "code": section_code(t_item["text"].split()[0], code) if vol == "L12" else code,
                        "t": f"{title} › {t_item['text']}",
                        "a": t_item["id"],
                        "s": t_item["text"],
                        "body": t_item["text"],
                    })

        for row in vol_officials:
            if row["anchor"] and row["anchor"] in vol_anchor_map:
                target_ch, target_title = vol_anchor_map[row["anchor"]]
                if target_ch != row["chapter"]:
                    row["chapter"] = target_ch
                    row["chapterTitle"] = target_title
            # Resolve cross-chapter links before assigning the teaching code.
            entry = scope[vol, row["chapter"]]
            row["oldCode"] = entry["old"]
            row["code"] = (section_code(row["section"], entry["code"])
                           if vol == "L12" else entry["code"])
        official_index.extend(vol_officials)

        (DATA_DIR / f"vol_{vol}.json").write_text(
            json.dumps({"volume": vol, "meta": meta, "stats": stats, "chapters": vol_chapters},
                       ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        volumes_meta.append({
            "id": vol,
            "level": meta["level"],
            "track": meta["track"],
            "title": meta["title"],
            "primary": meta["primary"],
            "chaptersCount": stats["chapters"],
            "simTotal": stats["sim_total"],
            "programSimTotal": stats["program_sim_total"],
            "officialTotal": stats["official_total"],
            "chapters": manifest_chapters,
        })

    manifest = {
        "version": BOOK_VERSION,
        "reviewDate": REVIEW_DATE,
        "totals": {
            "volumes": len(volumes_meta),
            "chapters": sum(v["chaptersCount"] for v in volumes_meta),
            "sims": len(quiz_bank),
            "officials": len(official_index),
        },
        "volumes": volumes_meta,
    }
    (DATA_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA_DIR / "quiz_bank.json").write_text(json.dumps(quiz_bank, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA_DIR / "official_index.json").write_text(json.dumps(official_index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA_DIR / "search_index.json").write_text(json.dumps(search_index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return manifest


def release_downloads() -> str:
    # Pin downloads to published assets even when the working book version changes.
    tag = "v0.5.0"
    releases = "https://github.com/zero2005x/ipasAI/releases"
    base = f"{releases}/download/{tag}"
    links = []
    for vol in ALL_VOLUMES:
        label = html.escape(f"下載 {vol} {VOLUME_META[vol]['title']} PDF")
        links.append(f'<a href="{base}/{vol}_{tag}.pdf" title="{label}" aria-label="{label}">{vol}</a>')
    return f"""<nav class="downloads" aria-label="教材下載">
            <div class="release-info">
              <a href="{releases}/tag/{tag}">{tag} 正式版</a>
              <span>2026-12-31 發布 · 981 頁</span>
            </div>
            <a class="btn btn-primary" href="{base}/ipasAI-{tag}-PDF.zip">
              <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/></svg>
              下載五冊 ZIP（42.2 MB）
            </a>
            <div class="pdf-links"><span>單冊 PDF</span>{' '.join(links)}</div>
          </nav>"""


SITE_HTML = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="description" content="iPAS AI 應用規劃師 116 年度備考版，對齊 115.12 版考綱。線上閱讀初級與中級教材、練習模擬題、查詢歷屆試題索引，或下載五冊 PDF 與完整 ZIP。" />
  <title>iPAS AI 應用規劃師考綱教科書｜初級＋中級線上閱讀與互動測驗</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700&family=Noto+Serif+TC:wght@400;600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="assets/site.css" />
</head>
<body>
  <a class="skip-link" href="#main-content">跳至主要內容</a>

  <header class="topbar" role="banner">
    <div class="topbar-left">
      <button type="button" class="icon-btn mobile-menu-btn" id="btn-sidebar-toggle" aria-label="開啟章節目錄" aria-expanded="false" aria-controls="sidebar">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
      </button>
      <a href="#home" class="brand" id="brand-home">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/><line x1="9" y1="7" x2="16" y2="7"/><line x1="9" y1="11" x2="14" y2="11"/></svg>
        </span>
        <span class="brand-text">
          <span class="brand-name">iPAS AI 應用規劃師教科書</span>
          <span class="brand-ver" id="header-ver">v0.5.0 · 初級＋中級</span>
        </span>
      </a>
    </div>

    <nav class="primary-nav" role="tablist" aria-label="主要功能切換">
      <button type="button" class="nav-tab is-active" role="tab" aria-selected="true" data-view="home">總覽</button>
      <button type="button" class="nav-tab" role="tab" aria-selected="false" data-view="reader">教材閱讀</button>
      <button type="button" class="nav-tab" role="tab" aria-selected="false" data-view="quiz">互動測驗</button>
      <button type="button" class="nav-tab" role="tab" aria-selected="false" data-view="official">官方試題索引</button>
    </nav>

    <div class="topbar-actions">
      <button type="button" class="search-trigger" id="btn-open-search" aria-label="搜尋全書內容">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <span class="search-trigger-label">搜尋全書</span>
        <kbd>/</kbd>
      </button>
      <div class="font-controls" role="group" aria-label="字級調整">
        <button type="button" class="icon-btn" id="btn-font-dec" aria-label="縮小字體" title="縮小字體">A-</button>
        <button type="button" class="icon-btn" id="btn-font-inc" aria-label="放大字體" title="放大字體">A+</button>
      </div>
      <button type="button" class="icon-btn" id="btn-theme" aria-label="切換深淺色主題" title="切換深淺色主題">
        <svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
        <svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
      </button>
    </div>
  </header>

  <div class="read-progress-track" aria-hidden="true"><div class="read-progress-bar" id="read-progress-bar"></div></div>

  <div class="app-shell">
    <div class="sidebar-backdrop" id="sidebar-backdrop" hidden></div>

    <aside class="sidebar" id="sidebar" aria-label="書冊與章節導覽">
      <div class="sidebar-header">
        <span class="sidebar-title">全系列書冊目錄</span>
        <button type="button" class="icon-btn sidebar-close-btn" id="btn-sidebar-close" aria-label="關閉目錄">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
      <div class="sidebar-progress" id="sidebar-progress"></div>
      <div class="sidebar-body" id="sidebar-tree"></div>
    </aside>

    <main class="main-content" id="main-content" tabindex="-1">
      <!-- HOME VIEW -->
      <section class="view-pane" id="view-home" aria-label="教科書總覽">
        <div class="home-container">
          <div class="hero-panel">
            <div class="hero-copy">
              <h1 class="hero-title">iPAS AI 應用規劃師考綱教科書</h1>
              <p class="hero-lead"><strong>116 年度備考版</strong>依 115.12 版考綱編排，涵蓋初級兩冊與中級三冊。可按章閱讀、練習 30 題新增情境題，或用新舊考綱代碼查詢歷屆試題。</p>
              <div class="hero-actions">
                <button type="button" class="btn btn-primary" id="btn-start-l11">開始閱讀初級 L11</button>
                <button type="button" class="btn btn-secondary" id="btn-start-quiz">進入互動模擬測驗</button>
                <button type="button" class="btn btn-ghost" id="btn-start-official">查閱歷屆試題對位</button>
              </div>
            </div>
            <dl class="hero-metrics" id="hero-metrics">
              <div class="metric-item"><dt>涵蓋冊別</dt><dd id="m-volumes">5 冊</dd></div>
              <div class="metric-item"><dt>系統章節</dt><dd id="m-chapters">-- 章</dd></div>
              <div class="metric-item"><dt>原創模擬題</dt><dd id="m-sims">-- 題</dd></div>
              <div class="metric-item"><dt>官方試題索引</dt><dd id="m-officials">-- 題</dd></div>
            </dl>
          </div>

          {{RELEASE_DOWNLOADS}}

          <section class="home-section" aria-labelledby="sec-primary-vols">
            <div class="section-head">
              <h2 id="sec-primary-vols">初級能力鑑定篇（完整對齊官方學習指引與 114-4～115-4 五場試題）</h2>
              <p>每科 75 分鐘／50 題單選、證書永久有效。完整納入初級官方學習指引、114.04 勘誤表與《人工智慧基本法》、RLM、MCP、SKILL.md、Vibe Coding、LLM-as-a-Judge 及 3 年 TCO 計算。</p>
            </div>
            <div class="volume-grid" id="grid-primary"></div>
          </section>

          <section class="home-section" aria-labelledby="sec-inter-vols">
            <div class="section-head">
              <h2 id="sec-inter-vols">中級能力鑑定篇（L21 必考，L22、L23 擇一）</h2>
              <p>每科 90 分鐘／50 題單選（L22／L23 含程式判讀題組），共通必考科 L21 搭配數據分析路線（L22）或機器學習路線（L23），收錄 114-2／115-1／115-2 官方對位索引。</p>
            </div>
            <div class="volume-grid" id="grid-intermediate"></div>
          </section>

          <section class="home-section" aria-labelledby="sec-official-resources">
            <div class="section-head">
              <h2 id="sec-official-resources">經濟部 iPAS 官方免費學習資源</h2>
              <p>本書嚴守著作權不轉載官方原題；建議搭配以下官方入口下載原卷 PDF、學習指引、勘誤表與免費課程同步備考。</p>
            </div>
            <div class="resource-grid">
              <a class="resource-card" href="https://ipd.nat.gov.tw/ipas/certification/AIAP/learning-resources" target="_blank" rel="noopener">
                <span class="resource-tag">官方總入口</span>
                <h3>iPAS AI 應用規劃師學習資源頁</h3>
                <p>下載初／中級官方學習指引、勘誤表、歷屆公告試題 PDF 與最新能力鑑定簡章。</p>
              </a>
              <a class="resource-card" href="https://eii.nat.gov.tw/aimfg/ai_learning" target="_blank" rel="noopener">
                <span class="resource-tag">產發署資源</span>
                <h3>製造業 AI 升級引擎</h3>
                <p>經濟部產業發展署提供《AI 導入指引》、AI 工具庫、產業案例與人才培訓資訊。</p>
              </a>
              <a class="resource-card" href="https://www.smelearning.org.tw/classes_zone.php?zid=45" target="_blank" rel="noopener">
                <span class="resource-tag">線上課程</span>
                <h3>中小企業網路大學校 AI 專區</h3>
                <p>免費 AI 基礎應用線上實戰課程，適合補足各產業導入情境與實務觀念。</p>
              </a>
            </div>
          </section>

          <footer class="site-footer">
            <p>教材與原創題庫採 <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hant" target="_blank" rel="noopener">CC BY-NC-SA 4.0</a> 授權；編譯與網站程式採 MIT License。本教材為社群自學開源專案，非經濟部 iPAS 官方出版品，不轉載官方公告試題原文。</p>
            <p class="footer-links">
              <a href="https://github.com/zero2005x/ipasai" target="_blank" rel="noopener">GitHub 原始碼</a>
              <span aria-hidden="true">·</span>
              <a href="https://github.com/zero2005x/ipasAI/releases" target="_blank" rel="noopener">歷次發行版本</a>
              <span aria-hidden="true">·</span>
              <a href="https://ipd.nat.gov.tw/ipas/certification/AIAP/learning-resources" target="_blank" rel="noopener">iPAS 官方學習資源</a>
              <span aria-hidden="true">·</span>
              <span id="footer-date">查核日：中華民國 115 年 12 月 31 日</span>
            </p>
          </footer>
        </div>
      </section>

      <!-- READER VIEW -->
      <section class="view-pane" id="view-reader" hidden aria-label="教科書內文閱讀">
        <div class="reader-layout">
          <article class="reader-article" id="reader-article">
            <div class="reader-breadcrumb" id="reader-breadcrumb"></div>
            <div class="prose-body" id="reader-body"></div>
            <div class="reader-footer-nav" id="reader-footer-nav"></div>
          </article>
          <aside class="page-toc" id="page-toc" aria-label="本章小節導覽">
            <div class="page-toc-inner">
              <div class="page-toc-title">本章大綱</div>
              <nav id="page-toc-list"></nav>
            </div>
          </aside>
        </div>
      </section>

      <!-- QUIZ VIEW -->
      <section class="view-pane" id="view-quiz" hidden aria-label="互動模擬測驗">
        <div class="operate-container">
          <div class="operate-header">
            <h1>互動模擬測驗</h1>
            <p>收錄全系列五冊原創情境模擬題（含逐項解析與干擾項設計理由），測驗紀錄與錯題本自動儲存於本機瀏覽器。</p>
          </div>
          <div class="quiz-controls" id="quiz-setup">
            <div class="control-grid">
              <label class="field">
                <span>選擇冊別</span>
                <select id="q-vol"></select>
              </label>
              <label class="field">
                <span>選擇章節</span>
                <select id="q-chap"><option value="ALL">全部章節</option></select>
              </label>
              <label class="field">
                <span>測驗模式</span>
                <select id="q-mode">
                  <option value="practice">練習模式（作答後即時顯示詳解）</option>
                  <option value="exam">計時模擬（交卷後統一計分檢討）</option>
                </select>
              </label>
              <label class="field">
                <span>抽取題數</span>
                <select id="q-count">
                  <option value="10">10 題快速練</option>
                  <option value="25">25 題半場測</option>
                  <option value="50">50 題全真模擬</option>
                  <option value="ALL">全部符合題目</option>
                </select>
              </label>
            </div>
            <div class="control-bar">
              <label class="checkbox-label">
                <input type="checkbox" id="q-wrong-only" />
                <span>僅練習錯題本題目（目前 <strong id="wrong-count">0</strong> 題）</span>
              </label>
              <div class="control-actions">
                <button type="button" class="btn btn-primary" id="btn-launch-quiz">開始作答</button>
                <button type="button" class="btn btn-ghost" id="btn-clear-wrong">清空錯題本</button>
              </div>
            </div>
          </div>

          <div class="quiz-presets" id="quiz-presets">
            <h2 class="presets-heading">快速啟動推薦測驗組合</h2>
            <div class="quiz-presets-grid">
              <button type="button" class="preset-card" data-preset-vol="L11" data-preset-mode="practice" data-preset-count="10">
                <span class="vol-pill is-primary">L11 初級</span>
                <strong>人工智慧基礎概論 10 題速測</strong>
                <span>即時顯示逐項解析，對齊 115-4 最新考點</span>
              </button>
              <button type="button" class="preset-card" data-preset-vol="L12" data-preset-mode="practice" data-preset-count="10">
                <span class="vol-pill is-primary">L12 初級</span>
                <strong>生成式／代理式 AI 應用與規劃 10 題速測</strong>
                <span>涵蓋 MCP、SKILL.md、TCO 與防護機制實務</span>
              </button>
              <button type="button" class="preset-card" data-preset-vol="L21" data-preset-mode="practice" data-preset-count="25">
                <span class="vol-pill">L21 中級</span>
                <strong>共通必考科 25 題半場精練</strong>
                <span>檢核 NLP、CV、生成式 AI 與系統部署能力</span>
              </button>
              <button type="button" class="preset-card" data-preset-vol="ALL" data-preset-mode="exam" data-preset-count="25">
                <span class="vol-pill">全科模擬</span>
                <strong>跨冊 25 題計時全真模擬考</strong>
                <span>不顯示即時答案，交卷計分並收錄錯題本</span>
              </button>
            </div>
          </div>

          <div class="quiz-stage" id="quiz-stage" hidden></div>
        </div>
      </section>

      <!-- OFFICIAL INDEX VIEW -->
      <section class="view-pane" id="view-official" hidden aria-label="官方試題雙向索引查詢">
        <div class="operate-container">
          <div class="operate-header">
            <h1>官方公告試題雙向索引</h1>
            <p>嚴守著作權規範，不轉載官方題幹與選項全文；完整收錄初級 <strong>114-4～115-4（500 題）</strong>與中級 <strong>114-2～115-2（450 題）</strong>共 950 題，可依場次、科目、新碼或「舊L12303」等關鍵字反查官方答案、原卷頁次，並一鍵跳至教科書對應章節精讀。</p>
          </div>
          <div class="filter-bar">
            <label class="field field-grow">
              <span>關鍵字搜尋（題號、考點摘述、章節）</span>
              <input type="search" id="off-query" placeholder="例如：MCP、SKILL.md、RLM、TCO、基本法、Q34..." />
            </label>
            <label class="field">
              <span>考試場次</span>
              <select id="off-exam">
                <option value="ALL">全部場次</option>
                <option value="115-4">115-4（初級 115.11.07）</option>
                <option value="115-3">115-3（初級 115.08.15）</option>
                <option value="115-2">115-2（初級 115.05.16／中級 115.11.14）</option>
                <option value="115-1">115-1（初級 115.03.21／中級 115.05.23）</option>
                <option value="114-4">114-4（初級 114.11.01）</option>
                <option value="114-2">114-2（中級 114.11.20 公告）</option>
              </select>
            </label>
            <label class="field">
              <span>考科冊別</span>
              <select id="off-vol">
                <option value="ALL">全部冊別</option>
                <option value="L11">L11 人工智慧基礎概論</option>
                <option value="L12">L12 生成式／代理式 AI 應用與規劃</option>
                <option value="L21">L21 人工智慧技術應用與規劃</option>
                <option value="L22">L22 大數據處理分析與應用</option>
                <option value="L23">L23 機器學習技術與應用</option>
              </select>
            </label>
          </div>
          <div class="result-meta" id="off-meta" aria-live="polite"></div>
          <div class="table-scroll">
            <table class="data-table">
              <thead>
                <tr>
                  <th>題目 ID</th>
                  <th>場次</th>
                  <th>科目</th>
                  <th>答案</th>
                  <th>頁次</th>
                  <th>核心考點摘述</th>
                  <th>對應教材</th>
                </tr>
              </thead>
              <tbody id="off-tbody"></tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  </div>

  <!-- SEARCH DIALOG -->
  <dialog class="search-dialog" id="search-dialog" aria-label="全書快速搜尋">
    <div class="search-dialog-head">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input type="search" id="global-search-input" placeholder="輸入概念、名詞、法規或題號（如 Context Rot、MCP、TCO、LoRA）..." autocomplete="off" />
      <button type="button" class="icon-btn" id="btn-close-search" aria-label="關閉搜尋">Esc</button>
    </div>
    <div class="search-dialog-results" id="global-search-results" aria-live="polite"></div>
  </dialog>

  <script src="assets/site.js" defer></script>
</body>
</html>
"""

SITE_CSS = r"""/* iPAS AI Textbook Web Design System — Editorial Read + Operate Mode
   Restrained academic paper ground, Deep Harbor Teal & Deep Academic Indigo accents,
   WCAG AA >= 4.5:1 contrast, zero decorative glass/gradients, full dark mode & RWD. */

:root {
  --bg: #FCFCFA;
  --surface: #F3F5F7;
  --surface-elevated: #FFFFFF;
  --ink: #17202A;
  --ink-secondary: #435261;
  --ink-muted: #5C6B7A;
  --hairline: #D6DFE6;
  --hairline-strong: #B6C4CF;

  --accent: #0F5C6E;
  --accent-deep: #0A4250;
  --accent-tint: #EBF4F6;
  --accent-border: #BBD7DE;

  --indigo: #233F6B;
  --indigo-deep: #172B4B;
  --indigo-tint: #EDF2F8;
  --indigo-border: #C3D3E7;

  --danger: #9B1C1C;
  --danger-tint: #FDF2F2;
  --danger-border: #E8B8B8;

  --success: #166534;
  --success-tint: #EFF9F3;
  --success-border: #B5DFC5;

  --amber: #9A4A06;
  --amber-tint: #FEF8EE;
  --amber-border: #E8CA9B;

  --font-serif: "Noto Serif TC", "DejaVu Serif", Georgia, serif;
  --font-sans: "Noto Sans TC", "DejaVu Sans", "Microsoft JhengHei", system-ui, -apple-system, sans-serif;
  --font-mono: "DejaVu Sans Mono", "Cascadia Mono", Consolas, monospace;

  --topbar-h: 58px;
  --sidebar-w: 288px;
  --toc-w: 232px;
  --reader-font-size: 17px;
  --radius-sm: 4px;
  --radius-md: 6px;
  --shadow-sm: 0 1px 2px rgba(23, 32, 42, 0.06);
  --shadow-dialog: 0 16px 40px rgba(23, 32, 42, 0.22);
  --ease: cubic-bezier(0.2, 0, 0, 1);
}

[data-theme="dark"] {
  --bg: #0F151B;
  --surface: #151E27;
  --surface-elevated: #1A242F;
  --ink: #E6EDF3;
  --ink-secondary: #B4C3D1;
  --ink-muted: #8B9CAE;
  --hairline: #273545;
  --hairline-strong: #3A4D63;

  --accent: #4FB3C7;
  --accent-deep: #7CD0E0;
  --accent-tint: #132C35;
  --accent-border: #235361;

  --indigo: #7FA7E6;
  --indigo-deep: #A6C3F0;
  --indigo-tint: #16243A;
  --indigo-border: #2D466E;

  --danger: #F87171;
  --danger-tint: #2D1619;
  --danger-border: #6E2B31;

  --success: #4ADE80;
  --success-tint: #132A1E;
  --success-border: #25593B;

  --amber: #FBBF24;
  --amber-tint: #2C2111;
  --amber-border: #66491D;

  --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.35);
  --shadow-dialog: 0 20px 50px rgba(0, 0, 0, 0.65);
}

/* Volume accent switching inside Reader */
:root,
html[data-volume="L21"],
html[data-volume="L22"],
html[data-volume="L23"] {
  --vol-accent: var(--accent);
  --vol-accent-deep: var(--accent-deep);
  --vol-accent-tint: var(--accent-tint);
  --vol-accent-border: var(--accent-border);
}
html[data-volume="L11"],
html[data-volume="L12"] {
  --vol-accent: var(--indigo);
  --vol-accent-deep: var(--indigo-deep);
  --vol-accent-tint: var(--indigo-tint);
  --vol-accent-border: var(--indigo-border);
}

*, *::before, *::after { box-sizing: border-box; }

html {
  scroll-behavior: smooth;
  font-variant-numeric: tabular-nums;
  overflow-x: clip;
}

body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.65;
  overflow-x: clip;
  -webkit-font-smoothing: antialiased;
}

::selection {
  background: var(--accent-tint);
  color: var(--accent-deep);
}

:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.skip-link {
  position: fixed;
  top: -100px;
  left: 12px;
  z-index: 999;
  background: var(--accent);
  color: #FFFFFF;
  padding: 10px 16px;
  border-radius: var(--radius-sm);
  font-weight: 700;
  text-decoration: none;
}
.skip-link:focus { top: 12px; }

/* Topbar */
.topbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: var(--topbar-h);
  background: var(--surface-elevated);
  border-bottom: 1px solid var(--hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 16px;
  z-index: 40;
}
.topbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  text-decoration: none;
  color: var(--ink);
  min-width: 0;
}
.brand-mark {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: #FFFFFF;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
[data-theme="dark"] .brand-mark { color: #0F151B; }
.brand-mark svg { width: 18px; height: 18px; }
.brand-text { display: flex; flex-direction: column; line-height: 1.2; min-width: 0; }
.brand-name { font-weight: 700; font-size: 14.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.brand-ver { font-size: 11.5px; color: var(--ink-muted); }

.primary-nav {
  display: flex;
  align-items: center;
  gap: 4px;
}
.nav-tab {
  appearance: none;
  background: transparent;
  border: 1px solid transparent;
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 14px;
  font-weight: 500;
  padding: 8px 13px;
  min-height: 40px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  white-space: nowrap;
  transition: background 160ms var(--ease), color 160ms var(--ease), border-color 160ms var(--ease);
}
.nav-tab:hover { background: var(--surface); color: var(--ink); }
.nav-tab.is-active {
  background: var(--accent-tint);
  color: var(--accent-deep);
  border-color: var(--accent-border);
  font-weight: 700;
}

.topbar-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}
.search-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 38px;
  padding: 0 11px;
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 13px;
  cursor: pointer;
  transition: border-color 160ms var(--ease), color 160ms var(--ease);
}
.search-trigger:hover { border-color: var(--accent); color: var(--ink); }
.search-trigger svg { width: 15px; height: 15px; }
.search-trigger kbd {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 1px 5px;
  border: 1px solid var(--hairline-strong);
  border-radius: 3px;
  background: var(--surface-elevated);
}

.font-controls { display: inline-flex; gap: 2px; }
.icon-btn {
  appearance: none;
  min-width: 38px;
  min-height: 38px;
  padding: 0 8px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background 150ms var(--ease), color 150ms var(--ease), border-color 150ms var(--ease);
}
.icon-btn:hover { background: var(--surface); color: var(--ink); border-color: var(--hairline); }
.icon-btn svg { width: 18px; height: 18px; }
.icon-sun { display: none; }
[data-theme="dark"] .icon-sun { display: block; }
[data-theme="dark"] .icon-moon { display: none; }
.mobile-menu-btn { display: none; }

.read-progress-track {
  position: fixed;
  top: var(--topbar-h);
  left: 0;
  right: 0;
  height: 2px;
  background: transparent;
  z-index: 39;
}
.read-progress-bar {
  height: 100%;
  width: 0;
  background: var(--vol-accent);
  transition: width 100ms linear;
}

/* App Shell */
.app-shell {
  display: flex;
  padding-top: var(--topbar-h);
  min-height: 100vh;
}

/* Sidebar */
.sidebar {
  position: fixed;
  top: var(--topbar-h);
  bottom: 0;
  left: 0;
  width: var(--sidebar-w);
  background: var(--surface);
  border-right: 1px solid var(--hairline);
  display: flex;
  flex-direction: column;
  z-index: 30;
  overflow: hidden;
}
.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px 8px 16px;
  border-bottom: 1px solid var(--hairline);
}
.sidebar-title { font-size: 12.5px; font-weight: 700; color: var(--ink-muted); letter-spacing: 0.03em; }
.sidebar-close-btn { display: none; }
.sidebar-progress {
  padding: 10px 16px;
  font-size: 12px;
  color: var(--ink-muted);
  border-bottom: 1px solid var(--hairline);
  background: var(--surface-elevated);
}
.sidebar-progress-bar {
  height: 4px;
  background: var(--hairline);
  border-radius: 2px;
  margin-top: 6px;
  overflow: hidden;
}
.sidebar-progress-fill {
  height: 100%;
  background: var(--accent);
  width: 0;
  transition: width 220ms var(--ease);
}
.sidebar-body {
  flex: 1;
  overflow-y: auto;
  padding: 10px 10px 28px 10px;
}
.vol-group-heading {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ink-muted);
  padding: 10px 8px 4px 8px;
}
.vol-accordion { margin-bottom: 4px; }
.vol-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 10px;
  min-height: 40px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13.5px;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
}
.vol-toggle:hover { background: var(--surface-elevated); border-color: var(--hairline); }
.vol-toggle.is-open { background: var(--surface-elevated); border-color: var(--hairline); }
.vol-pill {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 3px;
  color: #FFFFFF;
  background: var(--accent);
  flex-shrink: 0;
}
.vol-pill.is-primary { background: var(--indigo); }
[data-theme="dark"] .vol-pill { color: #0F151B; }
.vol-toggle-title { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.vol-chapters {
  list-style: none;
  margin: 4px 0 6px 0;
  padding: 0 0 0 8px;
  border-left: 1px solid var(--hairline);
}
.vol-chapters[hidden] { display: none; }
.chap-link {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 7px 9px;
  min-height: 36px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  line-height: 1.38;
}
.chap-link:hover { background: var(--surface-elevated); color: var(--ink); }
.chap-link.is-active {
  background: var(--accent-tint);
  color: var(--accent-deep);
  font-weight: 700;
}
.chap-done-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--success);
  flex-shrink: 0;
}

/* Main Content Area */
.main-content {
  flex: 1;
  margin-left: var(--sidebar-w);
  min-width: 0;
}
.view-pane[hidden] { display: none; }

/* Buttons */
.btn {
  appearance: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 42px;
  padding: 0 18px;
  border-radius: var(--radius-sm);
  border: 1px solid transparent;
  font-family: var(--font-sans);
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  text-decoration: none;
  transition: background 160ms var(--ease), border-color 160ms var(--ease), color 160ms var(--ease);
}
.btn-primary { background: var(--accent); color: #FFFFFF; }
.btn-primary:hover { background: var(--accent-deep); }
[data-theme="dark"] .btn-primary { color: #0F151B; }
.btn-secondary { background: var(--surface-elevated); color: var(--ink); border-color: var(--hairline-strong); }
.btn-secondary:hover { border-color: var(--accent); color: var(--accent-deep); }
.btn-ghost { background: transparent; color: var(--ink-secondary); border-color: var(--hairline); }
.btn-ghost:hover { background: var(--surface); color: var(--ink); }

/* Home View */
.home-container {
  max-width: 1040px;
  margin: 0 auto;
  padding: 36px 28px 56px 28px;
}
.hero-panel {
  border-top: 3px solid var(--accent);
  border-bottom: 1px solid var(--hairline);
  padding: 28px 0 30px 0;
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(240px, 1fr);
  gap: 32px;
  align-items: end;
}
.hero-title {
  font-size: 36px;
  line-height: 1.24;
  letter-spacing: -0.02em;
  margin: 0 0 14px 0;
  color: var(--ink);
}
.hero-lead {
  font-family: var(--font-serif);
  font-size: 16.5px;
  line-height: 1.78;
  color: var(--ink-secondary);
  margin: 0 0 22px 0;
  max-width: 60ch;
}
.hero-actions { display: flex; flex-wrap: wrap; gap: 10px; }
.hero-metrics {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1px;
  background: var(--hairline);
  border: 1px solid var(--hairline);
  margin: 0;
}
.metric-item {
  background: var(--surface-elevated);
  padding: 16px 16px;
}
.metric-item dt { font-size: 12px; color: var(--ink-muted); margin-bottom: 4px; }
.metric-item dd { margin: 0; font-size: 22px; font-weight: 700; color: var(--accent-deep); }

.downloads {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px 22px;
  padding: 18px 0;
  border-bottom: 1px solid var(--hairline);
  font-size: 14px;
  color: var(--ink-secondary);
}
.release-info { display: grid; gap: 2px; }
.release-info a { color: var(--accent-deep); font-weight: 700; text-underline-offset: 3px; }
.release-info span { font-size: 13px; }
.pdf-links { display: flex; align-items: center; gap: 6px; margin-left: auto; }
.pdf-links span { margin-right: 4px; }
.pdf-links a {
  display: grid;
  place-items: center;
  min-width: 44px;
  min-height: 42px;
  border: 1px solid var(--accent-border);
  border-radius: var(--radius-sm);
  color: var(--accent-deep);
  font-weight: 700;
  text-decoration: none;
}
.pdf-links a:hover { background: var(--accent-tint); border-color: var(--accent); }

.home-section { margin-top: 40px; }
.section-head { margin-bottom: 18px; }
.section-head h2 { font-size: 21px; margin: 0 0 6px 0; color: var(--ink); }
.section-head p { margin: 0; color: var(--ink-secondary); font-size: 14.5px; max-width: 72ch; }

.volume-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}
.vol-card {
  background: var(--surface-elevated);
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-sm);
  padding: 20px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 16px;
  box-shadow: var(--shadow-sm);
  transition: border-color 160ms var(--ease);
}
.vol-card:hover { border-color: var(--accent); }
.vol-card.is-primary:hover { border-color: var(--indigo); }
.vol-card.is-primary .btn-primary { background: var(--indigo); }
.vol-card.is-primary .btn-primary:hover { background: var(--indigo-deep); }
.vol-card-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; }
.vol-card-track { font-size: 12px; color: var(--ink-muted); font-weight: 500; }
.vol-card h3 { font-size: 18px; margin: 0 0 8px 0; color: var(--ink); }
.vol-card-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 13px;
  color: var(--ink-secondary);
  padding-top: 10px;
  border-top: 1px solid var(--hairline);
}
.vol-card-actions { display: flex; gap: 8px; }
.vol-card-actions .btn { flex: 1; min-height: 38px; padding: 0 12px; font-size: 13.5px; }

.resource-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 16px;
}
.resource-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 18px 20px;
  background: var(--surface-elevated);
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-sm);
  text-decoration: none;
  color: var(--ink);
  transition: border-color 160ms var(--ease), background 160ms var(--ease);
}
.resource-card:hover { border-color: var(--accent); background: var(--surface); }
.resource-tag {
  align-self: flex-start;
  font-size: 12px;
  font-weight: 700;
  color: var(--accent-deep);
  background: var(--accent-tint);
  border: 1px solid var(--accent-border);
  border-radius: 3px;
  padding: 2px 8px;
}
.resource-card h3 { margin: 0; font-size: 17px; line-height: 1.38; color: var(--ink); }
.resource-card p { margin: 0; font-size: 14px; line-height: 1.6; color: var(--ink-secondary); }

.site-footer {
  margin-top: 52px;
  padding-top: 20px;
  border-top: 1px solid var(--hairline);
  font-size: 13px;
  color: var(--ink-muted);
}
.site-footer a { color: var(--accent-deep); text-decoration: underline; text-underline-offset: 3px; }
.footer-links { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 8px; }

/* Reader View */
.reader-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) var(--toc-w);
  max-width: 1120px;
  margin: 0 auto;
  padding: 28px 28px 64px 28px;
  gap: 36px;
  align-items: start;
}
.reader-article { min-width: 0; max-width: 72ch; width: 100%; margin: 0 auto; }
.reader-breadcrumb {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 13px;
  color: var(--ink-muted);
  padding-bottom: 12px;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--hairline);
}
.crumb-path { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.mark-read-btn {
  appearance: none;
  background: var(--surface);
  border: 1px solid var(--hairline-strong);
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 12.5px;
  font-weight: 700;
  padding: 6px 12px;
  min-height: 34px;
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.mark-read-btn.is-done {
  background: var(--success-tint);
  border-color: var(--success-border);
  color: var(--success);
}

/* Prose Typography (Read Mode) */
.prose-body {
  font-family: var(--font-serif);
  font-size: var(--reader-font-size);
  line-height: 1.82;
  color: var(--ink);
}
.prose-body .chapter-header,
.prose-body .front-header {
  margin: 0 0 24px 0;
  padding-bottom: 14px;
  border-bottom: 2px solid var(--vol-accent);
}
.prose-body .chapter-title,
.prose-body .front-title {
  font-family: var(--font-sans);
  font-size: 27px;
  font-weight: 700;
  line-height: 1.3;
  margin: 0;
  color: var(--ink);
}
.prose-body .ch-lead { color: var(--vol-accent); margin-right: 6px; }
.prose-body h3 {
  font-family: var(--font-sans);
  font-size: 20px;
  font-weight: 700;
  margin: 38px 0 14px 0;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--vol-accent-border);
  color: var(--vol-accent-deep);
  scroll-margin-top: calc(var(--topbar-h) + 20px);
}
.prose-body h3.h3-trap { color: var(--danger); border-bottom-color: var(--danger-border); }
.prose-body h4 {
  font-family: var(--font-sans);
  font-size: 17px;
  font-weight: 700;
  margin: 28px 0 10px 0;
  color: var(--ink);
  scroll-margin-top: calc(var(--topbar-h) + 20px);
}
.prose-body h5 {
  font-family: var(--font-sans);
  font-size: 15.5px;
  font-weight: 700;
  margin: 20px 0 8px 0;
  color: var(--ink-secondary);
}
.prose-body p { margin: 0 0 14px 0; }
.prose-body ul, .prose-body ol { margin: 8px 0 16px 0; padding-left: 24px; }
.prose-body li { margin-bottom: 6px; }
.prose-body a { color: var(--vol-accent-deep); text-underline-offset: 3px; }
.prose-body code {
  font-family: var(--font-mono);
  font-size: 0.87em;
  background: var(--surface);
  color: var(--vol-accent-deep);
  padding: 2px 6px;
  border-radius: 3px;
}
.prose-body pre {
  font-family: var(--font-mono);
  font-size: 13.5px;
  line-height: 1.55;
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-top: 2px solid var(--vol-accent);
  border-radius: var(--radius-sm);
  padding: 14px 16px;
  overflow-x: auto;
  margin: 16px 0;
}
.prose-body pre code { background: none; padding: 0; color: var(--ink); font-size: inherit; }
.prose-body blockquote {
  margin: 16px 0;
  padding: 12px 16px;
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-top: 2px solid var(--ink-muted);
  border-radius: var(--radius-sm);
}

.prose-body ol.learning-goals {
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-top: 2px solid var(--vol-accent);
  border-radius: var(--radius-sm);
  padding: 16px 18px 14px 36px;
  margin: 12px 0 22px 0;
}
.prose-body li.li-highlight {
  list-style: none;
  margin: 10px 0 10px -18px;
  padding: 10px 14px;
  background: var(--amber-tint);
  border: 1px solid var(--amber-border);
  border-radius: var(--radius-sm);
  font-family: var(--font-sans);
  font-size: 0.93em;
  line-height: 1.65;
}
.prose-body li.li-highlight strong:first-child { color: var(--amber); }

/* Badges */
.badge {
  display: inline-block;
  font-family: var(--font-sans);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1;
  padding: 4px 8px;
  border-radius: 3px;
  vertical-align: middle;
  margin-left: 6px;
}
.badge-core { background: var(--vol-accent); color: #FFFFFF; }
[data-theme="dark"] .badge-core { color: #0F151B; }
.badge-supp { background: transparent; color: var(--vol-accent-deep); border: 1px solid var(--vol-accent); }
.badge-ext  { background: transparent; color: var(--ink-muted); border: 1px dashed var(--hairline-strong); }
.badge-ver  { background: var(--amber-tint); color: var(--amber); border: 1px solid var(--amber-border); }

/* Callouts & Section Boxes */
.callout {
  border: 1px solid var(--hairline);
  border-top-width: 2.5px;
  border-radius: var(--radius-sm);
  margin: 20px 0;
  overflow: hidden;
  background: var(--surface-elevated);
}
.callout-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  font-family: var(--font-sans);
  font-size: 14px;
  font-weight: 700;
  border-bottom: 1px solid transparent;
}
.callout-svg { width: 16px; height: 16px; flex-shrink: 0; }
.callout-body { padding: 12px 16px; }
.callout-body p:last-child { margin-bottom: 0; }
.callout-trap { border-color: var(--danger-border); border-top-color: var(--danger); }
.callout-trap .callout-header { background: var(--danger-tint); color: var(--danger); border-bottom-color: var(--danger-border); }
.callout-key { border-color: var(--vol-accent-border); border-top-color: var(--vol-accent); }
.callout-key .callout-header { background: var(--vol-accent-tint); color: var(--vol-accent-deep); border-bottom-color: var(--vol-accent-border); }
.callout-tip { border-color: var(--success-border); border-top-color: var(--success); }
.callout-tip .callout-header { background: var(--success-tint); color: var(--success); border-bottom-color: var(--success-border); }
.callout-ext { border-color: var(--hairline-strong); border-top-color: var(--ink-muted); }
.callout-ext .callout-header { background: var(--surface); color: var(--ink-secondary); border-bottom-color: var(--hairline); }
.callout-note { border-color: var(--hairline); border-top-color: var(--vol-accent-deep); }
.callout-note .callout-header { background: var(--surface); color: var(--ink-secondary); border-bottom-color: var(--hairline); }

.section-box {
  margin: 24px 0;
  padding: 16px 18px 14px 18px;
  border-top: 2px solid var(--vol-accent);
  border-bottom: 1px solid var(--vol-accent-border);
  background: var(--surface);
}
.section-box h4:first-child { margin-top: 0; }

/* Tables */
.table-scroll {
  overflow-x: auto;
  margin: 16px 0 22px 0;
  -webkit-overflow-scrolling: touch;
}
.prose-body table, .data-table {
  width: 100%;
  border-collapse: collapse;
  font-family: var(--font-sans);
  font-size: 13.8px;
  line-height: 1.55;
}
.prose-body th, .prose-body td, .data-table th, .data-table td {
  border: 1px solid var(--hairline);
  padding: 9px 11px;
  text-align: left;
  vertical-align: top;
}
.prose-body th, .data-table th {
  background: var(--surface);
  color: var(--vol-accent-deep);
  font-weight: 700;
  border-bottom: 2px solid var(--vol-accent);
}
.data-table th { white-space: nowrap; }
.prose-body table.info-card-table thead { display: none; }
.prose-body table.info-card-table td:first-child {
  width: 24%;
  background: var(--surface);
  color: var(--vol-accent-deep);
  font-weight: 700;
  white-space: nowrap;
}
.prose-body caption {
  font-family: var(--font-sans);
  font-weight: 700;
  font-size: 14px;
  text-align: left;
  color: var(--vol-accent-deep);
  margin-bottom: 8px;
}
.nowrap { white-space: nowrap; }

/* Inline Interactive Simulation Cards inside Reader */
.sim-card {
  background: var(--surface-elevated);
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-md);
  margin: 22px 0;
  overflow: hidden;
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.65;
}
.sim-header-band {
  background: var(--surface);
  border-bottom: 1px solid var(--hairline);
  padding: 12px 16px;
}
.sim-header { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 6px; }
.sim-title { margin: 0 !important; font-size: 15.5px !important; color: var(--vol-accent-deep) !important; }
.sim-hint { font-size: 12px; color: var(--ink-muted); }
.sim-meta { display: flex; flex-wrap: wrap; gap: 6px; }
.sim-tag {
  font-size: 11.5px;
  color: var(--ink-secondary);
  background: var(--surface-elevated);
  border: 1px solid var(--hairline);
  padding: 2px 8px;
  border-radius: 3px;
}
.sim-body { padding: 16px; }
.sim-options { display: flex; flex-direction: column; gap: 8px; margin-top: 14px; }
.sim-opt {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--hairline);
  border-radius: var(--radius-sm);
  background: var(--bg);
  cursor: pointer;
  transition: border-color 150ms var(--ease), background 150ms var(--ease);
}
.sim-opt:hover { border-color: var(--vol-accent); background: var(--vol-accent-tint); }
.sim-opt.is-selected { border-color: var(--vol-accent); background: var(--vol-accent-tint); }
.sim-opt.is-correct { border-color: var(--success); background: var(--success-tint); }
.sim-opt.is-wrong { border-color: var(--danger); background: var(--danger-tint); }
.opt-label { font-weight: 700; color: var(--vol-accent-deep); min-width: 28px; flex-shrink: 0; }
.sim-inline-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--hairline);
}
.sim-inline-exp {
  margin-top: 12px;
  padding: 14px 16px;
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-radius: var(--radius-sm);
  font-size: 14.2px;
  line-height: 1.68;
}
.sim-inline-exp .exp-verdict {
  font-weight: 700;
  margin-bottom: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.exp-verdict.ok { color: var(--success); }
.exp-verdict.err { color: var(--danger); }

/* Highlight pulse when deep-linked from Official Index or Search */
.is-highlighted-target {
  background: var(--amber-tint);
  outline: 2px solid var(--amber);
  outline-offset: 4px;
  border-radius: 3px;
}

/* On-page Right TOC */
.page-toc {
  position: sticky;
  top: calc(var(--topbar-h) + 24px);
  max-height: calc(100vh - var(--topbar-h) - 48px);
  overflow-y: auto;
  border-left: 1px solid var(--hairline);
  padding-left: 14px;
}
.page-toc-title { font-size: 12px; font-weight: 700; color: var(--ink-muted); margin-bottom: 10px; }
.toc-a {
  display: block;
  font-size: 12.8px;
  line-height: 1.45;
  color: var(--ink-muted);
  text-decoration: none;
  padding: 4px 0;
  transition: color 140ms var(--ease);
}
.toc-a:hover { color: var(--ink); }
.toc-a.lvl-4 { padding-left: 12px; font-size: 12.2px; }
.toc-a.is-current { color: var(--vol-accent-deep); font-weight: 700; }

.reader-footer-nav {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 40px;
  padding-top: 20px;
  border-top: 1px solid var(--hairline);
}
.pager-btn {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 14px 16px;
  border: 1px solid var(--hairline);
  border-radius: var(--radius-sm);
  background: var(--surface-elevated);
  color: var(--ink);
  text-align: left;
  font-family: var(--font-sans);
  cursor: pointer;
}
.pager-btn:hover { border-color: var(--vol-accent); }
.pager-btn.is-next { text-align: right; }
.pager-dir { font-size: 12px; color: var(--ink-muted); }
.pager-label { font-size: 14px; font-weight: 700; color: var(--vol-accent-deep); }

/* Operate Mode (Quiz & Official Lookup) */
.operate-container {
  max-width: 980px;
  margin: 0 auto;
  padding: 32px 28px 64px 28px;
}
.operate-header { margin-bottom: 24px; border-bottom: 1px solid var(--hairline); padding-bottom: 16px; }
.operate-header h1 { font-size: 28px; margin: 0 0 8px 0; }
.operate-header p { margin: 0; color: var(--ink-secondary); max-width: 72ch; }

.quiz-controls, .filter-bar {
  background: var(--surface-elevated);
  border: 1px solid var(--hairline);
  border-radius: var(--radius-md);
  padding: 18px;
  margin-bottom: 20px;
}
.control-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}
.filter-bar { display: flex; flex-wrap: wrap; gap: 14px; align-items: end; }
.field { display: flex; flex-direction: column; gap: 6px; font-size: 13px; font-weight: 500; color: var(--ink-secondary); }
.field-grow { flex: 1; min-width: 240px; }
.field select, .field input[type="search"] {
  min-height: 40px;
  padding: 0 12px;
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-sm);
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 14px;
}
.control-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding-top: 14px;
  border-top: 1px solid var(--hairline);
}
.checkbox-label { display: inline-flex; align-items: center; gap: 8px; cursor: pointer; font-size: 14px; min-height: 36px; }
.control-actions { display: flex; flex-wrap: wrap; gap: 8px; }

.quiz-presets { margin-top: 24px; }
.quiz-presets[hidden] { display: none; }
.presets-heading { font-size: 16px; margin: 0 0 12px 0; color: var(--ink-secondary); }
.quiz-presets-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
}
.preset-card {
  appearance: none;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  padding: 16px;
  background: var(--surface-elevated);
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-sm);
  text-align: left;
  cursor: pointer;
  color: var(--ink);
  font-family: var(--font-sans);
  transition: border-color 160ms var(--ease), background 160ms var(--ease);
}
.preset-card:hover { border-color: var(--accent); background: var(--surface); }
.preset-card strong { font-size: 14.5px; line-height: 1.4; }
.preset-card span:last-child { font-size: 12.5px; color: var(--ink-muted); line-height: 1.45; }

.quiz-topbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-radius: var(--radius-sm);
  margin-bottom: 16px;
  font-size: 14px;
}
.quiz-qcard {
  background: var(--surface-elevated);
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-md);
  padding: 22px;
}
.quiz-nav-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--hairline);
}
.quiz-summary {
  background: var(--surface-elevated);
  border: 1px solid var(--accent-border);
  border-radius: var(--radius-md);
  padding: 24px;
}
.score-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 18px;
  margin-bottom: 18px;
}
.score-big { font-size: 40px; font-weight: 700; color: var(--accent-deep); }
.result-meta { font-size: 13.5px; color: var(--ink-muted); margin-bottom: 10px; }
.jump-btn {
  appearance: none;
  background: var(--accent-tint);
  color: var(--accent-deep);
  border: 1px solid var(--accent-border);
  border-radius: 3px;
  padding: 4px 9px;
  font-family: var(--font-mono);
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}
.jump-btn:hover { background: var(--accent); color: #FFFFFF; }
[data-theme="dark"] .jump-btn:hover { color: #0F151B; }
.ans-pill {
  display: inline-block;
  min-width: 24px;
  text-align: center;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 3px;
  background: var(--surface);
  border: 1px solid var(--hairline-strong);
}

/* Search Dialog */
.search-dialog {
  width: min(680px, calc(100vw - 24px));
  max-height: min(76vh, 620px);
  padding: 0;
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-md);
  background: var(--surface-elevated);
  color: var(--ink);
  box-shadow: var(--shadow-dialog);
}
.search-dialog::backdrop { background: rgba(15, 21, 27, 0.55); }
.search-dialog-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--hairline);
}
.search-dialog-head svg { width: 18px; height: 18px; color: var(--ink-muted); flex-shrink: 0; }
.search-dialog-head input {
  flex: 1;
  border: none;
  background: transparent;
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 15px;
  min-height: 36px;
  outline: none;
}
.search-dialog-results {
  overflow-y: auto;
  max-height: calc(min(76vh, 620px) - 64px);
  padding: 8px;
}
.search-hit {
  width: 100%;
  display: block;
  text-align: left;
  padding: 11px 12px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--ink);
  font-family: var(--font-sans);
  cursor: pointer;
}
.search-hit:hover { background: var(--surface); border-color: var(--hairline); }
.search-hit-head { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 14px; margin-bottom: 4px; }
.search-hit-snippet { font-size: 13px; color: var(--ink-muted); line-height: 1.5; }
.search-empty { padding: 28px 16px; text-align: center; color: var(--ink-muted); font-size: 14px; }

/* Responsive Breakpoints */
@media (max-width: 1220px) {
  .reader-layout { grid-template-columns: minmax(0, 1fr); }
  .page-toc { display: none; }
}

@media (max-width: 960px) {
  .mobile-menu-btn { display: inline-flex; }
  .sidebar-close-btn { display: inline-flex; }
  .sidebar {
    transform: translateX(-102%);
    transition: transform 200ms var(--ease);
    width: min(310px, 86vw);
    box-shadow: var(--shadow-dialog);
  }
  .sidebar.is-open { transform: translateX(0); }
  .sidebar-backdrop:not([hidden]) {
    position: fixed;
    inset: var(--topbar-h) 0 0 0;
    background: rgba(15, 21, 27, 0.45);
    z-index: 25;
  }
  .main-content { margin-left: 0; }
  .hero-panel { grid-template-columns: 1fr; }
}

@media (max-width: 720px) {
  :root { --topbar-h: 98px; }
  .topbar {
    height: auto;
    min-height: var(--topbar-h);
    flex-wrap: wrap;
    padding: 8px 12px 0 12px;
    gap: 6px 8px;
  }
  .topbar-left { flex: 1; min-width: 0; }
  .brand-ver, .search-trigger-label, .search-trigger kbd, .font-controls { display: none; }
  .brand-name { font-size: 14px; }
  .primary-nav {
    order: 3;
    width: calc(100% + 24px);
    margin: 4px -12px 0 -12px;
    padding: 4px 8px;
    border-top: 1px solid var(--hairline);
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 4px;
  }
  .nav-tab {
    padding: 6px 4px;
    font-size: 13px;
    min-height: 36px;
    text-align: center;
  }
  .home-container, .reader-layout, .operate-container { padding: 20px 16px 48px 16px; }
  .hero-panel { gap: 20px; padding: 20px 0 22px 0; }
  .hero-panel > * { min-width: 0; }
  .hero-title { font-size: 28px; }
  .downloads { display: grid; }
  .downloads .btn { width: 100%; }
  .release-info { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; }
  .pdf-links { margin: 0; display: grid; grid-template-columns: repeat(5, 1fr); }
  .pdf-links span { grid-column: 1 / -1; }
  .prose-body .chapter-title, .prose-body .front-title { font-size: 23px; }
  .volume-grid { grid-template-columns: 1fr; }
  .reader-footer-nav { grid-template-columns: 1fr; }
}

@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  .sidebar, .nav-tab, .btn, .sim-opt, .read-progress-bar { transition-duration: 0.01ms !important; }
}
"""

SITE_JS = r"""(() => {
  'use strict';

  const STORAGE = {
    theme: 'ipas_theme_v1',
    font: 'ipas_font_v1',
    read: 'ipas_read_chapters_v1',
    wrong: 'ipas_wrong_sims_v1',
  };

  const state = {
    manifest: null,
    volumesCache: {},
    quizBank: null,
    quizMap: {},
    officialIndex: null,
    searchIndex: null,
    view: 'home',
    vol: 'L11',
    chapterId: null,
    readSet: new Set(JSON.parse(localStorage.getItem(STORAGE.read) || '[]')),
    wrongSet: new Set(JSON.parse(localStorage.getItem(STORAGE.wrong) || '[]')),
    quizSession: null,
    tocObserver: null,
  };

  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));

  function saveRead() {
    localStorage.setItem(STORAGE.read, JSON.stringify(Array.from(state.readSet)));
    updateSidebarProgress();
  }
  function saveWrong() {
    localStorage.setItem(STORAGE.wrong, JSON.stringify(Array.from(state.wrongSet)));
    const el = $('#wrong-count');
    if (el) el.textContent = String(state.wrongSet.size);
  }

  // Theme & Font size
  function initPreferences() {
    const qpTheme = new URLSearchParams(location.search).get('theme');
    const savedTheme = localStorage.getItem(STORAGE.theme);
    const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    const theme = (qpTheme === 'dark' || qpTheme === 'light') ? qpTheme : (savedTheme || (prefersDark ? 'dark' : 'light'));
    document.documentElement.setAttribute('data-theme', theme);

    const savedFont = Number(localStorage.getItem(STORAGE.font) || '17');
    const clamped = Math.min(22, Math.max(14, savedFont));
    document.documentElement.style.setProperty('--reader-font-size', `${clamped}px`);
  }

  function toggleTheme() {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem(STORAGE.theme, next);
  }

  function stepFont(delta) {
    const cur = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--reader-font-size'), 10) || 17;
    const next = Math.min(22, Math.max(14, cur + delta));
    document.documentElement.style.setProperty('--reader-font-size', `${next}px`);
    localStorage.setItem(STORAGE.font, String(next));
  }

  // Data loaders
  async function loadJSON(path) {
    const res = await fetch(path);
    if (!res.ok) throw new Error(`無法載入 ${path} (${res.status})`);
    return res.json();
  }

  async function ensureVolume(vol) {
    if (!state.volumesCache[vol]) {
      state.volumesCache[vol] = await loadJSON(`data/vol_${vol}.json`);
    }
    return state.volumesCache[vol];
  }

  async function ensureQuizBank() {
    if (!state.quizBank) {
      state.quizBank = await loadJSON('data/quiz_bank.json');
      state.quizMap = Object.fromEntries(state.quizBank.map(q => [q.id, q]));
    }
    return state.quizBank;
  }

  async function ensureOfficialIndex() {
    if (!state.officialIndex) {
      state.officialIndex = await loadJSON('data/official_index.json');
    }
    return state.officialIndex;
  }

  async function ensureSearchIndex() {
    if (!state.searchIndex) {
      state.searchIndex = await loadJSON('data/search_index.json');
    }
    return state.searchIndex;
  }

  // View Router
  function setView(viewName) {
    state.view = viewName;
    $$('.view-pane').forEach(el => { el.hidden = el.id !== `view-${viewName}`; });
    $$('.nav-tab').forEach(btn => {
      const active = btn.dataset.view === viewName;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    if (viewName !== 'reader') {
      $('#read-progress-bar').style.width = '0%';
    }
    closeMobileSidebar();
    window.scrollTo({ top: 0 });
  }

  // Sidebar
  function renderSidebar() {
    const tree = $('#sidebar-tree');
    const primary = state.manifest.volumes.filter(v => v.level === '初級');
    const inter = state.manifest.volumes.filter(v => v.level === '中級');

    const renderGroup = (label, vols) => {
      let html = `<div class="vol-group-heading">${label}</div>`;
      for (const v of vols) {
        const isPrimary = v.level === '初級';
        const isOpen = v.id === state.vol;
        html += `<div class="vol-accordion" data-vol-acc="${v.id}">
          <button type="button" class="vol-toggle ${isOpen ? 'is-open' : ''}" aria-expanded="${isOpen ? 'true' : 'false'}" data-vol-toggle="${v.id}">
            <span class="vol-pill ${isPrimary ? 'is-primary' : ''}">${v.id}</span>
            <span class="vol-toggle-title">${v.title}</span>
          </button>
          <ul class="vol-chapters" ${isOpen ? '' : 'hidden'}>`;
        for (const ch of v.chapters) {
          const key = `${v.id}/${ch.id}`;
          const done = state.readSet.has(key);
          const active = state.view === 'reader' && state.vol === v.id && state.chapterId === ch.id;
          const labelText = ch.code ? `${ch.code} ${ch.title.replace(/^第\s*\d+\s*章\s*/, '')}` : ch.title;
          html += `<li><button type="button" class="chap-link ${active ? 'is-active' : ''}" data-open-vol="${v.id}" data-open-ch="${ch.id}">
            <span>${escapeHtml(labelText)}</span>${done ? '<span class="chap-done-dot" title="已讀"></span>' : ''}
          </button></li>`;
        }
        html += `</ul></div>`;
      }
      return html;
    };

    tree.innerHTML = renderGroup('初級能力鑑定篇', primary) + renderGroup('中級能力鑑定篇', inter);
    updateSidebarProgress();
  }

  function updateSidebarProgress() {
    if (!state.manifest) return;
    const total = state.manifest.volumes.reduce((acc, v) => acc + v.chapters.filter(c => c.kind === 'chapter').length, 0);
    const done = Array.from(state.readSet).filter(k => k.includes('/ch')).length;
    const pct = total ? Math.round((done / total) * 100) : 0;
    $('#sidebar-progress').innerHTML = `<div>已研讀核心章節：<strong>${done} / ${total}</strong>（${pct}%）</div>
      <div class="sidebar-progress-bar"><div class="sidebar-progress-fill" style="width:${pct}%"></div></div>`;
  }

  function openMobileSidebar() {
    $('#sidebar').classList.add('is-open');
    $('#sidebar-backdrop').hidden = false;
    $('#btn-sidebar-toggle').setAttribute('aria-expanded', 'true');
  }
  function closeMobileSidebar() {
    $('#sidebar').classList.remove('is-open');
    $('#sidebar-backdrop').hidden = true;
    $('#btn-sidebar-toggle').setAttribute('aria-expanded', 'false');
  }

  // Home View
  function renderHome() {
    const { totals, volumes, version, reviewDate } = state.manifest;
    $('#header-ver').textContent = `${version} · 初級＋中級`;
    $('#m-volumes').textContent = `${totals.volumes} 冊`;
    $('#m-chapters').textContent = `${totals.chapters} 章`;
    $('#m-sims').textContent = `${totals.sims} 題`;
    $('#m-officials').textContent = `${totals.officials} 題`;
    $('#footer-date').textContent = `查核日：${reviewDate}`;

    const makeCard = (v) => {
      const isPrimary = v.level === '初級';
      const firstCh = v.chapters.find(c => c.kind === 'chapter') || v.chapters[0];
      return `<article class="vol-card ${isPrimary ? 'is-primary' : ''}">
        <div>
          <div class="vol-card-top">
            <span class="vol-pill ${isPrimary ? 'is-primary' : ''}">${v.id}</span>
            <span class="vol-card-track">${escapeHtml(v.track)}</span>
          </div>
          <h3>${escapeHtml(v.title)}</h3>
          <div class="vol-card-stats">
            <span>${v.chaptersCount} 章</span>
            <span>公告試題對位 ${v.officialTotal} 題</span>
            <span>模擬題 ${v.simTotal} 題</span>
          </div>
        </div>
        <div class="vol-card-actions">
          <button type="button" class="btn btn-primary" data-open-vol="${v.id}" data-open-ch="${firstCh.id}">開始閱讀</button>
          <button type="button" class="btn btn-secondary" data-quiz-vol="${v.id}">本冊測驗</button>
        </div>
      </article>`;
    };

    $('#grid-primary').innerHTML = volumes.filter(v => v.level === '初級').map(makeCard).join('');
    $('#grid-intermediate').innerHTML = volumes.filter(v => v.level === '中級').map(makeCard).join('');
  }

  // Reader View
  async function openChapter(vol, chId, anchor = '') {
    const volData = await ensureVolume(vol);
    await ensureQuizBank();
    const chIdx = volData.chapters.findIndex(c => c.id === chId);
    const ch = chIdx >= 0 ? volData.chapters[chIdx] : volData.chapters[0];

    state.vol = vol;
    state.chapterId = ch.id;
    document.documentElement.setAttribute('data-volume', vol);
    setView('reader');
    renderSidebar();

    const key = `${vol}/${ch.id}`;
    const isDone = state.readSet.has(key);
    $('#reader-breadcrumb').innerHTML = `
      <div class="crumb-path">
        <span class="vol-pill ${volData.meta.level === '初級' ? 'is-primary' : ''}">${vol}</span>
        <span>${escapeHtml(volData.meta.title)}</span>
        <span aria-hidden="true">/</span>
        <strong>${escapeHtml(ch.title)}</strong>
      </div>
      <button type="button" class="mark-read-btn ${isDone ? 'is-done' : ''}" id="btn-mark-read">${isDone ? '✓ 已標記研讀' : '標記本章已讀'}</button>
    `;

    $('#btn-mark-read').addEventListener('click', () => {
      if (state.readSet.has(key)) state.readSet.delete(key);
      else state.readSet.add(key);
      saveRead();
      const nowDone = state.readSet.has(key);
      const btn = $('#btn-mark-read');
      btn.classList.toggle('is-done', nowDone);
      btn.textContent = nowDone ? '✓ 已標記研讀' : '標記本章已讀';
      renderSidebar();
    });

    const body = $('#reader-body');
    body.innerHTML = ch.html;
    wireInlineSimCards(body);

    // On-page TOC
    const tocList = $('#page-toc-list');
    if (ch.toc && ch.toc.length) {
      tocList.innerHTML = ch.toc.map(item =>
        `<a class="toc-a lvl-${item.level}" href="#read/${vol}/${ch.id}/${item.id}" data-toc-id="${item.id}">${escapeHtml(item.text)}</a>`
      ).join('');
      setupTocObserver(ch.toc);
    } else {
      tocList.innerHTML = '<span style="font-size:12.5px;color:var(--ink-muted)">本篇無子節</span>';
    }

    // Prev/Next chapter navigation
    const prev = chIdx > 0 ? volData.chapters[chIdx - 1] : null;
    const next = chIdx < volData.chapters.length - 1 ? volData.chapters[chIdx + 1] : null;
    $('#reader-footer-nav').innerHTML = `
      ${prev ? `<button type="button" class="pager-btn" data-open-vol="${vol}" data-open-ch="${prev.id}"><span class="pager-dir">← 上一篇</span><span class="pager-label">${escapeHtml(prev.title)}</span></button>` : '<div></div>'}
      ${next ? `<button type="button" class="pager-btn is-next" data-open-vol="${vol}" data-open-ch="${next.id}"><span class="pager-dir">下一篇 →</span><span class="pager-label">${escapeHtml(next.title)}</span></button>` : '<div></div>'}
    `;

    history.replaceState(null, '', `#read/${vol}/${ch.id}${anchor ? '/' + anchor : ''}`);

    if (anchor) {
      requestAnimationFrame(() => {
        const target = document.getElementById(anchor);
        if (target) {
          target.scrollIntoView({ behavior: 'smooth', block: 'start' });
          target.classList.add('is-highlighted-target');
          setTimeout(() => target.classList.remove('is-highlighted-target'), 2600);
        }
      });
    }
  }

  function wireInlineSimCards(container) {
    $$('.sim-card[data-sim-id]', container).forEach(card => {
      const simId = card.dataset.simId;
      const item = state.quizMap[simId];
      if (!item) return;

      const hint = $('.sim-hint', card);
      if (hint) hint.textContent = '點選選項即時核對解析';

      const body = $('.sim-body', card);
      const actions = document.createElement('div');
      actions.className = 'sim-inline-actions';
      actions.innerHTML = `
        <span class="sim-hint">點擊 (A)–(D) 選項作答</span>
        <button type="button" class="btn btn-ghost" style="min-height:34px;padding:0 12px;font-size:13px" data-reveal-exp>直接查看詳解</button>
      `;
      const expBox = document.createElement('div');
      expBox.className = 'sim-inline-exp';
      expBox.hidden = true;
      body.appendChild(actions);
      body.appendChild(expBox);

      const showExplanation = (picked) => {
        const isCorrect = picked && picked === item.answer;
        $$('.sim-opt', card).forEach(optEl => {
          const ltr = $('.opt-label', optEl).textContent.replace(/[()]/g, '').trim();
          optEl.classList.remove('is-selected', 'is-correct', 'is-wrong');
          if (ltr === item.answer) optEl.classList.add('is-correct');
          else if (picked && ltr === picked) optEl.classList.add('is-wrong');
        });
        if (picked) {
          if (isCorrect) state.wrongSet.delete(simId);
          else state.wrongSet.add(simId);
          saveWrong();
        }
        const verdictHtml = picked
          ? (isCorrect
              ? `<div class="exp-verdict ok">✓ 答對了！正確答案：${item.answer}</div>`
              : `<div class="exp-verdict err">✕ 您選擇 (${picked})，正確答案為 (${item.answer})（已加入錯題本）</div>`)
          : `<div class="exp-verdict ok">正確答案：${item.answer}</div>`;
        expBox.innerHTML = verdictHtml + item.explanationHtml;
        expBox.hidden = false;
      };

      $$('.sim-opt', card).forEach(optEl => {
        optEl.setAttribute('role', 'button');
        optEl.setAttribute('tabindex', '0');
        const pick = () => {
          const ltr = $('.opt-label', optEl).textContent.replace(/[()]/g, '').trim();
          showExplanation(ltr);
        };
        optEl.addEventListener('click', pick);
        optEl.addEventListener('keydown', e => {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); }
        });
      });

      $('[data-reveal-exp]', actions).addEventListener('click', () => {
        if (!expBox.hidden) { expBox.hidden = true; return; }
        showExplanation(null);
      });
    });
  }

  function setupTocObserver(toc) {
    if (state.tocObserver) state.tocObserver.disconnect();
    const links = new Map($$('.toc-a', $('#page-toc-list')).map(a => [a.dataset.tocId, a]));
    state.tocObserver = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          links.forEach(a => a.classList.remove('is-current'));
          const hit = links.get(entry.target.id);
          if (hit) hit.classList.add('is-current');
          break;
        }
      }
    }, { rootMargin: '-72px 0px -70% 0px' });

    toc.forEach(item => {
      const el = document.getElementById(item.id);
      if (el) state.tocObserver.observe(el);
    });
  }

  // Quiz Engine
  async function initQuizView(presetVol = null) {
    await ensureQuizBank();
    const volSel = $('#q-vol');
    if (!volSel.options.length) {
      volSel.innerHTML = `<option value="ALL">全部五冊（${state.quizBank.length} 題）</option>` +
        state.manifest.volumes.map(v => `<option value="${v.id}">${v.id} ${v.title}（${v.simTotal} 題）</option>`).join('');
    }
    if (presetVol) volSel.value = presetVol;
    populateQuizChapters();
    saveWrong();
    setView('quiz');
    history.replaceState(null, '', '#quiz');
  }

  function populateQuizChapters() {
    const vol = $('#q-vol').value;
    const chSel = $('#q-chap');
    if (vol === 'ALL') {
      chSel.innerHTML = '<option value="ALL">全部章節</option>';
      return;
    }
    const vObj = state.manifest.volumes.find(v => v.id === vol);
    const chs = vObj ? vObj.chapters.filter(c => c.kind === 'chapter') : [];
    chSel.innerHTML = '<option value="ALL">本冊全部章節</option>' +
      chs.map(c => `<option value="${c.id}">${escapeHtml(c.code + ' ' + c.title)}（${c.simCount} 題）</option>`).join('');
  }

  function startQuizSession() {
    const vol = $('#q-vol').value;
    const chap = $('#q-chap').value;
    const mode = $('#q-mode').value;
    const countVal = $('#q-count').value;
    const wrongOnly = $('#q-wrong-only').checked;

    let pool = state.quizBank.filter(q => {
      if (vol !== 'ALL' && q.volume !== vol) return false;
      if (chap !== 'ALL' && q.chapter !== chap) return false;
      if (wrongOnly && !state.wrongSet.has(q.id)) return false;
      return true;
    });

    if (!pool.length) {
      const stage = $('#quiz-stage');
      stage.hidden = false;
      stage.innerHTML = `<div class="quiz-summary"><p>目前篩選條件下沒有符合的題目${wrongOnly ? '（錯題本為空）' : ''}，請調整冊別或取消「僅練習錯題本」。</p></div>`;
      return;
    }

    // Fisher-Yates shuffle
    pool = [...pool];
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    if (countVal !== 'ALL') pool = pool.slice(0, Number(countVal));

    if (state.quizSession && state.quizSession.timerId) clearInterval(state.quizSession.timerId);
    state.quizSession = {
      mode,
      questions: pool,
      idx: 0,
      picks: {},
      submitted: false,
      startedAt: Date.now(),
      timerId: null,
    };

    const presets = $('#quiz-presets');
    if (presets) presets.hidden = true;
    $('#quiz-stage').hidden = false;
    renderQuizQuestion();

    if (mode === 'exam') {
      state.quizSession.timerId = setInterval(() => {
        const el = $('#quiz-timer');
        if (!el || !state.quizSession || state.quizSession.submitted) return;
        const sec = Math.floor((Date.now() - state.quizSession.startedAt) / 1000);
        const mm = String(Math.floor(sec / 60)).padStart(2, '0');
        const ss = String(sec % 60).padStart(2, '0');
        el.textContent = `已作答時間 ${mm}:${ss}`;
      }, 1000);
    }
  }

  function renderQuizQuestion() {
    const s = state.quizSession;
    const stage = $('#quiz-stage');
    if (s.submitted) { renderQuizSummary(); return; }

    const q = s.questions[s.idx];
    const picked = s.picks[q.id];
    const answeredCount = Object.keys(s.picks).length;
    const showImmediate = s.mode === 'practice' && Boolean(picked);

    const optHtml = ['A', 'B', 'C', 'D'].filter(k => q.options[k]).map(ltr => {
      let cls = 'sim-opt';
      if (showImmediate) {
        if (ltr === q.answer) cls += ' is-correct';
        else if (ltr === picked) cls += ' is-wrong';
      } else if (ltr === picked) {
        cls += ' is-selected';
      }
      return `<div class="${cls}" role="button" tabindex="0" data-pick="${ltr}">
        <span class="opt-label">(${ltr})</span>
        <span class="opt-text">${(q.optionsHtml && q.optionsHtml[ltr]) || escapeHtml(q.options[ltr])}</span>
      </div>`;
    }).join('');

    let expHtml = '';
    if (showImmediate) {
      const ok = picked === q.answer;
      expHtml = `<div class="sim-inline-exp">
        <div class="exp-verdict ${ok ? 'ok' : 'err'}">${ok ? '✓ 答對了！正確答案：' + q.answer : '✕ 您選擇 (' + picked + ')，正確答案為 (' + q.answer + ')（已加入錯題本）'}</div>
        ${q.explanationHtml}
      </div>`;
    }

    stage.innerHTML = `
      <div class="quiz-topbar">
        <div>第 <strong>${s.idx + 1} / ${s.questions.length}</strong> 題（已作答 ${answeredCount} 題）</div>
        <div>
          <span class="vol-pill ${q.level === '初級' ? 'is-primary' : ''}">${q.volume}</span>
          <span style="margin-left:6px;color:var(--ink-secondary)">${escapeHtml(q.chapterTitle)}</span>
        </div>
        <div id="quiz-timer">${s.mode === 'exam' ? '計時模擬中' : '即時解析模式'}</div>
      </div>
      <div class="quiz-qcard">
        <div class="sim-header" style="margin-bottom:10px">
          <h3 class="sim-title" style="margin:0;border:none;padding:0">模擬題 ${escapeHtml(q.id)}</h3>
          <div class="sim-meta">
            <span class="sim-tag">${escapeHtml(q.type)}</span>
            <span class="sim-tag">難度：${escapeHtml(q.difficulty)}</span>
            ${q.code ? `<span class="sim-tag">${escapeHtml(q.code)}</span>` : ''}
          </div>
        </div>
        <div class="prose-body" style="font-size:15.5px">${q.stemHtml}</div>
        <div class="sim-options">${optHtml}</div>
        ${expHtml}
        <div class="quiz-nav-row">
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-secondary" id="q-prev" ${s.idx === 0 ? 'disabled' : ''}>← 上一題</button>
            <button type="button" class="btn btn-secondary" id="q-next" ${s.idx === s.questions.length - 1 ? 'disabled' : ''}>下一題 →</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost" data-open-vol="${q.volume}" data-open-ch="${q.chapter}">檢視本章教材</button>
            <button type="button" class="btn btn-primary" id="q-finish">交卷並查看總分</button>
          </div>
        </div>
      </div>
    `;

    $$('[data-pick]', stage).forEach(el => {
      const choose = () => {
        const ltr = el.dataset.pick;
        s.picks[q.id] = ltr;
        if (s.mode === 'practice') {
          if (ltr === q.answer) state.wrongSet.delete(q.id);
          else state.wrongSet.add(q.id);
          saveWrong();
        }
        renderQuizQuestion();
      };
      el.addEventListener('click', choose);
      el.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); }
      });
    });

    const prevBtn = $('#q-prev', stage);
    const nextBtn = $('#q-next', stage);
    if (prevBtn) prevBtn.addEventListener('click', () => { s.idx = Math.max(0, s.idx - 1); renderQuizQuestion(); });
    if (nextBtn) nextBtn.addEventListener('click', () => { s.idx = Math.min(s.questions.length - 1, s.idx + 1); renderQuizQuestion(); });
    $('#q-finish', stage).addEventListener('click', () => {
      s.submitted = true;
      if (s.timerId) clearInterval(s.timerId);
      for (const item of s.questions) {
        const p = s.picks[item.id];
        if (p && p === item.answer) state.wrongSet.delete(item.id);
        else state.wrongSet.add(item.id);
      }
      saveWrong();
      renderQuizSummary();
    });
  }

  function renderQuizSummary() {
    const s = state.quizSession;
    const total = s.questions.length;
    let correct = 0;
    const reviewItems = s.questions.map((q, idx) => {
      const picked = s.picks[q.id] || '未作答';
      const ok = picked === q.answer;
      if (ok) correct++;
      return `<details style="border:1px solid var(--hairline);border-radius:4px;padding:12px 14px;margin-bottom:10px;background:var(--bg)" ${ok ? '' : 'open'}>
        <summary style="cursor:pointer;font-weight:700;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <span>${ok ? '✓' : '✕'} 第 ${idx + 1} 題 · ${escapeHtml(q.id)}（${escapeHtml(q.volume)}）</span>
          <span style="color:${ok ? 'var(--success)' : 'var(--danger)'}">作答：${picked} ｜ 正解：${q.answer}</span>
        </summary>
        <div style="margin-top:12px">
          <div class="prose-body" style="font-size:14.5px">${q.stemHtml}</div>
          <div class="sim-inline-exp">${q.explanationHtml}</div>
          <div style="margin-top:10px"><button type="button" class="jump-btn" data-open-vol="${q.volume}" data-open-ch="${q.chapter}">前往 ${q.volume} ${escapeHtml(q.chapterTitle)}</button></div>
        </div>
      </details>`;
    }).join('');

    const pct = Math.round((correct / total) * 100);
    const passed = pct >= 70;
    $('#quiz-stage').innerHTML = `
      <div class="quiz-summary">
        <div class="score-banner">
          <div class="score-big">${pct} 分</div>
          <div>答對 <strong>${correct} / ${total}</strong> 題｜${passed ? '已達 iPAS 70 分及格門檻' : '未達 70 分門檻，錯題已自動收錄至錯題本'}</div>
        </div>
        <div style="margin-bottom:20px;display:flex;gap:10px;flex-wrap:wrap">
          <button type="button" class="btn btn-primary" id="btn-retry-quiz">重新抽題練習</button>
        </div>
        ${reviewItems}
      </div>
    `;
    $('#btn-retry-quiz').addEventListener('click', startQuizSession);
  }

  // Official Index Lookup
  async function initOfficialView(presetExam = null) {
    await ensureOfficialIndex();
    if (presetExam) $('#off-exam').value = presetExam;
    renderOfficialTable();
    setView('official');
    history.replaceState(null, '', '#official');
  }

  function renderOfficialTable() {
    if (!state.officialIndex) return;
    const q = $('#off-query').value.trim().toLowerCase();
    const exam = $('#off-exam').value;
    const vol = $('#off-vol').value;

    const filtered = state.officialIndex.filter(r => {
      if (exam !== 'ALL' && r.exam !== exam) return false;
      if (vol !== 'ALL' && r.volume !== vol) return false;
      if (q && /^l[12]\d{4}$/.test(q)) return r.code.toLowerCase() === q;
      if (q) {
        const hay = `${r.id} ${r.exam} ${r.volume} ${r.code} 舊${r.oldCode} ${r.summary} ${r.chapterTitle} ${r.section}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    $('#off-meta').textContent = `顯示 ${filtered.length} / ${state.officialIndex.length} 筆官方公告試題對位紀錄`;
    $('#off-tbody').innerHTML = filtered.map(r => `
      <tr>
        <td class="nowrap"><code>${escapeHtml(r.id)}</code></td>
        <td class="nowrap">${escapeHtml(r.exam)}</td>
        <td class="nowrap"><span class="vol-pill ${r.level === '初級' ? 'is-primary' : ''}">${r.volume}</span></td>
        <td class="nowrap"><span class="ans-pill">${escapeHtml(r.answer)}</span></td>
        <td class="nowrap">${escapeHtml(r.page)}</td>
        <td>${escapeHtml(r.summary || r.chapterTitle)}<br><small>115.12 ${escapeHtml(r.code)} · 舊${escapeHtml(r.oldCode)}</small></td>
        <td class="nowrap"><button type="button" class="jump-btn" data-open-vol="${r.volume}" data-open-ch="${r.chapter}" data-open-anchor="${r.anchor}">${escapeHtml(r.section)}</button></td>
      </tr>
    `).join('');
  }

  // Global Search Dialog
  async function openSearchDialog() {
    await ensureSearchIndex();
    const dlg = $('#search-dialog');
    dlg.showModal();
    const inp = $('#global-search-input');
    inp.focus();
    inp.select();
    renderSearchResults(inp.value);
  }

  function renderSearchResults(rawQuery) {
    const box = $('#global-search-results');
    const q = rawQuery.trim().toLowerCase();
    if (!q) {
      box.innerHTML = '<div class="search-empty">輸入關鍵字搜尋五冊教科書章節與重點，例如：<code>MCP</code>、<code>RLM</code>、<code>Context Rot</code>、<code>SKILL.md</code>、<code>TCO</code>、<code>人工智慧基本法</code>。</div>';
      return;
    }
    const tokens = q.split(/\s+/).filter(Boolean);
    const hits = [];
    for (const item of state.searchIndex) {
      const hay = `${item.v} ${item.code} ${item.t} ${item.body}`.toLowerCase();
      if (tokens.every(tok => hay.includes(tok))) {
        let score = item.t.toLowerCase().includes(q) ? 10 : 1;
        if (item.k === 'section') score += 2;
        hits.push({ item, score });
      }
    }
    hits.sort((a, b) => b.score - a.score);
    const top = hits.slice(0, 30);
    if (!top.length) {
      box.innerHTML = `<div class="search-empty">找不到符合「${escapeHtml(rawQuery)}」的段落，請嘗試縮短關鍵字或切換中英文術語。</div>`;
      return;
    }
    box.innerHTML = top.map(({ item }) => `
      <button type="button" class="search-hit" data-open-vol="${item.v}" data-open-ch="${item.c}" data-open-anchor="${item.a}">
        <div class="search-hit-head">
          <span class="vol-pill ${(item.v === 'L11' || item.v === 'L12') ? 'is-primary' : ''}">${item.v}</span>
          <span>${escapeHtml(item.t)}</span>
        </div>
        <div class="search-hit-snippet">${escapeHtml(item.s)}</div>
      </button>
    `).join('');
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  }

  // Global Event Delegation
  function wireEvents() {
    $('#btn-theme').addEventListener('click', toggleTheme);
    $('#btn-font-inc').addEventListener('click', () => stepFont(1));
    $('#btn-font-dec').addEventListener('click', () => stepFont(-1));
    $('#btn-sidebar-toggle').addEventListener('click', () => {
      if ($('#sidebar').classList.contains('is-open')) closeMobileSidebar();
      else openMobileSidebar();
    });
    $('#btn-sidebar-close').addEventListener('click', closeMobileSidebar);
    $('#sidebar-backdrop').addEventListener('click', closeMobileSidebar);

    $('#brand-home').addEventListener('click', e => { e.preventDefault(); setView('home'); history.replaceState(null, '', '#home'); });
    $$('.nav-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        const v = btn.dataset.view;
        if (v === 'home') { setView('home'); history.replaceState(null, '', '#home'); }
        else if (v === 'reader') openChapter(state.vol, state.chapterId || 'ch01');
        else if (v === 'quiz') initQuizView();
        else if (v === 'official') initOfficialView();
      });
    });

    $('#btn-start-l11').addEventListener('click', () => openChapter('L11', 'ch01'));
    $('#btn-start-quiz').addEventListener('click', () => initQuizView('L11'));
    $('#btn-start-official').addEventListener('click', () => initOfficialView('ALL'));

    $('#q-vol').addEventListener('change', populateQuizChapters);
    $('#btn-launch-quiz').addEventListener('click', startQuizSession);
    $('#btn-clear-wrong').addEventListener('click', () => {
      state.wrongSet.clear();
      saveWrong();
    });

    $('#off-query').addEventListener('input', renderOfficialTable);
    $('#off-exam').addEventListener('change', renderOfficialTable);
    $('#off-vol').addEventListener('change', renderOfficialTable);

    $('#btn-open-search').addEventListener('click', openSearchDialog);
    $('#btn-close-search').addEventListener('click', () => $('#search-dialog').close());
    $('#global-search-input').addEventListener('input', e => renderSearchResults(e.target.value));
    $('#search-dialog').addEventListener('click', e => {
      if (e.target === $('#search-dialog')) $('#search-dialog').close();
    });

    document.addEventListener('click', e => {
      const volToggle = e.target.closest('[data-vol-toggle]');
      if (volToggle) {
        const acc = volToggle.closest('.vol-accordion');
        const list = $('.vol-chapters', acc);
        const willOpen = list.hidden;
        list.hidden = !willOpen;
        volToggle.classList.toggle('is-open', willOpen);
        volToggle.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
        return;
      }
      const openTarget = e.target.closest('[data-open-vol]');
      if (openTarget) {
        if ($('#search-dialog').open) $('#search-dialog').close();
        openChapter(openTarget.dataset.openVol, openTarget.dataset.openCh, openTarget.dataset.openAnchor || '');
        return;
      }
      const quizVol = e.target.closest('[data-quiz-vol]');
      if (quizVol) {
        initQuizView(quizVol.dataset.quizVol);
        return;
      }
      const preset = e.target.closest('[data-preset-vol]');
      if (preset) {
        $('#q-vol').value = preset.dataset.presetVol;
        populateQuizChapters();
        $('#q-mode').value = preset.dataset.presetMode;
        $('#q-count').value = preset.dataset.presetCount;
        $('#q-wrong-only').checked = false;
        startQuizSession();
      }
    });

    document.addEventListener('keydown', e => {
      if ((e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) {
        e.preventDefault();
        openSearchDialog();
      } else if (e.key === 'Escape') {
        closeMobileSidebar();
      }
    });

    window.addEventListener('scroll', () => {
      if (state.view !== 'reader') return;
      const doc = document.documentElement;
      const max = doc.scrollHeight - doc.clientHeight;
      const pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
      $('#read-progress-bar').style.width = `${pct.toFixed(1)}%`;
    }, { passive: true });
  }

  async function handleHashRoute() {
    const hash = location.hash.replace(/^#/, '');
    if (hash.startsWith('read/')) {
      const [, v, c, a] = hash.split('/');
      if (v && c) {
        if (state.view === 'reader' && state.vol === v && state.chapterId === c) {
          if (a) {
            const target = document.getElementById(a);
            if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
          return;
        }
        await openChapter(v, c, a || '');
        return;
      }
    } else if (hash === 'quiz') {
      if (state.view !== 'quiz') await initQuizView();
      return;
    } else if (hash === 'official') {
      if (state.view !== 'official') await initOfficialView();
      return;
    } else if (hash === 'home' || hash === '') {
      setView('home');
    }
  }

  async function boot() {
    initPreferences();
    wireEvents();
    state.manifest = await loadJSON('data/manifest.json');
    renderHome();
    renderSidebar();

    window.addEventListener('hashchange', () => {
      handleHashRoute().catch(console.error);
    });
    await handleHashRoute();
  }

  boot().catch(err => {
    console.error(err);
    $('#main-content').innerHTML = `<div style="padding:40px;max-width:640px;margin:0 auto"><h2>載入教材資料失敗</h2><p>${escapeHtml(err.message)}</p><p>請透過本機 HTTP 伺服器或 GitHub Pages 開啟（瀏覽器安全政策不允許直接以 <code>file://</code> 讀取 JSON）。</p></div>`;
  });
})();
"""


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    manifest = build_data()
    page = SITE_HTML.replace("{{RELEASE_DOWNLOADS}}", release_downloads())
    (OUT_DIR / "index.html").write_text(page, encoding="utf-8")
    (ASSETS_DIR / "site.css").write_text(SITE_CSS, encoding="utf-8")
    (ASSETS_DIR / "site.js").write_text(SITE_JS, encoding="utf-8")
    t = manifest["totals"]
    print(f"Site built → {OUT_DIR / 'index.html'}")
    print(f"  Volumes: {t['volumes']} | Chapters: {t['chapters']} | Interactive Sims: {t['sims']} | Official Index: {t['officials']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
