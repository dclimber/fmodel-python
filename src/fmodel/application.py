"""Application primitives: repositories, managers, and aggregates."""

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
    TypeVar,
    cast,
)

from .domain import Decider, Saga, View

Command = TypeVar("Command")
State = TypeVar("State")
Event = TypeVar("Event")
Version = TypeVar("Version")
CommandMetadata = TypeVar("CommandMetadata")
EventMetadata = TypeVar("EventMetadata")
StateMetadata = TypeVar("StateMetadata")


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


class ActionPublisher(Protocol):
    """Port that publishes commands/actions produced by sagas."""

    async def publish(self, action: Any) -> None:
        """Publish a single action."""
        ...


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


@dataclass(frozen=True)
class SagaManager(Generic[Event, Command]):
    """Execute a saga and publish any resulting actions."""

    saga: Saga[Event, Command]
    action_publisher: ActionPublisher

    async def handle(self, action_result: Event) -> None:
        """React to an event and publish all resulting actions."""
        actions = self.saga.react(action_result)
        for a in actions:
            await self.action_publisher.publish(a)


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
