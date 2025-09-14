from __future__ import annotations

from typing import Any, Dict, Literal, Optional, Protocol, TypedDict, Union, cast

import pytest

from fmodel.application import MaterializedView
from fmodel.domain import View

# ########## Events ##########


class OddNumberAddedEvt(TypedDict):
    kind: Literal["OddNumberAddedEvt"]
    value: int


class OddNumberMultipliedEvt(TypedDict):
    kind: Literal["OddNumberMultipliedEvt"]
    value: int


OddNumberEvt = Union[OddNumberAddedEvt, OddNumberMultipliedEvt]


class EvenNumberAddedEvt(TypedDict):
    kind: Literal["EvenNumberAddedEvt"]
    value: int


class EvenNumberMultipliedEvt(TypedDict):
    kind: Literal["EvenNumberMultipliedEvt"]
    value: int


EvenNumberEvt = Union[EvenNumberAddedEvt, EvenNumberMultipliedEvt]
Event = Union[OddNumberEvt, EvenNumberEvt]

AllEventKind = Literal[
    "OddNumberAddedEvt",
    "OddNumberMultipliedEvt",
    "EvenNumberAddedEvt",
    "EvenNumberMultipliedEvt",
]


# ########## State / Metadata / Version ##########


class EvenViewState(TypedDict):
    even_state: int


class OddViewState(TypedDict):
    odd_state: int


class ViewState(EvenViewState, OddViewState):
    pass


class Version(TypedDict):
    version: int


class EventMetadata(TypedDict):
    trace_id: str


class StoredViewState(TypedDict):
    even_state: int
    odd_state: int
    version: int


# ########## Repository Protocol ##########


class ViewStateRepository(Protocol):
    async def fetch(self, event: Dict[str, Any]) -> Optional[StoredViewState]: ...
    async def save(
        self,
        state: ViewState,
        event_metadata: EventMetadata,
        version: Optional[Version],
    ) -> StoredViewState: ...


# ########## In-memory repository ##########

_storage: Optional[StoredViewState] = None


class InMemoryViewRepo(ViewStateRepository):
    async def fetch(self, _event: Dict[str, Any]) -> Optional[StoredViewState]:
        return _storage

    async def save(
        self,
        state: ViewState,
        event_metadata: EventMetadata,
        version: Optional[Version],
    ) -> StoredViewState:
        global _storage
        v = (version["version"] if version else 0) + 1
        _storage = {
            "even_state": state["even_state"],
            "odd_state": state["odd_state"],
            "version": v,
        }
        return _storage


# ########## Views ##########

even_view: View[EvenViewState, EvenNumberEvt] = View(
    evolve=lambda s, e: (
        {"even_state": s["even_state"] + e["value"]}
        if e["kind"] == "EvenNumberAddedEvt"
        else {"even_state": s["even_state"] * e["value"]}
        if e["kind"] == "EvenNumberMultipliedEvt"
        else {"even_state": s["even_state"]}
    ),
    initial_state={"even_state": 0},
)

odd_view: View[OddViewState, OddNumberEvt] = View(
    evolve=lambda s, e: (
        {"odd_state": s["odd_state"] + e["value"]}
        if e["kind"] == "OddNumberAddedEvt"
        else {"odd_state": s["odd_state"] * e["value"]}
        if e["kind"] == "OddNumberMultipliedEvt"
        else {"odd_state": s["odd_state"]}
    ),
    initial_state={"odd_state": 0},
)


@pytest.mark.asyncio
async def test_view_handle() -> None:
    repo = InMemoryViewRepo()
    combined_view = cast(View[ViewState, Event], even_view.combine(odd_view))
    mv = MaterializedView[ViewState, Event, Version, EventMetadata](
        view=combined_view,
        view_state_repository=repo,
    )
    ev = cast(
        Event,
        {"kind": "EvenNumberAddedEvt", "value": 2, "trace_id": "trc1"},
    )
    result = await mv.handle(ev)
    assert result == {"even_state": 2, "odd_state": 0, "version": 1}
