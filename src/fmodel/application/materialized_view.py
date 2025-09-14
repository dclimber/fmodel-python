"""Module with Materialize View class."""

from __future__ import annotations

from dataclasses import dataclass
from typing import (
    Any,
    Generic,
    cast,
)

from fmodel.application._typevars import (
    EventMetadata,
    Version,
)
from fmodel.domain import Event, State, View


@dataclass(frozen=True)
class MaterializedView(Generic[State, Event, Version, EventMetadata]):
    """Project events into a stored view using a `View` and a repository."""

    view: View[State, Event]
    view_state_repository: Any

    async def handle(self, event_with_meta: Event | EventMetadata) -> State | Version:
        """Evolve and persist the view state for the given event+metadata."""
        current = await self.view_state_repository.fetch(event_with_meta)
        state_only = cast(
            State, current if current is not None else self.view.initial_state
        )
        new_state = self.view.evolve(state_only, cast(Event, event_with_meta))
        version = (
            {"version": cast(Any, current)["version"]} if current is not None else None
        )
        saved = await self.view_state_repository.save(
            cast(State, new_state),
            cast(EventMetadata, event_with_meta),
            version,
        )
        return cast(State | Version, saved)
