"""Domain primitives: Decider, View, Saga.

This module provides functional modeling primitives and their combinators:
- Decider: decide (command -> events) + evolve (state × event -> state)
- View: read model evolution
- Saga: react to events and produce commands
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import (
    Any,
    Callable,
    Dict,
    Generic,
    List,
    Optional,
    Tuple,
    TypeVar,
    Union,
    cast,
)

Command = TypeVar("Command")
Command2 = TypeVar("Command2")
State = TypeVar("State")
State2 = TypeVar("State2")
Event = TypeVar("Event")
Event2 = TypeVar("Event2")


# ---- Helpers ----
def _merge_dicts(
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


# ---- Decider ----
DecideFn = Callable[[Command, Optional[State]], List[Event]]
EvolveFn = Callable[[Optional[State], Event], State]


@dataclass(frozen=True)
class Decider(Generic[Command, State, Event]):
    """A unit describing how to decide and evolve domain behavior.

    Attributes:
        decide: Function mapping (command, state) -> list of events.
        evolve: Function mapping (state, event) -> new state.
        initial_state: Optional initial state for folds.
    """

    decide: DecideFn[Command, State, Event]
    evolve: EvolveFn[State, Event]
    initial_state: Optional[State] = None

    def map_contra_on_command(
        self, transform: Callable[[Command2], Command]
    ) -> "Decider[Command2, State, Event]":
        """Contra-map the command type with `transform`.

        Args:
            transform: Function to map an incoming command into this decider's
                expected command type.

        Returns:
            A new decider that accepts the transformed command type.
        """

        def decide_mapped(cmd: Command2, state: Optional[State]) -> List[Event]:
            return self.decide(transform(cmd), state)

        return Decider(
            decide=decide_mapped, evolve=self.evolve, initial_state=self.initial_state
        )

    def combine(self, other: "Decider[Any, Any, Any]") -> "Decider[Any, Any, Any]":
        """Combine two deciders by merging states/events into a single dict state.

        The combined state is a `dict[str, Any]` with keys from both deciders'
        states. Both deciders receive the same command and their events are
        concatenated.
        """

        def decide_comb(cmd: Any, state: Optional[Dict[str, Any]]) -> List[Any]:
            state = state or _merge_dicts(
                cast(
                    Optional[Dict[str, Any]],
                    self.initial_state if isinstance(self.initial_state, dict) else {},
                ),
                cast(
                    Optional[Dict[str, Any]],
                    other.initial_state
                    if isinstance(other.initial_state, dict)
                    else {},
                ),
            )
            left_state = cast(Optional[State], state)
            right_state = cast(Optional[Any], state)
            left_events = cast(List[Any], self.decide(cmd, left_state))
            right_events = cast(List[Any], other.decide(cmd, right_state))
            return [*left_events, *right_events]

        def evolve_comb(state: Optional[Dict[str, Any]], event: Any) -> Dict[str, Any]:
            base = _merge_dicts(cast(Optional[Dict[str, Any]], state), {})
            left_state = cast(Optional[State], base)
            right_state = cast(Optional[Any], base)
            evolved_left = cast(Dict[str, Any], self.evolve(left_state, event))
            evolved_right = cast(Dict[str, Any], other.evolve(right_state, event))
            return _merge_dicts(evolved_left, evolved_right)

        init = _merge_dicts(
            cast(
                Optional[Dict[str, Any]],
                self.initial_state if isinstance(self.initial_state, dict) else {},
            ),
            cast(
                Optional[Dict[str, Any]],
                other.initial_state if isinstance(other.initial_state, dict) else {},
            ),
        )
        return Decider(
            decide=decide_comb,
            evolve=evolve_comb,
            initial_state=cast(Optional[Any], init),
        )

    def combine_via_tuples(
        self, other: "Decider[Command2, State2, Event2]"
    ) -> (
        "Decider[Union[Command, Command2], Tuple[State, State2], Union[Event, Event2]]"
    ):
        """Combine two deciders into a product state `(S1, S2)`.

        Both deciders receive the same command (union) and produce a union of
        events. Their states evolve independently in a tuple.
        """

        def decide_comb(
            cmd: Union[Command, Command2], state: Optional[Tuple[State, State2]]
        ) -> List[Union[Event, Event2]]:
            state1, state2 = (
                state
                if state is not None
                else (
                    cast(State, self.initial_state),
                    cast(State2, other.initial_state),
                )
            )
            left = self.decide(cast(Command, cmd), cast(Optional[State], state1))
            right = other.decide(cast(Command2, cmd), cast(Optional[State2], state2))
            return [
                *cast(List[Union[Event, Event2]], left),
                *cast(List[Union[Event, Event2]], right),
            ]

        def evolve_comb(
            state: Optional[Tuple[State, State2]], event: Union[Event, Event2]
        ) -> Tuple[State, State2]:
            state1, state2 = (
                state
                if state is not None
                else (
                    cast(State, self.initial_state),
                    cast(State2, other.initial_state),
                )
            )
            evolved1 = self.evolve(cast(Optional[State], state1), cast(Event, event))
            evolved2 = other.evolve(cast(Optional[State2], state2), cast(Event2, event))
            return evolved1, evolved2

        init: Tuple[State, State2] = (
            cast(State, self.initial_state),
            cast(State2, other.initial_state),
        )
        return Decider(decide=decide_comb, evolve=evolve_comb, initial_state=init)


# ---- View ----
EvolveViewFn = Callable[[State, Event], State]


@dataclass(frozen=True)
class View(Generic[State, Event]):
    """A read model evolution that folds events into a state."""

    evolve: EvolveViewFn[State, Event]
    initial_state: State

    def combine(self, other: "View[Any, Any]") -> "View[Dict[str, Any], Any]":
        """Combine two views by merging dict states from both evolutions."""

        def evolve_comb(state: Dict[str, Any], event: Any) -> Dict[str, Any]:
            left_state = cast(State, state)
            right_state = cast(Any, state)
            after_left = cast(Dict[str, Any], self.evolve(left_state, event))
            after_right = cast(Dict[str, Any], other.evolve(right_state, event))
            return _merge_dicts(after_left, after_right)

        init = _merge_dicts(
            cast(
                Optional[Dict[str, Any]],
                self.initial_state if isinstance(self.initial_state, dict) else {},
            ),
            cast(
                Optional[Dict[str, Any]],
                other.initial_state if isinstance(other.initial_state, dict) else {},
            ),
        )
        return View(evolve=evolve_comb, initial_state=cast(Any, init))

    def combine_via_tuples(
        self, other: "View[State2, Event2]"
    ) -> "View[Tuple[State, State2], Union[Event, Event2]]":
        """Combine two views into a product state `(S1, S2)`."""

        def evolve_comb(
            state: Tuple[State, State2], event: Union[Event, Event2]
        ) -> Tuple[State, State2]:
            state1, state2 = state
            evolved1 = self.evolve(state1, cast(Event, event))
            evolved2 = other.evolve(state2, cast(Event2, event))
            return evolved1, evolved2

        init: Tuple[State, State2] = (self.initial_state, other.initial_state)
        return View(evolve=evolve_comb, initial_state=init)


# ---- Saga ----
@dataclass(frozen=True)
class Saga(Generic[Event, Command]):
    """A process manager that reacts to events and emits commands."""

    react: Callable[[Event], List[Command]]

    def combine(
        self, other: "Saga[Event2, Command]"
    ) -> "Saga[Union[Event, Event2], Command]":
        """Combine two sagas by concatenating their reactions."""

        def react_comb(action_result: Union[Event, Event2]) -> List[Command]:
            left = self.react(cast(Event, action_result))
            right = other.react(cast(Event2, action_result))
            return [*left, *right]

        return Saga(react=react_comb)
