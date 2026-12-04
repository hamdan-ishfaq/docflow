"""Dashboard filters, turned into a parameterised WHERE clause over mart_items."""

from dataclasses import dataclass
from typing import Any

from fastapi import Query


@dataclass(frozen=True)
class Filters:
    company: str | None = None
    vendor: str | None = None
    spend_area: str | None = None
    month: str | None = None  # YYYY-MM, month the PO item was created
    flow: str | None = None
    reason: str | None = None  # status reason code
    code: str | None = None  # any flag: match exception or control

    def where(self) -> tuple[str, list[Any]]:
        clauses, params = ["true"], []
        for column in ("company", "vendor", "spend_area", "month", "flow"):
            value = getattr(self, column)
            if value:
                clauses.append(f"{column} = ?")
                params.append(value)
        if self.reason:
            clauses.append("reason_code = ?")
            params.append(self.reason)
        if self.code:
            clauses.append("list_contains(flag_codes, ?)")
            params.append(self.code)
        return " and ".join(clauses), params


def filters(
    company: str | None = Query(None),
    vendor: str | None = Query(None),
    spend_area: str | None = Query(None),
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    flow: str | None = Query(None),
    reason: str | None = Query(None),
    code: str | None = Query(None),
) -> Filters:
    return Filters(company, vendor, spend_area, month, flow, reason, code)
