#!/usr/bin/env python3
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROJECTS_PATH = ROOT / "content" / "en" / "projects.yml"
CACHE_PATH = ROOT / "data" / "metrics.json"
USER_AGENT = "oaklight-metrics-updater"


def fetch_json(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def load_projects():
    data = yaml.safe_load(PROJECTS_PATH.read_text(encoding="utf-8"))
    projects = {}
    for category in data["categories"]:
        for item in category["items"]:
            for entry in (item, *item.get("children", [])):
                key = entry["key"]
                if key in projects:
                    raise SystemExit(f"duplicate project key in {PROJECTS_PATH}: {key}")
                projects[key] = {
                    "repo": entry["repo"],
                    "pypi": entry.get("pypi"),
                    "docker": entry.get("docker"),
                }
    return projects


def fetch_pypi_monthly(package_name):
    try:
        data = fetch_json(
            f"https://pypistats.org/api/packages/{urllib.parse.quote(package_name)}/recent",
            headers={"User-Agent": USER_AGENT},
        )
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            return None
        raise
    return data.get("data", {}).get("last_month")


def fetch_docker_pulls(image_name):
    data = fetch_json(
        f"https://hub.docker.com/v2/repositories/{image_name}",
        headers={"User-Agent": USER_AGENT},
    )
    return data.get("pull_count")


def fetch_github_stars(repo):
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = fetch_json(f"https://api.github.com/repos/{repo}", headers=headers)
    return data.get("stargazers_count")


def attempt(fetch, previous, label):
    try:
        value = fetch()
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print(f"warning: {label} failed ({exc}); keeping previous value", file=sys.stderr)
        return previous
    return previous if value is None else value


def main():
    previous_entry = {}
    if CACHE_PATH.exists():
        previous_entry = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    previous_projects = previous_entry.get("projects", {})

    projects = {}
    for key, sources in load_projects().items():
        previous = previous_projects.get(key, {})
        entry = {"repo": sources["repo"]}
        if sources["pypi"]:
            entry["pypi_package"] = sources["pypi"]
            entry["pypi_monthly"] = attempt(
                lambda: fetch_pypi_monthly(sources["pypi"]),
                previous.get("pypi_monthly"),
                f"{key} pypi",
            )
        if sources["docker"]:
            entry["docker_image"] = sources["docker"]
            entry["docker_pulls"] = attempt(
                lambda: fetch_docker_pulls(sources["docker"]),
                previous.get("docker_pulls"),
                f"{key} docker",
            )
        entry["stars"] = attempt(
            lambda: fetch_github_stars(sources["repo"]),
            previous.get("stars"),
            f"{key} github",
        )
        projects[key] = entry

    if previous_projects == projects:
        print("metrics unchanged")
        return

    metrics = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "projects": projects,
    }
    CACHE_PATH.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"updated {CACHE_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
