Behavior
========

What docstring_parser promises about its output, and what it does not.
The case files under `docstring_parser/tests/cases` pin the exact output
for each style; this page states the rules they follow. Each example runs
as a test.

```python
>>> from docstring_parser import ParseError, compose, parse, try_parse
```

# Promised

## Styles are named by strings

`DocstringStyle` members equal their names, so `"google"` works wherever
`DocstringStyle.GOOGLE` does. The default style, `auto`, picks the style
that reads the most.

```python
>>> from docstring_parser import DocstringStyle
>>> DocstringStyle.GOOGLE == "google"
True
>>> parse(":param x: The x.", "rest").style
<DocstringStyle.REST: 'rest'>
```

## `parse` raises `ParseError` alone; `try_parse` does not raise

`parse` raises `ParseError`, and no other exception, on text it cannot
read. `try_parse` returns what it could read together with a list of
problems. Text it could not read is kept in the long description, not
dropped. `ParseError.problems` holds the same list.

```python
>>> result = try_parse("Short.\n\nArgs:\n    x (int) the x.\n    y: Y.", "google")
>>> [p.arg_name for p in result.docstring.params]
['y']
>>> result.docstring.long_description
'x (int) the x.'
>>> [(p.line, p.code) for p in result.problems]
[(4, 'missing-colon')]
>>> try:
...     parse("Short.\n\nArgs:\n    x (int) the x.", "google")
... except ParseError as ex:
...     [p.code for p in ex.problems]
['missing-colon']
```

With the `auto` style, `parse` picks among the styles that raise nothing,
even if they find no items. `try_parse` picks the style that finds the
most, so it can keep items that `parse` leaves in the text, and report
problems where `parse` does not raise. When it reports none, both return
the same.

```python
>>> text = "Short.\n\nArgs:\n    x (int) the x.\n    y: Y."
>>> parse(text).params
[]
>>> [p.arg_name for p in try_parse(text).docstring.params]
['y']
```

A problem's `line` counts from 1 in the docstring as written. Its `code`
stays the same between releases; its `message` may change. The codes are
listed [below](#problem-codes).

## Every item has a `kind` and a `key`

`kind` is what an item documents, as a `Kind`, the same in every style.
`key` is the field or section key it was written with. Two items of the
same kind can have different keys.

```python
>>> doc = parse(":param x: The x.\n:keyword y: The y.\n:ivar z: The z.", "rest")
>>> [(m.kind.name, m.key) for m in doc.meta]
[('PARAM', 'param'), ('KEYWORD', 'keyword'), ('ATTRIBUTE', 'ivar')]
```

## The lists on `Docstring` are views of `meta` by kind

`meta` holds every item in the order written. `params` holds params and
keywords but not attributes, which are in `attrs`. `returns` and
`many_returns` hold returns, and `yields` and `many_yields` hold yields.

```python
>>> doc = parse("Do it.\n\nArgs:\n    x: The x.\n\nAttributes:\n    a: The a.\n\nYields:\n    int: A number.", "google")
>>> [p.arg_name for p in doc.params], [a.arg_name for a in doc.attrs]
(['x'], ['a'])
>>> doc.returns is None, doc.yields.type_name
(True, 'int')
```

`params_by_name`, `attrs_by_name` and `raises_by_type` map a name to its
first item, when a name is given twice.

```python
>>> parse(":param x: One.\n:param x: Two.", "rest").params_by_name["x"].description
'One.'
```

## Missing text is `None`, never `""`

An item with no description, type or default has `None` there. A parsed
param's `is_optional` is always a bool.

```python
>>> param = parse(":param x:", "rest").params[0]
>>> param.description, param.type_name, param.is_optional
(None, None, False)
```

## The summary is the first paragraph

`short_description` is the whole first paragraph, however many lines it
has. The rest of the text before the first item is `long_description`.

```python
>>> doc = parse("First line\nsecond line.\n\nMore.", "google")
>>> doc.short_description, doc.long_description
('First line\nsecond line.', 'More.')
```

## Names are unescaped

A backslash that escapes a character in a name, as in `class\_` or
`\*args`, is removed.

```python
>>> parse(":param class\\_: The class.", "rest").params[0].arg_name
'class_'
```

## Line endings and indentation do not matter

`\r\n` and `\r` read as `\n`. A docstring is dedented the same way on
every Python version, whether its first line is indented or not.

```python
>>> parse("Short.\r\n\r\n    :param x: The x.", "rest").params[0].arg_name
'x'
```

## Composing reads back the same

A docstring parsed with no problems composes, in its own style and any
`RenderingStyle`, to text that parses back to an equal docstring. A few
inputs are known not to, and are listed in the tests.

```python
>>> text = "Sum.\n\nArgs:\n    x (int): The x.\n\nReturns:\n    int: The sum."
>>> doc = parse(text, "google")
>>> again = parse(compose(doc, "google"), "google")
>>> repr(again.meta) == repr(doc.meta)
True
```

# Not promised

These may change in any release:

- The text of a problem's `message` and of `ParseError`'s message.
- The exact layout `compose` writes: blank lines, line breaks and which
  field form it picks, as long as it reads back the same.
- Which style `auto` picks for a docstring that reads the same in several,
  such as one with no fields or sections.
- What a docstring composed in another style than it was read in keeps.
  Converting is best effort: a style may have no way to write an item.
- `repr()` of the classes, and `raw_type_name`, `extra` and the
  `blank_after_*` flags, which record how the text was laid out.
- Names starting with `_`, and module attributes not in `__all__`.

# Problem codes

Every code `try_parse` can return, by style:

| Code | Style | Meaning |
| --- | --- | --- |
| `bad-field` | ReST, Epydoc | A field whose head cannot be read, such as one with no colon after it |
| `wrong-arguments` | ReST, Epydoc | A field with too many or too few words in its head |
| `mixed-returns-and-yields` | Epydoc | Both `@return` and `@yield` fields in one docstring |
| `missing-colon` | Google | An item with no colon after its head, in a section of several items |
| `missing-name` | Google | A section of params that holds text and no named item |
| `no-items` | Google | A section whose items cannot be told apart by their indent, such as an empty one |
| `bad-underline` | Numpydoc | A section title whose underline is too short; the section is still read |

```python
>>> from docstring_parser.sections import Kind, Layout, SectionSpec, default_sections
>>> def codes(text, style, **kwargs):
...     return [p.code for p in try_parse(text, style, **kwargs).problems]
>>> codes("Short.\n\n:param x The x.", "rest")
['bad-field']
>>> codes("Short.\n\n:param a b c d: The x.", "rest")
['wrong-arguments']
>>> codes("Short.\n\n@return: A.\n@yield: B.", "epydoc")
['mixed-returns-and-yields']
>>> codes("Short.\n\nArgs:\n    x the x.", "google")
['missing-colon']
>>> block = SectionSpec("Inputs", Kind.PARAM, layout=Layout.BLOCK)
>>> codes("Short.\n\nInputs:\n    Some text.", "google", sections=[*default_sections("google"), block])
['missing-name']
>>> codes("Short.\n\nArgs:\n", "google")
['no-items']
>>> codes("Short.\n\nParameters\n-\nx\n    The x.", "numpydoc")
['bad-underline']
```
