import json
import re

import pytest

from .conftest import ROOT, run_python

EXAMPLES = ROOT.parent / "docs/documentation/examples"
NOTEBOOKS = ROOT.parent / "notebooks/demo"


def test_in_memory_caching_example(tmp_path):
    run_python(str(EXAMPLES / "caching/in_memory.py"), cwd=tmp_path)


def test_on_disk_caching_example_prints_its_page(tmp_path):
    out = run_python(str(EXAMPLES / "caching/on_disk.py"), cwd=tmp_path)
    # The page shows POSIX paths, and an age of 0 seconds that a slow runner can round up.
    printed = re.sub(r"age=\d\b", "age=0", out.replace("\\", "/"))
    assert printed == (EXAMPLES / "caching/output.txt").read_text(encoding="utf-8")


# The pickle-translation and sql-translation notebooks download the IMDb datasets.
@pytest.mark.parametrize(
    "notebook",
    [
        "translation-primer/api",  # Both primer notebooks assert the translated CSV that the primer shows.
        "translation-primer/config",
        "cookbook/dict-keys",
        "cookbook/pandas-index",
    ],
)
def test_notebook(notebook):
    path = NOTEBOOKS / f"{notebook}.ipynb"
    cells = ["".join(c["source"]) for c in json.loads(path.read_bytes())["cells"] if c["cell_type"] == "code"]
    code = "\n".join(line for line in "\n".join(cells).splitlines() if not line.startswith("!"))  # Shell commands.
    run_python("-c", code, cwd=path.parent)  # As __main__, where config.toml finds the heuristic it defines.
