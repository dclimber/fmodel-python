# **f`(`model`)`** – Functional Domain Modeling with Python

[![CI – Tests & Lint](https://github.com/dclimber/fmodel-python/actions/workflows/ci.yml/badge.svg)](https://github.com/dclimber/fmodel-python/actions/workflows/ci.yml)

<!-- TOC -->
- [**f`(`model`)`** – Functional Domain Modeling with Python](#fmodel--functional-domain-modeling-with-python)
  - [`IOR<Library, Inspiration>`](#iorlibrary-inspiration)
  - [`(command: C, state: S) -> list[E]`](#command-c-state-s---liste)
  - [`(state: S, event: E) -> S`](#state-s-event-e---s)
  - [Event-sourced or State-stored systems](#event-sourced-or-state-stored-systems)
  - [Decider](#decider)
    - [Event-sourcing aggregate](#event-sourcing-aggregate)
    - [State-stored aggregate](#state-stored-aggregate)
  - [View](#view)
    - [Materialized View](#materialized-view)
  - [Saga](#saga)
    - [Saga Manager](#saga-manager)
  - [Event Modeling](#event-modeling)
  - [Structuring the data](#structuring-the-data)
    - [`C` / Command / Intent to change state](#c--command--intent-to-change-state)
    - [`E` / Event / Fact](#e--event--fact)
    - [`S` / State / Current state](#s--state--current-state)
  - [Modeling the Behaviour](#modeling-the-behaviour)
    - [Decider – pure decision-making component](#decider--pure-decision-making-component)
    - [Event-sourcing aggregate example](#event-sourcing-aggregate-example)
  - [Install as a dependency of your project](#install-as-a-dependency-of-your-project)
  - [Examples](#examples)
  - [FModel in other languages](#fmodel-in-other-languages)
  - [Resources](#resources)
  - [Credits \& Acknowledgements](#credits--acknowledgements)
  - [Port status \& affiliation](#port-status--affiliation)
<!-- TOC -->

> This Python port follows the design and documentation of the original
> TypeScript library. In v2 of the model (mirrored here), we emphasize a clean
> separation between **domain** and **application** layers. Types such as
> metadata and stream versions live in the application layer and do **not**
> leak into pure domain logic.

When you’re developing an information system to automate business activities,
you are modeling the business. The abstractions you design, the behaviors you
implement, and the UI/IO you build all reflect the domain — together, they
constitute the model.

![event-modeling](./.assets/event-modeling.png)

## `IOR<Library, Inspiration>`

Use this as a **library**, as **inspiration**, or both. It provides just enough
tactical DDD patterns, optimized for **Event Sourcing** and **CQRS**.

The **domain** package is pure and independent from application/infrastructure.
It represents a declarative core of your program logic, implemented in Python
(3.10+ type annotations).

## `(command: C, state: S) -> list[E]`

On a higher level, any system handles an **intent** (`Command`) and, based on
the **current state** (`State`), produces new **facts** (`Events`):

- given current **State** `S` (input)
- when **Command** `C` is handled (input)
- expect a **list of Events** `E` to be emitted (output)

## `(state: S, event: E) -> S`

New state evolves from the current state `S` and the current event `E`:

- given current **State** `S` (input)
- when **Event** `E` is handled (input)
- expect **new State** `S` (output)

## Event-sourced or State-stored systems

- **State-stored** systems overwrite the current state in storage.
- **Event-sourced** systems append **events** to an immutable log.

**Both** types can be modeled with just these two pure functions and three
generic parameters.

![event sourced vs state stored](./.assets/es-ss-system.png)

`Decider` is the most important datatype, but not the only one. Below you’ll
see where each fits in an Onion architecture. Arrows show dependency direction:
everything points inward; **domain** depends on nothing.

![onion architecture image](./.assets/onion.png)

## Decider

`Decider` is the **pure** domain component that represents the main
decision-making algorithm:

- `C` — Command
- `S` — State
- `E` — Event

Python signature mirrors the TS version:

```python
from fmodel.domain import Decider

decider = Decider[Command, State, Event](
    decide=lambda command, state: [...],
    evolve=lambda state, event: state,
    initial_state=None,
)
````

`initial_state` gives you precise control over how folding/evolution starts.

### Event-sourcing aggregate

Belongs to the **application** layer. It delegates the pure decision/evolution
to a `Decider`, but performs I/O via an `EventRepository` port:

1. Fetch prior events for a stream (`fetch`)
2. Fold them to reconstruct current state (`decider.evolve`)
3. Decide on new events (`decider.decide`)
4. Save and enrich events with metadata/version (`save`)

![event sourced aggregate](./.assets/es-aggregate.png)

### State-stored aggregate

Also an application-layer component:

1. Fetch current state (`fetch`)
2. Decide on events (`decider.decide`)
3. Evolve new state (`decider.evolve`)
4. Save state with metadata/version (`save`)

![state storedaggregate](./.assets/ss-aggregate.png)

## View

`View` is the domain-side event handler that translates events into a
denormalized, query-friendly state. It’s typically used on the **query** side
of CQRS (while the command side is often event-sourced).

```python
from fmodel.domain import View

view = View[ViewState, Event](
    evolve=lambda state, event: state,
    initial_state={"...": "..."},
)
```

![view image](./.assets/view.png)

### Materialized View

Application-layer component that uses a `View` to handle events and persist a
read model via a `ViewStateRepository` port (fetch/save).

## Saga

`Saga` is a **stateless** domain component that decides **what to do next**:
it maps action results (often events emitted by aggregates) into **actions**
(commands for other aggregates).

* `AR` — Action Result
* `A`  — Action

```python
from fmodel.domain import Saga

saga = Saga[ActionResult, Action](react=lambda ar: [...])
```

![saga image](./.assets/saga.png)

### Saga Manager

Application-layer orchestrator that reacts to `ActionResult` and publishes the
resulting `Action`s via an `ActionPublisher` port.

## Event Modeling

[Event Modeling](https://eventmodeling.org/posts/what-is-event-modeling/):

* describes systems by examples of how information changes over time
* is scenario-based and UX-driven for defining requirements

![restaurant model](./.assets/restaurant-model.jpg)

## Structuring the data

In Python we use **TypedDicts**, **Unions**, **Tuples**, and regular classes
to model **sum** and **product** types (similar to ADTs in TS):

* **union types** model a *sum/OR* (e.g., `Command = C1 | C2 | C3`)
* **tuples/records** model a *product/AND* (e.g., `State = A & B`-like dict)

### `C` / Command / Intent to change state

Define precise command types (TypedDicts, dataclasses, or pydantic models).
Be explicit about identifiers, versions, and invariants.

### `E` / Event / Fact

Events are immutable facts. Keep them small, explicit, and versioned at the
application layer (e.g., `{"version": 1, ...}`).

### `S` / State / Current state

Your aggregate/entity state shaped for decision-making (not for persistence).

## Modeling the Behaviour

* Algebraic data types (unions, tuples, TypedDicts) shape **structure**.
* Pure functions (`decide`, `evolve`) provide **behavior**.
* This yields modular design with clear separation of **what** (data) from
  **how** (functions).

### Decider – pure decision-making component

```python
from typing import TypedDict, Literal, Optional
from fmodel.domain import Decider

class CreateOrderCommand(TypedDict):
    decider: Literal["Order"]
    kind: Literal["CreateOrderCommand"]
    id: str
    restaurant_id: str
    menu_items: list[str]

class MarkOrderAsPreparedCommand(TypedDict):
    decider: Literal["Order"]
    kind: Literal["MarkOrderAsPreparedCommand"]
    id: str

OrderCommand = CreateOrderCommand | MarkOrderAsPreparedCommand

class OrderCreatedEvent(TypedDict):
    version: int
    decider: Literal["Order"]
    kind: Literal["OrderCreatedEvent"]
    id: str
    restaurant_id: str
    menu_items: list[str]
    final: bool

class OrderPreparedEvent(TypedDict):
    version: int
    decider: Literal["Order"]
    kind: Literal["OrderPreparedEvent"]
    id: str
    final: bool

OrderEvent = OrderCreatedEvent | OrderPreparedEvent

class OrderState(TypedDict):
    order_id: str
    restaurant_id: str
    menu_items: list[str]
    status: Literal["CREATED", "PREPARED"]

order_decider: Decider[OrderCommand, Optional[OrderState], OrderEvent] = Decider(
    decide=lambda command, current: (
        [
            {
                "version": 1,
                "decider": "Order",
                "kind": "OrderCreatedEvent",
                "id": command["id"],
                "restaurant_id": command["restaurant_id"],
                "menu_items": command["menu_items"],
                "final": False,
            }
        ]
        if command["kind"] == "CreateOrderCommand" and current is None
        else [
            {
                "version": 1,
                "decider": "Order",
                "kind": "OrderPreparedEvent",
                "id": current["order_id"],  # type: ignore[index]
                "final": False,
            }
        ]
        if command["kind"] == "MarkOrderAsPreparedCommand" and current is not None
        else []
    ),
    evolve=lambda current, event: (
        {
            "order_id": event["id"],
            "restaurant_id": event["restaurant_id"],
            "menu_items": event["menu_items"],
            "status": "CREATED",
        }
        if event["kind"] == "OrderCreatedEvent"
        else {
            **current,  # type: ignore[arg-type]
            "status": "PREPARED",
        }
        if event["kind"] == "OrderPreparedEvent" and current is not None
        else current
    ),
    initial_state=None,
)
```

### Event-sourcing aggregate example

```python
from typing import Protocol, Optional, List, TypedDict
from fmodel.application import EventSourcingAggregate
from fmodel.domain import Decider

class Version(TypedDict):
    version: int

class CommandMetadata(TypedDict):
    trace_id: str

class EventMetadata(TypedDict):
    trace_id: str

class EventRepository(Protocol):
    async def fetch(self, command: OrderCommand) -> List[OrderEvent]: ...
    async def version_provider(self, event: OrderEvent) -> Optional[Version]: ...
    async def save(
        self,
        events: List[OrderEvent],
        command_metadata: CommandMetadata,
        version_provider,
    ) -> List[OrderEvent | Version | EventMetadata]: ...

# repo = YourEventRepository(...)
aggregate = EventSourcingAggregate[
    OrderCommand, Optional[OrderState], OrderEvent, Version, CommandMetadata,
    EventMetadata
](decider=order_decider, event_repository=repo)  # type: ignore[name-defined]

# result = await aggregate.handle(
#     {"decider": "Order", "kind": "CreateOrderCommand", ... , "trace_id": "t1"}
# )
```

> **Note:** In this architecture, the *application layer* (aggregates, views,
> saga manager) performs I/O via **ports** (protocols), while **domain**
> components (`Decider`, `View`, `Saga`) remain pure.

## Install as a dependency of your project

Once published to PyPI (choose your final name):

```bash
# with pip
pip install fmodel
# or
pip install fmodel

# with Poetry
poetry add fmodel
```

## Examples

* Start by browsing the unit tests in `tests/` (they mirror the TS specs).
* Try combining deciders via `.combine(...)` or `.combine_via_tuples(...)`.
* Build a read model using `View` + `MaterializedView`.

## FModel in other languages

* FModel in Kotlin – [https://github.com/fraktalio/fmodel](https://github.com/fraktalio/fmodel)
* FModel in Rust   – [https://github.com/fraktalio/fmodel-rust](https://github.com/fraktalio/fmodel-rust)
* FModel in TypeScript   – [https://github.com/fraktalio/fmodel-ts](https://github.com/fraktalio/fmodel-ts)

## Resources

* The Blog – Domain modeling: [https://fraktalio.com/blog/](https://fraktalio.com/blog/)
* Event Modeling – What is it? [https://eventmodeling.org/posts/what-is-event-modeling/](https://eventmodeling.org/posts/what-is-event-modeling/)

## Credits & Acknowledgements

Special thanks to **Jérémie Chassaing** for sharing his research and to
**Adam Dymitruk** for hosting the meetup that popularized these ideas.

## Port status & affiliation

This repository is a **community port** of the TypeScript project
**fmodel-ts** to Python. It was ported by **@dclimber** and
contributors. It is **not affiliated with** Fraktalio or the original authors.
All original design and documentation credits remain with them. This port is
released under the **Apache License 2.0**.
