"""Tests for ReST-style docstring routines."""

import pytest

from docstring_parser.common import RenderingStyle
from docstring_parser.rest import ReturnTypeStyle, compose, parse


@pytest.mark.parametrize(
    "source, style, rendering, expected",
    [
        (
            ":returns int: The sum.",
            ReturnTypeStyle.FIELD,
            RenderingStyle.COMPACT,
            ":returns: The sum.\n:rtype: int",
        ),
        (
            ":returns int: The sum.",
            ReturnTypeStyle.INLINE,
            RenderingStyle.COMPACT,
            ":returns int: The sum.",
        ),
        (
            ":returns int: The sum.",
            ReturnTypeStyle.INLINE,
            RenderingStyle.CLEAN,
            ":returns int: The sum.",
        ),
        (
            ":returns int: The sum.",
            ReturnTypeStyle.INLINE,
            RenderingStyle.EXPANDED,
            ":returns:\n    The sum.\n:rtype: int",
        ),
        (
            ":yields int: A number.",
            ReturnTypeStyle.FIELD,
            RenderingStyle.COMPACT,
            ":yields: A number.\n:ytype: int",
        ),
        (
            ":yields int: A number.",
            ReturnTypeStyle.INLINE,
            RenderingStyle.COMPACT,
            ":yields int: A number.",
        ),
        (
            ":returns: The map.\n:rtype: dict[str, int]",
            ReturnTypeStyle.INLINE,
            RenderingStyle.COMPACT,
            ":returns: The map.\n:rtype: dict[str, int]",
        ),
        (
            ":returns: The sum.\n:rtype total: int",
            ReturnTypeStyle.INLINE,
            RenderingStyle.COMPACT,
            ":returns: The sum.\n:rtype total: int",
        ),
    ],
)
def test_compose_return_type_style(
    source: str,
    style: ReturnTypeStyle,
    rendering: RenderingStyle,
    expected: str,
) -> None:
    """Test where compose writes a return's or a yield's type."""
    docstring = parse(source)
    text = compose(docstring, rendering, return_type_style=style)
    assert text == expected
    assert compose(parse(text), rendering, return_type_style=style) == text


def test_compose_return_type_style_defaults_to_field() -> None:
    """Test that compose writes a return's type in a type field by default."""
    docstring = parse(":returns int: The sum.")
    assert compose(docstring) == compose(
        docstring, return_type_style=ReturnTypeStyle.FIELD
    )


@pytest.mark.parametrize("field", ["keyword", "kwarg", "kwparam"])
def test_compose_keeps_keyword_fields(field: str) -> None:
    """Test that compose does not turn a keyword argument into a param."""
    source = f":{field} timeout: Seconds."
    assert compose(parse(source)) == source
