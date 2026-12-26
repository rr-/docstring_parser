Migrating from 0.18
===================

Each breaking change of the coming release, with what to write instead.
[BEHAVIOR.md](BEHAVIOR.md) states the rules the new output follows. Each
example runs as a test.

```python
>>> from docstring_parser import DocstringStyle, parse
```

## Attributes are in `attrs`, not `params`

Attributes moved from `params` to the new `attrs` in 1.0, with `kind`
`ATTRIBUTE`. Code that reads only `params` silently drops them, with no
error: a CLI tool such as tyro that takes option help from `params` loses
the help text of every option documented as an attribute.

These moved from `params` to `attrs`:

- items of Google and Numpydoc `Attributes` sections;
- Epydoc `@ivar`, `@cvar` and `@var` fields;
- attribute docstrings, the string literal right after a field, found by
  `parse_from_object`.

ReST `:ivar:`, `:var:` and `:cvar:` fields were not read as attributes in
0.18, so they are new in `attrs` rather than moved.

To read params and attributes together on both 0.18 and 1.0, add `attrs`
when it is there. 0.18 has no `attrs`, and its `params` already holds the
attributes.

```python
>>> doc = parse("Do it.\n\nAttributes:\n    a: The a.", "google")
>>> # Before: [p.arg_name for p in doc.params] == ['a']
>>> doc.params, [a.arg_name for a in doc.attrs]
([], ['a'])
>>> [p.arg_name for p in doc.params + getattr(doc, "attrs", [])]
['a']
```

## `DocstringMeta.args` is gone

`args` was the field's words as a list, such as `['param', 'int', 'x']`.
Use `key` for the field or section it was written with, `kind` for what it
documents, and the item's own fields, such as `arg_name` and `type_name`.
A text item keeps the words after its key in `name`.

```python
>>> # Before: meta.args == ['param', 'int', 'x']
>>> meta = parse(":param int x: The x.", "rest").meta[0]
>>> meta.kind.name, meta.key, meta.type_name, meta.arg_name
('PARAM', 'param', 'int', 'x')
>>> note = parse(":note x: Text.", "rest").meta[0]
>>> note.key, note.name
('note', 'x')
```

## The `common` keyword sets are read once, on import

Adding to `common.PARAM_KEYWORDS` and the other keyword sets used to change
what the next `parse` read. They are read when the parsers are imported, so
changing them later has no effect. Declare the extra field or section with
a `SectionSpec` and pass it as `sections`.

```python
>>> # Before: common.PARAM_KEYWORDS.add("input")
>>> from docstring_parser.sections import Kind, SectionSpec, default_sections
>>> sections = [*default_sections("rest"), SectionSpec("input", Kind.PARAM)]
>>> parse(":input x: The x.", "rest", sections=sections).params[0].arg_name
'x'
```

## `DocstringStyle` values are the style names

They were numbers. A style can now be given by name anywhere one is taken.

```python
>>> # Before: DocstringStyle.GOOGLE.value == 2
>>> DocstringStyle.GOOGLE.value
'google'
>>> parse("Short.", "google").style is DocstringStyle.GOOGLE
True
```

## Yields are in `yields`, not `returns`

Yields were in `returns` and `many_returns`, told apart by `is_generator`.
They are in the new `yields` and `many_yields`.

```python
>>> doc = parse("Do it.\n\nYields:\n    int: A number.", "google")
>>> # Before: doc.returns.type_name == 'int'
>>> doc.returns is None, doc.yields.type_name
(True, 'int')
```

## A parsed param's `is_optional` is always a bool

It was `None` when the docstring did not say, and is `False` now.

```python
>>> # Before: None
>>> parse(":param x: The x.", "rest").params[0].is_optional
False
```

## An item with no description has `None`, never `""`

Check for `None`, or for a false value, instead of `""`.

```python
>>> # Before: ''
>>> parse(":param x:", "rest").params[0].description is None
True
```

## The short description is the whole first paragraph

It was the first line only, and the rest of the paragraph started the long
description.

```python
>>> doc = parse("First line\nsecond line.\n\nMore.", "google")
>>> # Before: ('First line', 'second line.\n\nMore.')
>>> doc.short_description, doc.long_description
('First line\nsecond line.', 'More.')
```

## Customising Google and Numpydoc by overriding internals is gone

Declare sections with `SectionSpec`, as the README's
[Custom sections](README.md#custom-sections) shows. The attributes and
methods overriding used are gone or private now, and may change in any
release:

| Instead of | Use |
| --- | --- |
| overriding `GoogleParser._setup` to set `titles_re` | `SectionSpec` titles, with `bare=True` for titles with no colon |
| overriding `numpydoc.Section.title_pattern` | `SectionSpec` titles, with `bare=True` for titles with no underline |
| replacing `numpydoc.KV_REGEX` | `parse_item` |
| overriding `GoogleParser._build_meta`, `numpydoc.Section.parse` or `numpydoc._KVSection._parse_item` | `parse_item` |
| changing `google.DEFAULT_SECTIONS` or `numpydoc.DEFAULT_SECTIONS` | passing `sections` |

```python
>>> from docstring_parser import google
>>> parser = google.Parser([*default_sections("google"), SectionSpec("Inputs", Kind.PARAM)])
>>> parser.parse("Short.\n\nInputs:\n    x: The x.").params[0].arg_name
'x'
```

## Examples are split into `description` and `snippet`

An example's code and its output were in `description` with the text
around them. As doctest reads them, the text before the code is
`description` and the `>>>` lines with their output are `snippet`, one
`DocstringExample` per snippet.

```python
>>> doc = parse("Sum.\n\nExamples:\n    Add them:\n\n    >>> 1 + 1\n    2", "google")
>>> # Before: description == 'Add them:\n\n>>> 1 + 1\n2'
>>> doc.examples[0].description, doc.examples[0].snippet
('Add them:', '>>> 1 + 1\n2')
```

## `Methods` sections are in `Docstring.methods`

0.18 did not read a `Methods` section's items; development versions after
it kept the section as one text item. Each method is now a
`DocstringMethod` in `methods`, with the name or signature as written in
`name`.

```python
>>> doc = parse("Sum.\n\nMethods:\n    run(): Run it.\n    stop(): Stop it.", "google")
>>> [(m.name, m.description) for m in doc.methods]
[('run()', 'Run it.'), ('stop()', 'Stop it.')]
```
