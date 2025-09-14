from __future__ import annotations

from typing import (
    Awaitable,
    Callable,
    Generator,
    List,
    Literal,
    Optional,
    Protocol,
    Tuple,
    TypedDict,
    Union,
    cast,
)

import pytest

from fmodel.application import (
    EventSourcingAggregate,
    EventSourcingOrchestratingAggregate,
)
from fmodel.domain import Decider, Saga


@pytest.fixture(autouse=True)
def _reset_storage() -> Generator[None, None, None]:
    # Clear the module-level storage used by InMemoryEventRepo.
    global storage
    _storage.clear()

    yield

    _storage.clear()


# ########## Commands ##########


class AddOddNumberCmd(TypedDict):
    id: str
    kind_of_command: Literal["AddOddNumberCmd"]
    value_of_command: int


class MultiplyOddNumberCmd(TypedDict):
    id: str
    kind_of_command: Literal["MultiplyOddNumberCmd"]
    value_of_command: int


class AddEvenNumberCmd(TypedDict):
    id: str
    kind_of_command: Literal["AddEvenNumberCmd"]
    value_of_command: int


class MultiplyEvenNumberCmd(TypedDict):
    id: str
    kind_of_command: Literal["MultiplyEvenNumberCmd"]
    value_of_command: int


OddNumberCmd = Union[AddOddNumberCmd, MultiplyOddNumberCmd]
EvenNumberCmd = Union[AddEvenNumberCmd, MultiplyEvenNumberCmd]
Cmd = Union[OddNumberCmd, EvenNumberCmd]


# ########## Events ##########

AllEventKind = Literal[
    "OddNumberAddedEvt",
    "OddNumberMultipliedEvt",
    "EvenNumberAddedEvt",
    "EvenNumberMultipliedEvt",
]


class OddNumberAddedEvt(TypedDict):
    id: str
    value: int
    kind: Literal["OddNumberAddedEvt"]


class OddNumberMultipliedEvt(TypedDict):
    id: str
    value: int
    kind: Literal["OddNumberMultipliedEvt"]


class EvenNumberAddedEvt(TypedDict):
    id: str
    value: int
    kind: Literal["EvenNumberAddedEvt"]


class EvenNumberMultipliedEvt(TypedDict):
    id: str
    value: int
    kind: Literal["EvenNumberMultipliedEvt"]


OddEvt = Union[OddNumberAddedEvt, OddNumberMultipliedEvt]
EvenEvt = Union[EvenNumberAddedEvt, EvenNumberMultipliedEvt]
Evt = Union[OddEvt, EvenEvt]


class Version(TypedDict):
    version: int


class CmdMetadata(TypedDict):
    trace_id: str


class EvtMetadata(TypedDict):
    trace_id: str


class EnrichedEvt(TypedDict):
    id: str
    value: int
    kind: AllEventKind
    version: int
    trace_id: str


# ########## State ##########


class EvenState(TypedDict):
    even_number: int


class OddState(TypedDict):
    odd_number: int


# ########## Repository ##########


class EventRepository(Protocol):
    async def fetch(self, command: Cmd) -> List[EnrichedEvt]: ...
    async def version_provider(self, event: Evt) -> Optional[Version]: ...
    async def save(
        self,
        events: List[Evt],
        command_metadata: CmdMetadata,
        version_provider: Callable[[Evt], Awaitable[Optional[Version]]],
    ) -> List[EnrichedEvt]: ...


_storage: List[EnrichedEvt] = []


class InMemoryEventRepo(EventRepository):
    async def fetch(self, command: Cmd) -> List[EnrichedEvt]:
        return [e for e in _storage if e["id"] == command["id"]]

    async def version_provider(self, event: Evt) -> Optional[Version]:
        stream = [e for e in _storage if e["id"] == event["id"]]
        if not stream:
            return None
        return {"version": stream[-1]["version"]}

    async def save(
        self,
        events: List[Evt],
        command_metadata: CmdMetadata,
        version_provider: Callable[[Evt], Awaitable[Optional[Version]]],
    ) -> List[EnrichedEvt]:
        saved: List[EnrichedEvt] = []
        for e in events:
            latest = await self.version_provider(e)
            v = (latest["version"] if latest else 0) + 1
            enriched: EnrichedEvt = {
                "id": e["id"],
                "value": e["value"],
                "kind": e["kind"],
                "version": v,
                "trace_id": command_metadata["trace_id"],
            }
            _storage.append(enriched)
            saved.append(enriched)
        return saved


# ########## Deciders ##########
# State generic is the concrete state; evolve receives Optional[state].

even_decider: Decider[EvenNumberCmd, EvenState, EvenEvt] = Decider(
    decide=lambda c, _s: (
        [{"id": c["id"], "kind": "EvenNumberAddedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "AddEvenNumberCmd"
        else [
            {
                "id": c["id"],
                "kind": "EvenNumberMultipliedEvt",
                "value": c["value_of_command"],
            }
        ]
        if c["kind_of_command"] == "MultiplyEvenNumberCmd"
        else []
    ),
    evolve=lambda s, e: (
        {"even_number": (s["even_number"] if s else 0) + e["value"]}
        if e["kind"] == "EvenNumberAddedEvt"
        else {"even_number": (s["even_number"] if s else 0) * e["value"]}
        if e["kind"] == "EvenNumberMultipliedEvt"
        else {"even_number": (s["even_number"] if s else 0)}
    ),
    initial_state={"even_number": 0},
)

odd_decider: Decider[OddNumberCmd, OddState, OddEvt] = Decider(
    decide=lambda c, _s: (
        [{"id": c["id"], "kind": "OddNumberAddedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "AddOddNumberCmd"
        else [
            {
                "id": c["id"],
                "kind": "OddNumberMultipliedEvt",
                "value": c["value_of_command"],
            }
        ]
        if c["kind_of_command"] == "MultiplyOddNumberCmd"
        else []
    ),
    evolve=lambda s, e: (
        {"odd_number": (s["odd_number"] if s else 0) + e["value"]}
        if e["kind"] == "OddNumberAddedEvt"
        else {"odd_number": (s["odd_number"] if s else 0) * e["value"]}
        if e["kind"] == "OddNumberMultipliedEvt"
        else {"odd_number": (s["odd_number"] if s else 0)}
    ),
    initial_state={"odd_number": 0},
)


# ########## Sagas ##########

odd_saga: Saga[Evt, Cmd] = Saga(
    react=lambda ar: (
        [
            {
                "id": ar["id"],
                "kind_of_command": "AddEvenNumberCmd",
                "value_of_command": ar["value"] + 1,
            }
        ]
        if ar["kind"] == "OddNumberAddedEvt"
        else []
    )
)

even_saga: Saga[Evt, Cmd] = Saga(
    react=lambda ar: (
        [
            {
                "id": ar["id"],
                "kind_of_command": "MultiplyEvenNumberCmd",
                "value_of_command": ar["value"] * 3,
            }
        ]
        if ar["kind"] == "EvenNumberAddedEvt"
        else []
    )
)


# ########## Aggregates ##########


@pytest.mark.asyncio
async def test_aggregate_handle() -> None:
    repo = InMemoryEventRepo()
    agg = EventSourcingAggregate[
        Cmd, OddState | EvenState, Evt, Version, CmdMetadata, EvtMetadata
    ](
        decider=odd_decider.combine(even_decider),
        event_repository=repo,
    )
    req = {
        "kind_of_command": "AddOddNumberCmd",
        "id": "0",
        "value_of_command": 1,
        "trace_id": "trc1",
    }
    result = await agg.handle(cast(Cmd, req))
    out = cast(List[EnrichedEvt], result)
    assert out == [
        {
            "id": "0",
            "value": 1,
            "version": 1,
            "kind": "OddNumberAddedEvt",
            "trace_id": "trc1",
        }
    ]


@pytest.mark.asyncio
async def test_aggregate_handle_even() -> None:
    repo = InMemoryEventRepo()
    agg = EventSourcingAggregate[
        Cmd, OddState | EvenState, Evt, Version, CmdMetadata, EvtMetadata
    ](
        decider=odd_decider.combine(even_decider),
        event_repository=repo,
    )
    req = {
        "kind_of_command": "AddEvenNumberCmd",
        "id": "0",
        "value_of_command": 2,
        "trace_id": "trc1",
    }
    result = await agg.handle(cast(Cmd, req))
    out = cast(List[EnrichedEvt], result)
    assert out == [
        {
            "id": "0",
            "value": 2,
            "version": 1,
            "kind": "EvenNumberAddedEvt",
            "trace_id": "trc1",
        }
    ]


@pytest.mark.asyncio
async def test_aggregate_via_tuples_handle() -> None:
    repo = InMemoryEventRepo()
    agg = EventSourcingAggregate[
        Cmd, Tuple[OddState, EvenState], Evt, Version, CmdMetadata, EvtMetadata
    ](
        decider=odd_decider.combine_via_tuples(even_decider),
        event_repository=repo,
    )
    req = {
        "kind_of_command": "AddOddNumberCmd",
        "id": "0",
        "value_of_command": 1,
        "trace_id": "trc1",
    }
    result = await agg.handle(cast(Cmd, req))
    out = cast(List[EnrichedEvt], result)
    assert out[0]["kind"] == "OddNumberAddedEvt"
    assert out[0]["value"] == 1
    assert out[0]["version"] == 1
    assert out[0]["trace_id"] == "trc1"


@pytest.mark.asyncio
async def test_aggregate_via_tuples_handle_even() -> None:
    repo = InMemoryEventRepo()
    agg = EventSourcingAggregate[
        Cmd, Tuple[OddState, EvenState], Evt, Version, CmdMetadata, EvtMetadata
    ](
        decider=odd_decider.combine_via_tuples(even_decider),
        event_repository=repo,
    )
    req = {
        "kind_of_command": "AddEvenNumberCmd",
        "id": "0",
        "value_of_command": 2,
        "trace_id": "trc1",
    }
    result = await agg.handle(cast(Cmd, req))
    out = cast(List[EnrichedEvt], result)
    assert out[0]["kind"] == "EvenNumberAddedEvt"
    assert out[0]["value"] == 2
    assert out[0]["version"] == 1
    assert out[0]["trace_id"] == "trc1"


@pytest.mark.asyncio
async def test_aggregate_orchestrating_handle() -> None:
    repo = InMemoryEventRepo()
    agg = EventSourcingOrchestratingAggregate[
        Cmd, OddState | EvenState, Evt, Version, CmdMetadata, EvtMetadata
    ](
        decider=odd_decider.combine(even_decider),
        event_repository=repo,
        saga=cast(Saga[Evt | Version | EvtMetadata, Cmd], odd_saga.combine(even_saga)),
    )
    req = {
        "kind_of_command": "AddOddNumberCmd",
        "id": "0",
        "value_of_command": 3,
        "trace_id": "trc1",
    }
    result = await agg.handle(cast(Cmd, req))
    out = cast(List[EnrichedEvt], result)
    assert out == [
        {
            "id": "0",
            "value": 3,
            "version": 1,
            "kind": "OddNumberAddedEvt",
            "trace_id": "trc1",
        },
        {
            "id": "0",
            "value": 4,
            "version": 2,
            "kind": "EvenNumberAddedEvt",
            "trace_id": "trc1",
        },
    ]


@pytest.mark.asyncio
async def test_aggregate_via_tuples_orchestrating_handle() -> None:
    repo = InMemoryEventRepo()
    agg = EventSourcingOrchestratingAggregate[
        Cmd, Tuple[OddState, EvenState], Evt, Version, CmdMetadata, EvtMetadata
    ](
        decider=odd_decider.combine_via_tuples(even_decider),
        event_repository=repo,
        saga=cast(Saga[Evt | Version | EvtMetadata, Cmd], odd_saga.combine(even_saga)),
    )
    req = {
        "kind_of_command": "AddOddNumberCmd",
        "id": "0",
        "value_of_command": 3,
        "trace_id": "trc1",
    }
    result = await agg.handle(cast(Cmd, req))
    out = cast(List[EnrichedEvt], result)
    assert [e["kind"] for e in out] == ["OddNumberAddedEvt", "EvenNumberAddedEvt"]
    assert [e["version"] for e in out] == [1, 2]
