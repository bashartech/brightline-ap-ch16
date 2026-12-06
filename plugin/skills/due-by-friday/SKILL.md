---
name: due-by-friday
description: List the open invoices Brightline must pay by a cutoff date the person gives, with the count and total, from the tested due-list script. Use when someone asks what is due by a date, such as this Friday. Works inside the brightline-ap repository.
license: Proprietary. Brightline Wholesale Supply, for training use.
compatibility: Needs Node.js 24 or later inside the brightline-ap repository.
metadata:
  author: Brightline builders
---

The cutoff date comes after the skill's name, such as `/due-by-friday 2027-03-12`. If no date is given, ask for one. Never work out a date yourself, not even "this Friday".

Run `npm run due -- <cutoff date as YYYY-MM-DD>`. If the person mentions the weekend rule, run it again with `PAY_WEEKEND_RULE=on`.

Report the invoice count and total exactly as the script prints them. Never add, round or recompute a number.
