"""Check public repository candidates without changing project data."""

import os
import re
import subprocess

from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import dotenv_values


ROOT = Path(__file__).resolve().parent


SECRET_NAMES = (
    "TMS_API_KEY",
    "OPS_TOKEN",
    "APP_ENCRYPTION_KEY",
    "GROQ_API_KEY"
)


PATTERNS = (
    rb"gsk_[A-Za-z0-9]{20,}",

    rb"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"
)


def git(*args, check=True, data=None):

    return subprocess.run(

        ["git", *args],

        cwd=ROOT,

        input=data,

        capture_output=True,

        check=check
    )


def paths(raw):

    return [
        os.fsdecode(item)

        for item in raw.split(b"\0")

        if item
    ]


def scan_content(
    name,
    content,
    secrets,
    problems
):

    if any(
        value in content
        for value in secrets
    ):

        problems.add(
            f"{name}: contains a configured secret"
        )

    if any(
        re.search(pattern, content)
        for pattern in PATTERNS
    ):

        problems.add(
            f"{name}: resembles a credential or private key"
        )


def main():

    values = dotenv_values(
        ROOT / ".env"
    )

    secrets = {

        value.encode("utf-8")

        for key in SECRET_NAMES

        for value in (
            values.get(key),
            os.getenv(key)
        )

        if value and len(value) >= 8

    }

    # Preview Git ignore behavior using a temporary
    # repository without initializing the real project.

    with TemporaryDirectory() as temp:

        git(
            "init",
            "--bare",
            "--quiet",
            temp
        )

        candidate_files = set(

            paths(

                git(
                    f"--git-dir={temp}",

                    f"--work-tree={ROOT}",

                    "ls-files",

                    "--others",

                    "--exclude-standard",

                    "-z"
                ).stdout

            )

        )

    repo = git(
        "rev-parse",
        "--show-toplevel",
        check=False
    )

    tracked = set()

    if (

        repo.returncode == 0

        and Path(
            os.fsdecode(
                repo.stdout
            ).strip()
        ).resolve() == ROOT

    ):

        tracked = set(

            paths(

                git(
                    "ls-files",
                    "--cached",
                    "-z"
                ).stdout

            )

        )

    problems = set()

    # Previously tracked private files must be reviewed.

    for name in tracked - candidate_files:

        problems.add(
            f"{name}: tracked but now ignored or missing"
        )

    candidates = candidate_files | tracked

    required = {

        ".gitignore",

        ".env.example",

        "backend/app/main.py",

        "frontend/src/App.tsx"

    }

    for name in required - candidates:

        problems.add(
            f"{name}: required file missing or ignored"
        )

    for name in sorted(candidates):

        path = ROOT / name

        if path.is_file():

            if path.stat().st_size > 10 * 1024 * 1024:

                problems.add(
                    f"{name}: too large for automatic review"
                )

                continue

            scan_content(

                name,

                path.read_bytes(),

                secrets,

                problems

            )

        if name in tracked:

            staged = git(
                "show",
                ":" + name,
                check=False
            )

            if staged.returncode == 0:

                scan_content(

                    name + " (Git index)",

                    staged.stdout,

                    secrets,

                    problems

                )

    print(
        "Release candidates:",
        len(candidates)
    )

    print(
        "Configured credential scan: completed"
    )

    print(
        "Git index scan:",

        "completed"
        if tracked
        else "no tracked files"
    )

    if problems:

        print("\nREVIEW REQUIRED:")

        for problem in sorted(problems):

            print("-", problem)

        raise SystemExit(1)

    print(
        "PASS: no known secrets or prohibited "
        "tracked files found."
    )

    print(
        "Note: this does not scan all past Git commits "
        "or prove absence of every secret."
    )


if __name__ == "__main__":

    main()