from __future__ import annotations

from typing import Any, List, Literal, Protocol, TypedDict

import pytest

from fmodel.application.saga_manager import ActionPublisher, SagaManager

# ---------- Action Results (inputs to Saga) ----------


class OddAddedAR(TypedDict):
    kind: Literal["OddNumberAddedEvt"]
    value: int


class EvenAddedAR(TypedDict):
    kind: Literal["EvenNumberAddedEvt"]
    value: int


# ---------- Actions (outputs from Saga) ----------


class AddEvenCmd(TypedDict):
    kind_of_command: Literal["AddEvenNumberCmd"]
    value_of_command: int


class _Publisher(ActionPublisher):
    """Capture-publisher used by tests."""

    def __init__(self) -> None:
        self.sent: List[AddEvenCmd] = []

    async def publish(self, action: Any) -> None:
        self.sent.append(action)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_saga_manager_handles_and_publishes() -> None:
    # Reacts to OddAdded -> AddEven(value + 1). Ignores others.
    manager = SagaManager[OddAddedAR | EvenAddedAR, AddEvenCmd](
        react=lambda ar: (
            [
                {
                    "kind_of_command": "AddEvenNumberCmd",
                    "value_of_command": ar["value"] + 1,
                }
            ]
            if ar["kind"] == "OddNumberAddedEvt"
            else []
        ),
        action_publisher=_Publisher(),
    )

    await manager.handle({"kind": "OddNumberAddedEvt", "value": 2})
    assert manager.action_publisher.sent == [
        {"kind_of_command": "AddEvenNumberCmd", "value_of_command": 3}
    ]

    # Non-matching AR should emit nothing.
    await manager.handle({"kind": "EvenNumberAddedEvt", "value": 7})
    assert manager.action_publisher.sent == [
        {"kind_of_command": "AddEvenNumberCmd", "value_of_command": 3}
    ]
