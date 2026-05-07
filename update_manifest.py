#!/usr/bin/env python3
"""
update_manifest.py — Rebuild manifest.json and generate agent router pages.

Usage:
  python3 update_manifest.py          # rebuild manifest + agent pages
  python3 update_manifest.py --push   # + git commit and push to GitHub
"""

import json
import re
import sys
import subprocess
from datetime import date
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent

DATE_FOLDER = re.compile(r'^\d{4}-\d{2}-\d{2}$')

KNOWN_AGENTS = {
    "alex":     "Alex",
    "brian":    "Brian",
    "linda":    "Linda",
    "liz":      "Liz",
    "mikenley": "Mikenley",
}


def should_skip(filename):
    name = filename.lower()
    if "teaser" in name or "halfsheet" in name:
        return True
    # Skip collision-timestamped files like guide-Alex-2026-05-10-1523.html
    if re.search(r"-\d{4}\.html$", name):
        return True
    return False


def parse_filename(filename, date_str):
    """
    Parse '{slug}-{AgentFirstName}-{YYYY-MM-DD}.html'.
    Returns (agent_key, agent_name, slug) or None.
    """
    stem = filename[:-5]  # strip .html
    if not stem.endswith(date_str):
        return None
    stem = stem[:-(len(date_str) + 1)]  # strip -YYYY-MM-DD

    # Agent name is the last hyphen-separated segment
    parts = stem.rsplit("-", 1)
    if len(parts) == 2:
        candidate = parts[1].lower()
        if candidate in KNOWN_AGENTS:
            return candidate, KNOWN_AGENTS[candidate], parts[0]

    return None


def collect_guides():
    guides = []
    for folder in sorted(SCRIPT_DIR.iterdir()):
        if not folder.is_dir() or not DATE_FOLDER.match(folder.name):
            continue
        date_str = folder.name
        for html in sorted(folder.glob("*.html")):
            if should_skip(html.name):
                continue
            parsed = parse_filename(html.name, date_str)
            if not parsed:
                continue
            agent_key, agent_name, slug = parsed
            guides.append({
                "agent":     agent_key,
                "agentName": agent_name,
                "date":      date_str,
                "slug":      slug,
                "path":      f"{date_str}/{html.name}",
            })
    return guides


def write_manifest(guides):
    manifest = {"updated": date.today().isoformat(), "guides": guides}
    path = SCRIPT_DIR / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"✓ manifest.json — {len(guides)} guide(s)")


AGENT_PAGE_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{agent_name} — Open House | ABODEslc</title>
  <link rel="stylesheet" href="../router.css">
  <script>window.AGENT='{agent_key}'; window.AGENT_NAME='{agent_name}';</script>
</head>
<body>
  <div id="app"><div class="router-loading">Loading…</div></div>
  <script src="../router.js"></script>
</body>
</html>
"""


def ensure_agent_page(agent_key, agent_name):
    folder = SCRIPT_DIR / agent_key
    folder.mkdir(exist_ok=True)
    page = folder / "index.html"
    if not page.exists():
        page.write_text(
            AGENT_PAGE_TEMPLATE.format(agent_key=agent_key, agent_name=agent_name),
            encoding="utf-8",
        )
        print(f"✓ {agent_key}/index.html — created")


def ensure_agent_pages(guides):
    seen = {g["agent"]: g["agentName"] for g in guides}
    # Always ensure pages for all known agents
    for key, name in KNOWN_AGENTS.items():
        seen.setdefault(key, name)
    for key, name in seen.items():
        ensure_agent_page(key, name)


def git_push():
    subprocess.run(["git", "add", "-A"], cwd=SCRIPT_DIR, check=True)
    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet"], cwd=SCRIPT_DIR
    )
    if staged.returncode == 0:
        print("Nothing new to commit.")
        return
    today = date.today().isoformat()
    subprocess.run(
        ["git", "commit", "-m", f"Update guides {today}"],
        cwd=SCRIPT_DIR, check=True,
    )
    subprocess.run(["git", "push"], cwd=SCRIPT_DIR, check=True)
    print("✓ Pushed to GitHub — guides live in ~60s")


def main():
    guides = collect_guides()
    write_manifest(guides)
    ensure_agent_pages(guides)
    if "--push" in sys.argv:
        git_push()


if __name__ == "__main__":
    main()
