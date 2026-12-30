"""Tests for the line helpers."""

import pytest

from docstring_parser._lines import dedent


@pytest.mark.parametrize(
    "text, expected",
    [
        ("", ""),
        ("  one", "one"),
        ("  one\n    two", "one\n  two"),
        ("one\n  two", "one\n  two"),
        ("\tfirst\n second", "\tfirst\n second"),
        ("\t first\n\t  second", "first\n second"),
        ("  one\n \n\n  two", "one\n\n\ntwo"),
        ("   \n\t", "\n"),
        ("　one\n　two", "one\ntwo"),
        ("　one\n two", "　one\n two"),
    ],
)
def test_dedent(text: str, expected: str) -> None:
    """Only the whitespace every line starts with, char for char, is cut."""
    assert dedent(text) == expected
