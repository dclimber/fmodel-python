from __future__ import annotations

from typing import (
    Dict,
    Generator,
    Literal,
    Optional,
    Protocol,
    TypedDict,
    Union,
    cast,
)

import pytest

from fmodel.application import (
    StateStoredAggregate,
    StateStoredOrchestratingAggregate,
)
from fmodel.domain import Decider, Saga

# Module-level storage for the test repo (declare before fixtures for mypy)
_storage: Optional[Dict[str, int]] = None
_version: int = 0
_state_meta: Dict[str, str] = {}


@pytest.fixture(autouse=True)
def _reset_state_repo() -> Generator[None, None, None]:
    # Reset module-level globals used by InMemoryStateRepo
    global _storage, _version, _state_meta
    _storage = None
    _version = 0
    _state_meta = {}

    yield

    _storage = None
    _version = 0
    _state_meta = {}


# ########## Commands / Events ##########


class AddOddNumberCmd(TypedDict):
    kind_of_command: Literal["AddOddNumberCmd"]
    value_of_command: int


class MultiplyOddNumberCmd(TypedDict):
    kind_of_command: Literal["MultiplyOddNumberCmd"]
    value_of_command: int


class AddEvenNumberCmd(TypedDict):
    kind_of_command: Literal["AddEvenNumberCmd"]
    value_of_command: int


class MultiplyEvenNumberCmd(TypedDict):
    kind_of_command: Literal["MultiplyEvenNumberCmd"]
    value_of_command: int


OddNumberCmd = Union[AddOddNumberCmd, MultiplyOddNumberCmd]
EvenNumberCmd = Union[AddEvenNumberCmd, MultiplyEvenNumberCmd]
Cmd = Union[OddNumberCmd, EvenNumberCmd]


class OddNumberAddedEvt(TypedDict):
    kind: Literal["OddNumberAddedEvt"]
    value: int


class OddNumberMultipliedEvt(TypedDict):
    kind: Literal["OddNumberMultipliedEvt"]
    value: int


OddEvt = Union[OddNumberAddedEvt, OddNumberMultipliedEvt]


class EvenNumberAddedEvt(TypedDict):
    kind: Literal["EvenNumberAddedEvt"]
    value: int


class EvenNumberMultipliedEvt(TypedDict):
    kind: Literal["EvenNumberMultipliedEvt"]
    value: int


EvenEvt = Union[EvenNumberAddedEvt, EvenNumberMultipliedEvt]
Evt = Union[OddEvt, EvenEvt]


# ########## State / Meta / Version ##########


class EvenState(TypedDict):
    even_number: int


class OddState(TypedDict):
    odd_number: int


class State(EvenState, OddState):
    pass


class Version(TypedDict):
    version: int


class CmdMetadata(TypedDict):
    trace_id: str


class StateMetadata(TypedDict, total=False):
    trace_id: str


class StoredState(TypedDict, total=False):
    even_number: int
    odd_number: int
    version: int
    trace_id: str


# ########## Repository ##########


class StateRepository(Protocol):
    async def fetch(self, command: Cmd) -> Optional[StoredState]: ...
    async def save(
        self,
        state: State,
        command_metadata: Optional[CmdMetadata],
        version: Optional[Version],
    ) -> StoredState: ...


class InMemoryStateRepo(StateRepository):
    async def fetch(self, _command: Cmd) -> Optional[StoredState]:
        if _storage is None:
            return None
        data: StoredState = {
            "even_number": _storage.get("even_number", 0),
            "odd_number": _storage.get("odd_number", 0),
            "version": _version,
        }
        if "trace_id" in _state_meta:
            data["trace_id"] = _state_meta["trace_id"]
        return data

    async def save(
        self,
        state: State,
        command_metadata: Optional[CmdMetadata],
        version: Optional[Version],
    ) -> StoredState:
        global _storage, _version, _state_meta
        _version = (version["version"] if version else 0) + 1
        _storage = {
            "even_number": state["even_number"],
            "odd_number": state["odd_number"],
        }
        _state_meta = {}
        if command_metadata is not None and "trace_id" in command_metadata:
            _state_meta["trace_id"] = command_metadata["trace_id"]
        data: StoredState = {
            "even_number": _storage["even_number"],
            "odd_number": _storage["odd_number"],
            "version": _version,
        }
        if "trace_id" in _state_meta:
            data["trace_id"] = _state_meta["trace_id"]
        return data


# ########## Deciders ##########

even_decider: Decider[EvenNumberCmd, EvenState, EvenEvt] = Decider(
    decide=lambda c, _s: (
        [{"kind": "EvenNumberAddedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "AddEvenNumberCmd"
        else [{"kind": "EvenNumberMultipliedEvt", "value": c["value_of_command"]}]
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
        [{"kind": "OddNumberAddedEvt", "value": c["value_of_command"]}]
        if c["kind_of_command"] == "AddOddNumberCmd"
        else [{"kind": "OddNumberMultipliedEvt", "value": c["value_of_command"]}]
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
        [{"kind_of_command": "AddEvenNumberCmd", "value_of_command": ar["value"] + 1}]
        if ar["kind"] == "OddNumberAddedEvt"
        else []
    )
)

even_saga: Saga[Evt, Cmd] = Saga(
    react=lambda ar: (
        [
            {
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
async def test_aggregate_with_metadata_handle() -> None:
    repo = InMemoryStateRepo()
    agg = StateStoredAggregate[Cmd, State, Version, CmdMetadata, StateMetadata](
        decider=odd_decider.combine(even_decider),
        state_repository=repo,
    )
    req = {
        "kind_of_command": "AddOddNumberCmd",
        "value_of_command": 1,
        "trace_id": "1",
    }
    result = await agg.handle(cast(AddOddNumberCmd, req))
    assert result == {"version": 1, "even_number": 0, "odd_number": 1, "trace_id": "1"}


@pytest.mark.asyncio
async def test_aggregate_handle() -> None:
    repo = InMemoryStateRepo()
    agg = StateStoredAggregate[Cmd, State, Version, CmdMetadata, StateMetadata](
        decider=odd_decider.combine(even_decider),
        state_repository=repo,
    )
    cmd: AddOddNumberCmd = {
        "kind_of_command": "AddOddNumberCmd",
        "value_of_command": 1,
    }
    result = await agg.handle(cmd)
    assert result == {"version": 1, "even_number": 0, "odd_number": 1}


@pytest.mark.asyncio
async def test_orchestrated_aggregate_handle() -> None:
    repo = InMemoryStateRepo()
    agg = StateStoredOrchestratingAggregate[
        Cmd, State, Version, CmdMetadata, StateMetadata
    ](
        decider=odd_decider.combine(even_decider),
        state_repository=repo,
        saga=odd_saga.combine(even_saga),
    )
    cmd: AddOddNumberCmd = {
        "kind_of_command": "AddOddNumberCmd",
        "value_of_command": 1,
    }
    result = await agg.handle(cmd)
    assert result == {"version": 2, "even_number": 2, "odd_number": 1}


@pytest.mark.asyncio
async def test_orchestrated_aggregate_with_metadata_handle() -> None:
    repo = InMemoryStateRepo()
    agg = StateStoredOrchestratingAggregate[
        Cmd, State, Version, CmdMetadata, StateMetadata
    ](
        decider=odd_decider.combine(even_decider),
        state_repository=repo,
        saga=odd_saga.combine(even_saga),
    )
    req = {
        "kind_of_command": "AddOddNumberCmd",
        "value_of_command": 1,
        "trace_id": "trc1",
    }
    result = await agg.handle(cast(AddOddNumberCmd, req))
    assert result == {
        "version": 2,
        "even_number": 2,
        "odd_number": 1,
        "trace_id": "trc1",
    }
