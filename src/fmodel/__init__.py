"""fmodel: functional modeling primitives (Decider, View, Saga)."""

from .application import (
    EventSourcingAggregate,
    EventSourcingOrchestratingAggregate,
    MaterializedView,
    SagaManager,
    StateStoredAggregate,
    StateStoredOrchestratingAggregate,
)
from .domain import Decider, Saga, View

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
