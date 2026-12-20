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
