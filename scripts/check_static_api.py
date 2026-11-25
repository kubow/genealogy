#!/usr/bin/env python3
"""Check that the static site's JS API (app/static/static_api.js) returns the
same payloads as the Flask API for the read-only endpoints.

Run: python3 scripts/check_static_api.py [data files...]   (needs node)

Graph elements are compared as sets keyed by element id. Where several
shortest routes exist, Python and JS may legitimately highlight different
ones, so route highlights are compared by length rather than by members.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.flask_app import app  # noqa: E402
from app.genealogy_core import load_indexes  # noqa: E402
from scripts.genealogy_builder import DATA_DIR, STATIC_DATA_FILES  # noqa: E402


def request_urls(data_file: str) -> list[str]:
    _, people, events, _, people_by_id, children_by_parent, marriages, _ = load_indexes(DATA_DIR / data_file)
    ids = [person["id"] for person in people]
    urls = [f"/api/bootstrap?data={data_file}"]

    def graph(**params: str) -> str:
        return f"/api/graph?{urlencode({'data': data_file, **params})}"

    variants = [
        {},
        {"ancestor_depth": "4", "descendant_depth": "2"},
        {"ancestor_depth": "3", "ancestor_side": "father", "ancestor_siblings": "true"},
        {"ancestor_depth": "5", "ancestor_side": "matriline"},
        {"view_mode": "two-way-fan"},
    ]
    for person_id in ids:
        urls.append(f"/api/person/{person_id}?data={data_file}")
        urls.extend(graph(focus_id=person_id, **variant) for variant in variants)
    hub = ids[0]
    for person_id in ids[:: max(1, len(ids) // 12)]:
        urls.append(graph(focus_id=person_id, display_all="true"))
        urls.append(graph(focus_id=hub, trace_target_id=person_id, display_all="true"))
        urls.append(graph(focus_id=hub, trace_target_id=person_id, display_all="true", branch_only="true"))
    for person_id in ids:
        if children_by_parent.get(person_id):
            urls.append(graph(focus_id=person_id, branch_target_id=children_by_parent[person_id][-1]))
            urls.append(graph(focus_id=person_id, branch_target_id=children_by_parent[person_id][-1], branch_only="true"))
    for event in events:
        urls.append(f"/api/event/{event['id']}?data={data_file}")
        if event.get("event_type", "").lower() == "marriage":
            urls.append(f"/api/couple/{event['id']}?data={data_file}")
    urls.append(f"/api/event/NO_SUCH_EVENT?data={data_file}")
    return urls


def normalise(url: str, payload: dict) -> dict:
    payload = json.loads(json.dumps(payload))
    if url.startswith("/api/bootstrap"):
        payload.pop("data_files", None)  # Flask lists every database, the site only published ones
    if isinstance(payload.get("elements"), list):
        elements = {}
        route = 0
        for element in payload["elements"]:
            data = dict(element["data"])
            if data.pop("path", "false") == "true":
                route += 1
            elements[data["id"]] = data
        payload["elements"] = elements
        payload["route_size"] = route
    # Local media: Flask checks the disk, the site checks what was published.
    def strip_media(value):
        if isinstance(value, dict):
            return {k: strip_media(v) for k, v in value.items() if k not in {"local_image_available"}}
        if isinstance(value, list):
            return [strip_media(v) for v in value]
        return value
    payload = strip_media(payload)
    if isinstance(payload.get("focus_person"), dict):
        payload["focus_person"]["review"]["suggested_matches"] = []
    if isinstance(payload.get("review"), dict):
        payload["review"]["suggested_matches"] = []
    for key in ("groom", "bride"):
        if isinstance(payload.get(key), dict):
            payload[key]["review"]["suggested_matches"] = []
    return payload


def first_difference(left, right, where="") -> str:
    if type(left) is not type(right):
        return f"{where}: {type(left).__name__} != {type(right).__name__}"
    if isinstance(left, dict):
        for key in sorted(set(left) | set(right)):
            if key not in left or key not in right:
                return f"{where}.{key}: only in {'python' if key in left else 'js'}"
            diff = first_difference(left[key], right[key], f"{where}.{key}")
            if diff:
                return diff
        return ""
    if isinstance(left, list):
        if len(left) != len(right):
            return f"{where}: length {len(left)} != {len(right)}"
        for index, (a, b) in enumerate(zip(left, right)):
            diff = first_difference(a, b, f"{where}[{index}]")
            if diff:
                return diff
        return ""
    return "" if left == right else f"{where}: {left!r} != {right!r}"


def main() -> int:
    data_files = sys.argv[1:] or STATIC_DATA_FILES
    client = app.test_client()
    failures = 0
    total = 0
    for data_file in data_files:
        urls = request_urls(data_file)
        result = subprocess.run(
            ["node", str(ROOT / "scripts" / "static_api_harness.js"), json.dumps(data_files)],
            input=json.dumps(urls), capture_output=True, text=True, check=True,
        )
        js = json.loads(result.stdout)
        for url in urls:
            total += 1
            response = client.get(url)
            python = {"status": response.status_code, "payload": normalise(url, response.get_json())}
            static = {"status": js[url]["status"], "payload": normalise(url, js[url]["payload"])}
            diff = first_difference(python, static)
            if diff:
                failures += 1
                if failures <= 15:
                    print(f"MISMATCH {url}\n  {diff}")
    print(f"{total - failures}/{total} static API responses match Flask.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
