"""Dashboardet skal virke offline: Tailwind serveres lokalt, ikke fra et CDN."""
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


def test_no_cdn_reference_in_templates():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert "cdn.tailwindcss.com" not in html
    assert "tailwindcss.com" not in html
    assert 'href="tailwind.css"' in html


def test_built_tailwind_file_exists_and_has_used_classes():
    css = (FRONTEND / "tailwind.css").read_text(encoding="utf-8")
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
