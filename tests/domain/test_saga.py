from __future__ import annotations

from typing import Literal, TypedDict, Union, cast

from fmodel.domain.saga import Saga

# ---------- Action Results (inputs to Saga) ----------


class OddAddedAR(TypedDict):
    kind: Literal["OddNumberAddedEvt"]
    value: int


class EvenAddedAR(TypedDict):
    kind: Literal["EvenNumberAddedEvt"]
    value: int


AR = Union[OddAddedAR, EvenAddedAR]


# ---------- Actions (outputs from Saga) ----------


class AddEvenCmd(TypedDict):
    kind_of_command: Literal["AddEvenNumberCmd"]
    value_of_command: int


class MultiplyEvenCmd(TypedDict):
    kind_of_command: Literal["MultiplyEvenNumberCmd"]
    value_of_command: int


EvenAction = Union[AddEvenCmd, MultiplyEvenCmd]


# ---------- Base sagas ----------

# React to OddAdded -> AddEven(value + 1)
odd_saga: Saga[OddAddedAR, AddEvenCmd] = Saga(
    react=lambda ar: (
        [{"kind_of_command": "AddEvenNumberCmd", "value_of_command": ar["value"] + 1}]
        if ar["kind"] == "OddNumberAddedEvt"
        else []
    )
)

# React to EvenAdded -> MultiplyEven(value * 3)
even_saga: Saga[EvenAddedAR, MultiplyEvenCmd] = Saga(
    react=lambda ar: (
        [
            {
                "kind_of_command": "MultiplyEvenNumberCmd",
                "value_of_command": ar["value"] * 3,
            }
        ]
        if ar["kind"] == "EvenNumberAddedEvt"
        else []
    )
)


# ---------- Tests ----------


def test_saga_react_basic() -> None:
    ar: OddAddedAR = {"kind": "OddNumberAddedEvt", "value": 2}
    out = odd_saga.react(ar)
    assert out == [{"kind_of_command": "AddEvenNumberCmd", "value_of_command": 3}]


def test_map_on_action() -> None:
    # Map AddEven -> MultiplyEven (value * 2), using map_on_action
    mapped = odd_saga.map_on_action(
        lambda a: cast(
            MultiplyEvenCmd,
            {
                "kind_of_command": "MultiplyEvenNumberCmd",
                "value_of_command": a["value_of_command"] * 2,
            },
        )
    )
    ar: OddAddedAR = {"kind": "OddNumberAddedEvt", "value": 2}
    out = mapped.react(ar)
    assert out == [{"kind_of_command": "MultiplyEvenNumberCmd", "value_of_command": 6}]


def test_map_contra_on_action_result() -> None:
    # Expand accepted inputs to AR (Odd|Even), but only Odd leads to output.
    widened: Saga[AR, AddEvenCmd] = odd_saga.map_contra_on_action_result(
        lambda arn: cast(OddAddedAR, arn)  # ignore Even; runtime filter happens
    )

    out1 = widened.react({"kind": "OddNumberAddedEvt", "value": 1})
    assert out1 == [{"kind_of_command": "AddEvenNumberCmd", "value_of_command": 2}]

    out2 = widened.react({"kind": "EvenNumberAddedEvt", "value": 5})
    assert out2 == []


def test_combine_sagas() -> None:
    # Combine into a saga that reacts to both OddAdded and EvenAdded,
    # and concatenates their actions.
    combined = odd_saga.combine(even_saga)

    out_odd = combined.react({"kind": "OddNumberAddedEvt", "value": 3})
    assert out_odd == [{"kind_of_command": "AddEvenNumberCmd", "value_of_command": 4}]

    out_even = combined.react({"kind": "EvenNumberAddedEvt", "value": 3})
    assert out_even == [
        {"kind_of_command": "MultiplyEvenNumberCmd", "value_of_command": 9}
    ]
