"""Tests for the rule every style reads optional params and defaults by."""

import subprocess
import sys

import pytest

from docstring_parser import DocstringStyle, compose, parse

STYLES = [
    DocstringStyle.REST,
    DocstringStyle.GOOGLE,
    DocstringStyle.NUMPYDOC,
    DocstringStyle.EPYDOC,
]


def _parse(style: DocstringStyle, type_name: str, description: str):
    """Parse one param of a type and description, in a style."""
    if style == DocstringStyle.REST:
        text = f":param x: {description}"
        if type_name:
            type_name = type_name.replace("\\", "\\\\")
            text += f"\n:type x: {type_name}"
    elif style == DocstringStyle.GOOGLE:
        head = f"x ({type_name})" if type_name else "x"
        text = f"Args:\n    {head}: {description}"
    elif style == DocstringStyle.NUMPYDOC:
        head = f"x : {type_name}" if type_name else "x"
        text = f"Parameters\n----------\n{head}\n    {description}"
    else:
        text = f"@param x: {description}"
        if type_name:
            text += f"\n@type x: {type_name}"
    return parse(f"Short.\n\n{text}", style).params[0]


@pytest.mark.parametrize("style", STYLES, ids=lambda s: s.name.lower())
@pytest.mark.parametrize(
    ("type_name", "expected"),
    [
        ("int", ("int", False, None)),
        ("int, optional", ("int", True, None)),
        ("int, Optional", ("int", True, None)),
        ("int, *optional*", ("int", True, None)),
        ("int (optional)", ("int", True, None)),
        ("int?", ("int", True, None)),
        ("int, optional, default 3", ("int", True, "3")),
        ("int, default=3", ("int", True, "3")),
        ("int, default is 3", ("int", True, "3")),
        ("int, defaults to 3", ("int", True, "3")),
        ("int, default ``3``", ("int", True, "3")),
        ("int, optional (default=3)", ("int", True, "3")),
        ("int, optional (Default: 3)", ("int", True, "3")),
        ("int, optional, (default 3)", ("int", True, "3")),
        ("int (default=3)", ("int", True, "3")),
        ("int (optional, default=3)", ("int", True, "3")),
        ("int? (default=3)", ("int", True, "3")),
        ("optional (default=3)", (None, True, "3")),
        ("str, optional (default='a, b')", ("str", True, "'a, b'")),
        ("tuple (default=(1, 2))", ("tuple", True, "(1, 2)")),
        ("str, default: :rc:`a.b`", ("str", True, ":rc:`a.b`")),
        ("str (default=:func:`a.b`)", ("str", True, ":func:`a.b`")),
        ("str, default `a` or `b`", ("str", True, "`a` or `b`")),
        ("str, default ``a`` or ``b``", ("str", True, "``a`` or ``b``")),
        ("str, default ``a`b``", ("str", True, "a`b")),
        ("bool (default)", ("bool (default)", False, None)),
        ("int (optional in 2.0)", ("int (optional in 2.0)", False, None)),
        ("List[int], default [1, 2]", ("List[int]", True, "[1, 2]")),
        ("str, default 'a, b'", ("str", True, "'a, b'")),
        (r"str, default 'it\'s, fine'", ("str", True, r"'it\'s, fine'")),
        (r'Literal["a\"b"], optional', (r'Literal["a\"b"]', True, None)),
        (r'Literal["\\"], optional', (r'Literal["\\"]', True, None)),
    ],
)
def test_type_marks(style: DocstringStyle, type_name: str, expected) -> None:
    """Test that every style splits the same marks off a type."""
    param = _parse(style, type_name, "X.")
    assert param.type_name == expected[0]
    assert param.is_optional is expected[1]
    assert param.default == expected[2]


@pytest.mark.parametrize("style", STYLES, ids=lambda s: s.name.lower())
@pytest.mark.parametrize(
    ("description", "default"),
    [
        ("Defaults to 3.", "3"),
        ("Defaults to 1.5e-5.", "1.5e-5"),
        ("Defaults to 1e-5.", "1e-5"),
        ("Defaults to -2E+3.", "-2E+3"),
        ("X. Defaults to 3.", "3"),
        ("Value (default: 3).", "3"),
        ("Defaults to ``None``, meaning all.", "None"),
        ("Defaults to os.getcwd().", "os.getcwd()"),
        ("Defaults to 3 if unset.", "3"),
        ("Defaults to 0 (no padding).", "0"),
        ("The default value is 'x'.", "'x'"),
        (r'Defaults to "a\"b".', r'"a\"b"'),
        (r"Defaults to 'it\'s'.", r"'it\'s'"),
        (r'Defaults to "a\\".', r'"a\\"'),
        ("Defaults to [1, 2].", "[1, 2]"),
        ("Defaults to [[1, 2], [3, 4]].", "[[1, 2], [3, 4]]"),
        ('Default: {"a": {"b": 1}}.', '{"a": {"b": 1}}'),
        ("Defaults to (0, (1, 2)) if unset.", "(0, (1, 2))"),
        ("Defaults to np.zeros((3, 3)).", "np.zeros((3, 3))"),
        ('Defaults to ["]", ","].', '["]", ","]'),
        (r'Defaults to ["a\"]", [2]].', r'["a\"]", [2]]'),
        ("Defaults to (the user's home).", "(the user's home)"),
        ("Defaults to [the user's]. Else [x's].", "[the user's]"),
        ("Defaults to (5' long).", "(5' long)"),
        ("Defaults to (``x``'s shape).", "(``x``'s shape)"),
        ("Defaults to (the U.S.'s size).", "(the U.S.'s size)"),
        ("Defaults to (from '90s).", "(from '90s)"),
        ("Defaults to (in '90s).", "(in '90s)"),
        ("Defaults to (the 1990s, '00s).", "(the 1990s, '00s)"),
        ("Defaults to (x in '90s)').", "(x in '90s)')"),
        ("Defaults to [ '90s].", None),
        ("Defaults to (the b's).", "(the b's)"),
        ("Defaults to [the list[0]'s].", "[the list[0]'s]"),
        ("Defaults to (x if ok else ']').", "(x if ok else ']')"),
        ("Defaults to [r']', b']'].", "[r']', b']']"),
        ("Defaults to [rb']', fr']', t']'].", "[rb']', fr']', t']']"),
        ("Defaults to [[1]]. Defaults to 2.", "[[1]]"),
        ("Defaults to [[1]. Defaults to [[5]].", "[[5]]"),
        ("Defaults to f([1, 2).", None),
        ("Defaults to [[1]] items.", None),
        ("Defaults to [[1]].attr.", None),
        ("The default is to use all of them.", None),
        ("By default, nothing.", None),
        ("Unlike the default :meth:`run`.", None),
        ("The default is 3 seconds.", None),
        ("Defaults to 0.5.", "0.5"),
        ("Defaults to 0.5 seconds.", None),
        ("Defaults to 1,000 rows.", None),
        ("Defaults to np.pi radians.", None),
        ("Defaults to sizes.max[0].", None),
        ("Defaults to None.If unset, all.", "None"),
        ("If None, the NumPy default is used.", None),
        ("The default is used().", None),
        ("The default is used.value.", None),
        ("Raises KeyError if no default is given.", None),
        ("If the default value is passed, then nothing.", None),
        ("The error if no default value is provided.", None),
        ("If no default is specified, 3 is taken.", None),
        ("If no default is given, raise. Defaults to 3.", "3"),
        ("Raises KeyError if no default is given.Next sentence.", None),
        ("The default is unset.", "unset"),
        ("The default is set.", "set"),
        ("The default is PASSED.", "PASSED"),
        ("The default is passed().", "passed()"),
        ("The default is given.value.", "given.value"),
        ("The default is logging.INFO.", "logging.INFO"),
    ],
)
def test_default_in_description(
    style: DocstringStyle, description: str, default
) -> None:
    """Test that every style finds a default its description states."""
    param = _parse(style, "int", description)
    assert param.default == default
    assert param.is_optional is (default is not None)


@pytest.mark.parametrize("style", STYLES, ids=lambda s: s.name.lower())
@pytest.mark.parametrize(
    ("description", "default"),
    [
        ("Defaults to the\n        last axis.", None),
        ("Defaults to the\n        `data_format` value.", None),
        ("The default is to\n        use all of them.", None),
        ("The NumPy default is\n        used.", None),
        ("Defaults to zero\n        if unset.", "zero"),
        ("Defaults to zero\n        Must be positive.", "zero"),
        ("Defaults to None\n        for all of them.", "None"),
        ("Defaults to 'x'\n        for all of them.", "'x'"),
    ],
)
def test_default_before_line_break(
    style: DocstringStyle, description: str, default
) -> None:
    """Test that a word is no default if its sentence goes on in the next
    line."""
    param = _parse(style, "int", description)
    assert param.default == default
    assert param.is_optional is (default is not None)


@pytest.mark.parametrize("style", STYLES, ids=lambda s: s.name.lower())
def test_default_in_type_wins(style: DocstringStyle) -> None:
    """Test that a default in the type wins over one the description has."""
    param = _parse(style, "int, default 1", "Defaults to 2.")
    assert param.default == "1"


@pytest.mark.parametrize("style", STYLES, ids=lambda s: s.name.lower())
def test_is_optional_without_type(style: DocstringStyle) -> None:
    """Test that a param with no type is not optional, rather than None."""
    param = _parse(style, "", "X.")
    assert param.type_name is None
    assert param.is_optional is False


def test_numpydoc_optional_without_type_composes() -> None:
    """Test that an optional param with no type reads back by its name."""
    text = "Short.\n\nParameters\n----------\nx : optional\n    X."
    docstring = parse(text, DocstringStyle.NUMPYDOC)
    assert docstring.params[0].arg_name == "x"
    assert docstring.params[0].type_name is None
    assert docstring.params[0].is_optional is True
    assert compose(docstring) == text


def test_long_defaults_finish_promptly() -> None:
    """Long near misses of a type or a default must parse in one pass."""
    code = """
from docstring_parser import parse
desc = 'default ' * 20000 + ' is (' + '(' * 20000
doc = 'Short.\\n\\nArgs:\\n    x (int' + ', [' * 20000 + '): ' + desc
assert parse(doc, 'google').params[0].default is None
doc = 'Short.\\n\\nArgs:\\n    x (int): ' + 'Defaults to [' * 20000
assert parse(doc, 'google').params[0].default is None
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=5)
