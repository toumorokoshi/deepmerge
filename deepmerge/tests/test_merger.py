from collections import OrderedDict, defaultdict

import pytest
from deepmerge import Merger
from deepmerge.exception import StrategyNotFound


@pytest.fixture
def custom_merger():
    def merge_sets(merger, path, base, nxt):
        base |= nxt
        return base

    def merge_list(merger, path, base, nxt):
        if len(nxt) > 0:
            base.append(nxt[-1])
            return base

    return Merger(
        [(list, merge_list), (dict, "merge"), (set, merge_sets)],
        [],
        [],
    )


def test_custom_merger_applied(custom_merger):
    result = custom_merger.merge({"foo"}, {"bar"})
    assert result == {"foo", "bar"}


def test_custom_merger_list(custom_merger):
    result = custom_merger.merge([1, 2, 3], [4, 5, 6])
    assert result == [1, 2, 3, 6]


def test_builtin_strategy_for_dict_subclass():
    # A dict subclass can use the built-in dict strategies, so it can be
    # given a different strategy from plain dicts.
    merger = Merger(
        [(OrderedDict, "merge"), (dict, "override")],
        ["override"],
        ["override"],
    )
    assert merger.merge(OrderedDict(a=1), OrderedDict(b=2)) == OrderedDict(a=1, b=2)
    assert merger.merge({"a": 1}, {"b": 2}) == {"b": 2}


def test_builtin_strategy_for_defaultdict():
    merger = Merger([(defaultdict, "merge")], ["override"], ["override"])
    base = defaultdict(list, {"a": [1]})
    result = merger.merge(base, defaultdict(list, {"b": [2]}))
    assert result == {"a": [1], "b": [2]}


def test_builtin_strategy_for_list_and_set_subclasses():
    class MyList(list):
        pass

    class MySet(set):
        pass

    merger = Merger(
        [(MyList, "append_unique"), (MySet, "union")],
        ["override"],
        ["override"],
    )
    assert merger.merge(MyList([1, 2]), MyList([2, 3])) == [1, 2, 3]
    assert merger.merge(MySet({1}), MySet({2})) == {1, 2}


def test_unknown_builtin_strategy_for_subclass():
    with pytest.raises(StrategyNotFound):
        Merger([(OrderedDict, "append")], ["override"], ["override"])


@pytest.mark.parametrize("typ", [str, tuple, frozenset])
def test_builtin_strategy_still_rejected_for_other_types(typ):
    with pytest.raises(ValueError, match="Cannot handle"):
        Merger([(typ, "append")], ["override"], ["override"])


def test_tuple_of_types_with_callable_strategy():
    merger = Merger(
        [((list, tuple), lambda config, path, base, nxt: base + nxt)],
        ["override"],
        ["override"],
    )
    assert merger.merge([1], [2]) == [1, 2]
    assert merger.merge((1,), (2,)) == (1, 2)


@pytest.mark.parametrize(
    "strategy,expected",
    [
        ("append", [1, 2, 2, 3]),
        ("prepend", [2, 3, 1, 2]),
        ("append_unique", [1, 2, 3]),
    ],
)
def test_list_subclass_type_preserved(strategy, expected):
    class MyList(list):
        pass

    merger = Merger([(MyList, strategy)], ["override"], ["override"])
    result = merger.merge(MyList([1, 2]), MyList([2, 3]))
    assert result == expected
    assert type(result) is MyList


@pytest.mark.parametrize(
    "strategy,expected",
    [
        ("union", {1, 2, 3}),
        ("intersect", {2}),
    ],
)
def test_set_subclass_type_preserved(strategy, expected):
    class MySet(set):
        pass

    merger = Merger([(MySet, strategy)], ["override"], ["override"])
    result = merger.merge(MySet({1, 2}), MySet({2, 3}))
    assert result == expected
    assert type(result) is MySet


def test_subclass_strategy_still_applies_on_second_merge():
    # If the first merge downgraded MyList/MySet to plain list/set, the
    # second merge would fall through to the plain strategies below:
    # append would duplicate 2 and override would drop the set's values.
    class MyList(list):
        pass

    class MySet(set):
        pass

    merger = Merger(
        [
            (dict, "merge"),
            (MyList, "append_unique"),
            (list, "append"),
            (MySet, "union"),
            (set, "override"),
        ],
        ["override"],
        ["override"],
    )
    result = merger.merge(
        {"a": MyList([1]), "s": MySet({1})},
        {"a": MyList([1, 2]), "s": MySet({2})},
    )
    result = merger.merge(result, {"a": MyList([2, 3]), "s": MySet({3})})
    assert result == {"a": [1, 2, 3], "s": {1, 2, 3}}
    assert type(result["a"]) is MyList
    assert type(result["s"]) is MySet


def test_list_subclass_with_extra_init_args_and_attributes():
    # type(base)(result) would pass the merged list as ``name`` and
    # produce an empty NamedList; copying base keeps its attributes.
    class NamedList(list):
        def __init__(self, name, items=()):
            super().__init__(items)
            self.name = name

    merger = Merger([(NamedList, "append")], ["override"], ["override"])
    result = merger.merge(NamedList("base", [1]), NamedList("next", [2]))
    assert result == [1, 2]
    assert type(result) is NamedList
    assert result.name == "base"
