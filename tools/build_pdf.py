#!/usr/bin/env python3
"""Compile a volume's Markdown sources into an editorial A4 textbook HTML & PDF.

    python3 tools/build_pdf.py L11            # -> build/L11/L11_v0.5.0.pdf
    python3 tools/build_pdf.py L21 --draft    # -> build/L21/L21_v0.5.0_校訂稿.pdf
    python3 tools/build_pdf.py L12 --html-only
    python3 tools/build_pdf.py --all

Pipeline: book/<VOL>/v0.3/*.md -> Editorial HTML (+ Print CSS + SVG Icons + TOC) -> Chrome/WeasyPrint -> A4 PDF

Design System (Impeccable / Frontend Design / UI/UX Pro Max):
- Restrained editorial book typography (Noto Serif TC body + Noto Sans TC headings + DejaVu Sans Mono).
- Series palette: Deep Academic Indigo (#233F6B) for Primary (L11/L12); Deep Harbor Teal (#0F5C6E) for Intermediate (L21/L22/L23).
- Zero system emojis (uniform-stroke inline SVGs), zero repetitive left-bar rounded boxes, scoped .learning-goals <ol>,
  auto-generated Table of Contents, structured cover page, grayscale-legible >= 4.5:1 contrast.
"""
from __future__ import annotations

import argparse
import html
import math
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_files import read_expanded, render_stats, volume_dir, volume_files  # noqa: E402

BOOK_VERSION = "v0.5.0"
REVIEW_DATE = "中華民國 115 年 12 月 31 日"

VOLUME_META = {
    "L11": {
        "level": "初級",
        "track": "初級第 I 冊｜必考科目一",
        "title": "人工智慧基礎概論",
        "full_title": "iPAS AI應用規劃師（初級）考綱教科書　初級第 I 冊（L11）",
        "short_header": "初級第 I 冊（L11）人工智慧基礎概論",
        "primary": "#233F6B",
        "primary_deep": "#182D4F",
        "primary_tint": "#EDF2F8",
        "primary_border": "#C5D4E8",
        "exam_scope": "經濟部 iPAS《評鑑內容範圍參考》115.12 版｜對齊初級學習指引與 114-4～115-4 五場公告試題",
    },
    "L12": {
        "level": "初級",
        "track": "初級第 II 冊｜必考科目二",
        "title": "生成式／代理式 AI 應用與規劃",
        "full_title": "iPAS AI應用規劃師（初級）考綱教科書　初級第 II 冊（L12）",
        "short_header": "初級第 II 冊（L12）生成式／代理式 AI 應用與規劃",
        "primary": "#233F6B",
        "primary_deep": "#182D4F",
        "primary_tint": "#EDF2F8",
        "primary_border": "#C5D4E8",
        "exam_scope": "經濟部 iPAS《評鑑內容範圍參考》115.12 版｜對齊初級學習指引與 114-4～115-4 五場公告試題",
    },
    "L21": {
        "level": "中級",
        "track": "中級第 I 冊｜共通必考科目",
        "title": "人工智慧技術應用與規劃",
        "full_title": "iPAS AI應用規劃師（中級）考綱教科書　第 I 冊（L21）",
        "short_header": "中級第 I 冊（L21）人工智慧技術應用與規劃",
        "primary": "#0F5C6E",
        "primary_deep": "#0A4250",
        "primary_tint": "#EBF4F6",
        "primary_border": "#BDD8DE",
        "exam_scope": "經濟部 iPAS《評鑑內容範圍參考》115.12 版｜含 114-2、115-1、115-2 索引與 115-4 新考點",
        "review_date": "中華民國 115 年 12 月 31 日",
    },
    "L22": {
        "level": "中級",
        "track": "中級第 II 冊｜數據分析專業路線",
        "title": "大數據處理分析與應用",
        "full_title": "iPAS AI應用規劃師（中級）考綱教科書　第 II 冊（L22）",
        "short_header": "中級第 II 冊（L22）大數據處理分析與應用",
        "primary": "#0F5C6E",
        "primary_deep": "#0A4250",
        "primary_tint": "#EBF4F6",
        "primary_border": "#BDD8DE",
        "exam_scope": "經濟部 iPAS《評鑑內容範圍參考》115.12 版｜含 114-2、115-1、115-2 索引與 115-4 新考點",
        "review_date": "中華民國 115 年 12 月 31 日",
    },
    "L23": {
        "level": "中級",
        "track": "中級第 III 冊｜機器學習專業路線",
        "title": "機器學習技術與應用",
        "full_title": "iPAS AI應用規劃師（中級）考綱教科書　第 III 冊（L23）",
        "short_header": "中級第 III 冊（L23）機器學習技術與應用",
        "primary": "#0F5C6E",
        "primary_deep": "#0A4250",
        "primary_tint": "#EBF4F6",
        "primary_border": "#BDD8DE",
        "exam_scope": "經濟部 iPAS《評鑑內容範圍參考》115.12 版｜含 114-2、115-1、115-2 索引與 115-4 新考點",
        "review_date": "中華民國 115 年 12 月 31 日",
    },
}

BODY_CJK = "Noto Serif TC"
HEAD_CJK = "Noto Sans TC"
BODY_LATIN = "DejaVu Serif"
HEAD_LATIN = "DejaVu Sans"
MONO = "DejaVu Sans Mono"

BODY_STACK = f'"{BODY_CJK}", "{BODY_LATIN}", "Microsoft JhengHei", serif'
HEAD_STACK = f'"{HEAD_CJK}", "{HEAD_LATIN}", "Microsoft JhengHei", sans-serif'
MONO_STACK = f'"{MONO}", Consolas, monospace'

# Uniform-stroke inline SVG icons (zero system emojis, crisp in vector PDF & grayscale print)
CALLOUT_SVGS = {
    "trap": '<svg class="callout-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    "key": '<svg class="callout-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>',
    "tip": '<svg class="callout-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
    "ext": '<svg class="callout-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
    "note": '<svg class="callout-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
}


def build_css(meta: dict) -> str:
    return """
@page {
  size: A4;
  margin: 22mm 18mm 20mm 18mm;
  @top-left {
    content: "%(short_header)s";
    font-size: 8pt;
    color: #52606D;
    font-family: %(head)s;
    border-bottom: 0.4pt solid #D9E2EC;
    padding-bottom: 2mm;
    margin-bottom: 3mm;
  }
  @top-right {
    content: "iPAS AI 應用規劃師考綱教科書 %(version)s";
    font-size: 8pt;
    color: #52606D;
    font-family: %(head)s;
    border-bottom: 0.4pt solid #D9E2EC;
    padding-bottom: 2mm;
    margin-bottom: 3mm;
  }
  @bottom-center {
    content: "— " counter(page) " —";
    font-size: 8.5pt;
    color: #52606D;
    font-family: %(head)s;
    font-variant-numeric: tabular-nums;
  }
}
@page :first {
  margin: 20mm 18mm 18mm 18mm;
  @top-left { content: none; border-bottom: none; }
  @top-right { content: none; border-bottom: none; }
  @bottom-center { content: none; }
}

:root {
  --primary: %(primary)s;
  --primary-deep: %(primary_deep)s;
  --primary-tint: %(primary_tint)s;
  --primary-border: %(primary_border)s;
  --ink: #17202A;
  --ink-secondary: #435261;
  --ink-muted: #5C6B7A;
  --paper: #FFFFFF;
  --surface: #F7F9FA;
  --hairline: #D4DDE5;
  --danger: #9B1C1C;
  --danger-tint: #FDF2F2;
  --danger-border: #E8B8B8;
  --success: #166534;
  --success-tint: #F0F9F4;
  --success-border: #B5DFC5;
  --amber: #9A4A06;
  --amber-tint: #FEF8EE;
  --amber-border: #E8CA9B;
  --slate: #475569;
  --slate-tint: #F4F6F8;
  --slate-border: #CBD5E1;
}

* { box-sizing: border-box; }

html {
  font-family: %(body)s;
  font-size: 10.2pt;
  line-height: 1.74;
  color: var(--ink);
  text-align: justify;
  font-variant-numeric: tabular-nums;
}
body { margin: 0; background: var(--paper); }

/* Editorial Cover Page */
.cover-page {
  min-height: 245mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 10mm 0 4mm 0;
}
.cover-top-rule {
  height: 3pt;
  background: var(--primary);
  width: 100%%;
  margin-bottom: 14mm;
}
.cover-track {
  font-family: %(head)s;
  font-size: 10pt;
  font-weight: 700;
  color: var(--primary);
  letter-spacing: 0.08em;
  margin-bottom: 5mm;
}
.cover-series {
  font-family: %(head)s;
  font-size: 13pt;
  font-weight: 500;
  color: var(--ink-secondary);
  margin: 0 0 3mm 0;
}
.cover-main-title {
  font-family: %(head)s;
  font-size: 28pt;
  font-weight: 700;
  line-height: 1.28;
  color: var(--ink);
  margin: 0 0 5mm 0;
  letter-spacing: -0.01em;
}
.cover-vol-code {
  display: inline-block;
  font-family: %(head)s;
  font-size: 11pt;
  font-weight: 700;
  color: #FFFFFF;
  background: var(--primary);
  padding: 1.4mm 4mm;
  border-radius: 1mm;
  margin-bottom: 8mm;
}
.cover-subtitle {
  font-family: %(body)s;
  font-size: 11pt;
  color: var(--ink-secondary);
  line-height: 1.65;
  max-width: 135mm;
  margin: 0;
}
.cover-meta-box {
  border-top: 1.2pt solid var(--ink);
  border-bottom: 0.6pt solid var(--hairline);
  padding: 5mm 0;
  margin-top: 18mm;
}
.cover-meta-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 5mm;
  margin-bottom: 4mm;
}
.cover-stat-label {
  font-family: %(head)s;
  font-size: 8pt;
  color: var(--ink-muted);
  margin-bottom: 1mm;
}
.cover-stat-val {
  font-family: %(head)s;
  font-size: 13pt;
  font-weight: 700;
  color: var(--primary);
}
.cover-footnote {
  font-family: %(head)s;
  font-size: 8.5pt;
  color: var(--ink-muted);
  line-height: 1.65;
  border-top: 0.5pt solid var(--hairline);
  padding-top: 3.5mm;
}

/* Auto Table of Contents */
.toc-page {
  page-break-before: always;
  break-before: page;
}
.toc-heading {
  font-family: %(head)s;
  font-size: 18pt;
  font-weight: 700;
  color: var(--ink);
  border-bottom: 1.5pt solid var(--primary);
  padding-bottom: 2.5mm;
  margin: 0 0 5mm 0;
}
.toc-group-label {
  font-family: %(head)s;
  font-size: 9pt;
  font-weight: 700;
  color: var(--primary);
  margin: 4.5mm 0 1.8mm 0;
  letter-spacing: 0.04em;
}
.toc-list {
  list-style: none;
  margin: 0;
  padding: 0;
}
.toc-item {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  padding: 1.4mm 0;
  border-bottom: 0.4pt dotted #CBD5E1;
  font-family: %(head)s;
  font-size: 9.8pt;
  color: var(--ink);
}
.toc-code {
  font-family: %(mono)s;
  font-size: 8.5pt;
  color: var(--primary);
  font-weight: 700;
  margin-right: 2.5mm;
  min-width: 15mm;
  display: inline-block;
}
.toc-meta {
  font-size: 8.3pt;
  color: var(--ink-muted);
  white-space: nowrap;
  margin-left: 3mm;
}

/* Headings & Rhythm (more space above than below) */
h1, h2, h3, h4, h5, h6 {
  font-family: %(head)s;
  line-height: 1.38;
  text-align: left;
  color: var(--ink);
}
.chapter { page-break-before: always; break-before: page; }

.chapter-header {
  margin: 2mm 0 5.5mm 0;
  padding-bottom: 3mm;
  border-bottom: 1.6pt solid var(--primary);
  page-break-after: avoid;
  break-after: avoid;
}
.chapter-title {
  font-size: 17.5pt;
  font-weight: 700;
  color: var(--ink);
  margin: 0;
  border: none;
  padding: 0;
  letter-spacing: -0.01em;
}
.chapter-title .ch-lead {
  color: var(--primary);
  margin-right: 1.5mm;
}

.front-header {
  margin: 2mm 0 5mm 0;
  padding-bottom: 2.2mm;
  border-bottom: 1.2pt solid var(--primary);
  page-break-after: avoid;
  break-after: avoid;
}
.front-title {
  font-size: 15.5pt;
  font-weight: 700;
  color: var(--primary-deep);
  margin: 0;
  border: none;
  padding: 0;
}

h3 {
  font-size: 12.6pt;
  font-weight: 700;
  margin: 7mm 0 2.5mm 0;
  padding-bottom: 1.2mm;
  border-bottom: 0.8pt solid var(--primary-border);
  color: var(--primary-deep);
  page-break-after: avoid;
  break-after: avoid;
}
h3.h3-trap {
  border-bottom-color: var(--danger-border);
  color: var(--danger);
}
h3.h3-gov {
  border-bottom-color: var(--primary-border);
  color: var(--primary);
}

h4 {
  font-size: 11.2pt;
  font-weight: 700;
  margin: 5.5mm 0 1.8mm 0;
  color: var(--ink);
  page-break-after: avoid;
  break-after: avoid;
}
h4 .badge { margin-left: 2mm; }
h5 {
  font-size: 10.4pt;
  font-weight: 700;
  margin: 4mm 0 1.5mm 0;
  color: var(--ink-secondary);
  page-break-after: avoid;
  break-after: avoid;
}

p, li { orphans: 2; widows: 2; margin: 0 0 2.2mm 0; }
ul, ol { margin: 1.5mm 0 2.8mm 0; padding-left: 6mm; }
li { text-align: left; margin-bottom: 1.1mm; }

/* Fixed highlight item: clean block alignment, no bullet-inside-box collision */
li.li-highlight {
  list-style: none;
  margin-left: -4.5mm;
  margin-top: 1.6mm;
  margin-bottom: 1.8mm;
  padding: 1.8mm 3mm;
  background: var(--amber-tint);
  border: 0.6pt solid var(--amber-border);
  border-radius: 1mm;
  color: var(--ink);
  line-height: 1.68;
}
li.li-highlight strong:first-child {
  color: var(--amber);
}

/* Scoped Learning Goals ONLY (no longer hijacks general numbered lists) */
ol.learning-goals {
  background: var(--surface);
  border: 0.6pt solid var(--hairline);
  border-top: 1.8pt solid var(--primary);
  padding: 3mm 4mm 2.5mm 8mm;
  border-radius: 0.8mm;
  margin: 2mm 0 4.5mm 0;
}
ol.learning-goals li {
  margin-bottom: 1.3mm;
  color: var(--ink-secondary);
}
ol.learning-goals li:last-child { margin-bottom: 0; }

/* Tables */
table {
  border-collapse: collapse;
  width: 100%%;
  margin: 3.5mm 0 4.5mm 0;
  font-size: 9.3pt;
  page-break-inside: avoid;
  break-inside: avoid;
}
table.long-table { page-break-inside: auto; break-inside: auto; }
table.long-table tr { page-break-inside: avoid; break-inside: avoid; }
table.index-table { font-size: 8.6pt; }
th, td {
  border: 0.5pt solid #CBD5E1;
  padding: 1.6mm 2.2mm;
  text-align: left;
  vertical-align: top;
  line-height: 1.52;
}
th {
  background: var(--primary-tint);
  color: var(--primary-deep);
  font-family: %(head)s;
  font-weight: 700;
  border-bottom: 1.2pt solid var(--primary);
}
tbody tr:nth-child(even) td { background: #FAFBFD; }
caption {
  font-family: %(head)s;
  font-size: 9.6pt;
  font-weight: 700;
  color: var(--primary-deep);
  text-align: left;
  margin-bottom: 1.5mm;
}
.nowrap { white-space: nowrap; }

/* Info card table (章節識別卡) */
table.info-card-table {
  border: 0.75pt solid var(--primary-border);
  margin: 2mm 0 4.5mm 0;
}
table.info-card-table thead { display: none; }
table.info-card-table td:first-child {
  width: 22%%;
  background: var(--primary-tint);
  color: var(--primary-deep);
  font-family: %(head)s;
  font-weight: 700;
  white-space: nowrap;
  border-right: 0.75pt solid var(--primary-border);
}
table.info-card-table td:last-child { background: #FFFFFF; }

/* Code */
code {
  font-family: %(mono)s;
  font-size: 8.9pt;
  background: #F1F5F9;
  color: var(--primary-deep);
  padding: 0.25mm 1mm;
  border-radius: 0.6mm;
  word-break: break-word;
  overflow-wrap: anywhere;
}
pre {
  font-family: %(mono)s;
  font-size: 8.7pt;
  background: #F6F8FA;
  border: 0.6pt solid #D4DDE5;
  border-top: 1.6pt solid var(--primary);
  padding: 3mm 3.5mm;
  white-space: pre-wrap;
  line-height: 1.5;
  page-break-inside: avoid;
  break-inside: avoid;
  border-radius: 0.8mm;
  position: relative;
  margin: 3mm 0 4mm 0;
}
pre code { background: none; padding: 0; color: #1E293B; }
pre[data-lang]::before {
  content: attr(data-lang);
  position: absolute;
  top: 1.2mm;
  right: 2.5mm;
  font-size: 7.2pt;
  font-family: %(head)s;
  font-weight: 700;
  color: var(--ink-muted);
  letter-spacing: 0.04em;
}

blockquote {
  margin: 3mm 0;
  padding: 2.2mm 3.5mm;
  background: var(--surface);
  border: 0.6pt solid var(--hairline);
  border-top: 1.5pt solid var(--slate);
  border-radius: 0.8mm;
  page-break-inside: avoid;
  break-inside: avoid;
}

/* Badges (grayscale-distinct: solid vs crisp outline vs dashed) */
.badge {
  font-family: %(head)s;
  font-size: 7.6pt;
  font-weight: 700;
  line-height: 1;
  padding: 0.8mm 1.9mm;
  border-radius: 0.7mm;
  display: inline-block;
  vertical-align: middle;
  letter-spacing: 0.02em;
}
.badge-core { background: var(--primary); color: #FFFFFF; border: 0.6pt solid var(--primary); }
.badge-supp { background: #FFFFFF; color: var(--primary); border: 0.9pt solid var(--primary); }
.badge-ext  { background: #FFFFFF; color: var(--slate); border: 0.8pt dashed #64748B; }
.badge-ver  { background: var(--amber-tint); color: var(--amber); border: 0.8pt solid var(--amber); }
.badge-ans  { background: var(--primary); color: #FFFFFF; font-size: 9pt; padding: 1mm 2.8mm; border-radius: 0.8mm; }

/* Callouts: top accent rule + hairline full border + inline SVG icon */
.callout {
  border-radius: 1mm;
  margin: 4mm 0;
  border: 0.6pt solid var(--hairline);
  border-top-width: 2pt;
  overflow: hidden;
  page-break-inside: avoid;
  break-inside: avoid;
}
.callout-header {
  font-family: %(head)s;
  font-weight: 700;
  font-size: 9.6pt;
  padding: 1.8mm 3.2mm;
  display: flex;
  align-items: center;
  gap: 1.8mm;
  border-bottom: 0.5pt solid transparent;
}
.callout-svg {
  width: 3.6mm;
  height: 3.6mm;
  flex-shrink: 0;
}
.callout-body {
  padding: 2.2mm 3.4mm;
  background: #FFFFFF;
}
.callout-body p:last-child { margin-bottom: 0; }

.callout-trap { border-color: var(--danger-border); border-top-color: var(--danger); }
.callout-trap .callout-header { background: var(--danger-tint); color: var(--danger); border-bottom-color: var(--danger-border); }

.callout-key { border-color: var(--primary-border); border-top-color: var(--primary); }
.callout-key .callout-header { background: var(--primary-tint); color: var(--primary-deep); border-bottom-color: var(--primary-border); }

.callout-tip { border-color: var(--success-border); border-top-color: var(--success); }
.callout-tip .callout-header { background: var(--success-tint); color: var(--success); border-bottom-color: var(--success-border); }

.callout-ext { border-color: var(--slate-border); border-top-color: var(--slate); }
.callout-ext .callout-header { background: var(--slate-tint); color: var(--slate); border-bottom-color: var(--slate-border); }

.callout-note { border-color: var(--hairline); border-top-color: var(--primary-deep); }
.callout-note .callout-header { background: var(--surface); color: var(--ink-secondary); border-bottom-color: var(--hairline); }

/* Editorial Section Boxes (top/bottom horizontal rules, no heavy left bar) */
.section-box {
  margin: 4.5mm 0;
  padding: 3mm 4mm 2.5mm 4mm;
  border-top: 1.4pt solid var(--primary);
  border-bottom: 0.6pt solid var(--primary-border);
  background: #FAFCFD;
  page-break-inside: auto;
  break-inside: auto;
}
.section-box h4:first-child { margin-top: 0; }
.box-guide {
  border-top-color: var(--slate);
  border-bottom-color: var(--slate-border);
  background: #F8FAFB;
}
.box-module {
  border-top-color: #3B5284;
  border-bottom-color: #C7D2E7;
  background: #F7F9FC;
}

/* Simulation Question Cards (Structured Exam Sheet Frame) */
.sim-card {
  background: #FFFFFF;
  border: 0.75pt solid #CBD5E1;
  border-radius: 1.2mm;
  margin: 4.5mm 0;
  overflow: hidden;
  page-break-inside: avoid;
  break-inside: avoid;
}
.sim-header-band {
  background: var(--surface);
  border-bottom: 0.6pt solid #DCE4EC;
  padding: 2.2mm 4mm 2mm 4mm;
}
.sim-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 1.2mm;
}
.sim-title {
  margin: 0;
  font-size: 10.8pt;
  color: var(--primary-deep);
  font-weight: 700;
}
.sim-hint {
  font-size: 8pt;
  color: var(--ink-muted);
  font-family: %(head)s;
}
.sim-meta { display: flex; flex-wrap: wrap; gap: 1.4mm; }
.sim-tag {
  display: inline-block;
  font-family: %(head)s;
  font-size: 7.6pt;
  color: var(--ink-secondary);
  background: #FFFFFF;
  border: 0.5pt solid #CBD5E1;
  padding: 0.4mm 1.8mm;
  border-radius: 0.6mm;
}
.sim-body {
  padding: 3mm 4mm 3.2mm 4mm;
}
.sim-options {
  margin-top: 2.6mm;
  padding-top: 2mm;
  border-top: 0.4pt dashed #DCE4EC;
  page-break-inside: avoid;
  break-inside: avoid;
}
.sim-opt {
  display: flex;
  align-items: flex-start;
  margin-bottom: 1.6mm;
  line-height: 1.62;
}
.sim-opt:last-child { margin-bottom: 0; }
.opt-label {
  font-family: %(head)s;
  font-weight: 700;
  color: var(--primary);
  min-width: 7mm;
  flex-shrink: 0;
}
.opt-text { flex-grow: 1; }

/* Simulation Answers Section */
.sim-answers-section {
  margin-top: 8mm;
  padding-top: 3mm;
  border-top: 1.6pt solid var(--primary);
  page-break-before: auto;
  break-before: auto;
}
.ans-section-title {
  color: var(--primary-deep);
  border-bottom: 0.8pt solid var(--primary-border);
  padding-bottom: 1.8mm;
  margin-bottom: 4mm;
}
.ans-set-title {
  color: var(--ink);
  margin: 5mm 0 2.5mm 0;
  font-size: 10.8pt;
}
.sim-ans-item {
  margin-bottom: 4.5mm;
  padding-bottom: 3.2mm;
  border-bottom: 0.5pt dashed #CBD5E1;
  page-break-inside: avoid;
  break-inside: avoid;
}
.sim-ans-item:last-child { border-bottom: none; }
.sim-ans-header {
  margin-bottom: 1.8mm;
  display: flex;
  align-items: center;
  gap: 2.5mm;
}
.sim-ans-id {
  font-family: %(head)s;
  font-weight: 700;
  font-size: 10.5pt;
  color: var(--ink);
}
.sim-ans-body {
  font-size: 9.7pt;
  line-height: 1.65;
  color: var(--ink-secondary);
}
.sim-ans-body p { margin-bottom: 1.4mm; }

.pagebreak { page-break-after: always; break-after: page; }
.keep { page-break-inside: avoid; break-inside: avoid; }
ul.cont, ol.cont { margin-top: -1.2mm; }
""" % {
        "short_header": meta["short_header"],
        "version": BOOK_VERSION,
        "primary": meta["primary"],
        "primary_deep": meta["primary_deep"],
        "primary_tint": meta["primary_tint"],
        "primary_border": meta["primary_border"],
        "body": BODY_STACK,
        "head": HEAD_STACK,
        "mono": MONO_STACK,
    }


# --------------------------------------------------------- text normalisation

_MATH_SPAN = re.compile(r"\(([^()]{1,60})\)")
_CJK = r"\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef"
CJK_CHAR = r'[\u4e00-\u9fff\u3400-\u4dbf]'
LATIN_NUM = r'[A-Za-z0-9]'
ID_PATTERN = re.compile(r'\b((?:OFFICIAL|GUIDE|ERR|SIM|SET|GOV|IPAS)[-‑][A-Za-z0-9\-‑]+(?:\.[A-Za-z0-9\-‑]+)*)\b')


def tidy_math(t: str) -> str:
    def fix(m: re.Match) -> str:
        inner = m.group(1)
        if (m.start() > 0 and t[m.start() - 1] == "]") or inner.startswith(("http://", "https://")):
            return m.group(0)
        cjk = len(re.findall(f"[{_CJK}]", inner))
        if cjk > 1:
            return m.group(0)
        inner = re.sub(r"\s+", " ", inner).strip()
        inner = re.sub(r"\s*([/+=−\-×÷·^])\s*", r" \1 ", inner)
        inner = re.sub(r"\s{2,}", " ", inner).strip()
        return f"({inner})"
    for _ in range(3):
        new = _MATH_SPAN.sub(fix, t)
        if new == t:
            break
        t = new
    return t


def tidy_line(t: str) -> str:
    t = t.replace("\u00ad", "")
    t = re.sub(r"[ \t\u3000]{2,}", " ", t)
    t = re.sub(f"([{_CJK}])\\s+([，。、；：！？）】」』])", r"\1\2", t)
    t = re.sub(f"([（【「『])\\s+([{_CJK}])", r"\1\2", t)
    t = tidy_math(t)
    return t.strip()


def add_cjk_spacing(text: str) -> str:
    tokens = re.split(r'(<[^>]+>|\x00\d+\x00)', text)
    for i, tok in enumerate(tokens):
        if tok.startswith(('<', '\x00')):
            continue
        tok = re.sub(f'({CJK_CHAR})({LATIN_NUM})', lambda m: m.group(1) + '\u200a' + m.group(2), tok)
        tok = re.sub(f'({LATIN_NUM})({CJK_CHAR})', lambda m: m.group(1) + '\u200a' + m.group(2), tok)
        tokens[i] = tok
    return ''.join(tokens)


def calc_visual_width(text: str) -> int:
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'[`*]', '', text)
    w = 0
    for ch in text:
        if unicodedata.east_asian_width(ch) in ('F', 'W') or 0x4e00 <= ord(ch) <= 0x9fff:
            w += 2
        else:
            w += 1
    return w


def inline(t: str) -> str:
    t = html.escape(t, quote=False)
    t = re.sub(r"&lt;br\s*/?&gt;", "<br/>", t)
    spans: list[str] = []

    def stash(m: re.Match) -> str:
        spans.append(m.group(1))
        return f"\x00{len(spans) - 1}\x00"

    t = re.sub(r"`([^`]+)`", stash, t)
    t = re.sub(
        r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
        lambda m: f'<a href="{html.escape(html.unescape(m.group(2)), quote=True)}">{m.group(1)}</a>',
        t,
    )
    t = ID_PATTERN.sub(r'<span class="nowrap">\1</span>', t)
    t = re.sub(r"（產業延伸）", r'<span class="badge badge-ext">產業延伸</span>', t)
    t = re.sub(r"\*\*版本敏感\*\*", r'<span class="badge badge-ver">版本敏感</span>', t)
    t = re.sub(r"(?<![<\w])版本敏感(?![>\w])", r'<span class="badge badge-ver">版本敏感</span>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
    t = add_cjk_spacing(t)
    def restore_code(m: re.Match) -> str:
        val = spans[int(m.group(1))]
        cls = ' class="nowrap"' if ID_PATTERN.fullmatch(val) else ""
        return f"<code{cls}>{val}</code>"

    t = re.sub(r"\x00(\d+)\x00", restore_code, t)
    return t


def format_table(header: list[str], rows: list[list[str]], caption: str | None = None,
                 is_info_card: bool = False, is_index: bool = False) -> str:
    num_cols = len(header)
    for r in rows:
        if len(r) > num_cols:
            num_cols = len(r)
    header = header + [''] * (num_cols - len(header))
    padded_rows = [r + [''] * (num_cols - len(r)) for r in rows]

    col_max = [0] * num_cols
    col_avg = [0.0] * num_cols
    nowrap_cols = set()

    for c in range(num_cols):
        cells = [header[c]] + [r[c] for r in padded_rows]
        widths = [calc_visual_width(cell) for cell in cells]
        mx = max(widths) if widths else 8
        avg = sum(widths) / len(widths) if widths else 8.0
        col_max[c] = mx
        col_avg[c] = avg
        if mx <= 12:
            nowrap_cols.add(c)

    if is_info_card and num_cols == 2:
        pcts = [22.0, 78.0]
        nowrap_cols.add(0)
    else:
        fixed_widths = {c: max(col_max[c] + 2, 8) for c in nowrap_cols}
        non_fixed_cols = [c for c in range(num_cols) if c not in nowrap_cols]
        if not non_fixed_cols:
            tot = sum(fixed_widths.values()) or 1.0
            pcts = [fixed_widths[c] / tot * 100.0 for c in range(num_cols)]
        else:
            col_weights = {}
            for c in nowrap_cols:
                col_weights[c] = max(float(fixed_widths[c]), 8.0)
            for c in non_fixed_cols:
                col_weights[c] = max(math.sqrt(col_avg[c]) * 3.0, 8.0)
            tot = sum(col_weights.values()) or 1.0
            pcts = [col_weights[c] / tot * 100.0 for c in range(num_cols)]

    classes = []
    if len(rows) > 15:
        classes.append("long-table")
    if is_info_card:
        classes.append("info-card-table")
    if is_index:
        classes.append("index-table")
    cls_attr = f' class="{" ".join(classes)}"' if classes else ''

    out = [f'<table{cls_attr}>']
    if caption:
        out.append(f'<caption>{inline(caption)}</caption>')

    out.append('<colgroup>')
    for c in range(num_cols):
        col_cls = ' class="nowrap"' if c in nowrap_cols else ''
        out.append(f'<col style="width: {pcts[c]:.1f}%;"{col_cls}>')
    out.append('</colgroup>')

    out.append('<thead><tr>')
    for c in range(num_cols):
        col_cls = ' class="nowrap"' if c in nowrap_cols else ''
        out.append(f'<th{col_cls}>{inline(header[c])}</th>')
    out.append('</tr></thead><tbody>')

    for r in padded_rows:
        out.append('<tr>')
        for c in range(num_cols):
            col_cls = ' class="nowrap"' if c in nowrap_cols else ''
            out.append(f'<td{col_cls}>{inline(r[c])}</td>')
        out.append('</tr>')
    out.append('</tbody></table>')
    return "\n".join(out)


# ------------------------------------------------------------------ markdown

def extract_sim_questions(text: str) -> tuple[str, list]:
    lines = text.splitlines()
    out_lines = []
    answers = []
    current_set = None
    i = 0
    while i < len(lines):
        line = lines[i]
        m_set = re.match(r'^####\s*題組\s*(SET-[^\n]+)', line)
        if m_set:
            current_set = m_set.group(1).strip()
            out_lines.append(line)
            i += 1
            continue

        m_sim = re.match(r'^####\s*模擬題\s*(SIM-[^\s\n]+)', line)
        if m_sim:
            sim_id = m_sim.group(1).strip()
            i += 1
            meta_tags = []
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines) and lines[i].strip().startswith('模擬題 SIM-'):
                parts = [p.strip() for p in re.split(r'[｜|]', lines[i].strip())]
                meta_tags = parts[1:]
                i += 1

            stem_lines = []
            while i < len(lines):
                if re.match(r'^\s*\([A-D]\)', lines[i]):
                    break
                if lines[i].startswith(('#### 模擬題', '#### 題組', '### ', '## ')):
                    break
                if lines[i].strip() == '答案與逐項解析':
                    break
                stem_lines.append(lines[i])
                i += 1

            options = []
            while i < len(lines):
                m_opt = re.match(r'^\s*\(([A-D])\)\s*(.*)$', lines[i])
                if m_opt:
                    options.append((m_opt.group(1), m_opt.group(2)))
                    i += 1
                else:
                    break

            ans_letter = "?"
            explanation_lines = []
            in_ans = False
            while i < len(lines):
                if lines[i].startswith(('#### 模擬題', '#### 題組', '### ', '## ')):
                    break
                if lines[i].strip() == '答案與逐項解析':
                    in_ans = True
                    i += 1
                    continue
                if in_ans:
                    m_ans = re.match(r'^答案[：:]\s*([A-D])', lines[i].strip())
                    if m_ans and ans_letter == "?":
                        ans_letter = m_ans.group(1)
                        i += 1
                        continue
                    explanation_lines.append(lines[i])
                i += 1

            answers.append((current_set, sim_id, ans_letter, explanation_lines))

            card = [
                '<div class="sim-card">',
                '<div class="sim-header-band">',
                '<div class="sim-header">',
                f'<h4 class="sim-title">模擬題 {sim_id}</h4>',
                '<span class="sim-hint">解答見本章末</span>',
                '</div>',
            ]
            if meta_tags:
                card.append('<div class="sim-meta">')
                for t in meta_tags:
                    card.append(f'<span class="sim-tag">{inline(t)}</span>')
                card.append('</div>')
            card.append('</div>')  # sim-header-band
            card.append('<div class="sim-body">')
            card.extend(stem_lines)
            if options:
                card.append('<div class="sim-options">')
                for ltr, opt_text in options:
                    card.append(f'<div class="sim-opt"><span class="opt-label">({ltr})</span><span class="opt-text">{inline(opt_text)}</span></div>')
                card.append('</div>')
            card.append('</div>')  # sim-body
            card.append('</div><!-- /sim-card -->')
            out_lines.extend(card)
            continue

        out_lines.append(line)
        i += 1

    return "\n".join(out_lines), answers


def build_answers_section(answers: list) -> str:
    if not answers:
        return ""
    res = [
        '<div class="sim-answers-section">',
        '<h3 class="ans-section-title">模擬題解答與解析</h3>'
    ]
    cur_set = None
    for set_title, sim_id, ans_letter, exp_lines in answers:
        if set_title != cur_set:
            cur_set = set_title
            if cur_set:
                res.append(f'<h4 class="ans-set-title">題組 {cur_set}</h4>')
        res.append('<div class="sim-ans-item">')
        res.append(f'<div class="sim-ans-header"><span class="sim-ans-id">{sim_id}</span><span class="badge badge-ans">答案：{ans_letter}</span></div>')
        res.append('<div class="sim-ans-body">')
        res.extend(exp_lines)
        res.append('</div>')
        res.append('</div>')
    res.append('</div>')
    return "\n".join(res)


def md_to_html(md: str, is_apx_a: bool = False) -> str:
    out: list[str] = []
    lines = md.split("\n")
    i = 0
    in_code = False
    in_ul = False
    in_ol = False
    in_callout = False
    open_box = None
    prev_was_card_header = False
    prev_was_learning_goals = False
    pending_caption = None

    def close_ul():
        nonlocal in_ul
        if in_ul:
            out.append("</ul>")
            in_ul = False

    def close_ol():
        nonlocal in_ol
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def close_section_box():
        nonlocal open_box
        if open_box:
            out.append("</div>")
            open_box = None

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        if stripped.startswith("```"):
            close_ul(); close_ol()
            prev_was_learning_goals = False
            if in_code:
                out.append("</code></pre>")
                in_code = False
            else:
                lang = stripped.lstrip("`").strip()
                code_lang = lang.capitalize() if lang else ""
                lang_attr = f' data-lang="{code_lang}"' if code_lang else ''
                out.append(f'<pre class="code-block"{lang_attr}><code>')
                in_code = True
            i += 1
            continue
        if in_code:
            out.append(html.escape(raw))
            i += 1
            continue

        if not stripped:
            close_ul(); close_ol()
            i += 1
            continue

        if stripped == "<!-- pagebreak -->":
            close_ul(); close_ol()
            out.append('<div class="pagebreak"></div>')
            i += 1
            continue
        if stripped.startswith("<!--"):
            i += 1
            continue

        if stripped.startswith(('<div', '</div', '<table', '</table', '<span', '<h3', '<h4', '<p class="sim')):
            close_ul(); close_ol()
            prev_was_learning_goals = False
            out.append(stripped)
            i += 1
            continue

        m_callout = re.match(r"^:::(\w+)(?:\s+(.*))?$", stripped)
        if m_callout:
            close_ul(); close_ol()
            prev_was_learning_goals = False
            ctype = m_callout.group(1).lower()
            ctitle = m_callout.group(2).strip() if m_callout.group(2) else ""
            svg = CALLOUT_SVGS.get(ctype, CALLOUT_SVGS["note"])
            out.append(f'<div class="callout callout-{ctype}">')
            if ctitle:
                out.append(f'<div class="callout-header">{svg}<span class="callout-title">{inline(ctitle)}</span></div>')
            out.append('<div class="callout-body">')
            in_callout = True
            i += 1
            continue
        if stripped == ":::":
            close_ul(); close_ol()
            if in_callout:
                out.append('</div></div>')
                in_callout = False
            i += 1
            continue

        if stripped == "考綱對位" and i + 1 < len(lines) and "|" in lines[i + 1]:
            pending_caption = stripped
            prev_was_learning_goals = False
            i += 1
            continue

        stripped = tidy_line(stripped)

        if stripped in ("核心必考", "官方補充", "產業延伸", "版本敏感"):
            badge_map = {
                "核心必考": '<span class="badge badge-core">核心必考</span>',
                "官方補充": '<span class="badge badge-supp">官方補充</span>',
                "產業延伸": '<span class="badge badge-ext">產業延伸</span>',
                "版本敏感": '<span class="badge badge-ver">版本敏感</span>',
            }
            badge = badge_map[stripped]
            if out and re.search(r'</(h[2345])>$', out[-1]):
                out[-1] = re.sub(r'</(h[2345])>$', f' {badge}</\\1>', out[-1])
            else:
                out.append(f'<p>{badge}</p>')
            i += 1
            continue

        m_h = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m_h:
            close_ul(); close_ol()
            lvl = len(m_h.group(1))
            htext = m_h.group(2).strip()
            prev_was_learning_goals = False

            if lvl <= 3:
                close_section_box()

            if lvl == 2:
                m_ch = re.match(r"^第\s*(\d+)\s*章\s*(.*)$", htext)
                if m_ch:
                    num = int(m_ch.group(1))
                    name = m_ch.group(2).strip()
                    out.append('<div class="chapter-header">')
                    out.append(f'<h2 class="chapter-title"><span class="ch-lead">第 {num} 章</span>　{inline(name)}</h2>')
                    out.append('</div>')
                else:
                    out.append('<div class="front-header">')
                    out.append(f'<h2 class="front-title">{inline(htext)}</h2>')
                    out.append('</div>')
                i += 1
                continue

            if lvl == 3:
                prev_was_card_header = (htext == "章節識別卡")
                prev_was_learning_goals = (htext == "學習目標")
                if "常見陷阱與錯誤觀念" in htext:
                    out.append(f'<h3 class="h3-trap">{inline(htext)}</h3>')
                elif "政府指引與產業落地實務" in htext:
                    out.append(f'<h3 class="h3-gov">{inline(htext)}</h3>')
                else:
                    out.append(f'<h3>{inline(htext)}</h3>')
                i += 1
                continue

            if lvl == 4:
                close_section_box()
                if "考點補丁：" in htext:
                    out.append('<div class="section-box box-patch">')
                    open_box = 'patch'
                elif "學習指引補充：" in htext:
                    out.append('<div class="section-box box-guide">')
                    open_box = 'guide'
                elif "共用模組" in htext:
                    out.append('<div class="section-box box-module">')
                    open_box = 'module'
                out.append(f'<h4>{inline(htext)}</h4>')
                i += 1
                continue

            out.append(f'<h{lvl}>{inline(htext)}</h{lvl}>')
            i += 1
            continue

        if "|" in stripped and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:\-|]+\|[\s:\-|]*$", lines[i + 1]):
            close_ul(); close_ol()
            prev_was_learning_goals = False
            header = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                r_cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(r_cells)
                i += 1
            caption = pending_caption
            pending_caption = None
            is_info = prev_was_card_header
            prev_was_card_header = False
            is_idx = is_apx_a or any(any(ID_PATTERN.search(c) for c in r) for r in rows)
            out.append(format_table(header, rows, caption=caption, is_info_card=is_info, is_index=is_idx))
            continue

        if stripped.startswith(">"):
            close_ul(); close_ol()
            prev_was_learning_goals = False
            out.append(f"<blockquote>{inline(stripped.lstrip('> ').strip())}</blockquote>")
            i += 1
            continue

        m_num = re.match(r"^(\d+)[.．、]\s*(.*)$", stripped)
        if m_num:
            close_ul()
            if not in_ol:
                ol_cls = ' class="learning-goals"' if prev_was_learning_goals else ''
                out.append(f'<ol{ol_cls}>')
                in_ol = True
                prev_was_learning_goals = False
            out.append(f"<li>{inline(m_num.group(2))}</li>")
            i += 1
            continue

        m_ul = re.match(r"^[-*•]\s+(.*)$", stripped)
        if m_ul:
            close_ol()
            prev_was_learning_goals = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            content = m_ul.group(1)
            is_highlight = content.startswith(("**一句判斷規則**", "**易混點**"))
            li_cls = ' class="li-highlight"' if is_highlight else ''
            out.append(f"<li{li_cls}>{inline(content)}</li>")
            i += 1
            continue

        close_ul(); close_ol()
        prev_was_learning_goals = False
        out.append(f"<p>{inline(stripped)}</p>")
        i += 1

    close_ul(); close_ol()
    close_section_box()
    if in_callout:
        out.append('</div></div>')
    if in_code:
        out.append("</code></pre>")
    return "\n".join(keep_with_next(out))


_TIER_P = re.compile(r"^<p>(核心必考|官方補充|產業延伸|版本敏感)</p>$")
_SIM_META = re.compile(r"^<p>模擬題 SIM-")
_KEEP_MAX_LINES = 14


def _block_end(out: list[str], k: int) -> int:
    first = out[k]
    for opener, closer in (("<ul>", "</ul>"), ("<ol", "</ol>"),
                           ("<table", "</tbody></table>"), ("<table", "</table>"),
                           ("<pre", "</code></pre>"), ("<pre", "</pre>")):
        if first.startswith(opener):
            j = k
            while j < len(out) and not out[j].endswith(closer) and out[j] != closer:
                j += 1
            return j + 1
    return k + 1


def keep_with_next(out: list[str]) -> list[str]:
    res: list[str] = []
    k = 0
    while k < len(out):
        line = out[k]
        if not re.match(r"^<h[345]>", line) or "sim-title" in line or "ans-" in line:
            res.append(line); k += 1; continue
        group = [line]
        k += 1
        while k < len(out) and (_TIER_P.match(out[k]) or _SIM_META.match(out[k])
                                or (re.match(r"^<h[345]>", out[k]) and "sim-title" not in out[k])):
            group.append(out[k]); k += 1
        if k < len(out) and not re.match(r"^<h[1-6]>|^<div", out[k]):
            end = _block_end(out, k)
            block = out[k:end]
            if len(block) > _KEEP_MAX_LINES and block[0] == "<ul>":
                group += ["<ul>", block[1], "</ul>"]
                rest = ['<ul class="cont">'] + block[2:]
            elif len(block) > _KEEP_MAX_LINES and block[0].startswith("<ol"):
                group += [block[0], block[1], "</ol>"]
                rest = ['<ol class="cont">'] + block[2:]
            else:
                group += block
                rest = []
            k = end
            res.append('<div class="keep">')
            res += group
            res.append("</div>")
            res += rest
            continue
        res.append('<div class="keep">'); res += group; res.append("</div>")
    return res


# ------------------------------------------------------------------ assembly

def collect(vol: str) -> list[Path]:
    d = volume_dir(vol)
    if not d.exists():
        raise SystemExit(f"missing {d}")
    return volume_files(vol)


def build_toc_html(files: list[Path], stats: dict) -> str:
    front_items, chap_items, apx_items = [], [], []
    for f in files:
        txt = read_expanded(f)
        m_h2 = re.search(r"^##\s+(.+)$", txt, re.M)
        title = m_h2.group(1).strip() if m_h2 else f.stem
        if f.parent.name == "front":
            front_items.append(f'<li class="toc-item"><span>{inline(title)}</span><span class="toc-meta">前頁導讀</span></li>')
        elif f.name.startswith("ch"):
            m_code = re.search(r"^\|\s*官方代碼\s*\|\s*(L\d{5})\s*\|", txt, re.M)
            code = m_code.group(1) if m_code else ""
            sim_n = stats.get("sim", {}).get(f.stem, 0)
            off_n = stats.get("official", {}).get(f.stem, 0)
            code_span = f'<span class="toc-code">{code}</span>' if code else ''
            chap_items.append(
                f'<li class="toc-item"><span>{code_span}{inline(title)}</span>'
                f'<span class="toc-meta">公告對位 {off_n} 題 · 模擬題 {sim_n} 題</span></li>'
            )
        else:
            apx_items.append(f'<li class="toc-item"><span>{inline(title)}</span><span class="toc-meta">附錄</span></li>')

    parts = ['<!-- toc-start -->', '<div class="toc-page">', '<h2 class="toc-heading">目錄</h2>']
    if front_items:
        parts.append('<div class="toc-group-label">前頁與備考指引</div>')
        parts.append('<ul class="toc-list">' + "".join(front_items) + '</ul>')
    if chap_items:
        parts.append('<div class="toc-group-label">核心章節（對齊 115.12 官方考綱代碼）</div>')
        parts.append('<ul class="toc-list">' + "".join(chap_items) + '</ul>')
    if apx_items:
        parts.append('<div class="toc-group-label">附錄與參考規範</div>')
        parts.append('<ul class="toc-list">' + "".join(apx_items) + '</ul>')
    parts.append('</div>')
    parts.append('<!-- toc-end -->')
    return "\n".join(parts)


def build_html(vol: str, stats: dict, files: list[Path], draft: bool = False) -> str:
    meta = VOLUME_META[vol]
    body = []
    for f in files:
        body.append('<div class="chapter">')
        raw_md = render_stats(read_expanded(f), stats)
        card_md, answers = extract_sim_questions(raw_md)
        ans_section_md = build_answers_section(answers)
        file_md = card_md + ("\n\n" + ans_section_md if ans_section_md else "")
        body.append(md_to_html(file_md, is_apx_a=(f.name == "apxA.md")))
        body.append("</div>")

    draft_note = "｜校訂檢閱稿" if draft else "｜正式開源版"
    cover = f"""<!-- cover-start -->
<div class="cover-page">
  <div>
    <div class="cover-top-rule"></div>
    <div class="cover-track">{meta["track"]}</div>
    <p class="cover-series">iPAS 人工智慧應用規劃師（{meta["level"]}）考綱教科書</p>
    <h1 class="cover-main-title">{meta["title"]}</h1>
    <div class="cover-vol-code">{vol} · {BOOK_VERSION}{draft_note}</div>
    <p class="cover-subtitle">{meta["exam_scope"]}。全書以純文字 Markdown 單一來源編譯，收錄分層觀念拆解、官方試題雙向對位索引與原創情境模擬題。</p>
  </div>
  <div class="cover-meta-box">
    <div class="cover-meta-grid">
      <div><div class="cover-stat-label">收錄章節</div><div class="cover-stat-val">{stats.get("chapters", "?")} 章</div></div>
      <div><div class="cover-stat-label">官方試題對位</div><div class="cover-stat-val">{stats.get("official_total", "?")} 題</div></div>
      <div><div class="cover-stat-label">原創情境模擬題</div><div class="cover-stat-val">{stats.get("sim_total", "?")} 題</div></div>
    </div>
    <div class="cover-footnote">
      本版查核日期：{meta.get("review_date", REVIEW_DATE)}｜對應考綱：經濟部 iPAS《評鑑內容範圍參考》115.12 版<br/>
      開源授權：教材內容 CC BY-NC-SA 4.0 · 編譯工具 MIT License｜本教材為社群自學開放教材，非經濟部官方出版品
    </div>
  </div>
</div>
<!-- cover-end -->"""

    toc_html = build_toc_html(files, stats)
    css = build_css(meta)

    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"/>
<title>{meta["full_title"]} {BOOK_VERSION}</title>
<style>{css}</style></head>
<body>
{cover}
{toc_html}
{chr(10).join(body)}
</body></html>"""


def build_volume(vol: str, html_only: bool = False, draft: bool = False) -> int:
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "check_book.py"), vol],
                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if r.returncode != 0:
        print(f"[{vol}] 編譯關卡未通過：check_book.py 發現未完成項目。")
        print(r.stdout[-2500:])
        if not draft:
            return 1
        print(f"[{vol}] 以明確標示的校訂稿模式產生檢閱版。")

    from recount_stats import recount
    stats = recount(vol)
    files = collect(vol)
    doc = build_html(vol, stats, files, draft=draft)

    outdir = ROOT / "build" / vol
    outdir.mkdir(parents=True, exist_ok=True)
    stem = f"{vol}_{BOOK_VERSION}_校訂稿" if draft else f"{vol}_{BOOK_VERSION}"
    html_path = outdir / f"{stem}.html"
    html_path.write_text(doc, encoding="utf-8")
    print(f"HTML → {html_path} ({len(doc):,} chars, {len(files)} source files)")

    if html_only:
        return 0

    pdf_path = outdir / f"{stem}.pdf"
    try:
        from weasyprint import HTML
    except ImportError:
        chrome = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
        if not chrome.exists():
            chrome = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
        if not chrome.exists():
            print("無可用的 PDF 引擎；HTML 已產生，PDF 未完成。")
            return 1
        cmd = [str(chrome), "--headless", "--disable-gpu", "--no-sandbox",
               "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_path.as_uri()]
        completed = subprocess.run(cmd, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=180)
        if completed.returncode != 0 or not pdf_path.exists():
            print(completed.stderr[-2000:])
            return 1
    else:
        HTML(string=doc, base_url=str(outdir)).write_pdf(str(pdf_path))
    size = pdf_path.stat().st_size
    print(f"PDF  → {pdf_path} ({size:,} bytes)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("volume", nargs="?", help="L11 | L12 | L21 | L22 | L23")
    ap.add_argument("--all", action="store_true", help="Compile all available volumes")
    ap.add_argument("--html-only", action="store_true")
    ap.add_argument("--draft", action="store_true")
    args = ap.parse_args()

    vols = [v for v in VOLUME_META if volume_dir(v).exists()] if args.all else ([args.volume] if args.volume else [])
    if not vols:
        ap.error("specify a volume (L11/L12/L21/L22/L23) or --all")

    rc = 0
    for v in vols:
        if build_volume(v, html_only=args.html_only, draft=args.draft) != 0:
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
