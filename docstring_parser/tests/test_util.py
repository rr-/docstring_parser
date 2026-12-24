"""Test for utility functions."""

import pytest

from docstring_parser import parse
from docstring_parser.common import DocstringParam, DocstringReturns, Kind
from docstring_parser.util import combine_docstrings


def test_combine_docstrings() -> None:
    """Test combine_docstrings wrapper."""

    def fun1(arg_a, arg_b, arg_c, arg_d):
        """short_description: fun1

        :param arg_a: fun1
        :param arg_b: fun1
        :return: fun1
        """
        assert arg_a and arg_b and arg_c and arg_d

    def fun2(arg_b, arg_c, arg_d, arg_e):
        """short_description: fun2

        long_description: fun2

        :param arg_b: fun2
        :param arg_c: fun2
        :param arg_e: fun2
        """
        assert arg_b and arg_c and arg_d and arg_e

    @combine_docstrings(fun1, fun2)
    def decorated1(arg_a, arg_b, arg_c, arg_d, arg_e, arg_f):
        """
        :param arg_e: decorated
        :param arg_f: decorated
        """
        assert arg_a and arg_b and arg_c and arg_d and arg_e and arg_f

    assert decorated1.__doc__ == (
        "short_description: fun2\n"
        "\n"
        "long_description: fun2\n"
        "\n"
        ":param arg_a: fun1\n"
        ":param arg_b: fun2\n"
        ":param arg_c: fun2\n"
        ":param arg_e: decorated\n"
        ":param arg_f: decorated\n"
        ":return: fun1"
    )

    @combine_docstrings(fun1, fun2, exclude=[DocstringReturns])
    def decorated2(arg_a, arg_b, arg_c, arg_d, arg_e, arg_f):
        assert arg_a and arg_b and arg_c and arg_d and arg_e and arg_f

    assert decorated2.__doc__ == (
        "short_description: fun2\n"
        "\n"
        "long_description: fun2\n"
        "\n"
        ":param arg_a: fun1\n"
        ":param arg_b: fun2\n"
        ":param arg_c: fun2\n"
        ":param arg_e: fun2"
    )


@pytest.mark.parametrize(
    "excluded",
    [
        (DocstringParam,),
        (DocstringReturns,),
        (DocstringParam, DocstringReturns),
    ],
)
@pytest.mark.parametrize("iterator", [False, True])
def test_combine_docstrings_exclude(excluded: tuple, iterator: bool) -> None:
    """Test that every excluded type stays out, on each use."""

    def source(value):
        """Source.

        :param value: The value.
        :return: The result.
        """

    decorator = combine_docstrings(
        source, exclude=iter(excluded) if iterator else excluded
    )
    for _ in range(2):

        def wrapped(value):
            pass

        doc = parse(decorator(wrapped).__doc__ or "")
        assert bool(doc.params) == (DocstringParam not in excluded)
        assert bool(doc.many_returns) == (DocstringReturns not in excluded)


def test_combine_docstrings_param_precedence() -> None:
    """Test that the wrapper's params win, then the rightmost source's."""

    def first(value, fallback):
        """:param value: first value
        :param fallback: first fallback
        """

    def second(value, fallback):
        """:param value: second value
        :param fallback: second fallback
        """

    @combine_docstrings(first, second)
    def wrapped(value, fallback):
        """:param value: wrapped value"""

    params = parse(wrapped.__doc__ or "").params_by_name
    assert params["value"].description == "wrapped value"
    assert params["fallback"].description == "second fallback"


@pytest.mark.parametrize(
    ("source_doc", "arg_prefix", "kw_prefix"),
    [
        (
            ":param unused: Not part of the target signature.\n"
            ":param args: Positional values.\n"
            ":param kwargs: Named values.\n",
            "",
            "",
        ),
        (
            ":param unused: Not part of the target signature.\n"
            ":param *args: Positional values.\n"
            ":param **kwargs: Named values.\n",
            "*",
            "**",
        ),
        (
            "Args:\n"
            "    unused: Not part of the target signature.\n"
            "    *args: Positional values.\n"
            "    **kwargs: Named values.\n",
            "*",
            "**",
        ),
        (
            "Parameters\n"
            "----------\n"
            "unused\n"
            "    Not part of the target signature.\n"
            "*args\n"
            "    Positional values.\n"
            "**kwargs\n"
            "    Named values.\n",
            "*",
            "**",
        ),
    ],
    ids=["rest", "rest-starred", "google", "numpydoc"],
)
def test_combine_docstrings_variadic_params(
    source_doc: str, arg_prefix: str, kw_prefix: str
) -> None:
    """Test that *args and **kwargs keep their documentation."""

    def source(unused, *args, **kwargs):
        pass

    source.__doc__ = source_doc

    @combine_docstrings(source)
    def wrapped(*args, **kwargs):
        pass

    params = parse(wrapped.__doc__ or "").params
    assert [(param.arg_name, param.description) for param in params] == [
        (arg_prefix + "args", "Positional values."),
        (kw_prefix + "kwargs", "Named values."),
    ]


def test_combine_docstrings_keeps_attributes() -> None:
    """Test that documented attributes are kept, not dropped as params."""

    def source(name):
        """Short.

        Args:
            name: The name.
        """

    @combine_docstrings(source)
    def wrapped(name, size):
        """Short.

        Args:
            size: The size.

        Attributes:
            area: The area.
        """

    docstring = parse(wrapped.__doc__ or "")
    assert [param.arg_name for param in docstring.params] == ["name", "size"]
    attrs = [(attr.arg_name, attr.description) for attr in docstring.attrs]
    assert attrs == [("area", "The area.")]


def test_combine_docstrings_keeps_received_values() -> None:
    """Test that received values are kept, apart from same-named params."""

    @combine_docstrings()
    def wrapped(n):
        """Short.

        Parameters
        ----------
        n : int
            The start.

        Receives
        --------
        n : int
            The step.
        """

    docstring = parse(wrapped.__doc__ or "")
    params = [(param.kind, param.description) for param in docstring.params]
    assert params == [(Kind.PARAM, "The start."), (Kind.RECEIVES, "The step.")]


def test_combine_docstrings_keeps_sections_of_other_kinds() -> None:
    """Test that a section replaces only the same section of the others."""

    def source():
        """Short.

        Raises:
            ValueError: If it fails.

        Note:
            The source's note.

        Todo:
            The source's todo.
        """

    @combine_docstrings(source)
    def wrapped():
        """Short.

        Warns:
            UserWarning: If it is slow.

        Todo:
            The wrapper's todo.
        """

    docstring = parse(wrapped.__doc__ or "")
    assert [
        (meta.kind, meta.key, meta.description) for meta in docstring.meta
    ] == [
        (Kind.RAISES, "raises", "If it fails."),
        (Kind.TEXT, "notes", "The source's note."),
        (Kind.TEXT, "todo", "The wrapper's todo."),
        (Kind.WARNS, "warns", "If it is slow."),
    ]


def test_combine_docstrings_replaces_returns_with_yields() -> None:
    """Test that a decorated generator drops the return of the others."""

    def source():
        """Short.

        Returns:
            int: The number.
        """

    @combine_docstrings(source)
    def wrapped():
        """Short.

        Yields:
            int: Each number.
        """

    docstring = parse(wrapped.__doc__ or "")
    assert docstring.returns is None
    assert [item.description for item in docstring.many_yields] == [
        "Each number."
    ]


def test_combine_docstrings_drops_unlisted_other_params() -> None:
    """Test that other params not in the signature are still dropped."""

    @combine_docstrings()
    def wrapped(x):
        """Short.

        Parameters
        ----------
        x : int
            The x.

        Other Parameters
        ----------------
        y : int
            The y.
        """

    docstring = parse(wrapped.__doc__ or "")
    assert [param.arg_name for param in docstring.params] == ["x"]


def test_combine_docstrings_merges_listed_keywords() -> None:
    """Test that keywords in the signature are combined by name."""

    def source(*, color=None):
        """Short.

        Keyword Args:
            color: The color.
        """

    @combine_docstrings(source)
    def wrapped(*, color=None, width=None):
        """Short.

        Keyword Args:
            width: The width.
        """

    docstring = parse(wrapped.__doc__ or "")
    assert [param.arg_name for param in docstring.params] == ["color", "width"]
