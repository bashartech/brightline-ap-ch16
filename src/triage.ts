// Sort a batch of new invoices into the four AP piles, in the order the rules give.
// Run: npm run triage -- data/invoices-intake.csv 2027-03-08
//      npm run triage -- data/invoices-intake.csv 2027-03-08 --json
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { records, readData } from "./csv.ts";
import { dueDate } from "./due-date.ts";
import { usd } from "./money.ts";
import { InvoiceSchema, VendorSchema, type Invoice, type Vendor } from "./schemas.ts";

export type Pile = "exception" | "needs approval" | "urgent" | "ready";
export type TriageResult = { pile: Pile; reason: string; due: string };
export type PileSummary = { count: number; totalCents: number };
export type BatchSummary = Record<Pile, PileSummary>;

// AP policy v3, section 4.1 (see docs/ap-triage-rules.md): over $5,000.00, not at it.
export const CONTROLLER_LIMIT_CENTS = 5_000 * 100;
export const URGENT_DAYS = 3;

const PILES: Pile[] = ["exception", "needs approval", "urgent", "ready"];
const SKILL_PATH = new URL("../plugin/skills/invoice-triage/SKILL.md", import.meta.url);

function metadataValue(field: string): string {
  const lines = readFileSync(SKILL_PATH, "utf8").split(/\r?\n/);
  const start = lines.findIndex((line) => /^metadata:\s*$/.test(line));
  if (start === -1) {
    throw new Error("SKILL.md has no metadata block");
  }
  const pattern = new RegExp(`^\\s+${field}:\\s*(.*)$`);
  for (const line of lines.slice(start + 1)) {
    if (/^\S/.test(line)) {
      break;
    }
    const match = pattern.exec(line);
    if (match !== null) {
      return (match[1] ?? "").trim().replace(/^["']|["']$/g, "");
    }
  }
  throw new Error(`SKILL.md metadata.${field} is missing`);
}

export function version(): string {
  return metadataValue("version");
}

export function policy(): string {
  return metadataValue("policy");
}

export function labels(): string {
  return `brightline-ap ${version()}, ${policy()}`;
}

function addDays(iso: string, days: number): string {
  const date = new Date(`${iso}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

export function triage(
  invoice: Invoice,
  vendors: Vendor[],
  runDate: string,
  seen: ReadonlySet<string>,
): TriageResult {
  const vendor = vendors.find((v) => v.id === invoice.vendorId);
  const due = invoice.dueDate ?? dueDate(invoice.invoiceDate, vendor ? vendor.terms : invoice.terms);
  const urgentBy = addDays(runDate, URGENT_DAYS);

  // The first rule that matches decides the pile, so the order here is the rule order.
  if (vendor === undefined) {
    return { pile: "exception", reason: `Unknown vendor ${invoice.vendorId}`, due };
  }
  if (seen.has(invoice.number)) {
    return { pile: "exception", reason: `Possible duplicate: ${invoice.number} already seen`, due };
  }
  if (invoice.terms !== vendor.terms) {
    return {
      pile: "exception",
      reason: `Terms mismatch: invoice says ${invoice.terms}, vendor on file is ${vendor.terms}`,
      due,
    };
  }
  if (invoice.amountCents > CONTROLLER_LIMIT_CENTS) {
    return {
      pile: "needs approval",
      reason: `Amount ${usd(invoice.amountCents)} is over the ${usd(CONTROLLER_LIMIT_CENTS)} controller limit`,
      due,
    };
  }
  if (due <= urgentBy) {
    return { pile: "urgent", reason: `Due ${due}, urgent by ${urgentBy}`, due };
  }
  return { pile: "ready", reason: `Due ${due}, no exception`, due };
}

export function triageBatch(
  batch: Invoice[],
  vendors: Vendor[],
  ledger: Invoice[],
  runDate: string,
): BatchSummary {
  const summary: BatchSummary = {
    exception: { count: 0, totalCents: 0 },
    "needs approval": { count: 0, totalCents: 0 },
    urgent: { count: 0, totalCents: 0 },
    ready: { count: 0, totalCents: 0 },
  };
  const seen = new Set(ledger.map((i) => i.number));
  for (const invoice of batch) {
    const { pile } = triage(invoice, vendors, runDate, seen);
    summary[pile].count += 1;
    summary[pile].totalCents += invoice.amountCents;
    seen.add(invoice.number);
  }
  return summary;
}

export type TriageLine = TriageResult & { invoice: Invoice };

function groupBatch(
  batch: Invoice[],
  vendors: Vendor[],
  ledger: Invoice[],
  runDate: string,
): Record<Pile, TriageLine[]> {
  const grouped: Record<Pile, TriageLine[]> = {
    exception: [],
    "needs approval": [],
    urgent: [],
    ready: [],
  };
  const seen = new Set(ledger.map((i) => i.number));
  for (const invoice of batch) {
    const result = triage(invoice, vendors, runDate, seen);
    grouped[result.pile].push({ ...result, invoice });
    seen.add(invoice.number);
  }
  return grouped;
}

export function report(
  batch: Invoice[],
  vendors: Vendor[],
  ledger: Invoice[],
  runDate: string,
): string {
  const grouped = groupBatch(batch, vendors, ledger, runDate);
  const lines: string[] = [`Triage for run date ${runDate}, ${labels()}`];
  for (const pile of PILES) {
    const items = grouped[pile];
    const total = items.reduce((sum, x) => sum + x.invoice.amountCents, 0);
    lines.push(`${pile}: ${items.length} invoices, total ${usd(total)}`);
    for (const { invoice, reason } of items) {
      lines.push(`  ${invoice.number}  ${invoice.vendorId}  ${usd(invoice.amountCents)}  ${reason}`);
    }
  }
  const counts = PILES.map((pile) => `${grouped[pile].length} ${pile}`).join(", ");
  lines.push(`${batch.length} invoices: ${counts}`);
  return lines.join("\n");
}

export function reportJson(
  batch: Invoice[],
  vendors: Vendor[],
  ledger: Invoice[],
  runDate: string,
): string {
  const grouped = groupBatch(batch, vendors, ledger, runDate);
  const total = batch.reduce((sum, invoice) => sum + invoice.amountCents, 0);
  const piles = Object.fromEntries(
    PILES.map((pile) => {
      const items = grouped[pile];
      return [
        pile,
        {
          count: items.length,
          totalCents: items.reduce((sum, x) => sum + x.invoice.amountCents, 0),
          invoices: items.map(({ invoice, due, reason }) => ({
            number: invoice.number,
            vendorId: invoice.vendorId,
            amountCents: invoice.amountCents,
            due,
            reason,
          })),
        },
      ];
    }),
  );
  return JSON.stringify(
    { runDate, labels: labels(), total: { count: batch.length, totalCents: total }, piles },
    null,
    2,
  );
}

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

function parseVendors(csv: string): Vendor[] {
  return records(csv).map((r) =>
    VendorSchema.parse({ id: r["vendor_id"], name: r["vendor_name"], terms: r["terms"] }),
  );
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const args = process.argv.slice(2);
  const json = args.includes("--json");
  const positional = args.filter((a) => !a.startsWith("--"));
  const batchFile = positional[0] ?? "data/invoices-intake.csv";
  const runDate = positional[1];
  if (runDate === undefined) {
    console.error("Run date is required. Ask for an ISO date, YYYY-MM-DD.");
    process.exit(2);
  }

  const batch = parseInvoices(readFileSync(batchFile, "utf8"));
  const vendors = parseVendors(readData("vendors.csv"));
  const ledger = parseInvoices(readData("invoices.csv"));
  console.log(json ? reportJson(batch, vendors, ledger, runDate) : report(batch, vendors, ledger, runDate));
}
