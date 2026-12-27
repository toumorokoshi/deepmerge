from deepmerge.strategy.set import SetStrategies


def test_union_unions():
    assert SetStrategies.strategy_union({}, [], set("abc"), set("bcd")) == set("abcd")


def test_intersect_intersects():
    assert SetStrategies.strategy_intersect({}, [], set("abc"), set("bcd")) == set("bc")


def test_override_overrides():
    assert SetStrategies.strategy_override({}, [], set("abc"), set("bcd")) == set("bcd")


def test_always_merger_unions_frozensets():
    from deepmerge import always_merger

    assert always_merger.merge({"a": frozenset([1])}, {"a": frozenset([2])}) == {
        "a": frozenset([1, 2])
    }
    # Mixed set/frozenset pairs union too, keeping the base type.
    assert always_merger.merge({"a": {1}}, {"a": frozenset([2])}) == {"a": {1, 2}}
    assert always_merger.merge({"a": frozenset([1])}, {"a": {2}}) == {"a": frozenset([1, 2])}


def test_builtin_strategy_for_frozenset():
    from deepmerge import Merger

    merger = Merger([(frozenset, "intersect")], ["override"], ["override"])
    assert merger.merge(frozenset([1, 2]), frozenset([2, 3])) == frozenset([2])
