"""Application primitives: repositories, managers, and aggregates."""

from fmodel.application.eventsourcing_aggregate import (
    EventSourcingAggregate,
    EventSourcingOrchestratingAggregate,
)
from fmodel.application.materialized_view import (
    MaterializedView,
)
from fmodel.application.saga_manager import (
    SagaManager,
)
from fmodel.application.statestored_aggregate import (
    StateStoredAggregate,
    StateStoredOrchestratingAggregate,
)

__all__ = [
    "EventSourcingAggregate",
    "EventSourcingOrchestratingAggregate",
    "MaterializedView",
    "SagaManager",
    "StateStoredAggregate",
    "StateStoredOrchestratingAggregate",
]
