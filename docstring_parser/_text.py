"""Text rules that every style shares."""

import copy as _copy
import re
import typing as T

from .common import Docstring, DocstringDeprecated, DocstringParam


def clean_str(string: str) -> T.Optional[str]:
    """Strip a string, giving None if nothing is left."""
    return string.strip() or None


# Several names in one item head, as in ``x, y`` or ``*args, **kwargs``;
# ``...`` is a name too, as in napoleon's ``arg1, arg2, ...``.
_NAME = r"(?:\*{0,2}[A-Za-z_]\w*|\.\.\.)"
_NAMES = re.compile(rf"{_NAME}(?:[ \t]*,[ \t]*{_NAME})+")
_NAME_SEPARATOR = re.compile(r"[ \t]*,[ \t]*")
_ONE_NAME = re.compile(_NAME)


def _is_name(item: str) -> bool:
    """Tell whether one part of an item head is a name, by the ASCII
    pattern or as a Python identifier, so ``α`` and ``x²`` both count."""
    if _ONE_NAME.fullmatch(item):
        return True
    identifier = item.lstrip("*")
    return len(item) - len(identifier) <= 2 and identifier.isidentifier()


def split_names(name: T.Optional[str]) -> T.Optional[T.List[str]]:
    """Split an item head that lists several names, giving None for one
    that does not."""
    if not name or "," not in name:
        return None
    names = _NAME_SEPARATOR.split(name)
    if _NAMES.fullmatch(name) or all(_is_name(item) for item in names):
        return names
    return None


_ESCAPE = re.compile(r"\\(.?)", flags=re.S)


def unescape(name: str) -> str:
    """Drop the backslashes escaping ReST markup in a name, as in
    ``\\*\\*kwargs`` or ``class\\_``."""
    return _ESCAPE.sub(r"\1", name) if "\\" in name else name


def renamed(param: DocstringParam, name: str) -> DocstringParam:
    """Copy a param under another name."""
    copy = _copy.copy(param)
    copy.arg_name = name
    return copy


# The lines after the first that go on with the first paragraph, each with
# its newline: up to a blank line, or an indented one, which starts a block.
_PARAGRAPH_LINES = re.compile(r"(?:\S[^\n]*(?:\n|\Z))*")


def split_description(ret: Docstring, text: str) -> None:
    """Set the short and long description from the text before any field.

    The short description is the first paragraph: every line up to the
    first blank or indented one, which an indented block would start. The
    long description is everything after it. Its lines keep their indent
    in the dedented docstring, the first one too, which stripping it would
    lose.
    """
    first, newline, rest = text.partition("\n")
    if newline and first.strip():
        match = _PARAGRAPH_LINES.match(rest)
        more = match.end() if match else 0
        if more:
            # More lines of the first paragraph.
            first += "\n" + rest[:more].rstrip("\n")
            newline = "\n" if rest[more - 1] == "\n" else ""
            rest = rest[more:]
    ret.short_description = first.strip() or None
    if newline:
        # A line of whitespace before more text ends the first paragraph as
        # an empty one does.
        ret.blank_after_short_description = rest.startswith("\n") or bool(
            rest.strip() and not rest.partition("\n")[0].strip()
        )
        ret.blank_after_long_description = rest.endswith("\n\n")
        long = rest.strip()
        lead = rest[: len(rest) - len(rest.lstrip())]
        if long and lead and not lead.endswith("\n"):
            long = lead[lead.rfind("\n") + 1 :] + long
        ret.long_description = long or None


def leading_deprecation(
    docstring: Docstring,
) -> T.Optional[DocstringDeprecated]:
    """Return the deprecation to write right after the short description.

    A deprecation that comes first goes there, as Numpydoc writes it,
    with the long description read from after it. Not when the long
    description is followed by a blank line, which it is only when written
    before the directive, or when it starts indented, which would read
    back as the directive's body.
    """
    top = docstring.meta[0] if docstring.meta else None
    long = docstring.long_description
    if not isinstance(top, DocstringDeprecated) or (
        docstring.blank_after_long_description or (long and long[0].isspace())
    ):
        return None
    return top


def append_loose(
    ret: Docstring, chunks: T.Iterable[str], blank_around: bool
) -> None:
    """Add text found between or after the fields to the long description.

    :param chunks: the pieces of text, each a paragraph of its own
    :param blank_around: mark the description as followed by blank lines
    """
    loose = "\n\n".join(part.strip() for part in chunks if part.strip())
    if not loose:
        return
    if ret.short_description is None and ret.long_description is None:
        # With nothing before the fields, the text is the description, as
        # if written before them.
        split_description(ret, loose + "\n\n" if blank_around else loose)
        return
    ret.long_description = (
        f"{ret.long_description}\n\n{loose}" if ret.long_description else loose
    )
    if blank_around:
        ret.blank_after_short_description = True
        ret.blank_after_long_description = True
    elif not ret.blank_after_short_description:
        # Text written right after the summary, with no deprecation
        # between them, is a paragraph of its own, which would otherwise
        # read back as part of the summary.
        if leading_deprecation(ret) is None:
            ret.blank_after_short_description = True


# One exception type: a dotted name, maybe marked as Sphinx does it
# (``~pkg.Error``) or quoted (```Error```), with an optional subscript.
EXCEPTION_TYPE = r"`?[~!]?[A-Za-z_][\w.]*(?:\[[^\]\n]*\])?`?"

OPTIONAL_REGEX = re.compile(r"(?P<type>.*?)(?:, optional|\(optional\))$")

# A default given in the type, as in:
#
#   copy : bool, default True
#   copy : bool, default=True
#   copy : bool, default: True
#
DEFAULT_REGEX = re.compile(
    r"(?P<type>.*?)(?:, default|\(default\))(?: | |=| = |= |: |)*(?P<value>.*)$"  # noqa: E501
)


class TypeSpec(T.NamedTuple):
    """A param's type with the marks of an optional param split off."""

    type_name: T.Optional[str]
    is_optional: bool
    default: T.Optional[str]


_CLOSING = {"(": ")", "[": "]", "{": "}"}


def _split_commas(text: str) -> T.List[str]:
    """Split a type on the commas outside brackets and quotes."""
    parts = []
    closing: T.List[str] = []
    quote = ""
    escaped = False
    start = 0
    for i, char in enumerate(text):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char in _CLOSING:
            closing.append(_CLOSING[char])
        elif closing and char == closing[-1]:
            closing.pop()
        elif char == "," and not closing:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return parts


# A part of a type that marks the param optional.
_OPTIONAL = re.compile(r"\*?optional\*?", flags=re.I)
# A part of a type that names the default, as in ``default 1``,
# ``default=1``, ``default: 1``, ``default is 1``, ``defaults to 1`` or
# ``defaults 1``.
_DEFAULT_PART = re.compile(
    r"defaults?(?:\s*[=:]\s*|\s+(?:is\s+|to\s+)?)(?P<value>\S.*)",
    flags=re.I | re.S,
)
# Marks in parentheses after the type or another mark, as in
# ``int (optional)`` or ``optional (default=1)``.
_MARKS_SUFFIX = re.compile(
    r"\((?P<marks>(?:optional|default)(?:[^()]|\([^()]*\))*)\)$",
    flags=re.I,
)


def _type_parts(type_name: str) -> T.List[str]:
    """Split a type on its commas, and off it the marks in parentheses."""
    parts = []
    for part in _split_commas(type_name):
        part = part.strip()
        suffix = _MARKS_SUFFIX.search(part)
        if suffix is not None:
            marks = [m.strip() for m in _split_commas(suffix.group("marks"))]
            if all(
                _OPTIONAL.fullmatch(m) or _DEFAULT_PART.fullmatch(m)
                for m in marks
            ):
                parts.append(part[: suffix.start()].rstrip())
                parts.extend(marks)
                continue
        parts.append(part)
    return parts


def _strip_backticks(value: str) -> str:
    """Drop the backticks around a value, but keep those around a part of
    it, as in a role or in several quoted values."""
    inner = value.strip("`")
    if "``" in inner or ("`" in inner and not value.startswith("``")):
        return value
    return inner or value


# Whitespace a type is written with that is not a single space, which is
# normalised outside quoted text.
_LOOSE_SPACE = re.compile(r"\s\s|[^\S ]")
_QUOTE = re.compile(r"[\"'`]")


def type_spec(type_name: T.Optional[str]) -> TypeSpec:
    """Split the marks of an optional param, and its default, off its type.

    The type is split on the commas outside brackets and quotes:

    - A part ``optional``, in any case or emphasized as ``*optional*``, and
      a part ending in ``?`` mark the param optional.
    - A part ``default 1``, ``default=1``, ``default: 1``, ``default is
      1``, ``defaults to 1`` or ``defaults 1`` gives the default, without
      the backticks around all of it, and makes the param optional too.
    - Both marks may be in parentheses at the end of a part, as in ``int
      (optional)`` or ``int, optional (default=1)``.
    - The other parts are the type, with each run of whitespace made one
      space, unless the part quotes text.

    The same rule holds in every style.
    """
    if type_name is None or not type_name.strip():
        return TypeSpec(type_name=type_name, is_optional=False, default=None)
    is_optional = False
    default = None
    kept = []
    for part in _type_parts(type_name):
        if _OPTIONAL.fullmatch(part):
            is_optional = True
            continue
        match = _DEFAULT_PART.fullmatch(part)
        if match is not None:
            is_optional = True
            default = _strip_backticks(match.group("value").strip())
            continue
        if part.endswith("?"):
            is_optional = True
            part = part[:-1].rstrip()
        if part and _LOOSE_SPACE.search(part) and not _QUOTE.search(part):
            part = " ".join(part.split())
        if part:
            kept.append(part)
    return TypeSpec(
        type_name=", ".join(kept) or None,
        is_optional=is_optional,
        default=default,
    )


# A default that a description states, as in "Defaults to 3.", "(default:
# 3)" or "default is ``None`` if unset". The value must be one value: a
# literal, a name, a call, or a quoted or bracketed expression, maybe
# followed by a remark in parentheses or a condition. So "The default is to
# use all of them." states no default, and neither does "the default
# :meth:`run`", "the NumPy default is used" or "if no default is given",
# though "the default is passed()" and "given.value" state one. A plain
# lowercase word is no value either if its sentence goes on in the next line,
# which then starts in lowercase or with a backtick, as in "Defaults to
# the\nlast axis".
_DEFAULT_PREFIX = re.compile(
    r"(?<!\w)(?:defaults\s+to|default\s+(?:value\s+)?is|default:|default\s*=)"
    r"(?!(?<=is)\s+(?:used\b"
    r"|(?-i:(?:given|passed|provided|specified)\b(?!\(|\.[a-z_]))))\s*"
    r"(?!(?-i:[a-z]+[ \t]*\n[ \t]*(?!(?:if|when|unless)\b)[a-z`]))",
    flags=re.I | re.M,
)

# A point or comma inside a number or a name does not end the value.
_DEFAULT_SUFFIX = re.compile(
    r"\s*(?:\.(?!(?-i:[a-z_\d]))|,(?!\d)|[;)]|$)"
    r"|\s+(?:\(|(?:if|when|unless)\b)",
    flags=re.I | re.M,
)

# Also exposed as PARAM_DEFAULT_REGEX_IN_DESC in numpydoc.
DEFAULT_IN_DESCRIPTION = re.compile(
    _DEFAULT_PREFIX.pattern + r"(?P<value>"
    r"``[^`\n]+``|`[^`\n]+`"
    r"|'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\""
    r"|\([^()\n]*\)|\[[^\[\]\n]*\]|\{[^{}\n]*\}"
    r"|[-+]?(?:\d+(?:\.\d*)?|\.\d+)e[-+]\d+"
    r"|[-+]?[\w.]*\w(?:\([^()\n]*\))?"
    r")(?=" + _DEFAULT_SUFFIX.pattern + r")",
    flags=re.I | re.M,
)
_DEFAULT_OPEN = re.compile(r"[-+]?[\w.]*\w\(|[({\[]")
_STRING_PREFIX = re.compile(r"[rubft]|r[bft]|[bft]r", re.I)
# In prose like "(in '90s)", the apostrophe has no mate on this line.
_DECADE = re.compile(r"(?<=[\w,][ \t])'[0-9]{2}s\b(?![^'\n]*')")


def _starts_string(text: str, i: int) -> bool:
    """Distinguish a string in an expression from an apostrophe in prose."""
    if _DECADE.match(text, i):
        return False
    # A string may start with a prefix, as in r']'. Look past the prefix
    # and spaces to see whether a value can start here.
    start = i
    while start and text[start - 1].isalpha():
        start -= 1
    if start < i and not _STRING_PREFIX.fullmatch(text, start, i):
        return False
    while start and text[start - 1] in " \t":
        start -= 1
    if not start or text[start - 1] in "([{,:=+-*/%@&|^~<>!'\"":
        return True
    # A keyword can also introduce a value, as in x if ok else ']'.
    end = start
    while start and text[start - 1].isidentifier():
        start -= 1
    return text[start:end] in {"if", "else", "and", "or", "not", "in", "is"}


def _bracket_ends(
    text: str, start: int, ends: T.Dict[int, T.Optional[int]]
) -> None:
    """Pair brackets in one expression. Remember even the unclosed ones
    so repeated "Defaults to [" cannot make us scan the same tail again."""
    stack: T.List[int] = []
    quote = ""
    escaped = False
    for i in range(start, len(text)):
        char = text[i]
        if char == "\n":
            return
        elif quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
        elif char in "'\"" and _starts_string(text, i):
            quote = char
        elif char in _CLOSING:
            stack.append(i)
            ends[i] = None
        elif char in ")]}":
            opening = stack.pop()
            if char != _CLOSING[text[opening]]:
                return
            ends[opening] = i + 1
            if not stack:
                return


def default_in(description: T.Optional[str]) -> T.Optional[str]:
    """Find the default that a description states, if any."""
    if not description:
        return None
    ends: T.Dict[int, T.Optional[int]] = {}
    for prefix in _DEFAULT_PREFIX.finditer(description):
        start = prefix.end()
        opening = _DEFAULT_OPEN.match(description, start)
        if opening:
            pos = opening.end() - 1
            if pos not in ends:
                _bracket_ends(description, pos, ends)
            end = ends[pos]
            if end is not None and _DEFAULT_SUFFIX.match(description, end):
                return description[start:end]
        else:
            match = DEFAULT_IN_DESCRIPTION.match(description, prefix.start())
            if match:
                return _strip_backticks(match.group("value"))
    return None


def param_spec(
    type_name: T.Optional[str], description: T.Optional[str]
) -> TypeSpec:
    """Read a param's type, with its default from the type or else from
    its description. A param with a default is optional."""
    spec = type_spec(type_name)
    if spec.default is not None:
        return spec
    default = default_in(description)
    if default is None:
        return spec
    return TypeSpec(
        type_name=spec.type_name, is_optional=True, default=default
    )


class Example(T.NamedTuple):
    """One example of an examples section, as doctest reads it."""

    #: The text that introduces it, or None.
    description: T.Optional[str]
    #: The ``>>>`` lines with their ``...`` continuations and expected
    #: output, or None for text after the last snippet.
    snippet: T.Optional[str]


def _intro(lines: T.List[str]) -> T.Optional[str]:
    """Join the lines of an example's text, without blank lines around."""
    text = "\n".join(lines).strip("\n")
    return text if text.strip() else None


def split_examples(text: str) -> T.List[Example]:
    """Split an examples section into examples, the way doctest reads it.

    A snippet is a ``>>>`` line, the ``...`` lines that continue it, and
    its expected output: the lines up to a blank line or the next ``>>>``
    line. The text before a snippet introduces it, and text after the last
    snippet is an example of its own, with no snippet.
    """
    lines = text.split("\n")
    examples: T.List[Example] = []
    intro: T.List[str] = []
    i = 0
    count = len(lines)
    while i < count:
        line = lines[i]
        source = line.lstrip()
        if not source.startswith(">>>"):
            intro.append(line)
            i += 1
            continue
        # The continuations and output are indented at least as the
        # prompt, as doctest wants.
        indent = line[: len(line) - len(source)]
        start = i
        i += 1
        while (
            i < count
            and lines[i].startswith(indent)
            and lines[i].lstrip().startswith("...")
        ):
            i += 1
        while (
            i < count
            and lines[i].strip()
            and lines[i].startswith(indent)
            and not lines[i].lstrip().startswith(">>>")
        ):
            i += 1
        examples.append(Example(_intro(intro), "\n".join(lines[start:i])))
        intro = []
    description = _intro(intro)
    if description is not None:
        examples.append(Example(description, None))
    return examples
