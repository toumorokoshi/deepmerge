from __future__ import annotations

import deepmerge.merger
from .core import StrategyList, preserve_base_type
from ..extended_set import ExtendedSet


class ListStrategies(StrategyList):
    """
    Contains the strategies provided for lists.
    """

    NAME = "list"

    @staticmethod
    def strategy_override(
        config: deepmerge.merger.Merger, path: list, base: list, nxt: list
    ) -> list:
        """use the list nxt."""
        return nxt

    @staticmethod
    def strategy_prepend(
        config: deepmerge.merger.Merger, path: list, base: list, nxt: list
    ) -> list:
        """prepend nxt to base."""
        return preserve_base_type(base, nxt + base)

    @staticmethod
    def strategy_append(config: deepmerge.merger.Merger, path: list, base: list, nxt: list) -> list:
        """append nxt to base."""
        return preserve_base_type(base, base + nxt)

    @staticmethod
    def strategy_append_unique(
        config: deepmerge.merger.Merger, path: list, base: list, nxt: list
    ) -> list:
        """append items without duplicates in nxt to base."""
        base_as_set = ExtendedSet(base)
        merged = base[:]
        for item in nxt:
            if item not in base_as_set:
                merged.append(item)
                base_as_set._insert(item)
        return preserve_base_type(base, merged)
