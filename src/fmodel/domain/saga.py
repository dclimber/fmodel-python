"""Saga — central point of control for deciding next actions.

`Saga[ActionResult, Action]` represents the central point of control
deciding what to execute next (`Action`). It maps different events from
aggregates into action results (`ActionResult`) that the Saga then uses to
calculate the next actions (`Action`) to be mapped to commands of other
aggregates.

It provides:
- `map_contra_on_action_result` (contravariant map on ActionResult)
- `map_on_action` (covariant map on Action)
- `combine` to merge two sagas into one orchestrating saga
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import (
    Callable,
    Generic,
    List,
    TypeVar,
    Union,
    cast,
)

ActionResult = TypeVar("ActionResult")
Action = TypeVar("Action")
ActionResult2 = TypeVar("ActionResult2")
Action2 = TypeVar("Action2")
ActionResultNew = TypeVar("ActionResultNew")
ActionNew = TypeVar("ActionNew")
T_identity = TypeVar("T_identity")


def _identity(value: T_identity) -> T_identity:
    """Identity function."""
    return value


@dataclass(frozen=True)
class Saga(Generic[ActionResult, Action]):
    """A process manager that reacts to action results and emits actions.

    This mirrors the TypeScript interface:

      - `ActionResult` (AR): the input to the saga (what it reacts to)
      - `Action` (A): the output actions the saga produces

    Attributes:
        react: Function mapping an action result to a list of actions.
    """

    react: Callable[[ActionResult], List[Action]]

    def map_contra_on_action_result(
        self,
        transform: Callable[[ActionResultNew], ActionResult],
    ) -> "Saga[ActionResultNew, Action]":
        """Contra-map the ActionResult (input) type.

        Args:
            transform: Function that converts a new ActionResult type to the
                current saga's ActionResult type.

        Returns:
            A new saga that accepts the transformed ActionResult type.
        """
        return Saga(lambda arn: self.react(transform(arn)))

    def map_on_action(
        self,
        transform: Callable[[Action], ActionNew],
    ) -> "Saga[ActionResult, ActionNew]":
        """Map the Action (output) type.

        Args:
            transform: Function that converts each produced action to a new
                action type.

        Returns:
            A new saga that produces the transformed action type.
        """
        return Saga(lambda ar: [transform(a) for a in self.react(ar)])

    def combine(
        self,
        other: "Saga[ActionResult2, Action2]",
    ) -> "Saga[Union[ActionResult, ActionResult2], Union[Action, Action2]]":
        """Combine two sagas into one orchestrating saga.

        The combined saga reacts to a union of both ActionResult types and
        concatenates the resulting union of Actions.
        """
        saga_x: Saga[Union[ActionResult, ActionResult2], Union[Action, Action2]] = (
            self.map_contra_on_action_result(
                lambda arn: cast(ActionResult, arn)
            ).map_on_action(_identity)
        )

        saga_y: Saga[Union[ActionResult, ActionResult2], Union[Action, Action2]] = (
            other.map_contra_on_action_result(
                lambda arn: cast(ActionResult2, arn)
            ).map_on_action(_identity)
        )

        return Saga(lambda ar: [*saga_x.react(ar), *saga_y.react(ar)])
