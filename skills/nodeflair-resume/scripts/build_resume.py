#!/usr/bin/env python3
"""Build a one page resume PDF from a JSON data file.

Usage:
    python3 build_resume.py data.json --check            validate data against the format rules
    python3 build_resume.py data.json resume.pdf [--html resume.html]

Rendering: templates/resume.html is filled with the data, then printed to PDF
with a headless Chromium based browser (Chrome, Chromium or Edge). If no browser
is found it tries Playwright, then WeasyPrint. If the result is longer than one
page the font size is reduced in small steps down to style.min_font_size_pt.
Only the Python standard library is required.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "templates" / "resume.html"
FONTS = HERE.parent / "fonts"
FONT_FILES = [  # (file, weight, style); bundled Liberation Sans, SIL OFL 1.1
    ("LiberationSans-Regular.ttf", 400, "normal"),
    ("LiberationSans-Bold.ttf", 700, "normal"),
    ("LiberationSans-Italic.ttf", 400, "italic"),
]

BROWSER_CANDIDATES = [
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
    "microsoft-edge", "msedge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def esc(text):
    return html.escape(str(text), quote=True)


def render_contact(items):
    parts = []
    for item in items:
        if isinstance(item, dict):
            parts.append(f'<a href="{esc(item["url"])}">{esc(item["text"])}</a>')
        else:
            parts.append(esc(item))
    return " &bull; ".join(parts)


# ---------------------------------------------------------------- checks
WEAK_STARTS = ("worked", "helped", "assisted", "responsible", "participated", "involved", "tasked", "i ", "my ", "we ")
YEAR = re.compile(r"^\d{4}$")


def check(data):
    """Return (errors, warnings). Errors stop the build; warnings break the format rules."""
    errors, warnings = [], []

    def need(obj, key, where, kind=str):
        if key not in obj or obj[key] in (None, "") or not isinstance(obj[key], kind):
            errors.append(f"{where}: missing or invalid '{key}'")
            return False
        return True

    def bullet_rules(text, where):
        t = str(text).strip()
        if t.endswith("."):
            warnings.append(f"{where}: remove the trailing full stop")
        if t.lower().startswith(WEAK_STARTS):
            warnings.append(f"{where}: start with a strong action verb, not '{t.split()[0]}'")

    need(data, "name", "root")
    need(data, "contact", "root", list)
    if data.get("page_size", "A4") not in ("A4", "Letter"):
        errors.append("root: page_size must be A4 or Letter")

    if need(data, "highlights", "root", list):
        if len(data["highlights"]) != 3:
            warnings.append(f"highlights: use exactly 3 (found {len(data['highlights'])})")
        for i, h in enumerate(data["highlights"], 1):
            if str(h).strip().endswith("."):
                warnings.append(f"highlight {i}: remove the trailing full stop")

    if need(data, "skills", "root", list):
        for s_ in data["skills"]:
            if "|" in str(s_):
                warnings.append(f"skills: '{s_}' contains '|', list items separately")

    if need(data, "experience", "root", list):
        for n, j in enumerate(data["experience"], 1):
            where = f"experience {n}"
            if not isinstance(j, dict):
                errors.append(f"{where}: must be an object")
                continue
            for key in ("title", "company", "country", "start", "summary"):
                need(j, key, where)
            if "end" not in j:
                errors.append(f"{where}: missing 'end' (use a year, 'Present' or the start year)")
            start, end = str(j.get("start", "")).strip(), str(j.get("end", "")).strip()
            if start and not YEAR.match(start):
                errors.append(f"{where}: start must be YYYY")
            if end and end != "Present" and not YEAR.match(end):
                errors.append(f"{where}: end must be YYYY or Present")
            if YEAR.match(start) and YEAR.match(end) and int(end) < int(start):
                errors.append(f"{where}: end year is before start year")
            if j.get("summary") and not str(j["summary"]).strip().endswith("."):
                warnings.append(f"{where}: role description should be one sentence ending with a full stop")
            bl = j.get("bullets", [])
            if not isinstance(bl, list) or not bl:
                warnings.append(f"{where}: add at least 1 bullet")
                bl = []
            limit = 4 if n == 1 else 2
            if len(bl) > limit:
                warnings.append(f"{where}: {len(bl)} bullets, the format allows {limit}")
            for b, text in enumerate(bl, 1):
                bullet_rules(text, f"{where} bullet {b}")

    if need(data, "education", "root", list):
        if len(data["education"]) > 1:
            warnings.append("education: show only the most recent degree unless the user asked for more")
        for n, e in enumerate(data["education"], 1):
            need(e, "degree", f"education {n}")
            need(e, "school", f"education {n}")
            y = str(e.get("year", "")).strip()
            if y and not YEAR.match(y):
                errors.append(f"education {n}: year must be YYYY or empty")
            if "gpa" in json.dumps(e).lower():
                warnings.append(f"education {n}: do not show a GPA")

    recs = data.get("recommendations", [])
    if not isinstance(recs, list):
        errors.append("root: recommendations must be a list")
        recs = []
    if len(recs) > 3:
        warnings.append(f"recommendations: use at most 3 (found {len(recs)})")
    for n, rec in enumerate(recs, 1):
        need(rec, "quote", f"recommendation {n}")
        need(rec, "name", f"recommendation {n}")
    return errors, warnings


def page_fill(pdf_path):
    """Fraction of the printable height used on page 1, or None if it cannot be measured."""
    try:
        from pypdf import PdfReader
        page = PdfReader(str(pdf_path)).pages[0]
        height = float(page.mediabox.height)
        ys = []

        def visit(text, cm, tm, *_):
            if text.strip():
                ys.append(tm[4] * cm[1] + tm[5] * cm[3] + cm[5])
        page.extract_text(visitor_text=visit)
        if ys:
            return (height - 17 - min(ys)) / (height - 17 - 14)
    except Exception:
        pass
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-bbox", "-f", "1", "-l", "1", str(pdf_path), "-"],
                             capture_output=True, text=True).stdout
        page = re.search(r'<page width="[\d.]+" height="([\d.]+)"', out)
        bottoms = [float(y) for y in re.findall(r'yMax="([\d.]+)"', out)]
        if page and bottoms:
            height = float(page.group(1))
            return (max(bottoms) - 17) / (height - 17 - 14)
    return None


# ---------------------------------------------------------------- render
def font_faces():
    """@font-face rules pointing at the bundled fonts, so no install is needed."""
    rules = []
    for name, weight, style in FONT_FILES:
        f = FONTS / name
        if f.exists():
            rules.append(f'@font-face {{ font-family: "Resume Sans"; src: url("{f.resolve().as_uri()}"); '
                         f'font-weight: {weight}; font-style: {style}; }}')
    return "\n".join(rules)


def bullets(items, css=""):
    if not items:
        return ""
    cls = f' class="{css}"' if css else ""
    lis = "\n".join(f"<li>{esc(b)}</li>" for b in items)
    return f"<ul{cls}>\n{lis}\n</ul>"


def years(start, end):
    start, end = str(start).strip(), str(end).strip()
    if not end or end == start:
        return esc(start)
    return f"{esc(start)} - {esc(end)}"


def render_experience(jobs):
    out = []
    sep = '<span class="sep">|</span>'
    for j in jobs:
        head = (f'<div class="hl">{esc(j["title"])}, {esc(j["company"])}{sep}'
                f'<span class="meta">{esc(j["country"])}</span>{sep}'
                f'<span class="meta">{years(j["start"], j.get("end", ""))}</span></div>')
        summary = f'<div class="role">{esc(j["summary"])}</div>' if j.get("summary") else ""
        out.append(f'<div class="job sec">{head}\n{summary}\n{bullets(j.get("bullets", []))}</div>')
    return "\n".join(out)


def render_education(items):
    out = []
    for e in items:
        sep = '<span class="sep">|</span>'
        head = f'<div class="hl">{esc(e["degree"])}{sep}<span class="meta">{esc(e["school"])}</span>'
        if str(e.get("year", "")).strip():
            head += f'{sep}<span class="meta">{esc(e["year"])}</span>'
        head += "</div>"
        note = f'<div class="role">{esc(e["note"])}</div>' if e.get("note") else ""
        out.append(f'<div class="edu sec">{head}{note}</div>')
    return "\n".join(out)


def render_recommendations(recs, url=""):
    if not recs:
        return ""
    title = "Recommendations" if len(recs) > 1 else "Recommendation"
    if url:
        title = f'<a class="hlink" href="{esc(url)}">{title} &#8599;</a>'
    rows = []
    for r in recs:
        by = ", ".join(x for x in (r.get("name"), r.get("title"), r.get("company")) if x)
        rows.append(f'<div class="recrow sec"><div class="rec">&quot;{esc(r["quote"])}&quot;</div>'
                    f'<div class="recby">{esc(by)}</div></div>')
    return f"<h2>{title}</h2>\n" + "\n".join(rows)


def build_html(data, font_size):
    style = data.get("style", {})
    ratio = float(style.get("line_height_ratio", 1.5))
    tpl = Template(TEMPLATE.read_text(encoding="utf-8"))
    return tpl.substitute(
        name=esc(data["name"]),
        page_size=data.get("page_size", "A4"),
        font_size=f"{font_size:.2f}",
        line_height=f"{font_size * ratio:.2f}",
        block_gap=style.get("block_gap_pt", 7),
        font_faces=font_faces(),
        contact=render_contact(data.get("contact", [])),
        highlights=bullets(data.get("highlights", []), "top sec"),
        skills=" | ".join(esc(s) for s in data.get("skills", [])),
        experience=render_experience(data.get("experience", [])),
        education=render_education(data.get("education", [])),
        recommendations=render_recommendations(data.get("recommendations", []),
                                               data.get("recommendations_url", "")),
    )


def find_browser():
    env = os.environ.get("RESUME_BROWSER")
    if env:
        return env
    for c in BROWSER_CANDIDATES:
        path = shutil.which(c) or (c if os.path.isfile(c) else None)
        if path:
            return path
    return None


def print_pdf(html_path, pdf_path):
    browser = find_browser()
    if browser:
        cmd = [browser, "--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
               f"--print-to-pdf={pdf_path}", Path(html_path).resolve().as_uri()]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        if Path(pdf_path).exists():
            return "browser"
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page()
            page.goto(Path(html_path).resolve().as_uri())
            page.pdf(path=str(pdf_path), prefer_css_page_size=True, print_background=True)
            b.close()
        return "playwright"
    except Exception:
        pass
    try:
        import weasyprint
        weasyprint.HTML(filename=str(html_path)).write_pdf(str(pdf_path))
        return "weasyprint"
    except Exception:
        pass
    return None


def page_count(pdf_path):
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(pdf_path)).pages)
    except Exception:
        pass
    if shutil.which("pdfinfo"):
        out = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True).stdout
        m = re.search(r"Pages:\s+(\d+)", out)
        if m:
            return int(m.group(1))
    raw = Path(pdf_path).read_bytes()
    return max(1, len(re.findall(rb"/Type\s*/Page[^s]", raw)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data")
    ap.add_argument("pdf", nargs="?")
    ap.add_argument("--html", help="also save the final HTML here")
    ap.add_argument("--check", action="store_true", help="only validate the data against the format rules")
    args = ap.parse_args()

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    errors, warnings = check(data)
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"WARNING {w}")
    if errors:
        sys.exit(f"{len(errors)} error(s): fix the data file before building.")
    if args.check:
        print(f"Check finished: {len(warnings)} warning(s).")
        sys.exit(0)
    if not args.pdf:
        ap.error("the pdf path is required unless --check is given")
    style = data.get("style", {})
    size = float(style.get("font_size_pt", 9.0))
    min_size = float(style.get("min_font_size_pt", 8.0))

    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "resume.html"
        while True:
            html_path.write_text(build_html(data, size), encoding="utf-8")
            pdf = Path(args.pdf)
            if pdf.exists():
                pdf.unlink()
            engine = print_pdf(html_path, pdf)
            if not engine:
                fallback = Path(args.html or Path(args.pdf).with_suffix(".html"))
                shutil.copy(html_path, fallback)
                sys.exit(f"No PDF engine found. Open {fallback} in a browser and print to PDF "
                         "(margins: default, headers and footers off), or install Chrome, "
                         "Playwright or WeasyPrint.")
            pages = page_count(pdf)
            if pages <= 1 or size - 0.2 < min_size:
                break
            size = round(size - 0.2, 2)
        if args.html:
            shutil.copy(html_path, args.html)

    print(f"Wrote {args.pdf}: {pages} page(s), body font {size}pt, engine {engine}")
    if pages > 1:
        print("Still more than one page: trim bullets or recommendations and rebuild.")
    else:
        fill = page_fill(args.pdf)
        if fill is not None:
            print(f"Page fill: {fill:.0%}")
            if fill < 0.7:
                print("Page is underfilled: suggest another bullet for the most recent role or another recommendation.")


if __name__ == "__main__":
    main()
