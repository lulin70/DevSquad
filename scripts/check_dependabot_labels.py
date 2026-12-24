#!/usr/bin/env python3
"""Verify that every label declared in .github/dependabot.yml exists in the repo.

Dependabot only applies labels that already exist in the repository — it never
creates them. When a declared label is missing (deleted, renamed, never
created), Dependabot ships the pull request unlabeled and silently drops the
triage signal. This happened in December 2026: PRs #102/#103 ran fully green
with zero labels because none of the six declared labels existed.

The check is offline for parsing and read-only against the GitHub REST API for
the label list. On a public repo no token is needed; in CI the built-in
GITHUB_TOKEN raises the rate limit when ``GITHUB_REPOSITORY`` is set.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import yaml

DEPENDABOT_DOC = ".github/dependabot.yml"


def declared_labels(dependabot_text: str) -> list[str]:
    """Return the deduplicated union of labels across all update blocks."""
    config = yaml.safe_load(dependabot_text) or {}
    labels: list[str] = []
    for update in config.get("updates", []) or []:
        for label in update.get("labels", []) or []:
            if label not in labels:
                labels.append(label)
    return labels


def fetch_repo_labels(repo_slug: str, timeout: float = 15.0) -> list[str]:
    """Return the label names on the repo via a read-only REST call.

    Unauthenticated by default (public repo); a ``GH_TOKEN``/``GITHUB_TOKEN``
    environment raises the rate limit when present (CI provides one).
    """
    url = f"https://api.github.com/repos/{repo_slug}/labels?per_page=100"
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.load(response)
    return [item["name"] for item in payload]


def missing_labels(declared: list[str], present: list[str]) -> list[str]:
    """Return declared labels absent from the repo, in declaration order."""
    present_set = set(present)
    return [label for label in declared if label not in present_set]


def resolve_repo_slug() -> str:
    """Prefer the CI-provided slug, else parse the origin remote."""
    env_slug = os.environ.get("GITHUB_REPOSITORY")
    if env_slug:
        return env_slug
    try:
        remote = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout.strip()
    except (subprocess.SubprocessError, FileNotFoundError):
        return ""
    if "github.com" in remote:
        path = remote.split("github.com", 1)[1].lstrip(":/")
        return path.removesuffix(".git")
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root holding .github/dependabot.yml")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    text = (root / DEPENDABOT_DOC).read_text(encoding="utf-8")
    declared = declared_labels(text)
    if not declared:
        print("FAIL: no labels declared in .github/dependabot.yml — triage signal lost")
        return 1

    repo_slug = resolve_repo_slug()
    if not repo_slug:
        print("FAIL: cannot resolve the repository slug (set GITHUB_REPOSITORY or add an origin remote)")
        return 2
    try:
        present = fetch_repo_labels(repo_slug)
    except OSError as exc:
        print(f"ERROR: cannot fetch labels for {repo_slug}: {exc}", file=sys.stderr)
        return 2

    missing = missing_labels(declared, present)
    if missing:
        print(f"FAIL: Dependabot labels missing from {repo_slug}: {', '.join(missing)}")
        print("Dependabot never creates labels — PRs will ship unlabeled until these exist.")
        return 1

    print(f"dependabot-labels: {len(declared)} declared, all present on {repo_slug}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
