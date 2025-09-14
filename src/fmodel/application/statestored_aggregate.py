"""Module with State Stored Aggregate."""

from __future__ import annotations

from dataclasses import dataclass
from typing import (
    Any,
    Generic,
    List,
    Optional,
    Protocol,
    cast,
)

from fmodel.application._typevars import (
    CommandMetadata,
    StateMetadata,
    Version,
)
from fmodel.domain import Command, Decider, Saga, State


class StateRepository(Protocol):
    """Port for state-stored persistence."""

    async def fetch(self, command: Any) -> Optional[Any]:
        """Return the current state payload, if any."""
        ...

    async def save(
        self,
        state: Any,
        command_metadata: Optional[Any],
        version: Optional[Any],
    ) -> Any:
        """Persist state (and metadata/version) and return the stored payload."""
        ...


@dataclass(frozen=True)
class StateStoredAggregate(
    Generic[Command, State, Version, CommandMetadata, StateMetadata]
):
    """Aggregate that stores materialized state directly (no event history)."""

    decider: Decider[Command, State, Any]
    state_repository: StateRepository

    async def handle(
        self, command_with_meta: Command | CommandMetadata
    ) -> State | Version | StateMetadata:
        """Handle a command, evolve state, and persist the new state."""
        current = await self.state_repository.fetch(cast(Command, command_with_meta))
        state = cast(
            State, current if current is not None else self.decider.initial_state
        )
        events = self.decider.decide(cast(Command, command_with_meta), state)
        new_state = state
        for event in cast(List[Any], events):
            new_state = self.decider.evolve(new_state, event)
        version = (
            {"version": cast(Any, current)["version"]} if current is not None else None
        )
        saved = await self.state_repository.save(
            cast(State, new_state),
            cast(
                Optional[CommandMetadata],
                command_with_meta if isinstance(command_with_meta, dict) else None,
            ),
            version,
        )
        return cast(State | Version | StateMetadata, saved)


@dataclass(frozen=True)
class StateStoredOrchestratingAggregate(
    Generic[Command, State, Version, CommandMetadata, StateMetadata]
):
    """State-stored aggregate with a single orchestration pass via saga."""

    decider: Decider[Command, State, Any]
    state_repository: StateRepository
    saga: Saga[Any, Command]

    async def handle(
        self, command_with_meta: Command | CommandMetadata
    ) -> State | Version | StateMetadata:
        """Handle a command, persist, then orchestrate once and persist again."""
        current = await self.state_repository.fetch(cast(Command, command_with_meta))
        state = cast(
            State, current if current is not None else self.decider.initial_state
        )

        events = self.decider.decide(cast(Command, command_with_meta), state)
        for event in cast(List[Any], events):
            state = self.decider.evolve(state, event)
        version = (
            {"version": cast(Any, current)["version"]} if current is not None else None
        )
        saved = await self.state_repository.save(
            cast(State, state),
            cast(
                Optional[CommandMetadata],
                command_with_meta if isinstance(command_with_meta, dict) else None,
            ),
            version,
        )

        for event in cast(List[Any], events):
            actions = self.saga.react(event)
            for action in actions:
                extra_events = self.decider.decide(action, state)
                if not extra_events:
                    continue
                for extra_event in cast(List[Any], extra_events):
                    state = self.decider.evolve(state, extra_event)
                saved = await self.state_repository.save(
                    cast(State, state),
                    cast(
                        Optional[CommandMetadata],
                        command_with_meta
                        if isinstance(command_with_meta, dict)
                        else None,
                    ),
                    {"version": cast(Any, saved)["version"]},
                )

        return cast(State | Version | StateMetadata, saved)
