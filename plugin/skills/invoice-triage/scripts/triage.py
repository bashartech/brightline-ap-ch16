#!/usr/bin/env python3
"""Sort a batch of new invoices into the four AP piles.

A standard-library-only Python copy of src/triage.ts, for products that load the
invoice-triage skill but have no repository checkout.

Run:
    python triage.py --intake intake.csv --vendors vendors.csv \\
        --ledger ledger.csv --run-date 2027-03-08
    python triage.py ... --json
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Sequence

PILE_ORDER = ("exception", "needs approval", "urgent", "ready")
SKILL_FILE = Path(__file__).resolve().parent.parent / "SKILL.md"

# AP policy v3, section 4.1 (see references/ap-triage-rules.md): over $5,000.00, not at it.
CONTROLLER_LIMIT_CENTS = 5_000 * 100
URGENT_DAYS = 3

TERMS_DAYS = {
    "Net 15": 15,
    "Net 30": 30,
    "Net 45": 45,
    "Net 60": 60,
    "Due on receipt": 0,
}

_INVOICE_NUMBER = re.compile(r"^INV-\d{4}$")
_VENDOR_ID = re.compile(r"^V\d{3}$")
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_WHOLE_CENTS = re.compile(r"^-?\d+$")


@dataclass(frozen=True)
class Invoice:
    number: str
    vendor_id: str
    invoice_date: str
    due_date: str | None
    terms: str
    amount_cents: int
    status: str


@dataclass(frozen=True)
class Vendor:
    id: str
    name: str
    terms: str


@dataclass(frozen=True)
class TriageResult:
    pile: str
    reason: str
    due: str


def _pattern(pattern: re.Pattern[str], text: str, message: str) -> str:
    if not text or pattern.fullmatch(text) is None:
        raise ValueError(f"{message}: {text!r}")
    return text


def _date(text: str, field: str) -> str:
    if not text or _ISO_DATE.fullmatch(text) is None:
        raise ValueError(f"{field} must be a date as YYYY-MM-DD: {text!r}")
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field} must be a real calendar date: {text!r}") from exc
    return text


def _terms(text: str) -> str:
    if text not in TERMS_DAYS:
        raise ValueError(
            f"terms must be Net 15, Net 30, Net 45, Net 60 or Due on receipt: {text!r}"
        )
    return text


def _amount(text: str) -> int:
    cleaned = (text or "").strip()
    if _WHOLE_CENTS.fullmatch(cleaned) is None:
        raise ValueError(f"amount_cents must be whole cents: {text!r}")
    value = int(cleaned)
    if value <= 0:
        raise ValueError("amount_cents must be more than zero")
    return value


def _status(text: str) -> str:
    if text not in ("open", "paid"):
        raise ValueError(f"status must be open or paid: {text!r}")
    return text


def parse_invoices(path: str) -> list[Invoice]:
    invoices: list[Invoice] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            due = row["due_date"]
            invoices.append(
                Invoice(
                    number=_pattern(_INVOICE_NUMBER, row["invoice_number"], "must look like INV-8301"),
                    vendor_id=_pattern(_VENDOR_ID, row["vendor_id"], "must look like V001"),
                    invoice_date=_date(row["invoice_date"], "invoice_date"),
                    due_date=_date(due, "due_date") if due else None,
                    terms=_terms(row["terms"]),
                    amount_cents=_amount(row["amount_cents"]),
                    status=_status(row["status"]),
                )
            )
    return invoices


def parse_vendors(path: str) -> list[Vendor]:
    vendors: list[Vendor] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            name = row["vendor_name"]
            if not name:
                raise ValueError("vendor_name must not be empty")
            vendors.append(
                Vendor(
                    id=_pattern(_VENDOR_ID, row["vendor_id"], "must look like V001"),
                    name=name,
                    terms=_terms(row["terms"]),
                )
            )
    return vendors


def due_date(invoice_date: str, terms: str) -> str:
    return (date.fromisoformat(invoice_date) + timedelta(days=TERMS_DAYS[terms])).isoformat()


def add_days(iso: str, days: int) -> str:
    return (date.fromisoformat(iso) + timedelta(days=days)).isoformat()


def usd(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"{sign}${absolute // 100:,}.{absolute % 100:02d}"


def _metadata_value(field: str) -> str:
    lines = SKILL_FILE.read_text(encoding="utf-8").splitlines()
    in_metadata = False
    for line in lines:
        if line == "metadata:":
            in_metadata = True
            continue
        if not in_metadata:
            continue
        if line and not line[0].isspace():
            break
        key, separator, value = line.strip().partition(":")
        if separator and key == field:
            return value.strip().strip("\"'")
    raise ValueError(f"SKILL.md metadata.{field} is missing")


def labels() -> str:
    return f"brightline-ap {_metadata_value('version')}, {_metadata_value('policy')}"


def triage(
    invoice: Invoice,
    vendors: Sequence[Vendor],
    run_date: str,
    seen: set[str],
) -> TriageResult:
    vendor = next((v for v in vendors if v.id == invoice.vendor_id), None)
    terms = vendor.terms if vendor is not None else invoice.terms
    due = invoice.due_date if invoice.due_date is not None else due_date(invoice.invoice_date, terms)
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
            f"Amount {usd(invoice.amount_cents)} is over the {usd(CONTROLLER_LIMIT_CENTS)} controller limit",
            due,
        )
    if due <= urgent_by:
        return TriageResult("urgent", f"Due {due}, urgent by {urgent_by}", due)
    return TriageResult("ready", f"Due {due}, no exception", due)


def triage_batch(
    batch: Sequence[Invoice],
    vendors: Sequence[Vendor],
    ledger: Sequence[Invoice],
    run_date: str,
) -> dict[str, dict[str, int]]:
    summary = {pile: {"count": 0, "totalCents": 0} for pile in PILE_ORDER}
    seen = {invoice.number for invoice in ledger}
    for invoice in batch:
        result = triage(invoice, vendors, run_date, seen)
        summary[result.pile]["count"] += 1
        summary[result.pile]["totalCents"] += invoice.amount_cents
        seen.add(invoice.number)
    return summary


def _group_batch(
    batch: Sequence[Invoice],
    vendors: Sequence[Vendor],
    ledger: Sequence[Invoice],
    run_date: str,
) -> dict[str, list[tuple[Invoice, TriageResult]]]:
    grouped: dict[str, list[tuple[Invoice, TriageResult]]] = {pile: [] for pile in PILE_ORDER}
    seen = {invoice.number for invoice in ledger}
    for invoice in batch:
        result = triage(invoice, vendors, run_date, seen)
        grouped[result.pile].append((invoice, result))
        seen.add(invoice.number)
    return grouped


def report(
    batch: Sequence[Invoice],
    vendors: Sequence[Vendor],
    ledger: Sequence[Invoice],
    run_date: str,
) -> str:
    grouped = _group_batch(batch, vendors, ledger, run_date)
    lines: list[str] = [f"Triage for run date {run_date}, {labels()}"]
    for pile in PILE_ORDER:
        items = grouped[pile]
        total = sum(invoice.amount_cents for invoice, _ in items)
        lines.append(f"{pile}: {len(items)} invoices, total {usd(total)}")
        for invoice, result in items:
            lines.append(
                f"  {invoice.number}  {invoice.vendor_id}  {usd(invoice.amount_cents)}  {result.reason}"
            )
    counts = ", ".join(f"{len(grouped[pile])} {pile}" for pile in PILE_ORDER)
    lines.append(f"{len(batch)} invoices: {counts}")
    return "\n".join(lines)


def report_json(
    batch: Sequence[Invoice],
    vendors: Sequence[Vendor],
    ledger: Sequence[Invoice],
    run_date: str,
) -> str:
    grouped = _group_batch(batch, vendors, ledger, run_date)
    piles = {}
    for pile in PILE_ORDER:
        items = grouped[pile]
        piles[pile] = {
            "count": len(items),
            "totalCents": sum(invoice.amount_cents for invoice, _ in items),
            "invoices": [
                {
                    "number": invoice.number,
                    "vendorId": invoice.vendor_id,
                    "amountCents": invoice.amount_cents,
                    "due": result.due,
                    "reason": result.reason,
                }
                for invoice, result in items
            ],
        }
    total = sum(invoice.amount_cents for invoice in batch)
    return json.dumps(
        {
            "runDate": run_date,
            "labels": labels(),
            "total": {"count": len(batch), "totalCents": total},
            "piles": piles,
        },
        indent=2,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sort new invoices into the four AP piles.")
    parser.add_argument("--intake", required=True, help="CSV of new invoices")
    parser.add_argument("--vendors", required=True, help="CSV of vendors with their terms")
    parser.add_argument("--ledger", required=True, help="CSV of the AP export already seen")
    parser.add_argument("--run-date", required=True, help="ISO run date, for example 2027-03-08")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)

    batch = parse_invoices(args.intake)
    vendors = parse_vendors(args.vendors)
    ledger = parse_invoices(args.ledger)
    output = (
        report_json(batch, vendors, ledger, args.run_date)
        if args.json
        else report(batch, vendors, ledger, args.run_date)
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
