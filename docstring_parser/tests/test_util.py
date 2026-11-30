"""Test for utility functions."""

import pytest

from docstring_parser import parse
from docstring_parser.common import DocstringParam, DocstringReturns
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
