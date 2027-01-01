"""The match rules and controls of docflow.rules, as Spark window and column expressions.

`history` reduces each item's events to one row of facts; every rule is then a
column over that row, returning the event IDs that prove it, or null.
"""

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

from docflow.rules.model import (
    BLOCKED_THEN_RELEASED,
    CHANGE_AFTER_GR,
    CHANGE_AFTER_IR,
    CLEARED_BEFORE_GR,
    FLOW_AFTER_GR,
    FLOW_BEFORE_GR,
    FLOW_CONSIGNMENT,
    INVOICE_BEFORE_GR,
    INVOICE_REVERSALS,
    INVOICES,
    MATCH_EXCEPTIONS,
    PO_CHANGES,
    RETRO_PO,
    SOD_CREATE_INVOICE,
    SOD_CREATE_RECEIVE,
    UNEXPECTED_INVOICE,
    VALUE_EXCEEDS_GR,
    Tolerances,
)

# Event values are summed as decimals: a double sum depends on the order of the shuffle.
MONEY = "decimal(24,6)"


def _cls(*classes: str) -> Column:
    return F.col("event_class").isin(*classes)


def _ids(when: Column) -> Column:
    """Sorted IDs of the item's events matching a condition (empty when none)."""
    return F.sort_array(F.collect_list(F.when(when, F.col("event_id"))))


def _first(name: str, when: Column) -> Column:
    return F.min_by(F.when(when, F.col(name)), F.when(when, F.col("event_seq")))


def _last(name: str, when: Column) -> Column:
    return F.max_by(F.when(when, F.col(name)), F.when(when, F.col("event_seq")))


def history(events: DataFrame) -> DataFrame:
    """One row of facts per item, from its classified silver events."""
    item = Window.partitionBy("case_id")

    def first_over(name: str, when: Column) -> Column:
        return _first(name, when).over(item)

    gr, inv, clear = _cls("gr"), _cls(*INVOICES), _cls("clear")
    created = _cls("po_create")
    anchored = events.select(
        "*",
        first_over("event_seq", gr).alias("first_gr_seq"),
        first_over("event_seq", inv).alias("first_inv_seq"),
        first_over("event_ts", created).alias("created_ts"),
        first_over("user_id", created).alias("created_by"),
        first_over("user_kind", created).alias("creator_kind"),
        F.min(F.when(inv, F.col("event_ts"))).over(item).alias("first_ir_at"),
    )

    seq = F.col("event_seq")
    own = (F.col("creator_kind") == "human") & (F.col("user_id") == F.col("created_by"))
    change = _cls(*PO_CHANGES)
    # coalesce: with no goods receipt at all, every invoice is early
    early = inv & F.coalesce(seq < F.col("first_gr_seq"), F.lit(True))
    billed_before_po = _cls("vendor_invoice", *INVOICES) & (F.col("event_ts") < F.col("created_ts"))

    def total(*classes: str) -> Column:
        value = F.coalesce(F.col("net_worth_eur"), F.lit(0.0)).cast(MONEY)
        return F.coalesce(F.sum(F.when(_cls(*classes), value)), F.lit(0).cast(MONEY))

    def count(when: Column) -> Column:
        return F.count(F.when(when, 1))

    return anchored.groupBy("case_id").agg(
        F.first("first_gr_seq").alias("first_gr_seq"),
        F.first("first_inv_seq").alias("first_inv_seq"),
        _first("event_id", created).alias("created_id"),
        _first("event_id", gr).alias("first_gr_id"),
        _first("event_id", inv).alias("first_inv_id"),
        _first("event_seq", clear).alias("first_clear_seq"),
        _first("event_id", clear).alias("first_clear_id"),
        _last("event_seq", inv).alias("last_inv_seq"),
        _last("event_id", inv).alias("last_inv_id"),
        _last("event_seq", clear).alias("last_clear_seq"),
        _last("event_id", clear).alias("last_clear_id"),
        _last("event_id", gr).alias("last_gr_id"),
        _last("event_id", _cls("po_delete")).alias("last_delete_id"),
        F.max_by("event_id", "event_seq").alias("last_event_id"),
        (count(gr) - count(_cls("gr_cancel"))).alias("net_gr_count"),
        (count(inv) - count(_cls(*INVOICE_REVERSALS))).alias("net_inv_count"),
        (total("gr") - total("gr_cancel")).cast("double").alias("received"),
        (total(*INVOICES) - total(*INVOICE_REVERSALS)).cast("double").alias("invoiced"),
        (F.min("net_worth_eur") != F.max("net_worth_eur")).alias("document_values"),
        F.max(F.when(_cls("po_delete"), F.col("event_ts"))).alias("last_delete_at"),
        F.max(F.when(_cls("po_reactivate"), F.col("event_ts"))).alias("last_reactivate_at"),
        _ids(gr).alias("gr_ids"),
        _ids(inv).alias("inv_ids"),
        _ids(early).alias("early_inv_ids"),
        _ids(_cls("block_set")).alias("block_set_ids"),
        _ids(_cls("block_release")).alias("release_ids"),
        _ids(billed_before_po).alias("retro_ids"),
        _ids(gr & own).alias("sod_gr_ids"),
        _ids(inv & own).alias("sod_inv_ids"),
        _ids(change & (seq > F.col("first_gr_seq"))).alias("changed_after_gr_ids"),
        _ids(change & (seq > F.col("first_inv_seq"))).alias("changed_after_ir_ids"),
        F.count(F.when(F.col("is_manual_touch") & (F.col("user_kind") == "human"), 1)).alias(
            "manual_touches"
        ),
        F.min("first_ir_at").alias("first_ir_at"),
        F.min(F.when(clear & (F.col("event_ts") >= F.col("first_ir_at")), F.col("event_ts"))).alias(
            "cleared_after_ir_at"
        ),
    )


def evidence(*parts: str | Column) -> Column:
    """Sorted distinct event IDs from arrays and single IDs, nulls dropped."""
    arrays = [F.col(p) if isinstance(p, str) and p.endswith("_ids") else F.array(p) for p in parts]
    return F.array_compact(F.sort_array(F.array_distinct(F.concat(*arrays))))


def _any(name: str) -> Column:
    return F.size(name) > 0


def findings(tol: Tolerances) -> dict[str, Column]:
    """Code -> evidence array, or null when the rule does not fire.

    Match exceptions come first, in the precedence order of the rules engine.
    """
    flow = F.col("match_flow")
    has_gr, has_inv = F.col("first_gr_seq").isNotNull(), F.col("first_inv_seq").isNotNull()
    rules = {
        VALUE_EXCEEDS_GR: F.when(
            (flow == FLOW_AFTER_GR)
            & F.col("document_values")
            & (F.col("received") > 0)
            & (F.col("invoiced") > F.col("received") * F.lit(1 + tol.qty_pct / 100)),
            evidence("gr_ids", "inv_ids"),
        ),
        INVOICE_BEFORE_GR: F.when(
            (flow == FLOW_AFTER_GR) & _any("early_inv_ids"), evidence("early_inv_ids")
        ),
        CLEARED_BEFORE_GR: F.when(
            (flow == FLOW_BEFORE_GR)
            & F.col("first_clear_seq").isNotNull()
            & ~F.coalesce(F.col("first_gr_seq") < F.col("first_clear_seq"), F.lit(False)),
            evidence("first_clear_id"),
        ),
        UNEXPECTED_INVOICE: F.when(
            (flow == FLOW_CONSIGNMENT) & _any("inv_ids"), evidence("inv_ids")
        ),
        BLOCKED_THEN_RELEASED: F.when(
            _any("release_ids")
            & (
                (flow != FLOW_BEFORE_GR)
                | (has_gr & has_inv & (F.col("first_inv_seq") >= F.col("first_gr_seq")))
            ),
            evidence("block_set_ids", "release_ids"),
        ),
    }
    assert tuple(rules) == MATCH_EXCEPTIONS
    controls = {
        RETRO_PO: F.when(_any("retro_ids"), evidence("created_id", "retro_ids")),
        SOD_CREATE_RECEIVE: F.when(_any("sod_gr_ids"), evidence("created_id", "sod_gr_ids")),
        SOD_CREATE_INVOICE: F.when(_any("sod_inv_ids"), evidence("created_id", "sod_inv_ids")),
        CHANGE_AFTER_GR: F.when(
            _any("changed_after_gr_ids"), evidence("first_gr_id", "changed_after_gr_ids")
        ),
        CHANGE_AFTER_IR: F.when(
            _any("changed_after_ir_ids"), evidence("first_inv_id", "changed_after_ir_ids")
        ),
    }
    return rules | controls
