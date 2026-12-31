"""Verify the 116 syllabus, release data, site links and optional PDF contents."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import subprocess

from book_files import ROOT, volume_dir
from build_pdf import BOOK_VERSION

VOLS = ("L11", "L12", "L21", "L22", "L23")
DATA = ROOT / "docs/data"


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def keyed(items):
    result = {r["id"]: r for r in items}
    require(len(result) == len(items), "Duplicate IDs")
    return result


def check_release_links():
    base = "https://github.com/zero2005x/ipasAI/releases"
    files = [f"{v}_{BOOK_VERSION}.pdf" for v in VOLS] + [f"ipasAI-{BOOK_VERSION}-PDF.zip"]
    links = {f"{base}/download/{BOOK_VERSION}/{name}" for name in files}
    links.add(f"{base}/tag/{BOOK_VERSION}")
    for rel in ("README.md", "audit/v0.5.0-handoff.md", "docs/index.html"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        pattern = r'href="([^"]+)"' if rel.endswith(".html") else r'\]\(([^)]+)\)'
        missing = links - set(re.findall(pattern, text))
        require(not missing, f"{rel} missing release links: {sorted(missing)}")
    print("Release links: tag and six downloads in README, handoff and site")


def verify(pdf=False, baseline=None):
    with (ROOT / "shared/scope_11512.tsv").open(encoding="utf-8") as fp:
        rows = list(csv.DictReader(fp, delimiter="\t"))
    scope = {(r["volume"], r["chapter"]): r for r in rows}
    valid = {r["code"] for r in rows}
    require(len(scope) == len(rows) == len({r["old"] for r in rows}) == 50, "Crosswalk")
    require(len(valid) == 49 and "L11203" not in valid and "L12303" not in valid, "New codes")
    manifest = read(DATA / "manifest.json")
    require(manifest["version"] == BOOK_VERSION == "v0.5.0", "Site version")
    check_release_links()
    require(manifest["totals"] == dict(volumes=5, chapters=50, sims=330, officials=950), "Totals")
    official = keyed(read(DATA / "official_index.json"))
    bank = keyed(read(DATA / "quiz_bank.json"))
    require(len(official) == 950 and len(bank) == 330, "Bank size")
    anchors, sims, guides = {}, [], set()
    for v in VOLS:
        data = read(DATA / f"vol_{v}.json")
        stats = data["stats"]
        if v == "L12":
            html = "".join(c["html"] for c in data["chapters"])
            require("L12101–L12302" in html and "L12101–L12203" not in html, "L12 range")
            for code, label in (("L12101","Vibe Coding"), ("L12101","Tool Calling"),
                                ("L12301","AI 代理技能模組"), ("L12102","代理推理架構")):
                require(any(code in row and label in row for row in html.split("</tr>")),
                        "L12 table: " + label)
        require(stats == read(ROOT / "book" / v / "stats.json"), v + " stats out of sync")
        require(Counter(q["code"].split("、")[0] for q in bank.values() if q["volume"] == v)
                == stats["sim_by_code"], v + " SIM code counts")
        for c in data["chapters"]:
            if c["kind"] != "chapter":
                continue
            key = (v, c["id"])
            entry = scope[key]
            md = (volume_dir(v) / (c["id"] + ".md")).read_text(encoding="utf-8")
            require(c["code"] == entry["code"] and f'| 官方名稱 | {entry["title"]} |' in md, key)
            require("IPAS-SCOPE-11512" in md.replace("‑", "-"), key)
            require("{{stats." not in c["html"], key)
            anchors[key] = set(re.findall(r' id="([^"]+)"', c["html"]))
            ids = re.findall(r'data-sim-id="([^"]+)"', c["html"])
            require(ids == c["simIds"] and len(ids) == stats["sim"][c["id"]], key)
            sims.extend(ids)
            guides.update(re.findall(r"GUIDE-L\d+-\d+(?:\.\d+)?-\d\d", md))
        require("本版校訂日</td><td>中華民國 115 年 11" not in str(data), v + " revision date")
        if pdf:
            path = ROOT / "build" / v / f"{v}_{BOOK_VERSION}.pdf"
            text = subprocess.check_output(["pdftotext", "-layout", "-enc", "UTF-8", path, "-"]).decode()
            require(BOOK_VERSION in text and "115.12" in text, v + " PDF version")
            require("本版校訂日中華民國115年11" not in "".join(text.split()), v + " old PDF date")
            require(all(text.count(sid) >= 2 for sid,q in bank.items() if q["volume"] == v),
                    v + " missing SIM question or answer in PDF")
            print(v, text.count("\f"), "pages")
    require(set(anchors) == set(scope) and len(guides) == 179, "Chapters or guide index")
    require(Counter(sims) == Counter(bank.keys()), "SIM hooks")
    added = Counter()
    for sid, q in bank.items():
        require(all(code in valid for code in q["code"].split("、")) and q["code"].startswith(q["volume"]), sid)
        require(set(q["options"]) == set("ABCD") and q["answer"] in q["options"]
                and all(q["options"].values()) and q["explanationHtml"] and q["stemText"], sid)
        if re.fullmatch(r"SIM-L\d{5}-9\d\d", sid):
            added[q["volume"]] += 1
            exp = q["explanationHtml"]
            sec = re.search(r"複習節次：([\d.]+)", exp)
            require(sec and "sec-" + sec[1].replace(".", "-") in anchors[q["volume"], q["chapter"]], sid)
            require(exp.count("✓") == 1 and exp.count("×") == 3
                    and "(" + q["answer"] + ") ✓" in exp and not q["setTitle"], sid)
    require(added == dict(zip(VOLS, (5,12,8,2,3))), added)
    expected = set()
    for src in (ROOT / "sources_extracted").glob("exam_*_answers.json"):
        f = read(src)
        for item in f["questions"]:
            oid = f'OFFICIAL-{f["exam"]}-{f["volume"]}-Q{item["q"]:02}'
            expected.add(oid)
            r = official[oid]
            require((r["page"],r["answer"]) == (item["page"],item["answer"]), oid)
            key = (r["volume"],r["chapter"])
            require(r["anchor"] in anchors[key] and r["code"] in valid, oid)
            require(r["oldCode"] == item.get("code", scope[key]["old"]), oid)
            if r["volume"] == "L12":
                targets = {"4.1.3":"L12101", "4.1.6":"L12101", "4.1.7":"L12301", "4.1.10":"L12102"}
                if r["section"] in targets:
                    require(targets[r["section"]] == r["code"], oid)
    require(expected == set(official), "Exam coverage")
    if baseline:
        for file, current, fields in [
            ("quiz_bank", bank, ("chapter","stemText","options","answer")),
            ("official_index", official, ("chapter","section","anchor","page","answer","summary")),
        ]:
            old = json.loads(subprocess.check_output(
                ["git", "show", f"{baseline}:docs/data/{file}.json"], cwd=ROOT))
            for row in old:
                require(all(row[k] == current[row["id"]][k] for k in fields), row["id"])
            print(file, len(old), "preserved")
    print("PASS: 49 codes, 50 chapters, 179 guides, 950 exam links, 330 SIMs. Added", dict(added))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", action="store_true")
    parser.add_argument("--baseline", help="Optional Git revision, e.g. f837300")
    args = parser.parse_args()
    verify(args.pdf, args.baseline)
