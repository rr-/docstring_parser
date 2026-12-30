"""Tests for parsing what can be parsed, and telling what cannot."""

import random
import re
import typing as T

import pytest

from docstring_parser import (
    DocstringStyle,
    ParseError,
    ParseResult,
    Problem,
    epydoc,
    google,
    numpydoc,
    parse,
    rest,
    try_parse,
)
from docstring_parser._lines import Lines, cleandoc
from docstring_parser.tests.cases import CASES_DIR, dump, read_case

CASES = sorted(CASES_DIR.rglob("*.txt"))


@pytest.mark.parametrize("style", list(DocstringStyle), ids=lambda s: s.name)
def test_try_parse_agrees_with_parse(style: DocstringStyle) -> None:
    """Test that try_parse gives what parse gives, or what parse raises.

    In auto mode, it may also give problems that parse says nothing of.
    """
    for path in CASES:
        text = read_case(path).input
        result = try_parse(text, style)
        try:
            docstring = parse(text, style)
        except ParseError as ex:
            assert result.problems, path
            assert ex.problems == result.problems, path
            assert str(ex).startswith(result.problems[0].message), path
        else:
            if style == DocstringStyle.AUTO and result.problems:
                continue
            assert result.problems == [], path
            assert dump(result.docstring) == dump(docstring), path


def test_rest_problems() -> None:
    """Test that a field that cannot be read is kept as text."""
    result = try_parse(
        "\n\n    Short.\n\n    :param x: X.\n    :bad\n    :returns: R.\n",
        DocstringStyle.REST,
    )
    assert result.problems == [
        Problem(
            line=6,
            code="bad-field",
            message='Error parsing meta information near ":bad\n".',
        )
    ]
    assert result.docstring.params[0].arg_name == "x"
    assert result.docstring.returns is not None
    assert result.docstring.returns.description == "R."
    assert result.docstring.long_description == ":bad"


def test_google_problems() -> None:
    """Test that an item that cannot be read is kept as text."""
    result = google.try_parse(
        "Short.\n\nArgs:\n    no colon here\n    x: X.\n    y: Y.\n"
    )
    assert result.problems == [
        Problem(
            line=4,
            code="missing-colon",
            message="Expected a colon in 'no colon here'.",
        )
    ]
    assert result.docstring.params[0].arg_name == "x"
    assert result.docstring.params[1].arg_name == "y"
    assert result.docstring.long_description == "no colon here"


def test_google_problem_line_with_title_first() -> None:
    """Test the line of a problem in a docstring that opens with a title."""
    result = google.try_parse("Args:\n    no colon\n    x: X.\n")
    assert result.problems == [
        Problem(
            line=2,
            code="missing-colon",
            message="Expected a colon in 'no colon'.",
        )
    ]


def test_epydoc_problems() -> None:
    """Test that fields that cannot be read are kept as text."""
    result = epydoc.try_parse(
        "Short.\n\n@param x: X.\n@param: nameless\n@return: R.\n@yield: Y.\n"
    )
    assert result.problems == [
        Problem(
            line=4,
            code="wrong-arguments",
            message="Error parsing meta information near "
            '"@param: nameless\n".',
        ),
        Problem(
            line=6,
            code="mixed-returns-and-yields",
            message='Error parsing meta information for "return".',
        ),
    ]
    assert result.docstring.params[0].arg_name == "x"
    assert result.docstring.returns is not None
    assert result.docstring.returns.description == "R."
    assert (
        result.docstring.long_description == "@param: nameless\n\n@yield: Y."
    )


def test_numpydoc_has_no_problems() -> None:
    """Test that numpydoc reads any docstring."""
    text = "Short.\n\nParameters\n----------\nx\n"
    result = numpydoc.try_parse(text)
    assert isinstance(result, ParseResult)
    assert result.problems == []
    assert dump(result.docstring) == dump(numpydoc.parse(text))


def test_parse_error_carries_every_problem() -> None:
    """Test that parse raises one error with all problems and the result."""
    text = "Short.\n\n:param x: X.\n:bad\n:param: no name\n"
    with pytest.raises(ParseError) as info:
        rest.parse(text)
    assert str(info.value) == (
        'Error parsing meta information near ":bad\n". (and 1 more)'
    )
    assert info.value.problems == [
        Problem(
            line=4,
            code="bad-field",
            message='Error parsing meta information near ":bad\n".',
        ),
        Problem(
            line=5,
            code="wrong-arguments",
            message="Expected one or two arguments for a param keyword.",
        ),
    ]
    assert info.value.result is not None
    assert info.value.result.docstring.params[0].arg_name == "x"


def test_parser_try_parse() -> None:
    """Test that a parser object parses leniently, as the functions do."""
    text = "Short.\n\n:param x: X.\n:bad\n"
    expected = try_parse(text, "rest")
    result = rest.Parser().try_parse(text)
    assert result.problems == expected.problems
    assert dump(result.docstring) == dump(expected.docstring)
    result = try_parse(text, rest.Parser())
    assert result.problems == expected.problems
    assert dump(result.docstring) == dump(expected.docstring)


@pytest.mark.parametrize(
    "text, style, names, line",
    [
        ("Short.\n\n:param x: X.\n:bad\n", DocstringStyle.REST, ["x"], 4),
        ("Short.\n\n@param x: X.\n@bad\n", DocstringStyle.EPYDOC, ["x"], 4),
        (
            "Short.\n\nArgs:\n    x bad\n    y: Y.\n",
            DocstringStyle.GOOGLE,
            ["y"],
            4,
        ),
        ("Short.\n\nArgs:\n    x bad\n", DocstringStyle.GOOGLE, [], 4),
    ],
)
def test_auto_keeps_style_with_problems(
    text: str, style: DocstringStyle, names: T.List[str], line: int
) -> None:
    """Test that auto mode keeps the style that a broken item is in, rather
    than one that finds no items and so no problems."""
    result = try_parse(text)
    assert result.docstring.style == style
    assert [p.arg_name for p in result.docstring.params] == names
    assert [p.line for p in result.problems] == [line]


def test_auto_prefers_fewest_problems() -> None:
    """Test that auto mode breaks a tie by the number of problems."""
    text = "Short.\n\n:param x: X.\n\nArgs:\n    x bad\n"
    assert len(try_parse(text, "google").problems) == 1
    result = try_parse(text)
    assert result.problems == []
    assert result.docstring.style == DocstringStyle.REST


def test_auto_counts_items_read_with_a_problem_once() -> None:
    """Test that auto mode counts a section read despite its problem as
    one item, not two."""
    text = "Short.\n\nArgs:\n    x: X.\n\nParameters\n-\ny\n    Y.\n"
    assert len(try_parse(text, "numpydoc").docstring.params) == 1
    result = try_parse(text)
    assert result.problems == []
    assert result.docstring.style == DocstringStyle.GOOGLE
    assert [p.arg_name for p in result.docstring.params] == ["x"]


def test_empty_text_has_no_problems() -> None:
    """Test that an empty docstring parses with no problems."""
    for style in DocstringStyle:
        assert try_parse("", style).problems == []
        assert try_parse(None, style).problems == []


_MUTATIONS = [":", "@", "\n", " ", "\t", "\r", "\f", "-", "----\n", ".. ", "("]
_MUTATIONS += [")", "|", "Args:", "Returns:\n", "Parameters\n----------\n"]
_MUTATIONS += [":param", ":param x:", ":rtype:", "@param", "@yield:", "x"]


def _mutate(rnd: random.Random, text: str) -> str:
    chars = list(text)
    for _ in range(rnd.randint(1, 4)):
        pos = rnd.randint(0, len(chars))
        if rnd.random() < 0.6:
            chars[pos:pos] = rnd.choice(_MUTATIONS)
        else:
            del chars[pos : pos + rnd.randint(1, 8)]
    return "".join(chars)


@pytest.mark.parametrize("style", list(DocstringStyle), ids=lambda s: s.name)
def test_only_problems_or_parse_error(style: DocstringStyle) -> None:
    """Test that a broken docstring gives problems, or a ParseError from
    parse, and nothing else."""
    rnd = random.Random(0)
    # Python 3.13 dedents docstrings itself, so dedent them alike first.
    codes = set(
        re.findall(r"^``([a-z-]+)``$", cleandoc(Problem.__doc__ or ""), re.M)
    )
    for path in CASES:
        text = _mutate(rnd, read_case(path).input)
        result = try_parse(text, style)
        last_line = len(Lines(text).raw.split("\n"))
        for problem in result.problems:
            assert problem.code in codes, (path, problem)
            assert 1 <= problem.line <= last_line, (path, problem)
        try:
            parse(text, style)
        except ParseError as ex:
            assert ex.problems == result.problems, path
        else:
            # In auto mode, parse returns a style that raises nothing.
            if style != DocstringStyle.AUTO:
                assert result.problems == [], path
