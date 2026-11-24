# isky_extracting_solution — where we stopped (2026-11-24)

Working module, installed and green on Odoo 20. Resume here tomorrow.

## State

| Gate | Log | Result |
|---|---|---|
| Module alone | `claude/logs/ext7.log` | 0 failed, 0 errors of 15 |
| Whole stack (Mode A + cheque + extracts) | `claude/logs/ext_reg2.log` | 0 failed, 0 errors of 199 |
| Lints ×5 | — | all green |

Committed: `fa844bd` (module), `830218e` (PDF report), `0d68eb3` (the deduction grid following
the toggle), plus their record commits. **Nothing pushed.**

## What it does

`extract.extract` (the agreement) → `extract.line` (one مستخلص) → `extract.line.info` (its
deduction rows), plus `extract.deduction.type` for reusable statutory definitions and a wizard
that builds an extract from three typed values and a ticked list of deductions.

**The decoded arithmetic, which is the whole point** — the signed form's labels mislead twice:

```
works_excl   = works_incl / (1 + tax/100)
vat          = works_incl - works_excl
advance_rec  = works_incl * recovery_rate/100    <- INCLUSIVE base, though printed below (13)
pct deduction= works_excl * rate/100             <- EXCLUSIVE base
total_deduct = sum of all deductions
net_cumulative = works_incl - total_deduct + materials   <- INCLUSIVE, though labelled "(13+19)"
net_due      = net_cumulative - previously_paid
```

Reading item (20)'s label instead of its arithmetic loses the entire VAT — 14.8M on the
reference document. A test asserts it against the inclusive total **and** asserts it is not the
exclusive one.

Owner's rules, all implemented: typed works figure is tax-inclusive; raw materials are
cumulative with no tax and no deductions; previously-paid is computed but editable; exceeding
the advance warns rather than capping; no accounting in this phase.

## Known, deliberate gaps

- **3.01 EGP** will never reconcile against the paper: 3.00 is the form's own hand-rounding
  (three percentages each rounded up by exactly 1.00 — their implied bases differ, so it is a
  person, not a rule), 0.01 is per-row currency rounding. Explained in the test file; do not
  "fix" it.
- Rows on the paper form with **no field behind them yet**: (2) أعمال إضافية, (5) فروق الأسعار,
  (9) أوامر التغيير, (14) تأمين الأعمال المنفذة, and the header's أوامر التغيير المعتمدة /
  الخصومات المعتمدة / قيمة التعاقد المعدلة and the duration block. The report prints the
  numbering it has; these are additive when wanted.

## Suggested next steps

1. The fields above, if the client needs them on the printed form.
2. A state machine worth having: draft → approved → paid, with the approval signatures the
   paper form carries as recorded approvals rather than ink.
3. `extract.extract` is an awkward name for the agreement (`extract.agreement` reads better).
   Cheap now, never cheaper. Owner's call; nothing depends on it.
4. Accounting, when that phase comes — explicitly out of scope today.
