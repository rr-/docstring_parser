"""Tests for Google-style docstring routines."""

import subprocess
import sys

import pytest

import docstring_parser
from docstring_parser import DocstringRaises, DocstringStyle, google
from docstring_parser.google import (
    GoogleParser,
    Section,
    SectionType,
    compose,
    parse,
)


def test_google_parser_unknown_section() -> None:
    """Test parsing an unknown section with default GoogleParser
    configuration.
    """
    parser = GoogleParser()
    docstring = parser.parse(
        """
        Unknown:
            spam: a
        """
    )
    assert docstring.short_description == "Unknown:"
    assert docstring.long_description == "    spam: a"
    assert len(docstring.meta) == 0


def test_google_parser_multi_line_parameter_type() -> None:
    """Test parsing a multi-line parameter type with default GoogleParser"""
    parser = GoogleParser()
    docstring = parser.parse(
        """Description of the function.

        Args:
            output_type (Literal["searchResults", "sourcedAnswer",
                "structured"]): The type of output.
                This can be one of the following:
                - "searchResults": Represents the search results.
                - "sourcedAnswer": Represents a sourced answer.
                - "structured": Represents a structured output format.

        Returns:
            bool: Indicates success or failure.

        """
    )
    assert docstring.params[0].arg_name == "output_type"


@pytest.mark.parametrize(
    "type_name",
    [
        'Literal["):", ":)"]',
        "Literal['[', '{']",
        "Literal[r'end)']",
        'Literal["(" "a", ")"]',
        'Literal["(", "b" ")"]',
        'Literal["open("r"close)"]',
        'Annotated[str, "a(", "b)" * 2]',
        'Annotated[str, {"open(": "close)"}]',
        "str, B's label (users' choice)",
        "str, '90s (users' choice)",
        "list[str], B's label (users' choice) or list[int]",
        "list of R's",
        "str, '90s style",
        'float, 1/2" units',
        r'Annotated[str, "Use \"):\" as a separator"]',
        'Literal["""a"):b"""]',
    ],
)
def test_quoted_brackets_in_parameter_type(type_name: str) -> None:
    """Brackets in a string belong to the value, not the type's syntax."""
    doc = parse(
        f"Args:\n    token ({type_name}): Separator: a:b.\n    rest: Text."
    )
    token, rest = doc.params
    assert token.arg_name == "token"
    assert token.type_name == type_name
    assert token.description == "Separator: a:b."
    assert rest.arg_name == "rest"


def test_google_parser_custom_sections() -> None:
    """Test parsing an unknown section with custom GoogleParser
    configuration.
    """
    parser = GoogleParser(
        [
            Section("DESCRIPTION", "desc", SectionType.SINGULAR),
            Section("ARGUMENTS", "param", SectionType.MULTIPLE),
            Section("ATTRIBUTES", "attribute", SectionType.MULTIPLE),
            Section("EXAMPLES", "examples", SectionType.SINGULAR),
        ],
        title_colon=False,
    )
    docstring = parser.parse(
        """
        DESCRIPTION
            This is the description.

        ARGUMENTS
            arg1: first arg
            arg2: second arg

        ATTRIBUTES
            attr1: first attribute
            attr2: second attribute

        EXAMPLES
            Many examples
            More examples
        """
    )

    assert docstring.short_description is None
    assert docstring.long_description is None
    assert len(docstring.meta) == 6
    assert docstring.meta[0].key == "desc"
    assert docstring.meta[0].description == "This is the description."
    assert docstring.meta[1].key == "param"
    assert docstring.meta[1].arg_name == "arg1"
    assert docstring.meta[1].description == "first arg"
    assert docstring.meta[2].key == "param"
    assert docstring.meta[2].arg_name == "arg2"
    assert docstring.meta[2].description == "second arg"
    assert docstring.meta[3].key == "attribute"
    assert docstring.meta[3].arg_name == "attr1"
    assert docstring.meta[3].description == "first attribute"
    assert docstring.meta[4].key == "attribute"
    assert docstring.meta[4].arg_name == "attr2"
    assert docstring.meta[4].description == "second attribute"
    assert docstring.meta[5].key == "examples"
    assert docstring.meta[5].description == "Many examples\nMore examples"


def test_google_parser_custom_sections_after() -> None:
    """Test parsing an unknown section with custom GoogleParser configuration
    that was set at a runtime.
    """
    parser = GoogleParser(title_colon=False)
    parser.add_section(Section("Note", "note", SectionType.SINGULAR))
    docstring = parser.parse(
        """
        short description

        Note:
            a note
        """
    )
    assert docstring.short_description == "short description"
    assert docstring.long_description == "Note:\n    a note"

    docstring = parser.parse(
        """
        short description

        Note a note
        """
    )
    assert docstring.short_description == "short description"
    assert docstring.long_description == "Note a note"

    docstring = parser.parse(
        """
        short description

        Note
            a note
        """
    )
    assert len(docstring.meta) == 1
    assert docstring.meta[0].key == "note"
    assert docstring.meta[0].description == "a note"


def test_google_incomplete_type_finishes_promptly():
    """A bounded malformed declaration must not stall schema extraction."""
    code = """
from docstring_parser import parse, parse_from_object
name = 'a(' * 2048
doc = 'Summary.\\n\\nArgs:\\n    ' + name + ': description'
def tool():
    pass
tool.__doc__ = doc
for result in (parse(doc), parse_from_object(tool)):
    assert result.params[0].arg_name == name
    assert result.params[0].type_name is None
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=5)


def test_google_long_union_return_finishes_promptly():
    """A long union return type, or a near miss, must parse in one pass."""
    code = """
from docstring_parser import parse
union = ' | '.join(['dict[str, list[int]]'] * 20000)
for head, type_name in ((union, union), (union + ' x', None)):
    doc = 'Summary.\\n\\nReturns:\\n    ' + head + ': description'
    assert parse(doc, 'google').returns.type_name == type_name
near = '[' * 20000 + ' | x'
doc = 'Summary.\\n\\nReturns:\\n    ' + near + ': description'
assert parse(doc, 'google').returns.type_name is None
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=5)


def test_parse_reuses_default_parser() -> None:
    """Test that parse builds the default parser once."""
    google.parse("Short.")
    parsers = google._parsers.parsers()
    google.parse("Short.\n\nArgs:\n    a: A.")
    assert google._parsers.parsers() == parsers


def test_parse_follows_default_sections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test that parse picks up changes to DEFAULT_SECTIONS."""
    text = "Short.\n\nRemarks:\n    Mind the gap."
    assert parse(text).meta == []
    monkeypatch.setattr(
        google,
        "DEFAULT_SECTIONS",
        [
            *google.DEFAULT_SECTIONS,
            Section("Remarks", "remarks", SectionType.SINGULAR),
        ],
    )
    assert parse(text).meta[0].key == "remarks"


@pytest.mark.parametrize("title", ["Notes?", "C++ Notes", "Args (old)"])
def test_section_title_is_literal(title: str) -> None:
    """Test that regex characters in a section title match literally."""
    parser = GoogleParser(
        [Section(title, "custom", SectionType.SINGULAR)], title_colon=True
    )
    docstring = parser.parse(f"Short.\n\n{title}:\n    text")
    assert [(m.key, m.description) for m in docstring.meta] == [
        ("custom", "text")
    ]


def test_raises_without_type_among_typed() -> None:
    """Test that a raises with no type composes among typed ones and reads
    back the same."""
    docstring = google.parse("Short.\n\nRaises:\n    ValueError: Bad.\n")
    docstring.raises[0].type_name = None
    docstring.meta.append(
        DocstringRaises(description="Worse.", type_name="KeyError")
    )
    text = google.compose(docstring)
    assert text == "Short.\n\nRaises:\n    : Bad.\n    KeyError: Worse."
    again = google.parse(text)
    assert again.raises[0].type_name is None
    assert again.raises[0].description == "Bad."
    assert again.raises[1].type_name == "KeyError"
    assert again.raises[1].description == "Worse."


def test_raises_sphinx_type_head() -> None:
    """Test that a type marked as Sphinx does it is a raises head."""
    docstring = google.parse(
        "Short.\n\nRaises:\n    ~pkg.Error:\n        If it fails.\n"
    )
    assert docstring.raises[0].type_name == "~pkg.Error"
    assert docstring.raises[0].description == "If it fails."


def test_examples_split_as_doctest_reads_them() -> None:
    """Test that each example is its text, then its snippet and output."""
    text = (
        "Short.\n\n"
        "Examples:\n"
        "    To print a number:\n\n"
        "    >>> for i in range(1):\n"
        "    ...     print(i)\n"
        "    0\n\n"
        "    Then more.\n"
    )
    docstring = parse(text)
    assert len(docstring.examples) == 2
    assert docstring.examples[0].description == "To print a number:"
    assert docstring.examples[0].snippet == (
        ">>> for i in range(1):\n...     print(i)\n0"
    )
    assert docstring.examples[1].description == "Then more."
    assert docstring.examples[1].snippet is None
    assert compose(docstring) == text.rstrip("\n")


def test_examples_sections_without_snippets_stay_apart() -> None:
    """Test that examples sections with no snippet compose apart."""
    text = (
        "Short.\n\n"
        "Example:\n"
        "    One way.\n\n"
        "Examples:\n"
        "    >>> f()\n\n"
        "Example:\n"
        "    Another way."
    )
    docstring = parse(text)
    assert len(docstring.examples) == 3
    assert docstring.examples[0].description == "One way."
    assert docstring.examples[1].snippet == ">>> f()"
    assert docstring.examples[2].description == "Another way."
    again = parse(compose(docstring))
    assert len(again.examples) == 3
    assert again.examples[0].description == "One way."
    assert again.examples[1].snippet == ">>> f()"
    assert again.examples[2].description == "Another way."


def test_empty_examples_section_composes() -> None:
    """Test that an empty examples section after a snippet is kept."""
    docstring = parse("Short.\n\nExamples:\n    >>> f()\n\nExample:\n")
    assert len(docstring.examples) == 2
    assert len(parse(compose(docstring)).examples) == 2


def test_compose_keeps_blank_lines_in_descriptions() -> None:
    """Test that a blank line inside a param's description composes back
    as an empty line, with no indent on it (#61)."""
    text = "Short.\n\nArgs:\n    x (int): First.\n\n        Second.\n"
    composed = compose(parse(text))
    assert (
        composed == "Short.\n\nArgs:\n    x (int): First.\n\n        Second."
    )
    assert parse(composed).params[0].description == "First.\n\nSecond."


def test_bare_names_are_params() -> None:
    """Test that a name alone on its line, with a type or not, is a param,
    with its description, if any, indented below it."""
    docstring = parse(
        "Short.\n\nArgs:\n    x\n    y (int)\n        The y.\n    z: The z."
    )
    assert [param.arg_name for param in docstring.params] == ["x", "y", "z"]
    assert docstring.params[0].description is None
    assert docstring.params[1].type_name == "int"
    assert docstring.params[1].description == "The y."


def test_wrapped_line_continues_item() -> None:
    """Test that a line at the items' indent with no head goes on with the
    item before it, instead of starting one."""
    docstring = parse(
        "Short.\n\n"
        "Args:\n"
        "    x (int): The value, wrapped\n"
        "    without an indent (see below).\n"
        "    y: The y."
    )
    assert [param.arg_name for param in docstring.params] == ["x", "y"]
    assert docstring.params[0].description == (
        "The value, wrapped\nwithout an indent (see below)."
    )
    again = parse(compose(docstring))
    assert again.params[0].description == docstring.params[0].description


def test_colon_in_type_is_no_head_end() -> None:
    """Test that a colon inside the parentheses is part of the type."""
    docstring = parse("Short.\n\nArgs:\n    x (int, default: 3): The x.")
    assert docstring.params[0].arg_name == "x"
    assert docstring.params[0].type_name == "int"
    assert docstring.params[0].default == "3"
    assert docstring.params[0].description == "The x."


@pytest.mark.parametrize(
    "head, type_name",
    [
        ("list of str", "list of str"),
        ("dict[str, int]", "dict[str, int]"),
        ("int or None", "int or None"),
        ("dict[str, list[int]] | None", "dict[str, list[int]] | None"),
    ],
)
def test_short_return_type(head: str, type_name: str) -> None:
    """Test that a short type before a return's colon is its type."""
    docstring = parse(f"Short.\n\nReturns:\n    {head}: The result.")
    assert docstring.returns is not None
    assert docstring.returns.type_name == type_name
    assert docstring.returns.description == "The result."


@pytest.mark.parametrize(
    "section, head",
    [
        ("Returns", "`dict[str, Any]`"),
        ("Returns", "`list[dict[str, Any]]`"),
        ("Yields", "``tuple[int, str]``"),
        ("Returns", "`dict[str, list[tuple[int, str]]]`"),
    ],
)
def test_return_type_with_backticks(section: str, head: str) -> None:
    """A backtick-wrapped generic is the type, including its markup."""
    docstring = parse(f"Short.\n\n{section}:\n    {head}: The result.")
    assert len(docstring.meta) == 1
    assert docstring.meta[0].type_name == head
    assert docstring.meta[0].description == "The result."
    assert repr(parse(compose(docstring)).meta) == repr(docstring.meta)


@pytest.mark.parametrize(
    "text",
    [
        "A `dict[str, Any]`: The result.",
        "`list[str] or [None]`: The result.",
        "`list[str]` or `None`: The result.",
    ],
)
def test_backticks_around_more_than_a_generic_are_no_type(text: str) -> None:
    """Backticks that hold more than one generic do not make a type."""
    docstring = parse(f"Short.\n\nReturns:\n    {text}")
    assert docstring.returns is not None
    assert docstring.returns.type_name is None
    assert docstring.returns.description == text


@pytest.mark.parametrize("head", ["The value", "A list of str"])
def test_sentence_before_return_colon_is_no_type(head: str) -> None:
    """Test that a sentence before a return's colon is its description."""
    docstring = parse(f"Short.\n\nReturns:\n    {head}: a number.")
    assert docstring.returns is not None
    assert docstring.returns.type_name is None
    assert docstring.returns.description == f"{head}: a number."


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("x", "y"),
        ("α", "β"),
        ("input", "输出"),
        ("e\u0301", "β"),
        ("*α", "**β"),
        ("α", "..."),
        ("x²", "y"),
        ("α", "x²"),
        ("x²", "α"),
    ],
)
def test_several_names_give_one_param_each(first: str, second: str) -> None:
    """Test that a head listing several names gives each the same type and
    description, and composes to text that reads back the same."""
    docstring = parse(
        f"Short.\n\nArgs:\n    {first}, {second} (int): A point.\n"
        "    *args, **kwargs: Rest."
    )
    names = [param.arg_name for param in docstring.params]
    assert names == [first, second, "*args", "**kwargs"]
    assert docstring.params[1].type_name == "int"
    assert docstring.params[1].description == "A point."
    assert docstring.params[3].description == "Rest."
    again = parse(compose(docstring))
    assert [param.arg_name for param in again.params] == names
    assert again.params[1].type_name == "int"


@pytest.mark.parametrize(
    "head",
    ["x, or else", "α, or else", "α, 2β", "α, ***β", "x², 2β", "α, β,"],
)
def test_name_with_comma_and_no_list_stays_one_param(head: str) -> None:
    """Test that a head with a comma that lists no names is one param."""
    docstring = parse(f"Short.\n\nArgs:\n    {head} (int): Text.")
    assert [param.arg_name for param in docstring.params] == [head]


@pytest.mark.parametrize("section", ["Returns", "Yields"])
def test_named_return_head(section: str) -> None:
    """Test that a return's ``name (type): text`` head gives its name and
    type, and composes to text that reads back the same."""
    text = f"Short.\n\n{section}:\n    x (Dict[str, int]): The map."
    docstring = parse(text)
    item = docstring.many_returns + docstring.many_yields
    assert item[0].return_name == "x"
    assert item[0].type_name == "Dict[str, int]"
    assert item[0].description == "The map."
    assert parse(compose(docstring)).meta[0].return_name == "x"


_DOCBLOCKR = """An Example DocString

Arguments:
    text {str} -- The DocString Text
    title {str} -- The complete __doc__ string

Returns:
    DocstringMeta -- Parsed Typed Document String Returned
"""


def test_docblockr_items() -> None:
    """Test that docblockr items, as autoDocstring writes them, give their
    names, types and descriptions (issue #18)."""
    docstring = parse(_DOCBLOCKR)
    assert [
        (p.arg_name, p.type_name, p.description) for p in docstring.params
    ] == [
        ("text", "str", "The DocString Text"),
        ("title", "str", "The complete __doc__ string"),
    ]
    assert docstring.returns is not None
    assert docstring.returns.type_name == "DocstringMeta"
    assert docstring.returns.description == (
        "Parsed Typed Document String Returned"
    )


def test_docblockr_items_are_detected_as_google() -> None:
    """Test that auto-detection reads docblockr items as Google."""
    docstring = docstring_parser.parse(_DOCBLOCKR)
    assert docstring.style == DocstringStyle.GOOGLE
    assert [p.arg_name for p in docstring.params] == ["text", "title"]


def test_docblockr_param_without_type() -> None:
    """Test that a docblockr param with no type in braces has none, and that
    its description goes on below its head."""
    docstring = parse(
        "Short.\n\nArgs:\n    name -- The name,\n        in full.\n"
        "    size {Dict[str, int]} --\n        The sizes."
    )
    assert [
        (p.arg_name, p.type_name, p.description) for p in docstring.params
    ] == [
        ("name", None, "The name,\nin full."),
        ("size", "Dict[str, int]", "The sizes."),
    ]


def test_docblockr_raises() -> None:
    """Test that a docblockr raises item gives its type."""
    docstring = parse(
        "Short.\n\nRaises:\n    ValueError -- Bad value.\n"
        "    KeyError -- No key."
    )
    assert [(r.type_name, r.description) for r in docstring.raises] == [
        ("ValueError", "Bad value."),
        ("KeyError", "No key."),
    ]


@pytest.mark.parametrize("section", ["Returns", "Raises"])
def test_sentence_before_dashes_is_no_type(section: str) -> None:
    """Test that a sentence before a return's or raises' dashes is its
    description, with no type."""
    docstring = parse(f"Short.\n\n{section}:\n    the value -- or None")
    assert len(docstring.meta) == 1
    assert docstring.meta[0].type_name is None
    assert docstring.meta[0].description == "the value -- or None"


@pytest.mark.parametrize(
    "item, type_name, description",
    [
        (":class:`ValueError`: If bad.", ":class:`ValueError`", "If bad."),
        (":py:exc:`~os.error`: If bad.", ":py:exc:`~os.error`", "If bad."),
        (
            ":exc:`KeyError` or :exc:`OSError`: If bad.",
            ":exc:`KeyError` or :exc:`OSError`",
            "If bad.",
        ),
        (":exc:`ValueError`", ":exc:`ValueError`", None),
        (
            ":exc:`ValueError` if x is bad.",
            None,
            ":exc:`ValueError` if x is bad.",
        ),
    ],
)
def test_raises_leading_role(
    item: str, type_name: str, description: str
) -> None:
    """Test that a Sphinx role's colons do not end a raises item's head."""
    docstring = parse(f"Short.\n\nRaises:\n    {item}")
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name == type_name
    assert docstring.raises[0].description == description


@pytest.mark.parametrize("section", ["Returns", "Yields"])
def test_url_is_no_type(section: str) -> None:
    """Test that a URL's colon does not end a type."""
    text = "http://example.com is the result."
    docstring = parse(f"Short.\n\n{section}:\n    {text}")
    assert len(docstring.meta) == 1
    assert docstring.meta[0].type_name is None
    assert docstring.meta[0].description == text


@pytest.mark.parametrize(
    ("section", "url"),
    [
        ("Raises", "http://example.com"),
        ("Raises", "https://example.com"),
        ("Warns", "https://example.com"),
    ],
)
def test_raises_url_is_no_type(section: str, url: str) -> None:
    """Test that a leading URL in Raises/Warns is parsed as prose."""
    text = f"{url} explains the errors."
    docstring = parse(f"Short.\n\n{section}:\n    {text}")
    assert len(docstring.meta) == 1
    assert docstring.meta[0].type_name is None
    assert docstring.meta[0].description == text
    again = parse(compose(docstring))
    assert repr(again.meta) == repr(docstring.meta)


def test_raises_wrapped_url_stays_in_description() -> None:
    """Test that a wrapped line starting with a URL stays attached."""
    docstring = parse(
        "Short.\n\n"
        "Raises:\n"
        "    ValueError: See\n"
        "    https://example.com for details."
    )
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name == "ValueError"
    assert docstring.raises[0].description == (
        "See\nhttps://example.com for details."
    )


@pytest.mark.parametrize("section", ["Returns", "Yields"])
@pytest.mark.parametrize(
    "head",
    [
        ":class:`Foo`",
        ":py:class:`~pkg.Foo`",
        ":obj:`Dict[str, int]`",
        ":class:`Foo` or None",
        ":obj:`int` | dict[:obj:`str`, :obj:`int`] | None",
        "list of :class:`Foo`",
    ],
)
def test_return_type_with_role(section: str, head: str) -> None:
    """Test that a Sphinx role's colons do not end a return's type, which
    composes to text that reads back the same."""
    docstring = parse(f"Short.\n\n{section}:\n    {head}: The :obj:`x`: y.")
    assert len(docstring.meta) == 1
    assert docstring.meta[0].type_name == head
    assert docstring.meta[0].description == "The :obj:`x`: y."
    again = parse(compose(docstring))
    assert repr(again.meta) == repr(docstring.meta)


@pytest.mark.parametrize(
    "text",
    [
        ":class:`Foo`",
        ":class:`Foo` instance: a new one.",
        "The :class:`Foo` in items[0]: a new one.",
        ":class:`Foo`::\n\nfoo = Foo()",
    ],
)
def test_return_sentence_with_role_is_no_type(text: str) -> None:
    """Test that a return's sentence with a role is its description."""
    body = text.replace("\n", "\n    ")
    docstring = parse(f"Short.\n\nReturns:\n    {body}")
    assert docstring.returns is not None
    assert docstring.returns.type_name is None
    assert docstring.returns.description == text


@pytest.mark.parametrize(
    ("title", "body"),
    [
        ("Example", "for x in y:\n    foo(x)"),
        ("Note", "for x in y:\n    foo(x)"),
        ("Todo", "* Fix the parser:\n    * nested lists\n    * code blocks"),
        ("Warning", "This is risky\n    and the line continues here."),
        (
            "Example",
            ".. code-block:: python\n\n    x = 1\n\n    y = 2",
        ),
    ],
)
def test_section_body_keeps_indent_below_first_line(
    title: str, body: str
) -> None:
    """A section's body keeps lines indented below its first line."""
    indented = "\n".join(
        f"    {line}" if line else "" for line in body.split("\n")
    )
    text = f"Summary.\n\n{title}:\n{indented}\n"
    assert parse(text).meta[0].description == body
