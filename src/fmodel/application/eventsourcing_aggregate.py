"""Module with Event Sourcing Aggregate."""

from __future__ import annotations

from dataclasses import dataclass
from typing import (
    Any,
    Awaitable,
    Callable,
    Generic,
    List,
    Optional,
    Protocol,
    cast,
)

from fmodel.application._typevars import CommandMetadata, EventMetadata, Version
from fmodel.domain import Command, Decider, Event, Saga, State


class EventRepository(Protocol):
    """Port for event-sourced persistence."""

    async def fetch(self, command: Any) -> List[Any]:
        """Return the past events (with metadata/version) for the command stream."""
        ...

    async def version_provider(self, event: Any) -> Optional[Any]:
        """Return the current version for the event's stream, if any."""
        ...

    async def save(
        self,
        events: List[Any],
        command_metadata: Any,
        version_provider: Callable[[Any], Awaitable[Optional[Any]]],
    ) -> List[Any]:
        """Persist domain events and return the enriched events."""
        ...


@dataclass(frozen=True)
class EventSourcingAggregate(
    Generic[Command, State, Event, Version, CommandMetadata, EventMetadata]
):
    """Aggregate that loads state by folding events, then decides and saves."""

    decider: Decider[Command, State, Event]
    event_repository: EventRepository

    async def handle(
        self, command_with_meta: Command | CommandMetadata
    ) -> List[Event | Version | EventMetadata]:
        """Handle a command using event sourcing and return saved events."""
        history = await self.event_repository.fetch(cast(Command, command_with_meta))
        state = cast(Optional[State], self.decider.initial_state)
        for event in cast(List[Event], history):
            state = self.decider.evolve(state, event)
        events = self.decider.decide(cast(Command, command_with_meta), state)
        saved = await self.event_repository.save(
            events,
            cast(CommandMetadata, command_with_meta),
            self.event_repository.version_provider,
        )
        return cast(List[Event | Version | EventMetadata], saved)


@dataclass(frozen=True)
class EventSourcingOrchestratingAggregate(
    Generic[Command, State, Event, Version, CommandMetadata, EventMetadata]
):
    """Event-sourced aggregate that also orchestrates via a saga (one pass)."""

    decider: Decider[Command, State, Event]
    event_repository: EventRepository
    saga: Saga[Event | Version | EventMetadata, Command]

    async def handle(
        self, command_with_meta: Command | CommandMetadata
    ) -> List[Event | Version | EventMetadata]:
        """Handle command, then orchestrate once over original events."""
        history = await self.event_repository.fetch(cast(Command, command_with_meta))
        state = cast(Optional[State], self.decider.initial_state)
        for event in cast(List[Event], history):
            state = self.decider.evolve(state, event)

        to_save = self.decider.decide(cast(Command, command_with_meta), state)
        saved: List[Event | Version | EventMetadata] = await self.event_repository.save(
            to_save,
            cast(CommandMetadata, command_with_meta),
            self.event_repository.version_provider,
        )
        for event in cast(List[Event], saved):
            state = self.decider.evolve(state, event)

        # React only to the *original* events (no cascading in the same loop).
        original_events = list(cast(List[Event], saved))
        for original_event in original_events:
            actions = self.saga.react(
                cast(Event | Version | EventMetadata, original_event)
            )
            for action in actions:
                extra_events = self.decider.decide(action, state)
                if not extra_events:
                    continue
                extra_saved = await self.event_repository.save(
                    extra_events,
                    cast(CommandMetadata, command_with_meta),
                    self.event_repository.version_provider,
                )
                for extra_event in cast(List[Event], extra_saved):
                    state = self.decider.evolve(state, extra_event)
                saved.extend(extra_saved)

        return cast(List[Event | Version | EventMetadata], saved)
