"""Domain primitives: Decider, View, Saga.

This module provides functional modeling primitives and their combinators:
- Decider: decide (command -> events) + evolve (state × event -> state)
- View: read model evolution
- Saga: react to events and produce commands
"""

from fmodel.domain._typevars import Command, Event, State
from fmodel.domain.decider import Decider
from fmodel.domain.saga import Saga
from fmodel.domain.view import View

__all__ = [
    "Decider",
    "Saga",
    "View",
    "Command",
    "Event",
    "State",
]
