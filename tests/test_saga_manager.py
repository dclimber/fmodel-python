from __future__ import annotations

from typing import List, Literal, Protocol, TypedDict, Union

import pytest

from fmodel.application import SagaManager
from fmodel.domain import Saga

# ########## Commands / Events ##########


class AddOddNumberCmd(TypedDict):
    kind_of_command: Literal["AddOddNumberCmd"]
    value_of_command: int


class AddEvenNumberCmd(TypedDict):
    kind_of_command: Literal["AddEvenNumberCmd"]
    value_of_command: int


class MultiplyEvenNumberCmd(TypedDict):
    kind_of_command: Literal["MultiplyEvenNumberCmd"]
    value_of_command: int


OddNumberCmd = AddOddNumberCmd
EvenNumberCmd = Union[AddEvenNumberCmd, MultiplyEvenNumberCmd]


class OddNumberAddedEvt(TypedDict):
    kind: Literal["OddNumberAddedEvt"]
    value: int


class EvenNumberAddedEvt(TypedDict):
    kind: Literal["EvenNumberAddedEvt"]
    value: int


Action = Union[OddNumberCmd | EvenNumberCmd]
ActionResult = Union[OddNumberAddedEvt, EvenNumberAddedEvt]


# ########## Publisher ##########


class ActionPublisher(Protocol):
    async def publish(self, action: Action) -> None: ...


class CollectingPublisher(ActionPublisher):
    def __init__(self) -> None:
        self.published: List[Action] = []

    async def publish(self, action: Action) -> None:
        self.published.append(action)


# ########## Saga ##########

odd_saga: Saga[ActionResult, Action] = Saga(
    react=lambda ar: (
        [{"kind_of_command": "AddEvenNumberCmd", "value_of_command": ar["value"] + 1}]
        if ar["kind"] == "OddNumberAddedEvt"
        else []
    )
)


@pytest.mark.asyncio
async def test_saga_manager_handles_and_publishes() -> None:
    publisher = CollectingPublisher()
    sm = SagaManager[ActionResult, Action](saga=odd_saga, action_publisher=publisher)
    await sm.handle({"kind": "OddNumberAddedEvt", "value": 3})
    assert publisher.published == [
        {"kind_of_command": "AddEvenNumberCmd", "value_of_command": 4}
    ]
