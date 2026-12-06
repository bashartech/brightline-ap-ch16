import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { records, readData } from "../src/csv.ts";
import { InvoiceSchema, VendorSchema, type Invoice, type Vendor } from "../src/schemas.ts";
import { report, triage, triageBatch } from "../src/triage.ts";

const RUN_DATE = "2027-03-08";

const vendors: Vendor[] = records(readData("vendors.csv")).map((r) =>
  VendorSchema.parse({ id: r["vendor_id"], name: r["vendor_name"], terms: r["terms"] }),
);

function parseInvoices(csv: string): Invoice[] {
  return records(csv).map((r) =>
    InvoiceSchema.parse({
      number: r["invoice_number"],
      vendorId: r["vendor_id"],
      invoiceDate: r["invoice_date"],
      dueDate: r["due_date"] === "" ? null : r["due_date"],
      terms: r["terms"],
      amountCents: Number(r["amount_cents"]),
      status: r["status"],
    }),
  );
}

// A neutral invoice: known vendor, matching terms, small amount, due far away.
function invoice(over: Partial<Invoice> = {}): Invoice {
  return {
    number: "INV-9001",
    vendorId: "V001",
    invoiceDate: "2027-02-01",
    dueDate: "2027-03-31",
    terms: "Net 30",
    amountCents: 10000,
    status: "open",
    ...over,
  };
}

const noSeen = new Set<string>();

// One test per rule, in the sheet's order.

test("rule 1: unknown vendor is an exception", () => {
  const r = triage(invoice({ vendorId: "V999" }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "exception");
  assert.match(r.reason ?? "", /vendor/i);
  assert.equal(r.due, "2027-03-31");
});

test("rule 2: a number already seen is an exception", () => {
  const seen = new Set([invoice().number]);
  const r = triage(invoice(), vendors, RUN_DATE, seen);
  assert.equal(r.pile, "exception");
  assert.match(r.reason ?? "", /duplicate/i);
  assert.equal(r.due, "2027-03-31");
});

test("rule 3: terms that differ from the vendor's are an exception", () => {
  const r = triage(invoice({ terms: "Net 15" }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "exception");
  assert.match(r.reason ?? "", /terms/i);
  assert.equal(r.due, "2027-03-31");
});

test("rule 4: more than $5,000.00 needs controller approval", () => {
  const r = triage(invoice({ amountCents: 500001 }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "needs approval");
  assert.equal(r.due, "2027-03-31");
});

test("rule 5: due on the run date is urgent", () => {
  const r = triage(invoice({ dueDate: RUN_DATE }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "urgent");
  assert.equal(r.due, RUN_DATE);
});

test("rule 6: everything else is ready to pay", () => {
  const r = triage(invoice(), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "ready");
  assert.equal(r.due, "2027-03-31");
});

// The due-date rule: a blank due date is the invoice date plus the vendor's terms,
// through the due-date tool. V002 is Net 15; the invoice says Net 30, so only the
// vendor's terms give 2027-02-27 + 15 days = 2027-03-14.
test("a blank due date comes from the due-date tool using the vendor's terms", () => {
  const r = triage(
    invoice({ vendorId: "V002", terms: "Net 30", invoiceDate: "2027-02-27", dueDate: null }),
    vendors,
    RUN_DATE,
    noSeen,
  );
  assert.equal(r.due, "2027-03-14");
});

// One test per case in the "Cases I check by hand" table.

test("case: $5,000.01 needs controller approval", () => {
  const r = triage(invoice({ amountCents: 500001 }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "needs approval");
});

test("case: $5,000.00 is not large by size alone", () => {
  const r = triage(invoice({ amountCents: 500000 }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "ready");
});

test("case: due exactly three days after the run date is urgent", () => {
  const r = triage(invoice({ dueDate: "2027-03-11" }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "urgent");
});

test("case: due four days after the run date is not urgent by date alone", () => {
  const r = triage(invoice({ dueDate: "2027-03-12" }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "ready");
});

test("case: $12,500.00 due tomorrow needs controller approval (rule 4 before rule 5)", () => {
  const r = triage(invoice({ amountCents: 1250000, dueDate: "2027-03-09" }), vendors, RUN_DATE, noSeen);
  assert.equal(r.pile, "needs approval");
});

test("case: a duplicate from an unknown vendor is an exception for the unknown vendor (rule 1 before rule 2)", () => {
  const r = triage(invoice({ vendorId: "V999" }), vendors, RUN_DATE, new Set([invoice().number]));
  assert.equal(r.pile, "exception");
  assert.match(r.reason ?? "", /vendor/i);
});

// The batch summary. Expected per-pile numbers are left as TODO on purpose.
test("triageBatch counts and totals each pile for the intake batch", () => {
  const batch = parseInvoices(readData("invoices-intake.csv"));
  const ledger = parseInvoices(readData("invoices.csv"));
  const summary = triageBatch(batch, vendors, ledger, RUN_DATE);

  const piles = ["exception", "needs approval", "urgent", "ready"] as const;

  assert.deepEqual(Object.keys(summary).sort(), [...piles].sort());

  for (const pile of piles) {
    assert.ok(Number.isInteger(summary[pile].totalCents), `${pile} total is whole cents`);
  }
  assert.equal(
    piles.reduce((n, p) => n + summary[p].count, 0),
    batch.length,
  );
  assert.equal(
    piles.reduce((n, p) => n + summary[p].totalCents, 0),
    batch.reduce((n, i) => n + i.amountCents, 0),
  );

  // TODO: fill the per-pile counts and totals from the rules sheet; do not invent them.
  // assert.equal(summary["exception"].count, ???);
  // assert.equal(summary["exception"].totalCents, ???);
  // assert.equal(summary["needs approval"].count, ???);
  // assert.equal(summary["needs approval"].totalCents, ???);
  // assert.equal(summary["urgent"].count, ???);
  // assert.equal(summary["urgent"].totalCents, ???);
  // assert.equal(summary["ready"].count, ???);
  // assert.equal(summary["ready"].totalCents, ???);
});

test("the report's first line names the skill's version and policy", () => {
  const batch = parseInvoices(readData("invoices-intake.csv"));
  const ledger = parseInvoices(readData("invoices.csv"));
  const first = report(batch, vendors, ledger, RUN_DATE).split("\n")[0];
  assert.equal(first, "Triage for run date 2027-03-08, brightline-ap 0.1.0, AP policy v3");
});

test("the triage CLI refuses a missing run date instead of using today", () => {
  const root = fileURLToPath(new URL("..", import.meta.url));
  const cli = fileURLToPath(new URL("../src/triage.ts", import.meta.url));
  const intake = fileURLToPath(new URL("../data/invoices-intake.csv", import.meta.url));
  const run = spawnSync(process.execPath, [cli, intake], { cwd: root, encoding: "utf8" });

  assert.equal(run.status, 2);
  assert.match(String(run.stderr), /Run date is required/);
  assert.match(String(run.stderr), /YYYY-MM-DD/);
  assert.equal(String(run.stdout), "");
});
