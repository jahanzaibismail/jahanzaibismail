"""Refresh the auto-updated sections of the profile README.

Fills the block between <!--START_SECTION:repos--> and <!--END_SECTION:repos-->
with a table of your most recently updated public repositories, and stamps the
"last refreshed" date. Uses only the Python standard library.

Environment:
  GITHUB_TOKEN      token provided by GitHub Actions (raises the API rate limit)
  GITHUB_USER       username, default: owner of the current repository
  MAX_REPOS         how many repositories to list, default 6
  REPOS_JSON_FILE   for local testing: read repositories from this file instead of the API
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
USER = os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "jahanzaibismail"
MAX_REPOS = int(os.environ.get("MAX_REPOS", "6"))

LANG_EMOJI = {
    "Python": "🐍", "TSQL": "🗄️", "PLpgSQL": "🐘", "SQL": "🗄️", "C#": "💠",
    "Jupyter Notebook": "📓", "Shell": "🖥️", "PowerShell": "🖥️", "HCL": "🏗️",
}


def fetch_repos() -> list[dict]:
    test_file = os.environ.get("REPOS_JSON_FILE")
    if test_file:
        return json.loads(Path(test_file).read_text(encoding="utf-8"))
    url = f"https://api.github.com/users/{USER}/repos?per_page=100&sort=pushed&type=owner"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-readme"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def clean(text: str | None) -> str:
    text = (text or "").replace("|", "\\|").replace("\n", " ").strip()
    return text if len(text) <= 110 else text[:107].rstrip() + "…"


def build_table(repos: list[dict]) -> str:
    picked = [
        r for r in repos
        if not r.get("fork") and not r.get("archived") and not r.get("private")
        and r.get("name", "").lower() != USER.lower()
    ]
    picked.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    picked = picked[:MAX_REPOS]
    if not picked:
        return "_New projects are on the way. Check back soon._"
    lines = [
        "| Project | What it does | Language | ⭐ | Updated |",
        "|---|---|---|:---:|---|",
    ]
    for r in picked:
        lang = r.get("language") or "—"
        lang_cell = f"{LANG_EMOJI.get(lang, '')} {lang}".strip()
        updated = (r.get("pushed_at") or "")[:10]
        lines.append(
            f"| [**{r['name']}**]({r['html_url']}) | {clean(r.get('description')) or '—'} "
            f"| {lang_cell} | {r.get('stargazers_count', 0)} | {updated} |"
        )
    return "\n".join(lines)


def replace_section(text: str, name: str, body: str, inline: bool = False) -> str:
    pattern = re.compile(rf"(<!--START_SECTION:{name}-->)(.*?)(<!--END_SECTION:{name}-->)", re.S)
    if not pattern.search(text):
        sys.exit(f"Marker for section '{name}' not found in README.md")
    sep = "" if inline else "\n"
    return pattern.sub(lambda m: f"{m.group(1)}{sep}{body}{sep}{m.group(3)}", text, count=1)


def main() -> None:
    text = README.read_text(encoding="utf-8")
    new = replace_section(text, "repos", build_table(fetch_repos()))
    if new != text:  # only touch the date when content actually changed, to avoid empty daily commits
        today = dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y")
        new = replace_section(new, "updated", today, inline=True)
        README.write_text(new, encoding="utf-8")
        print("README updated")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
