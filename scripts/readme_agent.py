#!/usr/bin/env python3
"""Deterministic README review and maintenance agent."""

import argparse
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

REQUIRED_HEADINGS = (
    "## Status and architecture",
    "## Layout",
    "## Local setup",
    "## Run the scout",
    "## Run the R&D interface",
    "## Security design",
)

REQUIRED_MARKERS = (
    ("GITHUB_TOKEN", "GITHUB_TOKEN"),
    ("OPENAI_API_KEY", "OPENAI_API_KEY"),
    ("python src/ui_app.py", "UI launch command"),
)

EXPECTED_LAYOUT = """## Layout

```text
src/scout/github_scout.py   GitHub search and local deduplication
src/ui_app.py               Local R&D web interface
src/analyst/                Placeholder for analysis implementation
src/editor/                 Placeholder for editorial implementation
config/                     Role prompts and skills profile
data/                       Local ignored scout state
paperclip/                  Organization and governance blueprint
posts/                      Intended weekly radar drafts
proposals/                  Intended R&D proposal drafts
scripts/readme_agent.py     README review and maintenance agent
tests/                      Offline tests
```
"""


def validate(readme):
    errors = []
    for heading in REQUIRED_HEADINGS:
        if heading not in readme:
            errors.append(f"missing required heading: {heading}")
    for marker, label in REQUIRED_MARKERS:
        if marker not in readme:
            errors.append(f"missing documentation marker: {label}")

    commands = re.findall(r"^python ([^\n]+)$", readme, flags=re.MULTILINE)
    for command in commands:
        target = command.split()[0]
        if target.startswith("src/") and not (ROOT / target).exists():
            errors.append(f"documented command targets missing path: {target}")

    if "CONTRIBUTING.md" not in readme:
        errors.append("missing contributor guide reference")
    if ".github/workflows/tests.yml" not in readme:
        errors.append("missing automated test workflow reference")
    return errors


def update_layout(readme):
    pattern = re.compile(r"## Layout\n\n```text\n.*?\n```\n", flags=re.DOTALL)
    if not pattern.search(readme):
        return readme
    return pattern.sub(EXPECTED_LAYOUT + "\n", readme, count=1)


def add_maintenance_section(readme):
    section = """## README maintenance

The deterministic README agent reviews required sections, documented Python
paths, environment variables, contributor guidance, and CI configuration.
See [CONTRIBUTING.md](CONTRIBUTING.md) and
[.github/workflows/tests.yml](.github/workflows/tests.yml).

```bash
python scripts/readme_agent.py --check
python scripts/readme_agent.py --update
python scripts/install_git_hooks.py
```
"""
    if "## README maintenance" in readme:
        pattern = re.compile(r"## README maintenance\n.*?(?=\n## |\Z)", flags=re.DOTALL)
        return pattern.sub(section.rstrip() + "\n\n", readme, count=1)

    security_index = readme.find("## Security design")
    if security_index == -1:
        return readme.rstrip() + "\n\n" + section
    return readme[:security_index] + section + "\n" + readme[security_index:]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="review README and fail on issues")
    parser.add_argument("--update", action="store_true", help="synchronize known README sections")
    args = parser.parse_args(argv)

    readme = README.read_text(encoding="utf-8")
    if args.update:
        readme = update_layout(readme)
        readme = add_maintenance_section(readme)
        README.write_text(readme, encoding="utf-8")
        print("README maintenance agent updated README.md")

    errors = validate(README.read_text(encoding="utf-8"))
    if args.check or args.update:
        if errors:
            print("README review failed:", file=sys.stderr)
            for error in errors:
                print(f"- {error}", file=sys.stderr)
            return 1
        print("README review passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
