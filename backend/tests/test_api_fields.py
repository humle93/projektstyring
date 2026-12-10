"""Feltkontrakt: hvert svar-eksempel i docs/api-spec.md skal matche OpenAPI-skemaet felt for felt."""
import json
import re
from pathlib import Path

from app import db
from app.main import app

API_SPEC = Path(__file__).resolve().parents[2] / "docs" / "api-spec.md"

SECTION = re.compile(r"^### `([A-Z]+) ([^`\s]+)`", re.MULTILINE)
BLOCK = re.compile(r"```json\n(.*?)```", re.DOTALL)


def spec_text() -> str:
    return API_SPEC.read_text(encoding="utf-8")


def spec_examples() -> list[dict]:
    """Alle ```json-blokke med metode, sti og mærkatet Svar/Request fra linjen ovenover."""
    text, heads, out = spec_text(), list(SECTION.finditer(spec_text())), []
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else len(text)
        body = text[head.end():end]
        for block in BLOCK.finditer(body):
            before = body[:block.start()].rstrip().splitlines()
            out.append({
                "method": head.group(1),
                "path": head.group(2).split("?")[0],
                "label": before[-1].strip().rstrip(":") if before else "",
                "example": json.loads(block.group(1)),
            })
    return out


def resolved(node: dict) -> dict:
    """Følg $ref og vaelg den ikke-null gren af Optional, så vi står med et objekt/array-skema."""
    schema = app.openapi()
    while True:
        if "$ref" in node:
            node = schema["components"]["schemas"][node["$ref"].rsplit("/", 1)[-1]]
        elif "anyOf" in node:
            branches = [b for b in node["anyOf"] if b.get("type") != "null"]
            if len(branches) != 1:
                return node
            node = branches[0]
        else:
            return node


def compare(example, node: dict, where: str, problems: list[str]) -> None:
    node = resolved(node)
    if isinstance(example, dict):
        props = node.get("properties")
        if not props:
            problems.append(f"{where}: skemaet beskriver ikke et objekt med felter")
            return
        for name in sorted(set(props) - set(example)):
            problems.append(f"{where}: '{name}' står i skemaet, men ikke i svareksemplet")
        for name in sorted(set(example) - set(props)):
            problems.append(f"{where}: '{name}' står i svareksemplet, men ikke i skemaet")
        for name in sorted(set(props) & set(example)):
            if example[name] is not None:
                compare(example[name], props[name], f"{where}.{name}", problems)
    elif isinstance(example, list):
        if not node.get("items"):
            problems.append(f"{where}: skemaet beskriver ikke en liste")
            return
        for position, item in enumerate(example):
            compare(item, node["items"], f"{where}[{position}]", problems)


def response_schema(method: str, path: str) -> dict | None:
    operation = app.openapi()["paths"].get(path, {}).get(method.lower())
    if not operation:
        return None
    for code, response in operation["responses"].items():
        if code.startswith("2"):
            return response.get("content", {}).get("application/json", {}).get("schema")
    return None


def test_response_examples_match_the_schema_field_for_field():
    examples = [e for e in spec_examples() if e["label"] == "Svar"]
    assert len(examples) >= 6, f"kun {len(examples)} svar-eksempler fundet i docs/api-spec.md"

    problems = []
    for example in examples:
        schema = response_schema(example["method"], example["path"])
        where = f"{example['method']} {example['path']}"
        assert schema, f"{where}: specen har et svareksempel, men ruten har intet JSON-skema"
        compare(example["example"], schema, where, problems)

    assert problems == []


def test_every_route_documents_its_response_body():
    problems = []
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            content = {}
            for code, response in operation["responses"].items():
                if code.startswith("2"):
                    content = response.get("content", {})
                    break
            if not content:  # 204 og andre svar uden krop
                continue
            if any("schema" in (media or {}) for media in content.values()):
                continue
            problems.append(f"{method.upper()} {path} dokumenterer ingen svarfelter ({sorted(content)})")

    assert problems == []


def test_the_examples_are_labelled_so_none_is_silently_skipped():
    examples = spec_examples()
    labels = {e["label"] for e in examples}
    assert labels <= {"Svar", "Request"}, f"ukendte mærkater i specen: {sorted(labels - {'Svar', 'Request'})}"
    requests = [e for e in examples if e["label"] == "Request"]
    assert requests, "specen skal mærke anmodningseksempler med 'Request:', så de ikke tælles som svar"
    for example in requests:
        assert response_schema(example["method"], example["path"]), example


def _columns(table: str) -> set[str]:
    with db.get_conn() as conn:
        return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def test_responses_do_not_drop_fields_the_database_returns(client, auth):
    project = client.post("/api/projects", json={"name": "Steamgears"}, headers=auth).json()
    assert set(project) == _columns("projects")

    listed = client.get("/api/projects", headers=auth).json()[0]
    assert set(listed) == _columns("projects") | {"task_count", "done_count", "total_seconds"}

    task = client.post(f"/api/projects/{project['id']}/tasks", json={"title": "Skriv"}, headers=auth).json()
    assert set(task) == _columns("tasks")

    client.post("/api/timers/start", json={"project_id": project["id"], "task_id": task["id"]}, headers=auth)
    active = client.get("/api/timers/active", headers=auth).json()["active"]
    assert set(active) == _columns("time_logs") | {"project_name", "project_color", "task_title"}

    stopped = client.post("/api/timers/stop", headers=auth).json()["stopped"]
    assert set(stopped) == _columns("time_logs")

    log = client.get("/api/timelogs", headers=auth).json()[0]
    assert set(log) == _columns("time_logs") | {"project_name", "project_color", "task_title", "seconds"}
