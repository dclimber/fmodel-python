"""SagaManager — executes a Saga and publishes resulting actions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, TypeVar

from fmodel.domain import Saga

ActionResultType = TypeVar("ActionResultType")
ActionType = TypeVar("ActionType")


class ActionPublisher(Protocol):
    """Port that publishes commands/actions produced by sagas."""

    async def publish(self, action: Any) -> None:
        """Publish a single action."""
        ...


@dataclass(frozen=True)
class SagaManager(Saga[ActionResultType, ActionType]):
    """Execute a saga and publish any resulting actions.

    Attributes:
        react: Inherited from Saga. Use ``Saga(...).react`` to construct.
        action_publisher: Output port for publishing actions.
    """

    action_publisher: ActionPublisher

    async def handle(self, action_result: ActionResultType) -> None:
        """React to an action result and publish all resulting actions."""
        actions = self.react(action_result)
        for action in actions:
            await self.action_publisher.publish(action)
