from __future__ import annotations

from typing import Literal, Tuple, TypedDict, Union, cast

from fmodel.domain import Decider

# ########## Domain – Commands ##########


class AddOddNumberCmd(TypedDict):
    kind_of_command: Literal["AddOddNumberCmd"]
    value_of_command: int


class MultiplyOddNumberCmd(TypedDict):
    kind_of_command: Literal["MultiplyOddNumberCmd"]
    value_of_command: int


class AddEvenNumberCmd(TypedDict):
    kind_of_command: Literal["AddEvenNumberCmd"]
    value_of_command: int


class MultiplyEvenNumberCmd(TypedDict):
    kind_of_command: Literal["MultiplyEvenNumberCmd"]
    value_of_command: int


OddNumberCmd = Union[AddOddNumberCmd, MultiplyOddNumberCmd]
EvenNumberCmd = Union[AddEvenNumberCmd, MultiplyEvenNumberCmd]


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


# ########## Domain – State ##########


class EvenState(TypedDict):
    even_number: int


class OddState(TypedDict):
    odd_number: int


# ########## Deciders ##########
# Note: State generic param is the *concrete* state type. The evolve function
# still accepts Optional[state] as its first argument by design.

even_decider: Decider[EvenNumberCmd, EvenState, EvenNumberEvt] = Decider(
    decide=lambda c, _s: (
        [{"kind": "EvenNumberAddedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "AddEvenNumberCmd"
        else [{"kind": "EvenNumberMultipliedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "MultiplyEvenNumberCmd"
        else []
    ),
    evolve=lambda s, e: (
        {"even_number": (s["even_number"] if s else 0) + e["value"]}
        if e["kind"] == "EvenNumberAddedEvt"
        else {"even_number": (s["even_number"] if s else 0) * e["value"]}
        if e["kind"] == "EvenNumberMultipliedEvt"
        else {"even_number": (s["even_number"] if s else 0)}
    ),
    initial_state={"even_number": 0},
)

odd_decider: Decider[OddNumberCmd, OddState, OddNumberEvt] = Decider(
    decide=lambda c, _s: (
        [{"kind": "OddNumberAddedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "AddOddNumberCmd"
        else [{"kind": "OddNumberMultipliedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "MultiplyOddNumberCmd"
        else []
    ),
    evolve=lambda s, e: (
        {"odd_number": (s["odd_number"] if s else 0) + e["value"]}
        if e["kind"] == "OddNumberAddedEvt"
        else {"odd_number": (s["odd_number"] if s else 0) * e["value"]}
        if e["kind"] == "OddNumberMultipliedEvt"
        else {"odd_number": (s["odd_number"] if s else 0)}
    ),
    initial_state={"odd_number": 0},
)


# ########## Tests (mirroring TS spec) ##########


def test_odd_decider_evolve() -> None:
    s: OddState = {"odd_number": 1}
    e: OddNumberAddedEvt = {"kind": "OddNumberAddedEvt", "value": 1}
    assert odd_decider.evolve(s, e) == {"odd_number": 2}


def test_even_decider_evolve() -> None:
    s: EvenState = {"even_number": 1}
    e: EvenNumberAddedEvt = {"kind": "EvenNumberAddedEvt", "value": 2}
    assert even_decider.evolve(s, e) == {"even_number": 3}


def test_combined_via_tuples_decider_evolve() -> None:
    combined = odd_decider.combine_via_tuples(even_decider)
    s: Tuple[OddState, EvenState] = ({"odd_number": 0}, {"even_number": 0})
    e: EvenNumberAddedEvt = {"kind": "EvenNumberAddedEvt", "value": 2}
    assert combined.evolve(s, e) == ({"odd_number": 0}, {"even_number": 2})


def test_combined_decider_evolve() -> None:
    combined = odd_decider.combine(even_decider)
    s = {"odd_number": 0, "even_number": 0}
    e: OddNumberAddedEvt = {"kind": "OddNumberAddedEvt", "value": 3}
    assert combined.evolve(s, e) == {"odd_number": 3, "even_number": 0}


def test_odd_decider_decide() -> None:
    c: AddOddNumberCmd = {
        "kind_of_command": "AddOddNumberCmd",
        "value_of_command": 1,
    }
    s: OddState = {"odd_number": 1}
    assert odd_decider.decide(c, s) == [{"kind": "OddNumberAddedEvt", "value": 1}]


def test_odd_decider_decide_with_map() -> None:
    # Map Even -> Odd *type-wise*; at runtime the "kind" stays Even so
    # odd_decider returns [] as desired.
    mapped: Decider[EvenNumberCmd, OddState, OddNumberEvt] = (
        odd_decider.map_contra_on_command(lambda cn: cast(OddNumberCmd, cn))
    )
    c: AddEvenNumberCmd = {
        "kind_of_command": "AddEvenNumberCmd",
        "value_of_command": 2,
    }
    s: OddState = {"odd_number": 2}
    assert mapped.decide(c, s) == []


def test_combined_via_tuples_decider_decide() -> None:
    combined = odd_decider.combine_via_tuples(even_decider)
    c: AddOddNumberCmd = {
        "kind_of_command": "AddOddNumberCmd",
        "value_of_command": 1,
    }
    s: Tuple[OddState, EvenState] = ({"odd_number": 0}, {"even_number": 0})
    assert combined.decide(c, s) == [{"kind": "OddNumberAddedEvt", "value": 1}]


def test_combined_decider_decide() -> None:
    combined = odd_decider.combine(even_decider)
    c: AddEvenNumberCmd = {
        "kind_of_command": "AddEvenNumberCmd",
        "value_of_command": 2,
    }
    s = {"odd_number": 0, "even_number": 0}
    assert combined.decide(c, s) == [{"kind": "EvenNumberAddedEvt", "value": 2}]
