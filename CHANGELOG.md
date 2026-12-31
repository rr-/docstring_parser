# Unreleased

- General: **Breaking:** Remove `DocstringMeta.args`; use the new `key`, `name` and `kind`
- General: **Breaking:** Read the `common` keyword sets once on import; pass `sections` instead
- General: **Breaking:** Make `DocstringStyle` values the style names, such as `"google"`
- General: **Breaking:** Move attributes from `Docstring.params` to the new `Docstring.attrs`
- General: **Breaking:** Move yields from `returns` and `many_returns` to `yields` and `many_yields`
- General: **Breaking:** Make a parsed param's `is_optional` always a bool
- General: **Breaking:** Give an item with no description `None`, never `""`
- General: **Breaking:** Read the whole first paragraph as the short description
- Google, Numpydoc: **Breaking:** Remove customising by overriding internals; use `SectionSpec` instead
- Google, Numpydoc: **Breaking:** Split examples as doctest does, into `description` and `snippet`
- Google, Numpydoc: **Breaking:** Move `Methods` sections from text items to the new `Docstring.methods`, one per method
- General: Parse `\r\n` and `\r` line endings the same as `\n`
- General: Dedent docstrings and their items the same on every Python version
- General: Strip leading spaces from the short description
- General: Quote at most 60 characters of the text a `ParseError` points at
- General: Auto-detect docstrings with no fields or sections about 47% faster
- General: Raise `ValueError`, not `KeyError`, from `compose()` when no style is known
- General: Stop `combine_docstrings` from taking a same-named attribute as a param
- General: Apply every `exclude` type in `combine_docstrings`, params too, on each use (thanks to @Aschenbath)
- General: Leave nested class attributes out of `parse_from_object()` (thanks to @Aschenbath)
- General: Read attribute docs in `parse_from_object()` from a class holding a less indented string (thanks to @1AbdullahButt)
- General: Prefer the wrapper's params in `combine_docstrings`, then the rightmost source's (thanks to @Aschenbath)
- General: Keep `*args` and `**kwargs` documented in `combine_docstrings` (thanks to @Aschenbath)
- General: Keep documented attributes in `combine_docstrings` (thanks to @1AbdullahButt)
- General: Keep documented received values in `combine_docstrings` (thanks to @youdie006)
- General: Give every meta a `kind` that tells what it documents
- General: Compose items by `kind`, so hand-made metas may need `kind=`
- General: Add `docstring_parser.sections`, whose `SectionSpec` declares sections for any style
- General: Add `SectionSpec(bare=True)` for a title with no colon or underline
- General: Add `SectionSpec(parse_item=...)` to change or replace each parsed item
- General: Add a `Parser` to each style module and `auto`, taking `sections` once
- General: Keep `GoogleParser` and `NumpydocParser` as aliases of the new parsers
- General: Accept a style name, such as `"google"`, or a parser in `parse()` and `compose()`
- General: Add `try_parse()`, which returns the docstring and its problems instead of raising
- General: In auto mode, make `try_parse()` keep the style that finds the most items, even with problems (thanks to @mauvilsa)
- General: Add `params_by_name`, `attrs_by_name` and `raises_by_type`, read-only lookups where a repeated name maps to its first item
- General: Give `ParseError` all the docstring's `problems` and the partial `result`
- General: Show only the fields that are set in a docstring's or meta's `repr()`
- General: Read optional marks and defaults in types by one rule in every style
- General: Keep escaped quotes in parameter types when splitting off optional marks and defaults (thanks to @anticipate218)
- General: Take a default stated in a param's description, and make the param optional
- General: Keep a default with a signed exponent, such as `1e-5`, whole when read from a description (thanks to @lw-liuwang)
- General: Stop reading a word of a sentence as a default, as in `Defaults to the` at the end of a line or `the default is used` (thanks to @noegng)
- General: Stop reading part of a number or name as a default, as in `Defaults to 0.5 seconds` (thanks to @tm-droid)
- General: Stop reading `given`, `passed`, `provided` or `specified` after `default is` as a default, as in `if no default is given` (thanks to @conorbronsdon)
- General: Read marks in parentheses in a type, as in `int, optional (default=3)` (thanks to @tm-droid)
- General: Keep the backticks around a part of a default in a type, as in `` default: :rc:`image.cmap` `` (thanks to @conorbronsdon)
- General: Keep commas inside backticks when reading a default in a type, as in `` str, default `,` `` (thanks to @MumuTW)
- General: Add `raw_type_name` to params, the type as written
- General: Keep class attributes named like a param in `parse_from_object()`
- General: Handle built-ins and a non-string `__doc__` in `parse_from_object()` without raising
- General: Keep the long description's first-line indent, so indented blocks keep their shape
- General: Treat a line of only a tab or form feed at either end as blank
- General: Compose a param's type as written, such as `int, optional`
- General: Compose docstrings so they parse back the same
- Google, Numpydoc, Epydoc: Compose blank lines inside an item's description with no indent on them
- General: Unescape names in every style, such as `\*\*kwargs` or `class\_`
- General: Make each run of whitespace in a type one space
- General: Clean attribute docstrings in `parse_from_object()` as other docstrings
- General: Add `BEHAVIOR.md`, on what the output promises, and `MIGRATING.md`, on each breaking change
- General: Combine raises, warns and text sections separately in `combine_docstrings()`, so that one no longer replaces another (thanks to @Kelpy2004)
- General: Stop the Python 3.15 deprecation warning from `os.path.commonprefix` (thanks to @mohamedjijakli)
- ReST: Stop the last field from absorbing text after the field list (thanks to @apoorvdarshan)
- ReST: Raise `ParseError`, not `IndexError`, for a field with no name
- ReST: Indent compact continuation lines so a leading role isn't read as a field
- ReST: Compose a type such as `float or tuple` so it parses back
- ReST: End a `:type:` or `:rtype:` field at the next unindented line
- ReST: Keep blank lines and relative indents in field descriptions
- ReST: Keep `:type x:` and `:rtype name:` fields that describe nothing else
- ReST: Read `:ivar:`, `:var:` and `:cvar:` as attributes typed by `:vartype:`
- ReST: Read `:paramtype x:` as `:type x:`, as Sphinx does (thanks to @leninworld)
- ReST: Read an empty `:type x:` as no type
- ReST: Compose and read a return's name through `:rtype name:`
- ReST: Read and compose `:ytype:` as the type of the yields
- ReST: Parse `.. attribute::` directives, with `:type:` and `:value:`, as attributes
- ReST: Read types with spaces in field heads, such as `:param int or None x:`
- ReST: Read a line starting with a role, such as `:meth:`, as text
- ReST: Keep every line of a `:deprecated:` field that starts with a version
- ReST: Keep a type field for a param or return that already has a type
- ReST: Compose type fields, field names, versions and attribute values that read back
- ReST: Compose raises as `:raises ValueError:`, with no space before the colon (thanks to @RavSinghChandan)
- ReST: Read `:param \*\*kwargs:` as `**kwargs`, and escape names on compose
- ReST: Unescape types and `.. attribute::` names, and escape a trailing `_`
- ReST: Read `:key:` as a param, and `:kwarg:` and `:kwparam:` as keywords
- ReST: Compose `:kwarg:` and `:kwparam:` as they were, not as `:param:` (thanks to @leninworld)
- ReST: Ignore an empty `:rtype:` or `:ytype:` instead of giving an empty type
- ReST: Compose an empty `:return:` field typed by `:rtype:` instead of dropping it
- ReST: Compose a return's type as `:rtype:` or `:ytype:`, not in the head of `:returns:`, which Sphinx rejects; `rest.compose(..., return_type_style=ReturnTypeStyle.INLINE)` keeps the old form
- ReST: Parse short docstrings with no fields about 15–30% faster (thanks to @g4lb)
- ReST: Read a line of only `::`, which opens a literal block, as text, not as a field with no name (thanks to @FullerPing)
- ReST, Epydoc: Keep the indents of a field's description that starts on the line below its head, such as those of a code block (thanks to @ardazeybek-dev)
- Google: Parse union return and yield types such as `dict[str, int] | None` (thanks to @binggao1230)
- Google: Parse param types without slow regex backtracking (thanks to @akshitkhokhani)
- Google: Parse docstrings that open with a section title (thanks to @HardMax71)
- Google: Compose an untyped return without a colon that grew each round trip
- Google: Keep relative indents and blank lines in descriptions
- Google: Parse param types wrapped over three or more lines
- Google: Join wrapped item heads with spaces instead of gluing words together
- Google: End a param's type at its matching parenthesis
- Google: Ignore brackets in quoted subscript values such as `Literal["):"]` (thanks to @Boulea7)
- Google: Keep every section when a title appears twice
- Google: Keep the words after a param's type, as in `x (int) more:`, as `extra`
- Google: Keep text after a section in the long description
- Google: Read a type-only or prose `Raises:` item instead of raising `ParseError`
- Google: Compose blank lines in sections such as Examples without trailing spaces
- Google: Strip every space between an item's colon and its description
- Google: Compose sections in the items' order, one per return
- Google: Make a param optional when its type says `(optional)` or a default
- Google: Read bare param names, unindented wrapped lines and colons in types
- Google: Read a short return type, such as `list of str:`, as the type
- Google: Read a `Returns:` description that starts with a URL as text (thanks to @FullerPing)
- Google: Read a return's `name (type): text` head as its name and type
- Google: Drop spaces before an item's colon, as in `x : text`
- Google: Read docblockr items, as in `x {int} -- text` and `int -- text`
- Google: Keep a Sphinx role whole in a `Raises:` item, as in
  `:class:\`KeyError\`: text` (thanks to @FullerPing)
- Google: Do not read a URL at the start of a `Raises:` or `Warns:` item as a type (thanks to @vvvspec)
- Google: Read a return type written with Sphinx roles, as in ``:class:`Foo`: text`` or ``list of :class:`Foo`: text`` (thanks to @tm-droid)
- Google: Read a return type wrapped in backticks, such as `` `dict[str, Any]` `` (thanks to @leninworld)
- Google: Keep lines indented below the first line of a section such as `Examples` or `Note` (thanks to @menttii)
- Google: Read a title in another case right after a section, as in `Keyword args:` below `Args:` (thanks to @tokenlesss)
- Google: Read params written as a list, as in `- x (int): text`, without the marker in the name (thanks to @Ibrahem-al)
- Google: Keep a line holding only `:` as text when every section is bare (thanks to @Writepro)
- Numpydoc: Fix the type hint of `NumpydocParser`'s `sections` argument
- Numpydoc: Compose sections such as See Also with their own titles
- Numpydoc: Stop adding a blank line each round trip without a long description
- Numpydoc: End a section at an unknown underlined heading, kept as titled text
- Numpydoc: Stop ending a composed docstring with a blank line
- Numpydoc: Compose a blank line after the deprecation block, without trailing spaces
- Numpydoc: End a deprecation directive at its indented body
- Numpydoc: Parse examples sections in linear time instead of quadratic
- Numpydoc: Compose an untyped optional param as `x : optional`, which reads back
- Numpydoc: Rebuild the default parser when a `DEFAULT_SECTIONS` title changes in place
- Numpydoc: Compose raises written as ReST's `:raise:` or `:except:` instead of dropping them
- Numpydoc: Keep indented text before a section's first item in the long description
- Numpydoc: Read the items of a section indented as a whole, from its first item on, instead of moving them to the long description (thanks to @ardazeybek-dev)
- Numpydoc: Split a `Raises` or `Warns` head such as `ValueError : if bad.` after its type
- Numpydoc: Compose sections and deprecations in the items' order
- Numpydoc: Accept a title underline of `-` or `=` signs, at least 3 by default
- Numpydoc: Report a short underline as `bad-underline`; set `min_underline` or `exact_underline`
- Numpydoc: Keep text before a section's first item apart from the summary when read back
- Numpydoc: Keep a return type that starts with a role, such as ``:class:`int` ``, whole
- Numpydoc: Read `x :`, with nothing after the colon, as no type instead of an empty one (thanks to @mdemrc)
- Numpydoc: Keep a return type with a colon inside backticks or brackets, such as `dict of {str: int}`, whole (thanks to @JACKAUSTN)
- Numpydoc: Compose a text-only example and the next one in separate sections, so they read back as two (thanks to @leninworld)
- Epydoc: Match fields only at line starts, and stop hanging on colonless headers (thanks to @akshitkhokhani)
- Epydoc: Take a param's key and kind from its own field, not an earlier `@type`
- Epydoc: Give a name described by two fields an item for each
- Epydoc: Find a param's default in its description when `@type` comes first
- Epydoc: Take a return's key from `@return` or `@yield`, not an earlier `@rtype`
- Epydoc: Read Epydoc's synonym field names, such as `@raises`, `@arg` and `@kwarg`
- Epydoc: Keep the indent of a field's first continuation line
- Epydoc: Compose type fields and field names, such as `@arg`, that read back
- Epydoc: Read `@deprecated` as a deprecation, and compose it with its version
- Epydoc: Keep blank lines in a field's description
- Epydoc: Read an empty `@type x:` as no type, and ignore an empty `@rtype:` or `@ytype:`, instead of giving an empty type (thanks to @mdemrc)
- Epydoc: Read fields with a dotted name, such as `@raise urllib.error.HTTPError:` (thanks to @Kelpy2004)
- Epydoc: Compose the type of a return or yield without a description as `@rtype:` or `@ytype:` (thanks to @Kelpy2004)
- Epydoc: Keep an empty `@param` or `@ivar` field that has a type (thanks to @Kelpy2004)
- Epydoc: Ignore empty type fields when checking for mixed returns and yields (thanks to @labudoge)
- ReST, Numpydoc: Read text after the fields as the description when there is none
- ReST, Epydoc: Compose each param with its kind's field, such as `:keyword:` or `@ivar`
- ReST, Epydoc: Give each of a name's repeated type fields to its next item
- ReST, Epydoc: Keep type fields that no item takes in the order written (thanks to @Chorispora)
- ReST, Epydoc: Keep the snippets of examples from other styles when composing (thanks to @leoschifrin)
- Google, Numpydoc: Reuse the default parser between `parse()` calls, about 30–50% faster
- Google, Numpydoc: Compose params of every kind instead of dropping those without a section
- Google, Numpydoc: Compose ReST's `:ivar:` and Epydoc's `@ivar` fields as attributes
- Google, Numpydoc: Match custom section titles literally, so `?`, `+` or `(` work
- Google, Numpydoc: Match section titles in any case, such as `ARGS:`
- Google, Numpydoc: Read napoleon's other sections, such as `Keyword Args` and `Todo` (thanks to @BrianPugh)
- Google, Numpydoc: Give each name in `x, y : int` its own param
- Google, Numpydoc: Give each name its own param when names are not ASCII, as in `α, β : float` (thanks to @yqia03)
- Google, Numpydoc: Read `...` as a name, as in `arg1, arg2, ...`

# 0.18 (2026-04-14)

- General: Allow `parse()` to work with missing `__doc__` (thanks to @jamesbraza)
- General: Officially support Python 3.14 (thanks to @mauvilsa)
- General: Exclude `docstring_parser.tests` from built wheels (thanks to @gvalkov)
- Epydoc: Add missing attribute parsing, which includes the "@ivar", "@cvar" and "@var" syntax (thanks to @Masara)
- Numpydoc: Add support for defaults in type declarations and improve compose behavior (thanks to @jwlodek)

# 0.17 (2025-07-21)

- General: Replace poetry with hatchling (thanks to @LecrisUT)
- General: Drop support for Python 3.6 and 3.7 (thanks to @LecrisUT)
- General: Officially support Python 3.13 (thanks to @mauvilsa)
- General: Publish packages to PyPI with digital attestations (thanks to @mauvilsa)
- Google: Fix multi-line parameter definitions (thanks to @coolbeevip)
- Attrdoc: Remove use of deprecated ast classes (thanks to @fedepell)

# 0.16 (2024-03-15)

- Parser: add a new property, `description`, that combines short and long
  descriptions into a single string (thanks to @pR0Ps)
- General: support Python 3.12 (thanks to @mauvilsa)

# 0.15 (2022-09-05)

- Parser: add a new function, `parse_from_object`, that supports scattered
  docstrings (thanks to @mauvilsa)

# 0.14.1 (2022-04-27)

- Parser: fix autodetection (regression from 0.14)

# 0.14 (2022-04-25)

- Numpydoc: Improved support for Example / Examples section

# 0.13 (2021-11-17)

- Google: Added support for Example / Examples section (thanks to @yewentao)
- Google: Read and compose `.. deprecated::` directives with their version

# 0.12 (2021-10-15)

- General: Added support for lone `:rtype:` meta information (thanks to @abergou)

# 0.11 (2021-09-30)

- General: Started tracking changes
- General: Added ability to combine function docstrings (thanks to @abergou)
- ReST: Added support for `:type:` and `:rtype:` (thanks to @abergou)
- ReST: Read and compose `.. deprecated::` directives with their version
