"""Sort a batch of new invoices into the four AP piles, in rule order.

A Python copy of src/triage.ts. Dues for blank due dates come from due_date here.

Run from py/:
    uv run python -m brightline_ap.triage <intake.csv> <run date>
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from brightline_ap.data import records
from brightline_ap.due_date import due_date
from brightline_ap.schemas import InvoiceModel, VendorModel

Pile = Literal["exception", "needs approval", "urgent", "ready"]
PILES: tuple[Pile, ...] = ("exception", "needs approval", "urgent", "ready")

# AP policy v3, section 4.1 (see docs/ap-triage-rules.md): over $5,000.00, not at it.
CONTROLLER_LIMIT_CENTS = 5_000 * 100
URGENT_DAYS = 3


@dataclass(frozen=True)
class TriageResult:
    pile: Pile
    reason: str
    due: str


@dataclass
class PileSummary:
    count: int = 0
    total_cents: int = 0


def _usd(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"{sign}${absolute // 100:,}.{absolute % 100:02d}"


def add_days(iso: str, days: int) -> str:
    return (date.fromisoformat(iso) + timedelta(days=days)).isoformat()


def triage(
    invoice: InvoiceModel,
    vendors: Sequence[VendorModel],
    run_date: str,
    seen: set[str],
) -> TriageResult:
    vendor = next((v for v in vendors if v.id == invoice.vendor_id), None)
    terms = vendor.terms if vendor is not None else invoice.terms
    due = invoice.due_date.isoformat() if invoice.due_date is not None else due_date(invoice.invoice_date.isoformat(), terms)
    urgent_by = add_days(run_date, URGENT_DAYS)

    # The first rule that matches decides the pile, so the order here is the rule order.
    if vendor is None:
        return TriageResult("exception", f"Unknown vendor {invoice.vendor_id}", due)
    if invoice.number in seen:
        return TriageResult("exception", f"Possible duplicate: {invoice.number} already seen", due)
    if invoice.terms != vendor.terms:
        return TriageResult(
            "exception",
            f"Terms mismatch: invoice says {invoice.terms}, vendor on file is {vendor.terms}",
            due,
        )
    if invoice.amount_cents > CONTROLLER_LIMIT_CENTS:
        return TriageResult(
            "needs approval",
            f"Amount {_usd(invoice.amount_cents)} is over the {_usd(CONTROLLER_LIMIT_CENTS)} controller limit",
            due,
        )
    if due <= urgent_by:
        return TriageResult("urgent", f"Due {due}, urgent by {urgent_by}", due)
    return TriageResult("ready", f"Due {due}, no exception", due)


def triage_batch(
    batch: Sequence[InvoiceModel],
    vendors: Sequence[VendorModel],
    ledger: Sequence[InvoiceModel],
    run_date: str,
) -> dict[Pile, PileSummary]:
    summary: dict[Pile, PileSummary] = {pile: PileSummary() for pile in PILES}
    seen = {invoice.number for invoice in ledger}
    for invoice in batch:
        result = triage(invoice, vendors, run_date, seen)
        summary[result.pile].count += 1
        summary[result.pile].total_cents += invoice.amount_cents
        seen.add(invoice.number)
    return summary


def invoices_from_csv(csv: str) -> list[InvoiceModel]:
    return [
        InvoiceModel.model_validate(
            {
                "number": r["invoice_number"],
                "vendor_id": r["vendor_id"],
                "invoice_date": r["invoice_date"],
                "due_date": r["due_date"],
                "terms": r["terms"],
                "amount_cents": int(r["amount_cents"]),
                "status": r["status"],
            }
        )
        for r in records(csv)
    ]


def vendors_from_csv(csv: str) -> list[VendorModel]:
    return [
        VendorModel.model_validate({"id": r["vendor_id"], "name": r["vendor_name"], "terms": r["terms"]})
        for r in records(csv)
    ]
