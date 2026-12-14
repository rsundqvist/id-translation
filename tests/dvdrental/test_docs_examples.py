from id_translation import Translator

from ..conftest import ROOT, run_python
from .conftest import LINUX_ONLY, check_status

pytestmark = LINUX_ONLY

EXAMPLES = ROOT.parent / "docs/documentation/examples"


def test_dvdrental_example_prints_its_page():
    check_status("postgresql")
    out = run_python("dvdrental.py", cwd=EXAMPLES / "dvdrental")
    assert out == (EXAMPLES / "dvdrental/output.txt").read_text(encoding="utf-8")


def test_orm_example_prints_its_page():
    check_status("postgresql")
    # With a handler on the root logger, the example sends its verbose debug messages there (stderr), not stdout.
    out = run_python(
        "-c",
        "import logging, runpy; logging.basicConfig(); runpy.run_path('main.py', run_name='__main__')",
        cwd=EXAMPLES / "orm",
    )
    assert out == (EXAMPLES / "orm/output.txt").read_text(encoding="utf-8")


def test_override_only_fetching_config():
    check_status("postgresql")
    translator = Translator[str, str, int].from_config(EXAMPLES.parent / "override-only-fetching.toml")
    actual = translator.translate({"customer": [1], "category": [1], "country": [1]})
    translator.fetcher.close()  # Unclosed connections emit a ResourceWarning whenever the GC gets to them.
    assert actual == {"customer": ["1:MARY"], "category": ["1:Action"], "country": ["1:Afghanistan"]}
