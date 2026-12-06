---
name: ap-triage
description: The Monday AP triage report, started by a person by name with the batch file and run date, for example ap-triage data/invoices-intake.csv 2027-03-08. Produces the fixed report the AP team reads. Use only when a person asks for the AP triage report or runs ap-triage.
license: Proprietary. Brightline Wholesale Supply, for training use.
metadata:
  author: Ana Morales (AP analyst) and the Brightline builders
---

# The Monday AP triage report

The person gives a batch file and a run date after the skill's name. If either is missing, ask for it before doing anything.

1. Follow the invoice-triage skill's steps to run the tested tool on that file and date.
2. Write the report in exactly this shape, with every number copied from the tool's output:

```text
AP triage, run date <YYYY-MM-DD>, batch <file name>, <plugin version and policy, as the tool printed them>
Exception: <count> invoices, <total>      -> AP lead
Needs controller approval: <count>, <total> -> controller
Urgent: <count>, <total>                   -> AP clerk, today
Ready to pay: <count>, <total>             -> next payment run

Exceptions:
- <invoice>  <vendor>  <amount>  <reason>
```

3. Stop. Do not offer to pay, approve, email or change anything.

This skill only reads files and reports. It takes no action, so it may also be loaded automatically.
