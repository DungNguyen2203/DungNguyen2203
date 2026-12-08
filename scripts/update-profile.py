"""Refresh the public pull requests and contribution artwork in the profile README."""

import html
import json
import os
import re
import subprocess
from pathlib import Path


SNAKE = """<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./assets/github-snake-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./assets/github-snake.svg">
    <img src="./assets/github-snake.svg" alt="GitHub contribution snake animation">
  </picture>
</p>"""


def search_pull_requests(owner, *, merged_only=False):
    query = f"is:pr is:public author:{owner}"
    if merged_only:
        query += " is:merged"
    response = subprocess.check_output(
        [
            "gh", "api", "--method", "GET", "search/issues",
            "-f", f"q={query}", "-f", "sort=updated", "-f", "order=desc", "-F", "per_page=5",
        ],
        encoding="utf-8",
    )
    result = json.loads(response)
    if result.get("incomplete_results"):
        raise ValueError("GitHub returned incomplete pull request results")
    return result


def pull_request_line(position, item, *, show_status=False):
    url = item["html_url"]
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/pull/([1-9][0-9]*)", url)
    if not match:
        raise ValueError(f"Unexpected pull request URL: {url}")
    repository, number = match.groups()
    title = html.escape(" ".join(item["title"].split()), quote=False)
    title = re.sub(r"([\\*_~\[\]])", r"\\\1", title).replace(chr(96), "&#96;")
    status = ""
    if show_status:
        if item["pull_request"].get("merged_at"):
            status = "✅ Merged · "
        elif item["state"] == "open":
            status = "🟢 Open · "
        else:
            status = "⚪ Closed · "
    return f"{position}. {status}[{repository} #{number}]({url}) — {title}"


def update_section(text, name, body):
    start = f"<!-- {name}:START -->"
    end = f"<!-- {name}:END -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise ValueError(f"Invalid {name} markers in README.md")
    front, _, remainder = text.partition(start)
    _, _, back = remainder.partition(end)
    return f"{front}{start}\n{body}\n{end}{back}"


def main():
    paths = (Path("assets/github-snake.svg"), Path("assets/github-snake-dark.svg"))
    if any(not path.is_file() or path.stat().st_size == 0 for path in paths):
        raise FileNotFoundError("The contribution snake action must generate both SVGs first")

    owner = os.environ["GITHUB_REPOSITORY_OWNER"]
    merged = search_pull_requests(owner, merged_only=True)
    recent = search_pull_requests(owner)
    badge = (
        "![Public merged pull requests]"
        f"(https://img.shields.io/badge/Public%20Merged%20PRs-{int(merged['total_count'])}"
        "-1877F2?style=for-the-badge)"
    )
    merged_list = "\n".join(
        pull_request_line(i, item)
        for i, item in enumerate(merged["items"], 1)
    )
    recent_list = "\n".join(
        pull_request_line(i, item, show_status=True)
        for i, item in enumerate(recent["items"], 1)
    )
    readme = Path("README.md")
    original = readme.read_text(encoding="utf-8")
    updated = update_section(original, "MERGED_PRS", f"{badge}\n\n{merged_list}".rstrip())
    updated = update_section(updated, "RECENT_PRS", recent_list or "No public pull requests yet.")
    updated = update_section(updated, "SNAKE", SNAKE)
    if updated != original:
        readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
