import pytest

from deepmerge.extended_set import ExtendedSet


def test_len_counts_inserted_elements():
    es = ExtendedSet([1, 2, 3])
    assert len(es) == 3


def test_iteration_yields_inserted_elements():
    es = ExtendedSet([1, 2, 3])
    assert sorted(es) == [1, 2, 3]


def test_truthiness_reflects_contents():
    assert bool(ExtendedSet([1]))
    assert not bool(ExtendedSet([]))


def test_equality_compares_contents():
    assert ExtendedSet([1, 2]) == ExtendedSet([1, 2])
    assert ExtendedSet([1, 2]) != ExtendedSet([1, 3])


def test_not_equal_to_empty_set_when_nonempty():
    # A nonempty ExtendedSet used to compare equal to set() because
    # the inherited set.__eq__ only saw the (never-initialized)
    # underlying set storage.
    assert ExtendedSet([1, 2]) != set()
    assert set() != ExtendedSet([1, 2])


def test_membership_still_works():
    es = ExtendedSet([1, 2, 3])
    assert 1 in es
    assert 4 not in es


def test_membership_with_unhashable_elements():
    es = ExtendedSet([{"a": 1}, ([1],), [1, 2]])
    assert {"a": 1} in es
    assert ([1],) in es
    assert [1, 2] in es
    assert {"a": 2} not in es


def test_repr_shows_contents():
    es = ExtendedSet([1, 2, 3])
    assert "1" in repr(es)


@pytest.mark.parametrize(
    "stored_accepts,candidate_accepts", [(True, False), (False, True), (True, True), (False, False)]
)
def test_membership_accepts_equality_in_either_direction(stored_accepts, candidate_accepts):
    class Directional:
        def __init__(self, accepts):
            self.accepts = accepts

        def __eq__(self, other):
            return self.accepts

    stored = Directional(stored_accepts)
    candidate = Directional(candidate_accepts)
    equal = stored_accepts or candidate_accepts

    assert (candidate in ExtendedSet([stored])) is equal
    assert len(ExtendedSet([stored, candidate])) == (1 if equal else 2)


@pytest.mark.parametrize(
    "stored_accepts,candidate_accepts", [(True, False), (False, True), (True, True), (False, False)]
)
def test_append_unique_accepts_equality_in_either_direction(stored_accepts, candidate_accepts):
    from deepmerge import Merger

    class Directional:
        def __init__(self, accepts):
            self.accepts = accepts

        def __eq__(self, other):
            return self.accepts

    stored = Directional(stored_accepts)
    candidate = Directional(candidate_accepts)
    merger = Merger([(list, ["append_unique"])], ["override"], ["override"])
    result = merger.merge([stored], [candidate])
    assert len(result) == (1 if stored_accepts or candidate_accepts else 2)
    assert result[0] is stored
    if not (stored_accepts or candidate_accepts):
        assert result[1] is candidate


def test_set_operations_reflect_contents():
    # The inherited set operations used to act on the never-initialized
    # underlying set storage, silently dropping every element.
    es = ExtendedSet([1, 2, [3]])
    assert list(es | {4}) == [1, 2, [3], 4]
    assert list({4} | es) == [1, 2, [3], 4]
    assert list(es & {1, 2}) == [1, 2]
    assert list(es - {1}) == [2, [3]]
    assert list({1, 2, 4} - es) == [4]
    assert list(es ^ {2, 5}) == [1, [3], 5]
    assert list(es.copy()) == [1, 2, [3]]
    assert es.issubset([1, 2, [3]])
    assert es.issuperset({1})
    assert es.isdisjoint({9})
    assert not es.isdisjoint({2})
    assert es <= ExtendedSet([1, 2, [3]])
    assert es >= {1}
    assert not es < {1, 2}
    assert ExtendedSet([1]) < es


def test_mutation_reflects_contents():
    es = ExtendedSet([1, 2])
    es.add(3)
    es.add(3)
    assert list(es) == [1, 2, 3]
    es.discard(2)
    es.discard(99)
    assert list(es) == [1, 3]
    es.remove(3)
    assert list(es) == [1]
    with pytest.raises(KeyError):
        es.remove(3)
    es.update([4, 4, 5])
    assert list(es) == [1, 4, 5]
    es.intersection_update([4, 5, 6])
    assert list(es) == [4, 5]
    es.difference_update([5])
    assert list(es) == [4]
    es.symmetric_difference_update([4, 7])
    assert list(es) == [7]
    assert es.pop() == 7
    with pytest.raises(KeyError):
        es.pop()
    es.update([1])
    es.clear()
    assert list(es) == []
    assert len(es) == 0
