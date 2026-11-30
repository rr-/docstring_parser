"""Run the examples in the Markdown documents as doctests.

Each ``python`` code block holding ``>>>`` lines runs as a doctest, in
order, with the names one block defines seen by the next of the same
file, so that the examples cannot drift from the code.
"""

import doctest
import re
from pathlib import Path

import pytest

from docstring_parser.common import Problem

ROOT = Path(__file__).parent.parent.parent
DOCS = ["README.md", "BEHAVIOR.md", "MIGRATING.md"]
# A fenced Python block, up to its closing fence. Plain doctest would read
# the closing fence as part of the last expected output.
BLOCK = re.compile(r"^```python\n(.*?)^```", flags=re.M | re.S)
# A problem code: a string of lowercase words joined by hyphens. The
# package has no other strings of that shape.
CODE = re.compile(r"\"([a-z]+(?:-[a-z]+)+)\"")


@pytest.mark.parametrize("name", DOCS)
def test_doc_examples(name: str) -> None:
    """Test that every example in a document gives the output it shows."""
    path = ROOT / name
    text = path.read_text(encoding="utf-8")
    globs: dict = {}
    runner = doctest.DocTestRunner(optionflags=doctest.ELLIPSIS)
    report: list = []
    for block in BLOCK.finditer(text):
        lineno = text.count("\n", 0, block.start(1))
        test = doctest.DocTestParser().get_doctest(
            block.group(1), globs, name, str(path), lineno
        )
        runner.run(test, out=report.append, clear_globs=False)
        # A doctest runs in a copy of the names it is given.
        globs.update(test.globs)
    assert runner.tries, f"{name} has no examples"
    assert not runner.failures, "".join(report)


def test_every_problem_code_is_documented() -> None:
    """Test that the codes the package can return are the ones the Problem
    class and BEHAVIOR.md list."""
    path = ROOT / "BEHAVIOR.md"
    package = Path(__file__).parent.parent
    in_code = {
        code
        for module in package.glob("*.py")
        for code in CODE.findall(module.read_text(encoding="utf-8"))
    }
    in_table = set(
        re.findall(r"^\| `([a-z-]+)` \|", path.read_text("utf-8"), re.M)
    )
    in_class = set(
        re.findall(r"^\s*``([a-z-]+)``$", Problem.__doc__ or "", re.M)
    )
    assert in_code
    assert in_table == in_code
    assert in_class == in_code
