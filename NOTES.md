# Notes

## What the repository does (at ch14)
- `src/due-date.ts` and `py/brightline_ap/due_date.py`: the one due-date engine, with `Terms` as a literal type.
- `src/due-by-friday.ts`: the payment list. `npm run due -- 2027-03-05` gives 8 invoices, $19,229.53.
- `src/reconcile.ts`: checks stated due dates against the rule. 0 mismatches in `invoices.csv`, 2 in `invoices-check.csv`.
- `src/schemas.ts`, `src/load-invoices.ts`: every record checked at the edge. `invoices-messy.csv` gives 11 valid, 4 errors.
- `scripts/ap-api.ts` and `src/ap-client.ts`: the local sample API and the async client. Key in `.env` only.

## How changes reach main (from Chapter 15)
- Every change is a pull request. `REVIEW.md` holds the review rules and the risk tiers. `.github/CODEOWNERS` names who must approve the high tier.
- Required checks in `.github/workflows/ci.yml`, three jobs: `checks` (both type checks, both test suites, Ruff), `tests-unchanged` and `no-secrets`.
- AI review gives findings. It never approves, and it never blocks on its own.
- A change that moves money gets a brief in `changes/`.

## Flags
- `PAY_WEEKEND_RULE=on` turns on the weekend rule: 10 invoices, $33,109.53 for March 5. It is off by default, so `main` gives 8 invoices, $19,229.53, until AP approves the policy.


## TASK 2:

| Job | Piece | Why |
| --- | --- | --- |
| 1. Read the new batch file | Built-in tool | The agent can already read a file |
| 2. Work out which invoices are due within three days of the run date | Your own tested code | A number people act on, so code works it out and tests hold it |
| 3. Write the Monday report in the shape the AP team reads | A skill that runs tested code | The steps and the report's shape are judgment, so they go in a skill. The sorting and totals stay in code |
| 4. Check a vendor's tax form in the purchasing system | A connector | Another system, which the agent cannot reach on its own. A tax form is sensitive, so it should be read-only |
| 5. Never change a vendor's terms in `data/vendors.csv` | A setting (a deny rule) | It must hold even if the agent ignores the words |
| 6. Read two years of old statements to find one vendor's past disputes | A subagent | It is side work. The reading stays in the helper's own context, and this session gets only the result |


----------------

Please make a branch called setup from main, and replace @your-github-name in .github/CODEOWNERS with @<bashartech>. Commit it, push the branch, and open a pull request with gh pr create --fill

## Manifest and Plugin Details

| Manifest | Who made it? | Version | Hooks | Scripts | Connectors | Skills |
|----------|--------------|---------|-------|---------|------------|--------|
| plugin/plugin.json (Agent Plugins 1.0.0) | Brightline builders and Ana Morales | 0.1.0 | GitHub Actions ci.yml runs on push and pull request: `npm test`, `npm run typecheck`, `npm run test:py`, `npm run check:py` | `src/triage.ts`, `src/due-by-friday.ts`, `scripts/ap-api.ts`, `scripts/ap-client.ts`, `plugin/skills/invoice-triage/scripts/triage.py` | `apdata` connector, `npx -y @modelcontextprotocol/server-filesystem@2.1.0 ./data` (read‑only, folder `./data`) | `invoice-triage`: follows SKILL.md, asks for run date, reports piles, never decides pay/approve/reject. `ap-triage`: Monday report, reads files, reports fixed shape, never decides. `due-by-friday`: reads invoices due by a date. All skills use only the six fields, never decide pay/approve/reject, never edit data. |
| plugin/.claude-plugin/plugin.json (Claude manifest) | Brightline builders and Ana Morales | 0.1.0 | N/A (manifest static; hooks defined in GitHub Actions) | Same scripts as above, referenced via `data_folder` setting | Same `apdata` connector, Claude manifest uses `${user_config.data_folder}` (read‑only) | Same skills; steps match description, no send/upload/delete. |

## TASK 12: Repeatable checks

- Case 1, March 8: predicted 4 exception / 2 needs approval / 2 urgent / 5 ready; `npm run triage -- data/invoices-intake.csv 2027-03-08` printed the same, with totals $4,136.95 / $17,500.01 / $2,321.42 / $12,698.00.
- Case 2, March 11: predicted exception and needs approval unchanged; rule 5 moves INV-6007 (March 13) and INV-6009 (March 12) into urgent. Actual: 4 / 2 / 4 / 3; urgent $4,444.42, ready $10,575.00.
- Case 3, no run date: the skill's step 2 says to ask for the date and not guess. The CLI now also refuses a missing date: `npm run triage -- data/invoices-intake.csv` exits 2 with `Run date is required. Ask for an ISO date, YYYY-MM-DD.` The interactive check could not run because of the Claude CLI model/connection error.
- Case 4, Monday report first line: `Triage for run date 2027-03-08, brightline-ap 0.1.0, AP policy v3`; the `ap-triage` report carries the same version and policy.
- Surprise: the missing-date case was the only one that needed a code change; the CLI used to fall back to today's date, and now it exits 2, so the skill's question has a second guard.