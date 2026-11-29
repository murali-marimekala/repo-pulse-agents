#!/usr/bin/env python3
"""Install a local pre-commit hook that runs repository documentation checks."""

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def main():
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks/pre-commit"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    hook = (ROOT / result.stdout.strip()).resolve()
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(
        "#!/usr/bin/env sh\n"
        "python scripts/readme_agent.py --check\n"
        "python -m unittest discover -s tests -v\n",
        encoding="utf-8",
    )
    hook.chmod(0o755)
    print(f"Installed README and test pre-commit hook at {hook}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
