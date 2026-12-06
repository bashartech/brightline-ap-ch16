// The rules sheet and every copy of its rule must agree, so none can move alone.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { usd } from "../src/money.ts";
import { CONTROLLER_LIMIT_CENTS, policy } from "../src/triage.ts";

const sheet = readFileSync(new URL("../docs/ap-triage-rules.md", import.meta.url), "utf8");
const rule4 = sheet.split(/\r?\n/).find((line) => line.includes("**Large amount.**")) ?? "";
// Rule 4 says the amount twice, and both must be the limit.
const amounts = [...new Set(rule4.match(/\$[\d,]+\.\d\d/g) ?? [])];

function cents(expression: string): number {
  return expression
    .replace(/_/g, "")
    .split("*")
    .map((part) => Number(part.trim()))
    .reduce((product, value) => product * value, 1);
}

function limitIn(file: string): number {
  const text = readFileSync(new URL(`../${file}`, import.meta.url), "utf8");
  const found = /CONTROLLER_LIMIT_CENTS = ([^;\n]+)/.exec(text);
  assert.ok(found, `${file} has no CONTROLLER_LIMIT_CENTS`);
  return cents(found[1] ?? "");
}

test("rule 4 names the limit in src/triage.ts", () => {
  assert.deepEqual(amounts, [usd(CONTROLLER_LIMIT_CENTS)], `rule 4 says: ${rule4}`);
});

test("rule 4 names the limit in the skill's script", () => {
  const limit = limitIn("plugin/skills/invoice-triage/scripts/triage.py");
  assert.deepEqual(amounts, [usd(limit)], `rule 4 says: ${rule4}`);
});

test("rule 4 names the limit in the Python engine", () => {
  const limit = limitIn("py/brightline_ap/triage.py");
  assert.deepEqual(amounts, [usd(limit)], `rule 4 says: ${rule4}`);
});

test("the sheet's source line names the skill's policy", () => {
  const onSheet = /comes from (AP policy v\d+)/.exec(sheet)?.[1];
  assert.ok(onSheet, "the sheet has no source line");
  assert.equal(onSheet, policy(), `the sheet says ${onSheet}, and the skill says ${policy()}`);
});
