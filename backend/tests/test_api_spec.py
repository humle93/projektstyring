"""Kontrakttest: docs/api-spec.md og OpenAPI-skemaet skal beskrive det samme API."""
import re
from pathlib import Path

from app.main import app

API_SPEC = Path(__file__).resolve().parents[2] / "docs" / "api-spec.md"

# Hver endpoint-overskrift i specen, fx: ### `GET /api/projects?include_archived=false` → 200
ENDPOINT = re.compile(r"^### `([A-Z]+) ([^`\s]+)`(?:\s*→\s*(\d{3}))?", re.MULTILINE)


def spec_text() -> str:
    return API_SPEC.read_text(encoding="utf-8")


def documented_endpoints() -> list[dict]:
    """Specens ruter med metode, sti, dokumenteret statuskode og query-parametre."""
    out = []
    for method, url, status in ENDPOINT.findall(spec_text()):
        path, _, query = url.partition("?")
        out.append({
            "method": method,
            "path": path,
            "status": status or None,
            "query": [part.split("=", 1)[0] for part in query.split("&") if part],
        })
    return out


def schema_endpoints() -> list[dict]:
    """De ruter, som /openapi.json udstiller."""
    return [
        {"method": method.upper(), "path": path, "operation": operation}
        for path, operations in app.openapi()["paths"].items()
        for method, operation in operations.items()
    ]


def by_route() -> dict[tuple[str, str], dict]:
    return {(e["method"], e["path"]): e["operation"] for e in schema_endpoints()}


def test_every_documented_endpoint_is_in_the_openapi_schema():
    schema = {(e["method"], e["path"]) for e in schema_endpoints()}
    missing = sorted(
        (e["method"], e["path"]) for e in documented_endpoints()
        if (e["method"], e["path"]) not in schema
    )

    assert missing == [], f"dokumenteret i docs/api-spec.md, men ikke i /openapi.json: {missing}"


def test_openapi_exposes_no_endpoint_the_spec_does_not_document():
    documented = {(e["method"], e["path"]) for e in documented_endpoints()}
    undocumented = sorted(
        (e["method"], e["path"]) for e in schema_endpoints()
        if (e["method"], e["path"]) not in documented
    )

    assert undocumented == [], (
        f"/openapi.json har ruter, som docs/api-spec.md ikke beskriver: {undocumented}"
    )


def test_documented_status_codes_are_declared_on_the_route():
    routes, problems = by_route(), []
    for e in documented_endpoints():
        if not e["status"]:
            continue
        declared = routes.get((e["method"], e["path"]), {}).get("responses", {})
        if e["status"] not in declared:
            problems.append(
                f"{e['method']} {e['path']}: {e['status']} er dokumenteret, "
                f"men ruten erklærer {sorted(declared)}"
            )

    assert problems == []


def test_documented_query_parameters_exist_on_the_route():
    routes, problems = by_route(), []
    for e in documented_endpoints():
        if not e["query"]:
            continue
        declared = {
            p["name"] for p in routes.get((e["method"], e["path"]), {}).get("parameters", [])
            if p["in"] == "query"
        }
        for name in e["query"]:
            if name not in declared:
                problems.append(
                    f"{e['method']} {e['path']}: query-parameteren '{name}' er dokumenteret, "
                    f"men findes ikke ({sorted(declared)})"
                )

    assert problems == []


def test_login_requirement_matches_the_conventions_section():
    """Specens »Auth … undtagen …«-linje skal stemme med Authorization-parameteren i skemaet."""
    match = re.search(r"undtagen\s+([^.]*?)\.", spec_text())
    assert match, "specens »Auth«-linje skal nævne de endpoints, der ikke kræver login"
    public_names = set(re.findall(r"`([a-z_]+)`", match.group(1)))
    assert public_names, "»undtagen«-linjen skal navngive de offentlige endpoints i backticks"

    documented_paths = {e["path"] for e in documented_endpoints()}
    public_paths = {p for p in documented_paths if p.rsplit("/", 1)[-1] in public_names}
    assert len(public_paths) == len(public_names), (
        f"hvert offentligt endpoint i specen skal have en dokumenteret rute: "
        f"{sorted(public_names)} → {sorted(public_paths)}"
    )

    problems = []
    for e in schema_endpoints():
        has_login = any(
            p["name"].lower() == "authorization" and p["in"] == "header"
            for p in e["operation"].get("parameters", [])
        )
        if has_login != (e["path"] not in public_paths):
            problems.append(
                f"{e['method']} {e['path']}: login {'kræves' if has_login else 'kræves ikke'}, "
                f"men specen siger det modsatte"
            )

    assert problems == []


def test_the_spec_is_one_contract_file_with_unique_endpoints():
    assert API_SPEC.is_file(), f"kontrakten mangler filen {API_SPEC}"
    endpoints = [(e["method"], e["path"]) for e in documented_endpoints()]
    assert len(endpoints) >= 20, f"kun {len(endpoints)} endpoints fundet i docs/api-spec.md"
    duplicates = sorted({e for e in endpoints if endpoints.count(e) > 1})
    assert duplicates == [], f"dokumenteret mere end én gang i specen: {duplicates}"
