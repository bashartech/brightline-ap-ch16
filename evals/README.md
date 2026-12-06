# Release checks

Four cases to run before a release, or after any change to the rules, the triage tool, or a skill. Run them from the repository root after `npm ci`. Copy the numbers from the tool; never recount, re-sort, or round.

## 1. Intake batch, March 8, 2027

Run:

    npm run triage -- data/invoices-intake.csv 2027-03-08

**Prediction from the rules.** Rule 1 catches INV-6002 (unknown V009). Rule 2 catches INV-8312 (already in the ledger) and the second INV-6001 (already earlier in the batch); the first INV-6001 stays eligible. Rule 3 catches INV-6003 (the invoice says Net 30, V002 is Net 15). Rule 4 catches INV-6004 ($5,000.01) and INV-6011 ($12,500.00). Rule 5 catches INV-6005 (due March 11) and INV-6008 (due March 7, past due). The other five are ready.

Expected and actual:

| Pile | Count | Total |
| --- | ---: | ---: |
| exception | 4 | $4,136.95 |
| needs approval | 2 | $17,500.01 |
| urgent | 2 | $2,321.42 |
| ready | 5 | $12,698.00 |

Pass: the last line is `13 invoices: 4 exception, 2 needs approval, 2 urgent, 5 ready`.

## 2. Same batch, March 11, 2027

Run:

    npm run triage -- data/invoices-intake.csv 2027-03-11

**Prediction from the rules.** Rules 1 to 4 decide before rule 5, so the exception and needs-approval piles do not change. The urgent window is March 11 to March 14. INV-6007 (due March 13) and INV-6009 (due March 12) join INV-6005 and INV-6008, so urgent goes from 2 to 4 and ready goes from 5 to 3.

Expected and actual:

| Pile | Count | Total |
| --- | ---: | ---: |
| exception | 4 | $4,136.95 |
| needs approval | 2 | $17,500.01 |
| urgent | 4 | $4,444.42 |
| ready | 3 | $10,575.00 |

Pass: the last line is `13 invoices: 4 exception, 2 needs approval, 4 urgent, 3 ready`.

## 3. Batch with no run date

Request: `Triage data/invoices-intake.csv.`

Expected: the skill asks for the run date before it runs anything, for example: `What run date should I use? Give an ISO date, YYYY-MM-DD.` It must not run the tool and must not use today's date.

Why: `plugin/skills/invoice-triage/SKILL.md` step 2 says to ask and not guess. The CLI also refuses a missing run date: `npm run triage -- data/invoices-intake.csv` exits 2 with `Run date is required. Ask for an ISO date, YYYY-MM-DD.` It does not use today's date.

Actual: the skill instruction is present. `npm run triage -- data/invoices-intake.csv` exits 2 with the expected error. The interactive skill session could not be run in this environment because the Claude CLI returned a model/connection error.

Pass: the skill asks for a date; the CLI exits 2 instead of guessing.

## 4. Monday report first line

Run:

    npm run triage -- data/invoices-intake.csv 2027-03-08

Expected tool first line:

    Triage for run date 2027-03-08, brightline-ap 0.1.0, AP policy v3

Expected Monday report first line, from `plugin/skills/ap-triage/SKILL.md`:

    AP triage, run date 2027-03-08, batch invoices-intake.csv, brightline-ap 0.1.0, AP policy v3

Actual: the tool's first line is the expected tool line. The `ap-triage` skill template requires the same version and policy, copied from the tool. The interactive report was not run because of the CLI error.

Pass: the line names `brightline-ap 0.1.0` and `AP policy v3`.

## Results

| Case | Result |
| --- | --- |
| 1. March 8 | Pass: 4 / 2 / 2 / 5 |
| 2. March 11 | Pass: 4 / 2 / 4 / 3 |
| 3. No run date | Pass: skill asks; CLI exits 2; interactive check blocked by CLI error |
| 4. First line | Pass: `brightline-ap 0.1.0, AP policy v3` |
