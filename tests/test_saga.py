from __future__ import annotations

from typing import Literal, TypedDict, Union

from fmodel.domain import Saga

# ########## Commands ##########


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


# ########## Events ##########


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


# ########## Sagas ##########

odd_saga: Saga[OddNumberEvt | EvenNumberEvt, OddNumberCmd | EvenNumberCmd] = Saga(
    react=lambda ar: (
        [{"kind_of_command": "AddEvenNumberCmd", "value_of_command": ar["value"] + 1}]
        if ar["kind"] == "OddNumberAddedEvt"
        else []
    )
)

even_saga: Saga[OddNumberEvt | EvenNumberEvt, OddNumberCmd | EvenNumberCmd] = Saga(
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


def test_odd_saga_react() -> None:
    ar: OddNumberAddedEvt = {"kind": "OddNumberAddedEvt", "value": 3}
    assert odd_saga.react(ar) == [
        {"kind_of_command": "AddEvenNumberCmd", "value_of_command": 4}
    ]


def test_even_saga_react() -> None:
    ar: EvenNumberAddedEvt = {"kind": "EvenNumberAddedEvt", "value": 2}
    assert even_saga.react(ar) == [
        {"kind_of_command": "MultiplyEvenNumberCmd", "value_of_command": 6}
    ]


def test_combined_saga_react() -> None:
    combined = odd_saga.combine(even_saga)
    assert combined.react({"kind": "OddNumberAddedEvt", "value": 1}) == [
        {"kind_of_command": "AddEvenNumberCmd", "value_of_command": 2}
    ]
    assert combined.react({"kind": "EvenNumberAddedEvt", "value": 2}) == [
        {"kind_of_command": "MultiplyEvenNumberCmd", "value_of_command": 6}
    ]
