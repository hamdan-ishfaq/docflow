"""Small queries over one item's event history."""

from docflow.rules.model import Event, Item


def events_of(item: Item, *classes: str) -> list[Event]:
    return [e for e in item.events if e.cls in classes]


def first(item: Item, *classes: str) -> Event | None:
    return next((e for e in item.events if e.cls in classes), None)


def last(item: Item, *classes: str) -> Event | None:
    return next((e for e in reversed(item.events) if e.cls in classes), None)


def net_count(item: Item, posted: tuple[str, ...], reversed_: tuple[str, ...]) -> int:
    return len(events_of(item, *posted)) - len(events_of(item, *reversed_))


def net_value(item: Item, posted: tuple[str, ...], reversed_: tuple[str, ...]) -> float:
    """Sum of document values, reversals subtracted. Meaningful only for value_basis 'document'."""
    plus = sum(e.value or 0.0 for e in events_of(item, *posted))
    minus = sum(e.value or 0.0 for e in events_of(item, *reversed_))
    return plus - minus


def ids(*events: Event | None) -> tuple[int, ...]:
    return tuple(sorted({e.event_id for e in events if e is not None}))
