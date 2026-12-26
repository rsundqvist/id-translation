"""Tasks for maintaining the project.

Execute 'invoke --list' for guidance on using Invoke.
"""

import json
import os
import platform
import webbrowser
from pathlib import Path

from invoke.context import Context
from invoke.exceptions import Exit
from invoke.runners import Result
from invoke.tasks import call, task

ROOT_DIR = Path(__file__).parent
DOCS_DIR = ROOT_DIR.joinpath("docs")
DOCS_BUILD_DIR = DOCS_DIR.joinpath("_build")
COVERAGE_FILE = ROOT_DIR.joinpath(".coverage")
COVERAGE_DIR = ROOT_DIR.joinpath("htmlcov")
COVERAGE_REPORT = COVERAGE_DIR.joinpath("index.html")
SOURCE_DIR = ROOT_DIR.joinpath("src/id_translation")
TEST_DIR = ROOT_DIR.joinpath("tests")
NOXFILE = ROOT_DIR.joinpath("noxfile.py")
TASKS = ROOT_DIR.joinpath("tasks.py")
CACHING_EXAMPLES = ROOT_DIR.joinpath("docs/documentation/examples/caching")  # Strict-clean; the ORM ones are not.
NOTEBOOK_DIR = ROOT_DIR.joinpath("notebooks")
PYTHON_TARGETS = [
    SOURCE_DIR,
    TEST_DIR,
    NOTEBOOK_DIR,
    ROOT_DIR.joinpath("noxfile.py"),
    Path(__file__),
]
PYTHON_TARGETS_STR = " ".join([str(p) for p in PYTHON_TARGETS])


def _run(c: Context, command: str, env: dict[str, str] | None = None, *, warn: bool = False) -> Result | None:
    print(f"Command: {command}")
    return c.run(command, pty=platform.system() != "Windows", env=env, warn=warn)


@task
def clean_build(c: Context) -> None:
    """Clean up files from package building."""
    _run(c, "rm -fr build/")
    _run(c, "rm -fr dist/")
    _run(c, "rm -fr .eggs/")
    _run(c, "find . -maxdepth 3 -name '*.egg-info' -exec rm -fr {} +")
    _run(c, "find . -maxdepth 3 -name '*.egg' -exec rm -f {} +")


@task
def clean_python(c: Context) -> None:
    """Clean up python file artifacts."""
    _run(c, "find . -name '*.pyc' -exec rm -f {} +")
    _run(c, "find . -name '*.pyo' -exec rm -f {} +")
    _run(c, "find . -name '*~' -exec rm -f {} +")
    _run(c, "find . -name '__pycache__' -exec rm -fr {} +")


@task
def clean_tests(c: Context) -> None:
    """Clean up files from testing."""
    _run(c, f"rm -f {COVERAGE_FILE} {COVERAGE_FILE}.*")  # Per-version shards from a nox matrix run.
    _run(c, f"rm -fr {COVERAGE_DIR}")
    _run(c, "rm -fr .pytest_cache")


@task
def clean_docs(c: Context) -> None:
    """Clean up files from documentation builds."""
    _run(c, f"rm -fr {DOCS_BUILD_DIR}")

    dirs = "api", "changelog", "auto_examples", "gen_modules", "documentation/examples/notebooks"
    more_dirs = " ".join(map(str, map(DOCS_DIR.joinpath, dirs)))
    _run(c, f"rm -fr {more_dirs}")


@task
def clean_ruff(c: Context) -> None:
    """Clean ruff cache (linter)."""
    _run(c, "ruff clean")


@task(pre=[clean_build, clean_python, clean_ruff, clean_tests, clean_docs])
def clean(_: Context) -> None:
    """Run all clean sub-tasks."""


@task(name="format")
def format_(c: Context, check: bool = False) -> None:
    """Format code."""
    format_options = ["--check", "--diff"] if check else []
    _run(c, f"uv run ruff format {' '.join(format_options)} {PYTHON_TARGETS_STR}")
    if not check:
        _run(c, f"uv run ruff check --fix-only {' '.join(format_options)} {PYTHON_TARGETS_STR}")


@task
def flake8(c: Context, check: bool = False) -> None:
    """Run flake8."""
    lint_options = ["--no-fix"] if check else []
    _run(c, f"uv run ruff check {' '.join(lint_options)} {PYTHON_TARGETS_STR}")


@task
def spelling(c: Context) -> None:
    """Run spell check."""
    _run(c, f"uv run codespell {PYTHON_TARGETS_STR}")


@task(
    help={
        "upgrade": "Upgrade vulnerable packages in uv.lock before auditing. Default: on, except in CI.",
        "strict": "Fail on findings. Default: on, except in CI, where findings are a warning annotation instead.",
    },
)
def audit(
    c: Context,
    upgrade: bool = not os.environ.get("CI"),
    strict: bool = not os.environ.get("CI"),
) -> None:
    """Audit dependencies for known vulnerabilities, except the local-dev groups (which are still upgraded)."""
    audit_options = [
        "--preview-features audit-command,json-output",
    ]

    if upgrade:
        # No pty: it merges stderr into stdout. Findings exit non-zero too, so only a missing report is an error.
        command = f"uv audit {' '.join(audit_options)} --output-format json"
        result = c.run(command, hide=True, warn=True)
        try:
            report = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise Exit(f"Command: {command}\n{result.stderr}", code=result.exited or None) from None
        vulnerable = sorted({v["dependency"]["name"] for v in report["vulnerabilities"]})
        audit_options.extend(f"--upgrade-package {name}" for name in vulnerable)

    audit_options.extend(
        f"--no-group {group}"
        for group in [
            "notebooks",
            "docs",
        ]
    )

    command = f"uv audit {' '.join(audit_options)}"
    audit_result = _run(c, command, warn=not strict)
    if audit_result is not None and audit_result.failed:
        # A new advisory should not block unrelated changes; the annotation keeps it visible on the run.
        print(f"::warning title=uv audit::Exit code {audit_result.exited}; see the audit step output.")


@task(pre=[call(audit, upgrade=False), call(flake8, check=True), call(format_, check=True), spelling])  # type: ignore[arg-type]
def lint(_: Context) -> None:
    """Run all linting."""


@task
def mypy(c: Context) -> None:
    """Run mypy."""
    _run(c, f"uv run mypy {SOURCE_DIR} {TEST_DIR} {NOXFILE} {TASKS} {CACHING_EXAMPLES}")


@task(help={"path": "Run only the tests under this path, instead of all tests and the doctests in src."})
def tests(c: Context, path: str = "") -> None:
    """Run tests."""
    pytest_options = [
        "--xdoctest",
        "--xdoctest-options=-NORMALIZE_REPR",
        "--cov",
        "--cov-append",
        "--cov-report=",
        "--cov-fail-under=0",
    ]
    _run(c, f"uv run pytest {' '.join(pytest_options)} {path or f'{TEST_DIR} {SOURCE_DIR}'}")


@task(
    help={
        "fmt": "Build a local report: report, html, json, annotate, html, xml.",
        "open_browser": "Open the coverage report in the web browser (requires --fmt html)",
    }
)
def coverage(c: Context, fmt: str = "report", open_browser: bool = False) -> None:
    """Create coverage report."""
    # `coverage combine` looks beside COVERAGE_FILE, so glob there rather than in the cwd.
    data_file = Path(os.environ.get("COVERAGE_FILE") or ".coverage")
    if any(data_file.parent.glob(f"{data_file.name}.*")):
        _run(c, "uv run coverage combine")

    _run(c, f"uv run coverage {fmt} -i --fail-under=0")
    if fmt != "report":
        # Always print the report
        _run(c, "uv run coverage report -i")

    if fmt == "html" and open_browser:
        webbrowser.open(COVERAGE_REPORT.as_uri())


@task(
    help={
        "open_browser": "Open the docs in the web browser",
    }
)
def docs(c: Context, open_browser: bool = False) -> None:
    """Build documentation."""
    build_docs = f"sphinx-build -T -E -W --keep-going -a {DOCS_DIR} {DOCS_BUILD_DIR}"
    _run(c, build_docs)
    if open_browser:
        index = DOCS_BUILD_DIR / "index.html"
        webbrowser.open(index.absolute().as_uri())


@task(
    help={
        "part": "Part of the version to be bumped.",
        "dry_run": "Don't write any files, just pretend. (default: False)",
    }
)
def version(c: Context, part: str, dry_run: bool = False) -> None:
    """Bump version."""
    commit_options = ["--amend", "--date=now", "--no-edit", "--no-verify", "--quiet"]
    bump_options = ["--dry-run"] if dry_run else []

    _run(c, f"uv run --frozen bump2version {' '.join(bump_options)} {part}")
    _run(c, f"uv lock && git add uv.lock && git commit {' '.join(commit_options)}")

    if not dry_run and part != "dev":
        print("Add dev suffix..")

        no_dev = ["CHANGELOG.md"]

        part = "dev"
        _run(
            c,
            f"uv run --frozen bump2version {' '.join(bump_options)} {part}",
        )
        print(f"Undo changes to release-only files: {' '.join(map(repr, no_dev))}")
        _run(c, f"git checkout HEAD^ -- {' '.join(no_dev)}")
        _run(c, f"uv lock && git add uv.lock {' '.join(no_dev)} && git commit {' '.join(commit_options)}")


@task
def pyupgrade(c: Context, check: bool = False) -> None:
    """Apply ``pyupgrade`` to all .py-files in ``PYTHON_TARGETS``."""
    flags = ["--py311-plus"]
    if not check:
        flags.append("--exit-zero-even-if-changed")

    def apply(*paths: Path) -> None:
        for path in paths:
            if path.is_file() and path.suffix == ".py":
                _run(c, f"pyupgrade {' '.join(flags)} {path}")
            elif path.is_dir():
                apply(*path.rglob("*/*.py"))

    apply(*PYTHON_TARGETS)
