# CLAUDE.md

## Project overview

`id-translation` is a Python library for translating database IDs into human-readable labels. It supports multiple ID
types (int, str, UUID), collection types (list, dict, DataFrame, etc.), and data sources (SQL, CSV, in-memory).

## Related repositories

- **`id-translation-project`** (`../id-translation-project/`, https://github.com/rsundqvist/id-translation-project/) — the
  official cookiecutter template for adopters. A generated project ships `create_translator()` wrappers, a bundled
  config, and a test suite that doubles as a config CI gate. **Before building onboarding/adoption tooling here**
  (CLIs, validators, bootstrappers), check what it already provides — start with its `README.md` and
  `{{cookiecutter.project_slug}}/`.
- **`rics`** (`../rics/`) — upstream dependency; also supplies the Sphinx patches this docs build relies on. A docs
  build that breaks without a local docs change usually broke there.

## Build and run

Run everything through `uv run`; `uv run inv --list` has the full task list. The non-obvious parts:

- **`inv mypy`, not `mypy src/id_translation`** — the task covers `tests/` too, and test-only type errors are
  otherwise invisible.
- **`inv tests` runs `--xdoctest` over `src/` as well as `tests/`** — a stale `>>>` example in a docstring fails
  the suite.
- **`inv docs` builds with `-W`** and generates `llms.txt` / `llms-full.txt`. RTD sets `fail_on_warning: true`.
- **`./run-docker-dvdrental.sh`** starts the databases `tests/dvdrental/` needs. That suite fails with an explicit
  message naming the script when they aren't running.
- **`uv run nox`** runs the CI matrix locally: `tests-3.*` plus `mypy-3.*`. Use it to catch the
  version-specific breakage a single-interpreter run cannot — a bare `sys.version_info` assert, a 3.11-only syntax
  gap. `uv run nox -s tests-3.11` runs one session. Check the result, not the exit code of a pipeline ending in
  `tail`: a multi-session run prints `* tests-3.11: failed` per session, a single-session run only
  `Session tests-3.11 failed` — and a session killed by the interpreter assert says **`aborted`**, not
  `failed`. That assert is what stops a wrong interpreter quietly testing the same version multiple times.
  `uv run` bootstraps the outer `.venv` *unlocked* before nox starts, so run `uv sync --locked --all-extras`
  first (as CI does) if you want lockfile drift to be refused rather than silently written.

## Running alongside other agents

Several paths are shared process-wide, so parallel test runs (multiple agents, or nox beside a manual run) corrupt
each other silently. Give each run its own:

- **`pytest.log`** — `pyproject.toml` sets `log_file`, and `--log-file-mode` defaults to `w`, so concurrent runs
  *truncate* each other. Override with `PYTEST_ADDOPTS="--log-file=..."`, which reaches the inner `uv run pytest`
  even when you invoke `inv tests`.
- **`.coverage`** — `inv tests` passes `--cov-append`, so a second run inflates the first's totals. Set
  `COVERAGE_FILE=...`; nox sessions honour it in preference to their own per-version name, which also
  means all the `tests` sessions then share one file and you lose the per-version split.
- **`.nox/`** — sessions of the same name share one venv, so two concurrent runs sync over each other.
  Pass `--envdir ...`.
- **`.mypy_cache`** — not concurrency-safe within a version. Set `MYPY_CACHE_DIR=...`.
- **`.venv`** — `uv run --python <version>` retargets the project venv, and `uv sync --active` recreates it. Both
  change the interpreter under any run already in flight. Build a throwaway venv elsewhere instead.
- **`docs/_build`, `docs/api`** — `inv docs` regenerates both; two builds at once interleave.
- **Branch switches** — other sessions may hold uncommitted work here. Message them before `git checkout`, and stash
  only the paths that differ between the two commits (`git stash push -- <path>`), never a bare `git stash`.

## Docs build

`.python-version` and `.readthedocs.yml` both pin **regular CPython 3.14**, and the build only works there:
`rics`'s `_internal_support/` monkeypatches `Autosummary.run` with a `functools.partial`, which became a method
descriptor in 3.14. Under 3.11-3.13 the build dies on a missing `self` argument, masking the real Sphinx warnings.

`nitpicky = True` makes an unresolved xref a hard error. A type alias used in a public signature must live in a
*documented* module, not a private one.

## Key concepts

Read source for API details, but the mapping/fetching vocabulary (names, sources, placeholders — and their
`Mapper` aliases values, candidates, context) and the TOML config grammar are *not* recoverable from signatures.
Read the narrative docs before non-trivial work: `docs/documentation/translation-primer.rst`,
`translator-config.rst`, and `mapping-primer.rst`.

## Conventions

Ruff enforces the mechanical rules (Google docstrings, PEP 604 unions, import order, `TYPE_CHECKING` guards) — run
`inv lint` rather than matching style by eye. Beyond that:

- **Heavy generics:** `Generic[NameType, SourceType, IdType]` and `@overload` throughout; match the existing
  parameterization when extending public API.
- **Public docstrings** are written as the maintainer writes them by hand, which is shorter than agent output. The extra
  length comes from extra sentences (qualifiers, "e.g." subtypes, edge cases), not longer ones:
  - One line per Args or Raises entry where it fits: what the argument is and its default, or the condition in general
    terms. A Raises entry names no subclasses ("e.g. `ScoringDisabledError`") and no caveats for one fetcher or
    dialect.
  - Keep every condition a caller needs to use the method correctly ("Requires `translatable`.", "Offline mode
    only."). Cut explanations instead: how the method works inside, and how other options interact with this one,
    which go stale first.
  - Each fact has one home: a narrative page, the class, or the method that owns it. Elsewhere, at most a one-line
    pointer ("🔑 This is a key event method. See :ref:`key-events` for details.").
  - The exception: the Args and Raises entries shared by the `Translator` entry points are copied word for word, since
    each method has a docs page of its own. A method's own difference goes after the shared text, as a sentence of its
    own; edit a shared entry in every method that has it.
  - Write for the Sphinx docs, the primary consumer; a useful `help()` is a bonus. Use roles freely.
  - Type annotations are not rendered (`autodoc_typehints = "none"`), so a property's summary and a Returns section
    name the type.
  - Section order: summary, Args, Returns, Raises, Notes, See Also, Examples. Notes take at most two lines; the thread
    note is one (`🧵 Thread safe.` or `🧵 Not thread safe.`, plus the link).
- **Wrapped signatures and calls:** a `def` or call that doesn't fit one line gets one parameter or argument per line
  plus a trailing comma, never several on one indented line. Ruff can't enforce it: without the trailing comma, `ruff
  format` packs them. Explode them in code you write, and in existing code a commit already edits; no sweeps.
- **`isinstance()` takes a tuple**, never an `X | Y` union, and so does `issubclass()`: a union is rebuilt on every
  call, which costs several times the check on 3.14. Ruff can't enforce it.
- **Name a user object by its type** with `_utils.type_name(x)` (`include_module=False` for the short name), never
  `tname()`: it follows a `func` attribute, even on a type, which may run user code or return the wrong name. To name a
  class itself, call `tname(cls, attrs=None)`.
- **Private docstrings** (any the API docs do not render: `_` names, unexported classes, tests) must save the reader
  significant effort over the code: a non-obvious why, an invariant, a lock or ordering rule, the bug a test guards
  against. Leave one out rather than restate the name, signature or body. Ruff requires docstrings only on public
  names, including `__call__` in a public module.
- **Log extras must be JSON-serializable** (enforced by test fixtures; use `sorted()` or `list()` to convert sets).
- **Types per module:** each subpackage has its own `types.py` and `exceptions.py` — put new ones there.
- **Exception constructors** take `(msg, *, <data>, hints=())` with every data argument optional; a required one
  breaks pickling (enforced by `tests/test_exception_pickling.py`). Store list-like data with `_utils.as_tuple`, so a
  bare `str` is one item. The `for_*` factory rules are in the `id_translation.exceptions` module docstring.

## Commits

- **Group by area of concern:** one commit per concern; keep unrelated changes apart.
- **Refine with `fixup!`, don't rewrite:** when a later change reworks an earlier commit, record it
  as a `fixup!` commit (`git commit --fixup=<sha>`) instead of amending the original.
- **Fixups over sweeps:** a change that spans code from many commits goes in as `fixup!`s of the commits that own each
  part; a standalone sweep commit holds only what no unmerged commit owns.
- **Never rebase on your own:** don't run the autosquash — the unsquashed history is useful during
  development. Rebase only when explicitly instructed.
- **Isolate disposable notes:** keep scratch/working notes (e.g. an `adoption-notes/` folder or `claude-todos.txt` file)
  in their own standalone commits, separate from real code/docs, so they can be dropped later. Later edits to them are
  `fixup!` commits to the commit that holds them, never part of a code commit.
- **One changelog commit:** until the final changelog is drafted just before a release, every `CHANGELOG.md` entry goes
  in one commit, as `fixup!` commits to it. Spread over code commits, it conflicts on every rebase.
- **Commit fixups directly:** don't ask which sha to patch; the maintainer checks the targets before any autosquash.
- **Write lean messages:** state the *why* and any non-obvious *what*; omit whatever the diff shows.
  Prefer a single-line message when the subject already conveys the why. No mechanical consequences
  (renames, updated references, call-site fixups), and no "verified"/"tests pass"/"build clean" lines.
- **Shape messages for skimming:** an area prefix on every subject (`fetching:`, `toml:`, `translator:`, ...), naming
  the area the change is *about*, not every package it touches; a sweep with no single origin takes a broad one
  (`api:`, `deps:`). A body with one explanation, or two short points within three lines, reads fine as prose; more
  points or more lines go in `- ` bullets, one point each. Cut what carries no signal ("so it is a change of its own").
  These are guidelines: use judgement, and flag a message you're unsure about so the maintainer can decide.
