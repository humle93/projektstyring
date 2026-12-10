"""Dashboardet skal virke offline og være responsivt: Tailwind bygges lokalt."""
import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


def _html() -> str:
    return (FRONTEND / "index.html").read_text(encoding="utf-8")


def _css() -> str:
    return (FRONTEND / "tailwind.css").read_text(encoding="utf-8")


def _inline_classes(html: str) -> set[str]:
    """Klasser fra sidens egen <style>-blok (fx .tick), som ikke kommer fra Tailwind."""
    style = "".join(re.findall(r"<style>(.*?)</style>", html, re.S))
    return set(re.findall(r"\.([A-Za-z][\w-]*)", style))


def _markup_classes(html: str) -> set[str]:
    """Tailwind-klasser skrevet i markup. JS-udtryk i class-attributter frasorteres."""
    classes = set()
    for attr in re.findall(r'class="([^"]*)"', html):
        for raw in attr.split():
            token = raw.strip("'\"")
            if not re.fullmatch(r"[a-z][a-z0-9:_\[\]/\-]*", token) or "$" in token:
                continue
            # 'done' og lignende statusstrenge er ikke klasser; rigtige utilities har bindestreg
            if "-" not in token and token not in {"flex", "hidden", "block", "grid", "truncate", "border"}:
                continue
            classes.add(token)
    return classes - _inline_classes(html)


def test_no_cdn_reference_in_templates():
    html = _html()
    assert "cdn.tailwindcss.com" not in html
    assert "tailwindcss.com" not in html
    assert 'href="tailwind.css"' in html


def test_built_tailwind_file_exists_and_has_used_classes():
    css = _css()
    assert len(css) > 5000
    assert ".bg-slate-950" in css
    assert ".md\\:grid-cols-\\[260px_1fr\\]" in css


def test_app_serves_dashboard_and_local_stylesheet(client):
    page = client.get("/")
    assert page.status_code == 200
    assert 'href="tailwind.css"' in page.text
    css = client.get("/tailwind.css")
    assert css.status_code == 200
    assert css.headers["content-type"].startswith("text/css")
    assert ".bg-slate-950" in css.text


def test_served_stylesheet_is_the_committed_bundle(client):
    """Appen skal servere præcis den byggede fil, ikke en gammel kopi."""
    assert client.get("/tailwind.css").text == _css()


def test_built_css_covers_every_class_used_in_markup():
    """Glemt `npm run build:css` efter markup-ændringer skal fejle her."""
    css = _css().replace("\\", "")
    missing = sorted(c for c in _markup_classes(_html()) if f".{c}" not in css)
    assert missing == []


def test_layout_responds_at_sm_md_and_lg():
    html, css = _html(), _css()
    assert 'name="viewport"' in html
    assert "md:grid-cols-[260px_1fr]" in html   # sidepanel fra 768 px
    assert "lg:grid-cols-3" in html              # tre opgavekolonner fra 1024 px
    assert "sm:grid-cols-3" in html              # statskort ved siden af hinanden på tablet
    for px in ("640", "768", "1024"):
        assert f"@media (min-width: {px}px)" in css


def test_report_table_scrolls_instead_of_clipping():
    assert "overflow-x-auto" in _html()
    assert "min-w-[28rem]" in _html()
    assert "overflow-hidden" not in _html()
    assert ".overflow-x-auto" in _css().replace("\\", "")


def test_long_rows_wrap_on_narrow_screens():
    html, css = _html(), _css()
    assert 'class="flex flex-wrap items-center gap-3 mb-2"' in html
    assert 'class="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2"' in html
    assert ".flex-wrap" in css
