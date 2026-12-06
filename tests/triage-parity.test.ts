import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { records, readData } from "../src/csv.ts";
import { InvoiceSchema, VendorSchema, type Invoice, type Vendor } from "../src/schemas.ts";
import { labels, triage, triageBatch, type Pile } from "../src/triage.ts";

const RUN_DATE = "2027-03-08";
const PILES: Pile[] = ["exception", "needs approval", "urgent", "ready"];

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

function expectedPiles(batch: Invoice[], ledger: Invoice[]): Record<Pile, string[]> {
  const grouped: Record<Pile, string[]> = {
    exception: [],
    "needs approval": [],
    urgent: [],
    ready: [],
  };
  const seen = new Set(ledger.map((i) => i.number));
  for (const invoice of batch) {
    const { pile } = triage(invoice, vendors, RUN_DATE, seen);
    grouped[pile].push(invoice.number);
    seen.add(invoice.number);
  }
  return grouped;
}

type PileReport = {
  count: number;
  totalCents: number;
  invoices: { number: string; vendorId: string; amountCents: number; due: string; reason: string }[];
};

type ParityJson = {
  runDate: string;
  labels: string;
  total: { count: number; totalCents: number };
  piles: Record<Pile, PileReport>;
};

test("the Python triage copy agrees with triageBatch on the intake batch", () => {
  const batch = parseInvoices(readData("invoices-intake.csv"));
  const ledger = parseInvoices(readData("invoices.csv"));
  const expected = triageBatch(batch, vendors, ledger, RUN_DATE);

  const python = process.env["PYTHON"] ?? (process.platform === "win32" ? "python" : "python3");
  const script = fileURLToPath(new URL("../plugin/skills/invoice-triage/scripts/triage.py", import.meta.url));
  const run = spawnSync(
    python,
    [
      script,
      "--intake",
      fileURLToPath(new URL("../data/invoices-intake.csv", import.meta.url)),
      "--vendors",
      fileURLToPath(new URL("../data/vendors.csv", import.meta.url)),
      "--ledger",
      fileURLToPath(new URL("../data/invoices.csv", import.meta.url)),
      "--run-date",
      RUN_DATE,
      "--json",
    ],
    { encoding: "utf8" },
  );
  assert.equal(run.status, 0, String(run.stderr ?? ""));

  const actual = JSON.parse(String(run.stdout)) as ParityJson;
  const grouped = expectedPiles(batch, ledger);

  assert.equal(actual.runDate, RUN_DATE);
  assert.equal(actual.labels, labels());
  assert.equal(actual.total.count, batch.length);
  assert.equal(
    actual.total.totalCents,
    batch.reduce((sum, invoice) => sum + invoice.amountCents, 0),
  );
  assert.deepEqual(Object.keys(actual.piles).sort(), [...PILES].sort());

  for (const pile of PILES) {
    assert.equal(actual.piles[pile].count, expected[pile].count, `${pile} count`);
    assert.equal(actual.piles[pile].totalCents, expected[pile].totalCents, `${pile} total`);
    assert.deepEqual(
      actual.piles[pile].invoices.map((invoice) => invoice.number),
      grouped[pile],
      `${pile} invoices`,
    );
  }
});
