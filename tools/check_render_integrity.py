#!/usr/bin/env python3
"""Verify rendering integrity between source Markdown and compiled HTML / PDF.

Usage:
    python -B tools/check_render_integrity.py [L11 L12 L21 L22 L23] [--draft]
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_files import read_expanded, render_stats, volume_dir, volume_files  # noqa: E402
from recount_stats import recount  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ALL_VOLUMES = ("L11", "L12", "L21", "L22", "L23")


def check_sim_counts(vol: str, html_text: str) -> tuple[bool, list[str]]:
    """Verify simulation question count vs answer count per chapter, and no answer leaks."""
    errors = []
    stats = recount(vol)
    files = volume_files(vol)

    cards = re.findall(r'<div class="sim-card">.*?<!-- /sim-card -->', html_text, re.S)
    if not cards:
        cards = re.findall(r'<div class="sim-card">.*?</div>\s*</div>', html_text, re.S)
    for idx, card in enumerate(cards):
        if "答案與逐項解析" in card:
            errors.append(f"Card {idx+1} contains '答案與逐項解析'!")

    ch_blocks = html_text.split('<div class="chapter">')[1:]
    if len(ch_blocks) != len(files):
        errors.append(f"Chapter block count mismatch: {len(ch_blocks)} in HTML vs {len(files)} files")

    for f, block in zip(files, ch_blocks):
        raw_md = render_stats(read_expanded(f), stats)
        sim_matches = re.findall(r'^####\s*模擬題\s*(SIM-[^\s\n]+)', raw_md, re.M)
        num_sims = len(sim_matches)
        ans_items = re.findall(r'<div class="sim-ans-item">', block)
        num_ans = len(ans_items)
        if num_sims != num_ans:
            errors.append(f"{f.name}: {num_sims} questions in MD but {num_ans} answers in HTML")

    return (len(errors) == 0, errors)


def check_pdf_ids(vol: str, pdf_path: Path) -> tuple[bool, list[str]]:
    """Verify that pdftotext preserves all official, guide, and err IDs without breaks."""
    errors = []
    if not pdf_path.exists():
        return (False, [f"PDF file not found: {pdf_path}"])

    stats = recount(vol)
    files = volume_files(vol)

    id_patterns = [
        re.compile(r'\b(OFFICIAL-\d{3}-\d-L[12]\d-Q\d\d)\b'),
        re.compile(r'\b(GUIDE-L[12]\d-\d+(?:\.\d+)?-\d\d)\b'),
        re.compile(r'\b(ERR-(?:1150410|11404|PRI)-\d\d)\b'),
    ]

    expected_counts: dict[str, int] = {}
    for f in files:
        raw_md = render_stats(read_expanded(f), stats)
        for pat in id_patterns:
            for m in pat.findall(raw_md):
                expected_counts[m] = expected_counts.get(m, 0) + 1

    try:
        r = subprocess.run(["pdftotext", str(pdf_path), "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return (False, ["pdftotext not available in PATH"])

    if r.returncode != 0:
        return (False, [f"pdftotext failed: {r.stderr[:500]}"])

    pdf_text = r.stdout
    actual_counts: dict[str, int] = {}
    for pat in id_patterns:
        for m in pat.findall(pdf_text):
            actual_counts[m] = actual_counts.get(m, 0) + 1

    for id_str, exp_count in expected_counts.items():
        act_count = actual_counts.get(id_str, 0)
        if act_count != exp_count:
            errors.append(f"ID {id_str}: expected {exp_count} in MD, got {act_count} in PDF")

    return (len(errors) == 0, errors)


def check_character_multiset(vol: str, html_text: str) -> tuple[bool, list[str]]:
    """Compare CJK character multiset between source Markdown and compiled HTML with whitelist."""
    errors = []
    stats = recount(vol)
    files = volume_files(vol)

    md_parts = [render_stats(read_expanded(f), stats) for f in files]
    all_md = "\n".join(md_parts)

    num_sims = 0
    num_ch_with_sims = 0
    for f in files:
        raw_md = render_stats(read_expanded(f), stats)
        sims = re.findall(r'^####\s*模擬題\s*(SIM-[^\s\n]+)', raw_md, re.M)
        if sims:
            num_sims += len(sims)
            num_ch_with_sims += 1

    cleaned = re.sub(r'<!-- cover-start -->.*?<!-- cover-end -->', '', html_text, flags=re.S)
    cleaned = re.sub(r'<!-- toc-start -->.*?<!-- toc-end -->', '', cleaned, flags=re.S)
    cleaned = re.sub(r'<div class="cover">.*?</div>\s*<div class="pagebreak"></div>', '', cleaned, flags=re.S)
    body_match = re.search(r'<body[^>]*>(.*)</body>', cleaned, re.S)
    if not body_match:
        return (False, ["Could not find <body> in HTML"])
    body_html = body_match.group(1)
    # Remove inline SVG markup before extracting text
    body_html = re.sub(r'<svg\b[^>]*>.*?</svg>', '', body_html, flags=re.S)
    plain_html = html.unescape(re.sub(r'<[^>]+>', '', body_html))

    cjk_re = re.compile(r'[\u4e00-\u9fff]')
    c_md = Counter(cjk_re.findall(all_md))
    c_html = Counter(cjk_re.findall(plain_html))

    expected_added = Counter()
    for _ in range(num_sims):
        expected_added.update(cjk_re.findall("解答見本章末"))
    for _ in range(num_ch_with_sims):
        expected_added.update(cjk_re.findall("模擬題解答與解析"))
    sets_in_vol = re.findall(r'^####\s*題組\s*(SET-[^\n]+)', all_md, re.M)
    for s in sets_in_vol:
        expected_added.update(cjk_re.findall(f"題組 {s}"))
    # Chapter headers emit an inline chapter-num badge "第 N 章" in addition to the title?
    # Keep chapter header text strictly 1:1 with source "第 N 章 <name>" so 0 extra CJK chars are added!

    expected_removed = Counter()
    for _ in range(num_sims):
        expected_removed.update(cjk_re.findall("模擬題"))
        expected_removed.update(cjk_re.findall("答案與逐項解析"))

    adj_html = c_html - expected_added
    adj_md = c_md - expected_removed

    diff_md_not_html = adj_md - adj_html
    diff_html_not_md = adj_html - adj_md

    if diff_md_not_html or diff_html_not_md:
        errors.append(f"CJK multiset mismatch: in MD not HTML: {diff_md_not_html}, in HTML not MD: {diff_html_not_md}")

    return (len(errors) == 0, errors)


def verify_volume(vol: str, draft: bool = False) -> bool:
    print(f"=== Verifying {vol} ===")
    outdir = ROOT / "build" / vol
    candidates = [f"{vol}_v0.4_校訂稿", f"{vol}_v0.4", f"{vol}_v0.3_校訂稿", f"{vol}_v0.3"]
    if draft:
        candidates = [f"{vol}_v0.4_校訂稿", f"{vol}_v0.3_校訂稿"]
    html_path = None
    pdf_path = None
    for stem in candidates:
        hp = outdir / f"{stem}.html"
        if hp.exists():
            html_path = hp
            pdf_path = outdir / f"{stem}.pdf"
            break

    if not html_path:
        print(f"ERROR: No compiled HTML found in {outdir}. Run build_pdf.py first.")
        return False

    html_text = html_path.read_text(encoding="utf-8")

    ok1, errs1 = check_sim_counts(vol, html_text)
    print("  [OK] Simulation questions and answers count verified." if ok1 else "  [FAIL] Sim counts:\n    - " + "\n    - ".join(errs1))

    ok2, errs2 = check_character_multiset(vol, html_text)
    print("  [OK] Character multiset integrity verified (whitelist exact match)." if ok2 else "  [FAIL] Multiset:\n    - " + "\n    - ".join(errs2))

    ok3, errs3 = check_pdf_ids(vol, pdf_path)
    print("  [OK] PDF IDs verified intact via pdftotext." if ok3 else "  [FAIL] PDF IDs:\n    - " + "\n    - ".join(errs3))

    success = ok1 and ok2 and ok3
    print(f"Result for {vol}: {'PASS' if success else 'FAIL'}\n")
    return success


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("volumes", nargs="*", default=[])
    ap.add_argument("--draft", action="store_true")
    args = ap.parse_args()
    vols = args.volumes or [v for v in ALL_VOLUMES if volume_dir(v).exists()]

    all_ok = True
    for v in vols:
        if not verify_volume(v, draft=args.draft):
            all_ok = False
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
