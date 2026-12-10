#!/usr/bin/env python3
"""Render the static site from content/ into _site/."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
LANGS = ("en", "zh")

FOOTER_LABELS = {
    "en": {"last_updated": "updated", "last_built": "built"},
    "zh": {"last_updated": "更新", "last_built": "构建"},
}


def read_front_matter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise SystemExit(f"{path}: missing YAML front matter")
    parts = text.split("---", 2)
    if len(parts) != 3:
        raise SystemExit(f"{path}: malformed YAML front matter")
    meta = yaml.safe_load(parts[1]) or {}
    return meta, parts[2].strip()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_content(lang: str) -> dict:
    base = ROOT / "content" / lang
    whoami, whoami_body = read_front_matter(base / "whoami.md")
    research_text = (base / "research.md").read_text(encoding="utf-8").strip()
    return {
        "whoami": whoami,
        "whoami_html": markdown.markdown(whoami_body),
        "research_html": markdown.markdown(research_text),
        "projects": load_yaml(base / "projects.yml"),
        "publications": load_yaml(base / "publications.yml"),
    }


def project_structure(projects: dict) -> list[dict]:
    result = []
    for category in projects["categories"]:
        items = []
        for item in category["items"]:
            items.append({
                "key": item["key"],
                "name": item["name"],
                "repo": item["repo"],
                "pypi": item.get("pypi"),
                "docker": item.get("docker"),
                "children": [
                    {
                        "key": child["key"],
                        "name": child["name"],
                        "repo": child["repo"],
                        "pypi": child.get("pypi"),
                        "docker": child.get("docker"),
                    }
                    for child in item.get("children", [])
                ],
            })
        result.append({"key": category["key"], "items": items})
    return result


def publication_structure(publications: list[dict]) -> list[dict]:
    return [
        {
            "key": pub["key"],
            "venue": pub["venue"],
            "url": pub.get("url"),
            "authors": pub["authors"],
        }
        for pub in publications
    ]


def validate_content(content: dict) -> None:
    en, zh = content["en"], content["zh"]

    for field in ("name", "title", "university", "advisor", "contacts", "cv"):
        if en["whoami"].get(field) is None or zh["whoami"].get(field) is None:
            raise SystemExit(f"content mismatch: whoami field {field!r} missing")

    en_projects = project_structure(en["projects"])
    zh_projects = project_structure(zh["projects"])
    if en_projects != zh_projects:
        raise SystemExit(
            "content mismatch: content/en/projects.yml and content/zh/projects.yml "
            "must share the same categories, keys, order and structural fields"
        )

    en_pubs = publication_structure(en["publications"])
    zh_pubs = publication_structure(zh["publications"])
    if en_pubs != zh_pubs:
        raise SystemExit(
            "content mismatch: content/en/publications.yml and "
            "content/zh/publications.yml must share the same keys, order, venues, "
            "URLs and authors"
        )


def build_i18n(content: dict) -> dict:
    i18n = {}
    for lang in LANGS:
        data = content[lang]
        whoami = data["whoami"]
        strings = {
            "name": whoami["name"],
            "title": whoami["title"],
            "university": whoami["university"]["text"],
            "advisor": whoami["advisor"]["label"],
            "side_interest": data["whoami_html"],
            "research_focus": data["research_html"],
            "cv_download": whoami["cv"]["text"],
            **FOOTER_LABELS[lang],
        }
        for index, tag in enumerate(whoami["tags"], 1):
            strings[f"tag_{index}"] = tag
        for category in data["projects"]["categories"]:
            strings[f"cat_{category['key']}"] = category["title"]
            for item in category["items"]:
                strings[f"proj_{item['key']}"] = item["desc"]
                for child in item.get("children", []):
                    strings[f"proj_{child['key']}"] = child["desc"]
        for pub in data["publications"]:
            strings[pub["key"]] = pub["title"]
        i18n[lang] = strings
    return i18n


def load_metrics() -> dict:
    path = ROOT / "data" / "metrics.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("projects", {})


def last_content_commit(now: datetime) -> datetime:
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%cI", "--", "content"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        value = result.stdout.strip()
        if value:
            return datetime.fromisoformat(value).astimezone(timezone.utc)
    except (OSError, subprocess.CalledProcessError, ValueError):
        pass
    return now


def display_time(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def asset_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:8]


def main() -> None:
    content = {lang: load_content(lang) for lang in LANGS}
    validate_content(content)

    now = datetime.now(timezone.utc)
    updated = last_content_commit(now)
    metrics = load_metrics()

    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("index.html.j2")

    html = template.render(
        whoami=content["en"]["whoami"],
        whoami_html=content["en"]["whoami_html"],
        projects=content["en"]["projects"],
        publications=content["en"]["publications"],
        metrics=metrics,
        i18n=build_i18n(content),
        css_hash=asset_hash(ROOT / "style.css"),
        script_hash=asset_hash(ROOT / "script.js"),
        updated_display=display_time(updated),
        updated_iso=updated.isoformat(),
        built_display=display_time(now),
        built_iso=now.isoformat(),
    )

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / "index.html").write_text(html, encoding="utf-8")

    for name in ("style.css", "script.js"):
        shutil.copy2(ROOT / name, OUT / name)

    shutil.copytree(ROOT / "resume", OUT / "resume")

    (OUT / "data").mkdir()
    shutil.copy2(ROOT / "data" / "metrics.json", OUT / "data" / "metrics.json")

    print(f"built {OUT.relative_to(ROOT)}/index.html")


if __name__ == "__main__":
    try:
        main()
    except KeyError as exc:
        raise SystemExit(f"content error: missing key {exc}") from exc
