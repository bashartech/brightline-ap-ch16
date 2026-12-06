---
name: invoice-triage
description: "Sorts a new batch of accounts-payable invoices into four piles — exception, needs approval, urgent, and ready — with the tested triage tool, then reports each pile's count and total, each invoice with its reason, and who acts on each pile. Use it every Monday before the payment run, on the new batch with the vendor list and the AP export (ledger). Do not use it to pay, approve, or reject an invoice; do not use it to edit the AP export or vendor terms; and do not use it on paid or already-settled invoices. Inside the repository run `npm run triage`; anywhere else run the bundled `scripts/triage.py`. The rule order and hand-checked cases are in references/ap-triage-rules.md."
metadata:
  author: "Ana Morales"
  version: "0.1.0"
  policy: "AP policy v3"
---

# Invoice triage

Sort a new batch of invoices into the four AP piles. Use this every Monday before
the payment run. It sorts invoices; it never decides to pay, approve, or reject one.

## 1. Find the three files

You need three CSV files. If one is missing, ask for it before running anything.

- **Intake** — the batch of new invoices. In the repository this is usually `data/invoices-intake.csv`.
- **Vendors** — the vendor list with the terms on file, usually `data/vendors.csv`.
- **Ledger** — the AP export already seen, usually `data/invoices.csv`.

Confirm the three paths with the person before you run the tool.

## 2. Get the run date

Ask for the run date if it is not already given. It must be an ISO date, `YYYY-MM-DD`.
Do not guess it and do not quietly use today's date.

## 3. Run the tested tool

Do not sort invoices by hand and do not reimplement the rules. Run the tested tool
and copy its numbers exactly.

Inside this repository:

    npm run triage -- <intake.csv> <run date>

Anywhere else (a product that loads this skill but has no repository):

    python scripts/triage.py --intake <intake.csv> --vendors <vendors.csv> --ledger <ledger.csv> --run-date <run date>

Add `--json` to either command when the caller wants JSON.

Report what the tool prints: each pile with its count and total, each invoice with
its reason, and the final summary line. Copy the counts, totals, due dates, and
reasons exactly. Never round, recount, re-sort, or edit them.

## The rules

The rule order, pile meanings, and hand-checked cases are in
`references/ap-triage-rules.md`. Read that file and follow it. Do not restate the
rules here and do not work them out from memory.

## Never

- Never decide that an invoice should be paid, approved, or rejected. A person decides.
- Never edit the AP export, the vendor list, or vendor terms to make an invoice fit a pile.
- Never triage paid or already-settled invoices.
- Never work out a due date, count, or total by hand. Use the tool.
- Never change a number the tool reports.

## Who acts on each pile

End your report with this list, as the rules sheet gives it:

- **Exception** — AP lead.
- **Needs approval** — the controller signs before it can be paid.
- **Urgent** — AP clerk, today.
- **Ready** — AP clerk, in the normal payment run.
