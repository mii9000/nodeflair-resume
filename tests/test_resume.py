"""Fast tests: data schema, format rules, PDF structure and PDF text.

Run from the repository root:  pip install -r requirements-dev.txt && pytest
PDF tests are skipped when no PDF engine (Chrome, Chromium, Edge) is found.
"""
import copy
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "nodeflair-resume"
SCRIPT = SKILL / "scripts" / "build_resume.py"
EXAMPLE = SKILL / "templates" / "resume_data.example.json"

spec = importlib.util.spec_from_file_location("build_resume", SCRIPT)
br = importlib.util.module_from_spec(spec)
spec.loader.exec_module(br)


@pytest.fixture
def data():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


# ------------------------------------------------------------ schema
def test_example_is_clean(data):
    assert br.check(data) == ([], [])


@pytest.mark.parametrize("path", [
    ("name",), ("contact",), ("highlights",), ("skills",), ("experience",), ("education",),
    ("experience", 0, "company"), ("experience", 0, "start"), ("education", 0, "degree"),
])
def test_missing_required_field_is_error(data, path):
    obj = data
    for key in path[:-1]:
        obj = obj[key]
    del obj[path[-1]]
    errors, _ = br.check(data)
    assert errors, f"removing {path} should be an error"


@pytest.mark.parametrize("start,end", [("22", "2024"), ("2022", "soon"), ("2024", "2020")])
def test_bad_years_are_errors(data, start, end):
    data["experience"][0].update(start=start, end=end)
    assert br.check(data)[0]


def test_bad_page_size_is_error(data):
    data["page_size"] = "A5"
    assert br.check(data)[0]


# ------------------------------------------------------------ format rules
def warns(data, text):
    return any(text in w for w in br.check(data)[1])


def test_highlights_must_be_three(data):
    data["highlights"].append("A fourth highlight")
    assert warns(data, "exactly 3")


def test_trailing_full_stop(data):
    data["experience"][1]["bullets"][0] += "."
    assert warns(data, "trailing full stop")


def test_weak_verb(data):
    data["experience"][1]["bullets"][0] = "Worked on the booking API"
    assert warns(data, "strong action verb")


def test_bullet_limits(data):
    data["experience"][1]["bullets"].append("Shipped a third thing")
    assert warns(data, "allows 2")
    data = copy.deepcopy(data)
    data["experience"][1]["bullets"].pop()
    data["experience"][0]["bullets"] += ["Shipped a", "Shipped b"]
    assert not warns(data, "allows")  # most recent role may have up to 4


def test_one_degree(data):
    data["education"].append({"degree": "MSc", "school": "Other University", "year": "2019"})
    assert warns(data, "most recent degree")


def test_role_description_sentence(data):
    data["experience"][0]["summary"] = "Builds checkout services"
    assert warns(data, "role description")


# ------------------------------------------------------------ PDF
needs_engine = pytest.mark.skipif(br.find_browser() is None, reason="no Chromium based browser found")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("pdf")
    pdf = out / "resume.pdf"
    res = subprocess.run([sys.executable, str(SCRIPT), str(EXAMPLE), str(pdf)], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr
    return pdf, res.stdout


@needs_engine
def test_pdf_is_one_a4_page(built):
    from pypdf import PdfReader
    reader = PdfReader(str(built[0]))
    assert len(reader.pages) == 1
    box = reader.pages[0].mediabox
    assert abs(float(box.width) - 595.3) < 2 and abs(float(box.height) - 841.9) < 2


@needs_engine
def test_pdf_embeds_bundled_font(built):
    from pypdf import PdfReader
    page = PdfReader(str(built[0])).pages[0]
    fonts = set()
    for f in page["/Resources"]["/Font"].values():
        fonts.add(str(f.get_object().get("/BaseFont", "")))
    assert any("LiberationSans" in f for f in fonts), fonts


@needs_engine
def test_pdf_body_font_size(built):
    assert "body font 9.0pt" in built[1]


@needs_engine
def test_pdf_text_order_and_content(built, data):
    from pypdf import PdfReader
    text = re.sub(r"\s+", " ", PdfReader(str(built[0])).pages[0].extract_text())
    expected = [data["name"], data["highlights"][0], "CORE SKILLS", data["skills"][0], "EXPERIENCE"]
    for job in data["experience"]:
        expected += [f'{job["title"]}, {job["company"]}', job["bullets"][0]]
    expected += ["EDUCATION", data["education"][0]["degree"], "RECOMMENDATIONS"]
    expected += [r["name"] for r in data["recommendations"]]
    pos = 0
    for item in expected:
        found = text.find(item, pos)
        assert found >= 0, f"'{item}' missing or out of order"
        pos = found + len(item)


@needs_engine
def test_page_fill_reported(built):
    fill = br.page_fill(built[0])
    assert fill is not None and 0.7 <= fill <= 1.0


@needs_engine
def test_overflow_shrinks_to_one_page(tmp_path, data):
    data["recommendations"] *= 3
    data["recommendations"] = data["recommendations"][:3]
    for job in data["experience"]:
        job["bullets"] = job["bullets"] * 2 if job is data["experience"][0] else job["bullets"]
    data["experience"] += copy.deepcopy(data["experience"][1:]) + copy.deepcopy(data["experience"][1:2])  # about 5% too long
    src = tmp_path / "big.json"
    src.write_text(json.dumps(data))
    pdf = tmp_path / "big.pdf"
    res = subprocess.run([sys.executable, str(SCRIPT), str(src), str(pdf)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    from pypdf import PdfReader
    assert len(PdfReader(str(pdf)).pages) == 1
    assert "body font 9.0pt" not in res.stdout  # it had to shrink
