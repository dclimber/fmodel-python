"""Module with a View datatype.

View is a datatype that represents the event handling algorithm, responsible
for translating the events into denormalized state, which is more adequate for
querying.

View is a pure "internal" domain component.
It is not exportaed, and rather used to differentiate covariant and contravariant
paremeters, so we can map over them correctly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import (
    Any,
    Callable,
    Dict,
    Generic,
    Optional,
    Tuple,
    Union,
    cast,
)

from fmodel.domain._helpers import merge_dicts
from fmodel.domain._typevars import (
    Event,
    Event2,
    State,
    State2,
)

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
            return merge_dicts(after_left, after_right)

        init = merge_dicts(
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
