"""ReST-style docstring parsing."""

import enum
import re
import typing as T

from ._compose import (
    description_lines,
    field_description,
    field_name,
    field_text,
    start_on_new_line,
    written_type,
)
from ._directives import (
    DEPRECATED,
    Directive,
    cut_directives,
    deprecation,
    deprecation_lines,
    description_with_deprecation,
    directive_pattern,
    lead_directive,
)
from ._fields import AFTER_ALL, FieldPos, ParamTypes, ReturnTypes, assign_types
from ._lines import Lines, dedent, item_description
from ._sections import ParserCache, SectionSpec, apply
from ._text import (
    append_loose,
    leading_deprecation,
    param_spec,
    split_description,
)
from ._text import (
    unescape as _unescape,
)
from .common import (
    ATTRIBUTE_FIELD_KEYWORDS,
    PARAM_KEYWORDS,
    PARAM_KINDS,
    RAISES_KINDS,
    BaseParser,
    Docstring,
    DocstringDeprecated,
    DocstringExample,
    DocstringMeta,
    DocstringParam,
    DocstringRaises,
    DocstringReturns,
    DocstringStyle,
    ItemError,
    Kind,
    ParseResult,
    Problem,
    RenderingStyle,
    continuation_indented,
    excerpt,
)

# The fields ReST recognises by default, by the kind of item each gives.
# ReST has no example fields of its own.
_DEFAULT_FIELDS = (
    (Kind.PARAM, ("param", "parameter", "arg", "argument", "key")),
    (Kind.KEYWORD, ("keyword", "kwarg", "kwparam")),
    (Kind.ATTRIBUTE, ("attribute", "ivar", "var", "cvar")),
    (Kind.RETURNS, ("returns", "return")),
    (Kind.YIELDS, ("yields", "yield")),
    (Kind.RAISES, ("raises", "raise", "except", "exception")),
    (Kind.DEPRECATION, ("deprecation", "deprecated")),
)


def default_sections() -> T.List[SectionSpec]:
    """Return the fields ReST recognises when given none."""
    return [SectionSpec(names, kind) for kind, names in _DEFAULT_FIELDS]


def _field_table(
    sections: T.Optional[T.Sequence[SectionSpec]],
) -> T.Dict[str, SectionSpec]:
    return {
        name: spec
        for spec in (default_sections() if sections is None else sections)
        for name in spec.titles
    }


_DEFAULT_TABLE = _field_table(None)


# Words that join the words around them into one type, as in
# ``int or None`` or ``list of str``.
_TYPE_JOINERS = frozenset({"or", "of", "|"})


def _join_type(words: T.List[str]) -> T.Optional[str]:
    """Join the words of a field's head that make up one type.

    A type can have spaces inside brackets, as in ``Dict[str, int]``,
    after a comma, as in ``A, B``, and around ``or``, ``of`` and ``|``.
    Other words in a row are no type, so the field cannot be read.

    :returns: the type, or None if the words are not one
    """
    if len(words) == 1:
        return words[0]
    parts: T.List[str] = []
    depth = 0
    for word in words:
        if depth > 0:
            parts[-1] += " " + word
        elif not parts or (
            parts[-1].endswith(",")
            or parts[-1] in _TYPE_JOINERS
            or word in _TYPE_JOINERS
        ):
            parts.append(word)
        else:
            return None
        for char in word:
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
                if depth < 0:
                    return None
    return " ".join(parts) if depth == 0 else None


# A backslash or star anywhere, or an underscore ending the name, which
# docutils would read as a reference.
_ESCAPED = re.compile(r"[\\*]|_$")


def _escape(name: T.Optional[str]) -> T.Optional[str]:
    """Escape the characters in a field's name that read as markup."""
    if name and ("\\" in name or "*" in name or name.endswith("_")):
        return _ESCAPED.sub(r"\\\g<0>", name)
    return name


def _build_meta(args: T.List[str], desc: str, kind: Kind) -> DocstringMeta:
    key = args[0]

    if kind in PARAM_KINDS:
        # The field's head is its key, maybe a type, and the param's name.
        raw_type_name = (
            _unescape(_join_type(args[1:-1]) or "") or None
            if len(args) > 2
            else None
        )
        if len(args) < 2 or (len(args) > 2 and raw_type_name is None):
            raise ItemError(
                "wrong-arguments",
                f"Expected one or two arguments for a {key} keyword.",
            )
        arg_name = _unescape(args[-1])
        spec = param_spec(raw_type_name, desc)
        return DocstringParam(
            key=key,
            description=desc,
            arg_name=arg_name,
            type_name=spec.type_name,
            is_optional=spec.is_optional,
            default=spec.default,
            kind=kind,
            raw_type_name=raw_type_name,
        )

    if kind in (Kind.RETURNS, Kind.YIELDS) or kind in RAISES_KINDS:
        type_name = _join_type(args[1:]) if len(args) > 1 else None
        if len(args) > 1 and type_name is None:
            raise ItemError(
                "wrong-arguments",
                f"Expected one or no arguments for a {key} keyword.",
            )
        if kind in RAISES_KINDS:
            return DocstringRaises(
                description=desc, type_name=type_name, kind=kind, key=key
            )
        return DocstringReturns(
            key=key,
            description=desc,
            type_name=type_name,
            is_generator=kind is Kind.YIELDS,
        )

    if kind is Kind.DEPRECATION:
        match = _VERSION.search(desc)
        return DocstringDeprecated(
            key=key,
            version=match.group("version") if match else None,
            description=match.group("desc") if match else desc,
        )

    if kind is Kind.EXAMPLES:
        return DocstringExample(snippet=None, description=desc, key=key)

    return DocstringMeta(desc, key, " ".join(args[1:]) or None)


# A field's name and the colon closing it, as docutils reads them: a colon
# in the name is followed by neither whitespace nor a backtick, and the
# closing one is followed by whitespace or the end of the line. So a line
# starting with a role, as in ``:meth:`run` does stuff.``, is text.
_NAME = r"((?:[^:\n]|:(?![\s`]))*):(?=\s|\Z)"
_FIELD_NAME = re.compile(_NAME)
# What follows the colon starting a field: a name, or a line with no other
# colon, as in ``:param x``, which is a field that cannot be read. A line
# of only ``::``, which opens a literal block, starts no field.
_STARTS_FIELD = rf"(?!:[^\S\n]*$){_NAME}|[^:\n]*$"
_START = rf"^:(?={_STARTS_FIELD})"
_FIELD_START = re.compile(_START, flags=re.M)
# A field ends at the next field, at the end of the text (``\Z``), or at a
# blank line followed by unindented content that starts no field.
_FIELD = re.compile(
    rf"({_START}.*?)(?={_START}"
    rf"|\n[ \t]*\n(?=[^ \t\n:]|:(?!{_STARTS_FIELD}))|\Z)",
    flags=re.S | re.M,
)
_TYPE_FIELD = re.compile(r":(?:[ry]|var|param)?type(?=:?(?:\s|\Z))")
# The fields that give a type by name. Sphinx reads
# ``:paramtype x:`` as ``:type x:``.
_NAMED_TYPE_FIELDS = frozenset({"type", "paramtype", "vartype"})
_UNINDENTED = re.compile(r"\n(?=[^ \t\n])")
_NOT_INLINE = re.compile(r"[\s:]")
# The directives ReST reads, as Sphinx writes them:
#
#   .. attribute:: name
#      :type: int
#
#      Its description.
#
#   .. deprecated:: 1.0
#      Use other.
_ATTRIBUTE = r"(?:py:)?attribute[ \t]*::[ \t]*(?P<name>\S[^\n]*?)"
_OPTION = re.compile(r":([\w-]+):[ \t]*(.*)")
_VERSION = re.compile(
    r"^(?P<version>v?((?:\d+)(?:\.[0-9a-z\.]+))) (?P<desc>.+)",
    flags=re.I | re.S,
)


def _spec_of(
    table: T.Dict[str, SectionSpec], name: str, kind: Kind
) -> T.Optional[SectionSpec]:
    """Return the spec of a field, if it gives items of a kind."""
    spec = table.get(name)
    return spec if spec is not None and spec.kind is kind else None


def _directive_pattern(
    attributes: bool, deprecations: bool
) -> T.Optional[T.Pattern[str]]:
    """Match the first line of the directives a parser reads, if any."""
    names = [
        name
        for name, wanted in (
            (_ATTRIBUTE, attributes),
            (DEPRECATED, deprecations),
        )
        if wanted
    ]
    return directive_pattern(names) if names else None


def _attribute(name: str, body: T.List[str]) -> DocstringParam:
    """Build an attribute from its directive's name and indented body."""
    body = dedent("\n".join(body)).split("\n")
    options: T.Dict[str, str] = {}
    # Options Sphinx has but that say nothing of the attribute, such as
    # ``:no-index:``, are kept with the description.
    other: T.List[str] = []
    start = 0
    while start < len(body):
        option = _OPTION.fullmatch(body[start])
        if option is None:
            break
        if option.group(1) in ("type", "value"):
            options[option.group(1)] = option.group(2).strip()
        else:
            other.append(body[start])
        start += 1
    raw_type_name = _unescape(options.get("type") or "") or None
    description = "\n".join(other + body[start:]).strip()
    spec = param_spec(raw_type_name, description)
    default = options.get("value") or spec.default
    return DocstringParam(
        description,
        arg_name=name,
        type_name=spec.type_name,
        is_optional=spec.is_optional or default is not None,
        default=default,
        kind=Kind.ATTRIBUTE,
        key="attribute",
        raw_type_name=raw_type_name,
    )


class Parser(BaseParser):
    """Parser for ReST-style docstrings."""

    name = "rest"

    def __init__(
        self, sections: T.Optional[T.Sequence[SectionSpec]] = None
    ) -> None:
        """Set up the parser.

        :param sections: the fields to recognise, instead of the default
            ones; each meta's ``key`` is the name its field is written with
        """
        self._table = (
            _DEFAULT_TABLE if sections is None else _field_table(sections)
        )
        # The specs of attribute and deprecated directives, if the fields
        # of their kinds are recognised.
        self._attribute = _spec_of(self._table, "attribute", Kind.ATTRIBUTE)
        self._deprecated = _spec_of(
            self._table, "deprecated", Kind.DEPRECATION
        )
        self._directives = _directive_pattern(
            self._attribute is not None, self._deprecated is not None
        )
        # The names of the directives read, to skip docstrings with none.
        self._names = tuple(
            name
            for name, spec in (
                ("attribute", self._attribute),
                ("deprecated", self._deprecated),
            )
            if spec is not None
        )

    def _directive_meta(self, directive: Directive) -> DocstringMeta:
        """Build the meta of a directive cut out of a docstring."""
        # Only a pattern that reads attributes has their name.
        name = directive.match.groupdict().get("name")
        if name is not None:
            spec = self._attribute
            meta: DocstringMeta = _attribute(_unescape(name), directive.body)
        else:
            spec = self._deprecated
            assert spec is not None
            meta = deprecation(
                directive.match.group("version"), directive.body, spec.key
            )
        return apply(spec, meta)

    def try_parse(self, text: T.Optional[str]) -> ParseResult:
        """Parse what can be parsed of a docstring, and tell what cannot."""
        table = self._table
        ret = Docstring(style=DocstringStyle.REST)
        if not text:
            return ParseResult(ret, [])

        lines = Lines(text)
        # The directives, each with where it was, in the order written.
        directives: T.List[T.Tuple[int, DocstringMeta]] = []
        if self._directives is not None and any(
            name in lines.text for name in self._names
        ):
            lines = lead_directive(lines, self._directives)
            lines, found = cut_directives(lines, self._directives)
            directives = [(d.offset, self._directive_meta(d)) for d in found]
        text = lines.text
        problems: T.List[Problem] = []
        match = _FIELD_START.search(text)
        meta_start = match.start() if match else len(text)
        if match:
            desc_chunk = text[: match.start()]
            meta_chunk = text[match.start() :]
        else:
            if not directives:
                split_description(ret, text)
                return ParseResult(ret, [])
            desc_chunk = text
            meta_chunk = ""
            if text.endswith("\n"):
                # A blank line set the description off from the directives
                # cut from after it, as it would from fields.
                desc_chunk += "\n"

        split_description(ret, desc_chunk)

        types: ParamTypes = {}
        vartypes: ParamTypes = {}
        # The type fields with no type, by field name, name and position.
        untyped: T.List[T.Tuple[str, str, FieldPos]] = []
        rtypes: ReturnTypes = {}
        ytypes: ReturnTypes = {}
        # Whether the field before gave an item, rather than a type.
        after_item = False
        # Text between or after the fields, such as an example block, which
        # goes to the long description instead of being dropped.
        loose_chunks = []
        loose_start = 0
        # A field ends at the next field, at the end of the chunk
        # (``\Z``), or at a blank line followed by unindented, non-field
        # content. The last case ends the field list so that a trailing block
        # (e.g. an ``Example`` section) is not absorbed into the last field.
        # The next directive to add, in the order it was written in, and
        # where it was in the fields.
        next_directive = 0
        next_at = directives[0][0] - meta_start if directives else len(text)
        for match in _FIELD.finditer(meta_chunk):
            if match.start() >= next_at:
                while (
                    next_directive < len(directives)
                    and directives[next_directive][0]
                    <= meta_start + match.start()
                ):
                    ret.meta.append(directives[next_directive][1])
                    next_directive += 1
                next_at = (
                    directives[next_directive][0] - meta_start
                    if next_directive < len(directives)
                    else len(text)
                )
            loose_chunks.append(meta_chunk[loose_start : match.start()])
            loose_start = match.end()
            chunk = match.group(0)
            if not chunk:
                continue
            # A type is a single value, so an unindented line after it ends the
            # field rather than continuing the type.
            if _TYPE_FIELD.match(chunk):
                unindented = _UNINDENTED.search(chunk)
                if unindented:
                    loose_chunks.append(chunk[unindented.end() :])
                    chunk = chunk[: unindented.start()]
            at = meta_start + match.start()
            stripped = chunk.lstrip(":")
            name = _FIELD_NAME.match(stripped)
            if name:
                head, colon = name.group(1), ":"
                desc_chunk = stripped[name.end() :]
            else:
                head, colon, desc_chunk = stripped.partition(":")
            args = head.split()
            if not colon or not args:
                # A field that cannot be read is kept as text.
                problems.append(
                    Problem(
                        lines.source_line(at),
                        "bad-field",
                        "Error parsing meta information near "
                        f'"{excerpt(chunk)}".',
                    )
                )
                loose_chunks.append(chunk)
                after_item = False
                continue
            desc = item_description(desc_chunk).strip()

            # Add special handling for :type a: typename
            if len(args) == 2 and args[0] in _NAMED_TYPE_FIELDS:
                pos = (len(ret.meta), at)
                if desc:
                    by_name = vartypes if args[0] == "vartype" else types
                    by_name.setdefault(_unescape(args[1]), []).append(
                        (_unescape(desc), pos, args[0])
                    )
                else:
                    untyped.append((args[0], _unescape(args[1]), pos))
            elif len(args) in [1, 2] and args[0] in ("rtype", "ytype"):
                name = None if len(args) == 1 else _unescape(args[1])
                yields = args[0] == "ytype"
                last = ret.meta[-1] if ret.meta and after_item else None
                if (
                    name is not None
                    and isinstance(last, DocstringReturns)
                    and last.return_name is None
                    and last.type_name is None
                    and (last.is_generator or not yields)
                ):
                    # A type for a named return value, right after a
                    # return with neither, names that return.
                    last.return_name = name
                    last.type_name = desc or None
                elif not desc:
                    pass  # An empty type field is ignored.
                elif yields:
                    # A yield made of a type alone goes after every field.
                    ytypes.setdefault(name, []).append(
                        (desc, (AFTER_ALL, at), Kind.YIELDS, None)
                    )
                else:
                    # A return made of a type alone goes after every field.
                    rtypes.setdefault(name, []).append(
                        (desc, (AFTER_ALL, at), Kind.RETURNS, None)
                    )
            else:
                spec = table.get(args[0])
                kind = spec.kind if spec else Kind.TEXT
                try:
                    meta = _build_meta(args, desc, kind)
                except ItemError as ex:
                    problems.append(
                        Problem(lines.source_line(at), ex.code, str(ex))
                    )
                    loose_chunks.append(chunk)
                    after_item = False
                    continue
                ret.meta.append(apply(spec, meta))
                after_item = True
                continue
            after_item = False
        loose_chunks.append(meta_chunk[loose_start:])
        if directives:
            ret.meta.extend(meta for _at, meta in directives[next_directive:])

        append_loose(ret, loose_chunks, blank_around=True)

        if untyped:
            # A type field with no type types nothing, but one naming what no
            # other field does still gives an item, so that its name is kept.
            named = {
                meta.arg_name
                for meta in ret.meta
                if isinstance(meta, DocstringParam)
            }
            for field, name, pos in untyped:
                by_name = vartypes if field == "vartype" else types
                if name not in named and name not in by_name:
                    by_name[name] = [("", pos, field)]
        assign_types(ret.meta, types, rtypes, ytypes, vartypes)
        return ParseResult(ret, problems)


_DEFAULT_PARSER = Parser()
_parsers: ParserCache[Parser] = ParserCache()


def parse(
    text: T.Optional[str],
    sections: T.Optional[T.Sequence[SectionSpec]] = None,
) -> Docstring:
    """Parse the ReST-style docstring into its components.

    :param sections: the fields to recognise, instead of the default ones;
        each meta's ``key`` is the name its field is written with
    :returns: parsed docstring
    """
    return _parser(sections).parse(text)


def try_parse(
    text: T.Optional[str],
    sections: T.Optional[T.Sequence[SectionSpec]] = None,
) -> ParseResult:
    """Parse what can be parsed of a ReST-style docstring, and tell what
    cannot, instead of raising.

    :param sections: as for :func:`parse`
    :returns: the docstring, and a problem for each part that cannot be
        read, whose text goes to the long description
    """
    return _parser(sections).try_parse(text)


def _parser(sections: T.Optional[T.Sequence[SectionSpec]]) -> Parser:
    if sections is None:
        return _DEFAULT_PARSER
    return _parsers.get(list(sections), Parser, sections)


def _fits_inline(type_name: T.Optional[str]) -> bool:
    """Tell whether a type can go inside a field name, as in ``:param int a:``.

    A type with a space or a colon in it would read back as more arguments
    or end the field name early, so it needs a ``:type:`` field of its own.
    """
    return not type_name or not _NOT_INLINE.search(type_name)


_PARAM_FIELD_OF_KIND = {Kind.ATTRIBUTE: "attribute"}
_OWN_PARAM_FIELDS = frozenset(PARAM_KEYWORDS | ATTRIBUTE_FIELD_KEYWORDS)


def _attribute_directive(meta: DocstringParam, indent: str) -> str:
    """Compose an attribute as a directive, with its type and value."""
    lines = [f".. attribute:: {meta.arg_name}"]
    type_name = meta.raw_type_name or meta.type_name
    if type_name:
        type_name = type_name.replace("\\", "\\\\")
        lines.append(f"{indent}:type: {type_name}")
    lines.append(f"{indent}:value: {meta.default}")
    if meta.description:
        lines.append("")
        lines.extend(
            indent + line if line else ""
            for line in meta.description.split("\n")
        )
    return "\n".join(lines)


def _type_field(indent: str, head: str, type_name: str) -> str:
    """Compose a type field, whose lines after the first are indented, as
    an unindented line ends it."""
    return f":{head}: " + f"\n{indent}".join(type_name.split("\n"))


# The kind of item each field ReST recognises by default gives.
_KIND_OF_FIELD = {name: spec.kind for name, spec in _DEFAULT_TABLE.items()}


def _own_key(meta: DocstringMeta, default: str) -> str:
    """Return the field name a return or raises was read from, such as
    ``raise``, if ReST reads it as the same kind, or else the default one."""
    key = meta.key
    if key and key != default and _KIND_OF_FIELD.get(key) is meta.kind:
        return key
    return default


def _param_key(meta: DocstringParam) -> str:
    """Return the field name that keeps a param's kind, such as ``key``.

    That is the name it was read from, such as ``arg`` or ``kwarg``, if
    ReST reads it as the same kind.
    """
    key = meta.key
    if key and _KIND_OF_FIELD.get(key) is meta.kind:
        return key
    return field_name(meta, _OWN_PARAM_FIELDS, _PARAM_FIELD_OF_KIND)


def _type_key(meta: DocstringParam) -> str:
    """Return the name of a param's type field: ``vartype`` for one
    written as ``:ivar:``, ``:var:``, ``:cvar:`` or a ``:vartype:`` alone,
    as Sphinx reads it, and ``paramtype`` for a ``:paramtype:`` alone."""
    if meta.key in ATTRIBUTE_FIELD_KEYWORDS or meta.key == "vartype":
        return "vartype"
    return "paramtype" if meta.key == "paramtype" else "type"


def _as_directive(meta: DocstringMeta) -> bool:
    """Whether compose writes a meta as a ``deprecated`` directive."""
    return isinstance(meta, DocstringDeprecated) and (
        not meta.description or meta.key in (None, "deprecation")
    )


class ReturnTypeStyle(enum.Enum):
    """Where compose writes the type of a return or a yield."""

    #: In a type field after the return field, as in ``:returns: text``
    #: and ``:rtype: int``, which Sphinx reads.
    FIELD = 1
    #: In the head of the return field, as in ``:returns int: text``,
    #: where it fits; Sphinx rejects this head.
    INLINE = 2


def compose(
    docstring: Docstring,
    rendering_style: RenderingStyle = RenderingStyle.COMPACT,
    indent: str = "    ",
    *,
    return_type_style: ReturnTypeStyle = ReturnTypeStyle.FIELD,
) -> str:
    """Render a parsed docstring into docstring text.

    :param docstring: parsed docstring representation
    :param rendering_style: the style to render docstrings
    :param indent: the characters used as indentation in the docstring string
    :param return_type_style: where to write the type of a return or a
        yield; :attr:`ReturnTypeStyle.INLINE` writes it in the head of
        the return field, except in the expanded rendering, for a named
        return, or for a type that does not fit there
    :returns: docstring text
    """

    # A quoted annotation is not evaluated on every call.
    def process_desc(desc: "T.Optional[str]") -> str:
        if not desc:
            return ""

        # Continuation lines are indented, so that one starting with a colon
        # is not read back as a field of its own.
        (first, *rest) = desc.split("\n")
        rest = [indent + line if line else "" for line in rest]
        if rendering_style == RenderingStyle.EXPANDED or (
            continuation_indented(desc)
        ):
            return "\n".join(["\n" + indent + first] + rest)
        return "\n".join([" " + first] + rest)

    # Most docstrings have no deprecation, so only look for one to write
    # as a directive when the first or last meta is one.
    metas = docstring.meta
    first = type(metas[0]) is DocstringDeprecated if metas else False
    last = type(metas[-1]) is DocstringDeprecated if metas else False
    top = None
    if first and _as_directive(metas[0]):
        top = leading_deprecation(docstring)
    parts = (
        description_with_deprecation(docstring, top, indent)
        if top is not None
        else description_lines(docstring)
    )
    long_description = docstring.long_description

    for meta in docstring.meta:
        if meta is top:
            continue
        if isinstance(meta, DocstringParam):
            name = _escape(meta.arg_name)
            type_name = written_type(meta)
            if type_name is None and meta.type_name:
                type_name = (
                    f"{meta.type_name}?"
                    if meta.is_optional
                    else meta.type_name
                )
            if (
                meta.kind is Kind.ATTRIBUTE
                and meta.default is not None
                and param_spec(type_name, meta.description).default
                != meta.default
            ):
                # Only the directive gives an attribute a default of its
                # own, as its value.
                parts.append(_attribute_directive(meta, indent))
                continue
            if type_name:
                # Parsing a parameter type removes one layer of ReST escapes.
                type_name = type_name.replace("\\", "\\\\")
            if meta.description is None and (
                meta.key in _NAMED_TYPE_FIELDS
                or (type_name and meta.key is None)
            ):
                # A type field alone, which reads back as a param, or an
                # attribute, with no description, even with no type. A
                # field of its own kind, such as ``:param int x:``, also
                # has none.
                head = f"{_type_key(meta)} {name}"
                parts.append(
                    _type_field(indent, head, type_name)
                    if type_name
                    else f":{head}:"
                )
            elif rendering_style == RenderingStyle.EXPANDED or not (
                _fits_inline(type_name)
            ):
                text = f":{_param_key(meta)} {name}:"
                text += process_desc(meta.description)
                parts.append(text)
                if type_name:
                    parts.append(
                        _type_field(
                            indent,
                            f"{_type_key(meta)} {name}",
                            type_name,
                        )
                    )
            else:
                type_text = f" {type_name} " if type_name else " "
                text = f":{_param_key(meta)}{type_text}{name}:"
                text += process_desc(meta.description)
                parts.append(text)
        elif isinstance(meta, DocstringReturns):
            key = _own_key(meta, "yields" if meta.is_generator else "returns")
            type_key = "ytype" if meta.is_generator else "rtype"
            if meta.return_name:
                type_key += f" {_escape(meta.return_name)}"

            if (
                meta.description is None
                and meta.type_name
                and not (
                    docstring.style == DocstringStyle.REST
                    and _KIND_OF_FIELD.get(meta.key or "") is meta.kind
                )
            ):
                # A type field alone, which reads back as a return with no
                # description. One read from an empty return field, as
                # PyCharm's stubs write, keeps the field, as below.
                parts.append(_type_field(indent, type_key, meta.type_name))
            elif (
                return_type_style is ReturnTypeStyle.INLINE
                and rendering_style != RenderingStyle.EXPANDED
                and not meta.return_name
                and _fits_inline(meta.type_name)
            ):
                type_text = f" {meta.type_name}" if meta.type_name else ""
                text = f":{key}{type_text}:"
                parts.append(text + process_desc(meta.description))
            else:
                # Sphinx's return field takes no argument, so the type goes
                # in a type field after it, which also names the return.
                parts.append(f":{key}:" + process_desc(meta.description))
                if meta.type_name:
                    parts.append(_type_field(indent, type_key, meta.type_name))
                elif meta.return_name:
                    parts.append(f":{type_key}:")
        elif isinstance(meta, DocstringRaises):
            type_text = f" {meta.type_name}" if meta.type_name else ""
            key = _own_key(meta, "raises")
            text = f":{key}{type_text}:" + process_desc(meta.description)
            parts.append(text)
        elif _as_directive(meta):
            # A field would read a version alone as the description, no
            # description as an empty one, and lose the indents of the
            # lines after its first. Blank lines around the directive read
            # back as one after the descriptions, unless one is before it.
            blank = not parts or not parts[-1]
            parts.append(deprecation_lines(meta, indent))
            if blank:
                parts.append("")
        elif isinstance(meta, DocstringDeprecated) and meta.version:
            # The version starts the description, on the same line.
            desc = meta.version
            if meta.description:
                desc += " " + meta.description
            parts.append(f":{meta.key or 'deprecated'}:" + process_desc(desc))
        else:
            text = f":{field_text(meta)}:" + process_desc(
                field_description(meta)
            )
            parts.append(text)
    if last and _as_directive(docstring.meta[-1]) and not parts[-1]:
        parts.pop()
    text = "\n".join(parts)
    # Every field starts a line of its own, unindented, so only a lone
    # one, or an indented long description with no field after it, can
    # have all the other lines indented.
    if docstring.meta:
        # A directive on the first line is dedented with its body.
        if len(parts) > 1 or (first and _as_directive(docstring.meta[0])):
            return text
    elif not (long_description and long_description[0].isspace()):
        return text
    return start_on_new_line(text)
