"""fmodel: functional modeling primitives (Decider, View, Saga)."""

from fmodel.application import (
    EventSourcingAggregate,
    EventSourcingOrchestratingAggregate,
    MaterializedView,
    SagaManager,
    StateStoredAggregate,
    StateStoredOrchestratingAggregate,
)
from fmodel.domain import Decider, Saga, View

__all__ = [
    "Decider",
    "Saga",
    "View",
    "EventSourcingAggregate",
    "EventSourcingOrchestratingAggregate",
    "MaterializedView",
    "SagaManager",
    "StateStoredAggregate",
    "StateStoredOrchestratingAggregate",
]

__version__ = "0.1.0"
