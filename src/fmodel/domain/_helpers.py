"""Internal helper functions."""

from __future__ import annotations

from typing import (
    Any,
    Dict,
    Optional,
)


def merge_dicts(
    left: Optional[Dict[str, Any]], right: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    """Return a new dict that is the shallow merge of `left` over `right`.

    Args:
        left: Optional left mapping.
        right: Optional right mapping.

    Returns:
        A new dict containing the keys of both dictionaries.
        Values from `left` override `right` on conflicts.
    """
    left_map = left or {}
    right_map = right or {}
    merged: Dict[str, Any] = {}
    merged.update(left_map)
    merged.update(right_map)
    return merged
