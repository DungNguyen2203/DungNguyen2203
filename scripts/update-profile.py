"""Refresh the public pull requests, reported issues and contribution artwork in the profile README."""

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


def search(query, *, sort="updated"):
    response = subprocess.check_output(
        [
            "gh", "api", "--method", "GET", "search/issues",
            "-f", f"q={query}", "-f", f"sort={sort}", "-f", "order=desc", "-F", "per_page=5",
        ],
        encoding="utf-8",
    )
    result = json.loads(response)
    if result.get("incomplete_results"):
        raise ValueError("GitHub returned incomplete search results")
    return result


def item_line(position, item, *, show_status=False):
    url = item["html_url"]
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/(?:pull|issues)/([1-9][0-9]*)", url)
    if not match:
        raise ValueError(f"Unexpected pull request or issue URL: {url}")
    repository, number = match.groups()
    title = html.escape(" ".join(item["title"].split()), quote=False)
    title = re.sub(r"([\\*_~\[\]])", r"\\\1", title).replace(chr(96), "&#96;")
    status = ""
    if show_status:
        if item.get("pull_request", {}).get("merged_at"):
            status = "✅ Merged · "
        elif item["state"] == "open":
            status = "🟢 Open · "
        elif item.get("state_reason") == "completed":
            status = "✅ Completed · "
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
    # The totals are live badges in README.md, so only the lists are refreshed here.
    merged = search(f"is:pr is:public is:merged author:{owner}")
    recent = search(f"is:pr is:public author:{owner}")
    issues = search(f"is:issue is:public author:{owner} -user:{owner}", sort="created")
    merged_list = "\n".join(item_line(i, item) for i, item in enumerate(merged["items"], 1))
    recent_list = "\n".join(item_line(i, item, show_status=True) for i, item in enumerate(recent["items"], 1))
    issue_list = "\n".join(item_line(i, item, show_status=True) for i, item in enumerate(issues["items"], 1))
    readme = Path("README.md")
    original = readme.read_text(encoding="utf-8")
    updated = update_section(original, "MERGED_PRS", merged_list or "No merged pull requests yet.")
    updated = update_section(updated, "RECENT_PRS", recent_list or "No public pull requests yet.")
    updated = update_section(updated, "REPORTED_ISSUES", issue_list or "No reported issues yet.")
    updated = update_section(updated, "SNAKE", SNAKE)
    # The stats card is cached for days per URL, so give it a new URL when the totals change.
    version = f"{recent['total_count']}-{issues['total_count']}"
    updated = re.sub(r'(github-stats-extended\.vercel\.app/api\?[^"]*&amp;v=)[\w-]*', rf"\g<1>{version}", updated)
    if updated != original:
        readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
