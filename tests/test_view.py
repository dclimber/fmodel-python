from __future__ import annotations

from typing import Literal, Tuple, TypedDict, Union

from fmodel.domain import View

# ########## Domain – Events ##########


class OddNumberAddedEvt(TypedDict):
    kind: Literal["OddNumberAddedEvt"]
    value: int


class OddNumberMultipliedEvt(TypedDict):
    kind: Literal["OddNumberMultipliedEvt"]
    value: int


OddNumberEvt = Union[OddNumberAddedEvt, OddNumberMultipliedEvt]


class EvenNumberAddedEvt(TypedDict):
    kind: Literal["EvenNumberAddedEvt"]
    value: int


class EvenNumberMultipliedEvt(TypedDict):
    kind: Literal["EvenNumberMultipliedEvt"]
    value: int


EvenNumberEvt = Union[EvenNumberAddedEvt, EvenNumberMultipliedEvt]


# ########## View State ##########


class EvenViewState(TypedDict):
    even_state: int


class OddViewState(TypedDict):
    odd_state: int


# ########## Views ##########

even_view: View[EvenViewState, EvenNumberEvt] = View(
    evolve=lambda s, e: (
        {"even_state": s["even_state"] + e["value"]}
        if e["kind"] == "EvenNumberAddedEvt"
        else {"even_state": s["even_state"] * e["value"]}
        if e["kind"] == "EvenNumberMultipliedEvt"
        else {"even_state": s["even_state"]}
    ),
    initial_state={"even_state": 0},
)

odd_view: View[OddViewState, OddNumberEvt] = View(
    evolve=lambda s, e: (
        {"odd_state": s["odd_state"] + e["value"]}
        if e["kind"] == "OddNumberAddedEvt"
        else {"odd_state": s["odd_state"] * e["value"]}
        if e["kind"] == "OddNumberMultipliedEvt"
        else {"odd_state": s["odd_state"]}
    ),
    initial_state={"odd_state": 0},
)


# ########## Tests ##########


def test_odd_view_evolve_add() -> None:
    e: OddNumberAddedEvt = {"kind": "OddNumberAddedEvt", "value": 1}
    assert odd_view.evolve({"odd_state": 1}, e) == {"odd_state": 2}


def test_odd_view_evolve_multiply() -> None:
    e: OddNumberMultipliedEvt = {"kind": "OddNumberMultipliedEvt", "value": 5}
    assert odd_view.evolve({"odd_state": 2}, e) == {"odd_state": 10}


def test_even_view_evolve_add() -> None:
    e: EvenNumberAddedEvt = {"kind": "EvenNumberAddedEvt", "value": 2}
    assert even_view.evolve({"even_state": 1}, e) == {"even_state": 3}


def test_even_view_evolve_multiply() -> None:
    e: EvenNumberMultipliedEvt = {"kind": "EvenNumberMultipliedEvt", "value": 6}
    assert even_view.evolve({"even_state": 2}, e) == {"even_state": 12}


def test_combined_view_evolve() -> None:
    combined = odd_view.combine(even_view)
    e: OddNumberAddedEvt = {"kind": "OddNumberAddedEvt", "value": 1}
    state = {"odd_state": 0, "even_state": 0}
    assert combined.evolve(state, e) == {"odd_state": 1, "even_state": 0}


def test_combined_via_tuples_view_evolve() -> None:
    combined = odd_view.combine_via_tuples(even_view)
    e: OddNumberAddedEvt = {"kind": "OddNumberAddedEvt", "value": 1}
    s: Tuple[OddViewState, EvenViewState] = (
        {"odd_state": 0},
        {"even_state": 0},
    )
    assert combined.evolve(s, e) == ({"odd_state": 1}, {"even_state": 0})
