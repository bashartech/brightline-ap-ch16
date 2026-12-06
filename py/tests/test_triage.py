from typing import Any

import pytest

from brightline_ap.data import read_data
from brightline_ap.schemas import InvoiceModel
from brightline_ap.triage import (
    Pile,
    invoices_from_csv,
    triage,
    triage_batch,
    vendors_from_csv,
)

RUN_DATE = "2027-03-08"

VENDORS = vendors_from_csv(read_data("vendors.csv"))
NO_SEEN: set[str] = set()


def invoice(**over: Any) -> InvoiceModel:
    data: dict[str, Any] = {
        "number": "INV-9001",
        "vendor_id": "V001",
        "invoice_date": "2027-02-01",
        "due_date": "2027-03-31",
        "terms": "Net 30",
        "amount_cents": 10000,
        "status": "open",
    }
    data.update(over)
    return InvoiceModel.model_validate(data)


# One test per rule, in the sheet's order.


def test_rule_1_unknown_vendor_is_an_exception() -> None:
    result = triage(invoice(vendor_id="V999"), VENDORS, RUN_DATE, NO_SEEN)
    assert result.pile == "exception"
    assert "vendor" in result.reason.lower()
    assert result.due == "2027-03-31"


def test_rule_2_seen_number_is_an_exception() -> None:
    seen = {invoice().number}
    result = triage(invoice(), VENDORS, RUN_DATE, seen)
    assert result.pile == "exception"
    assert "duplicate" in result.reason.lower()


def test_rule_3_terms_mismatch_is_an_exception() -> None:
    result = triage(invoice(terms="Net 15"), VENDORS, RUN_DATE, NO_SEEN)
    assert result.pile == "exception"
    assert "terms" in result.reason.lower()


def test_rule_4_over_the_limit_needs_approval() -> None:
    result = triage(invoice(amount_cents=500001), VENDORS, RUN_DATE, NO_SEEN)
    assert result.pile == "needs approval"


def test_rule_5_due_on_the_run_date_is_urgent() -> None:
    result = triage(invoice(due_date=RUN_DATE), VENDORS, RUN_DATE, NO_SEEN)
    assert result.pile == "urgent"


def test_rule_6_everything_else_is_ready() -> None:
    result = triage(invoice(), VENDORS, RUN_DATE, NO_SEEN)
    assert result.pile == "ready"


# A blank due date is the invoice date plus the vendor's terms, through due_date.
# V002 is Net 15; the invoice says Net 30, so only the vendor's terms give 2027-03-14.
def test_blank_due_date_uses_the_vendor_terms() -> None:
    result = triage(
        invoice(vendor_id="V002", terms="Net 30", invoice_date="2027-02-27", due_date=None),
        VENDORS,
        RUN_DATE,
        NO_SEEN,
    )
    assert result.due == "2027-03-14"


# One test per case in the "Cases I check by hand" table.
@pytest.mark.parametrize(
    ("over", "expected"),
    [
        ({"amount_cents": 500001}, "needs approval"),
        ({"amount_cents": 500000}, "ready"),
        ({"due_date": "2027-03-11"}, "urgent"),
        ({"due_date": "2027-03-12"}, "ready"),
        ({"amount_cents": 1250000, "due_date": "2027-03-09"}, "needs approval"),
    ],
)
def test_hand_checked_cases(over: dict[str, Any], expected: Pile) -> None:
    assert triage(invoice(**over), VENDORS, RUN_DATE, NO_SEEN).pile == expected


def test_duplicate_from_unknown_vendor_reports_the_vendor_first() -> None:
    result = triage(invoice(vendor_id="V999"), VENDORS, RUN_DATE, {invoice().number})
    assert result.pile == "exception"
    assert "vendor" in result.reason.lower()


def test_intake_batch_counts_and_totals() -> None:
    batch = invoices_from_csv(read_data("invoices-intake.csv"))
    ledger = invoices_from_csv(read_data("invoices.csv"))
    summary = triage_batch(batch, VENDORS, ledger, RUN_DATE)

    assert sum(s.count for s in summary.values()) == len(batch)
    assert summary["exception"].count == 4
    assert summary["exception"].total_cents == 413695
    assert summary["needs approval"].count == 2
    assert summary["needs approval"].total_cents == 1750001
    assert summary["urgent"].count == 2
    assert summary["urgent"].total_cents == 232142
    assert summary["ready"].count == 5
    assert summary["ready"].total_cents == 1269800
