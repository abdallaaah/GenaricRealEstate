# Bug Backlog — pre-existing issues found during verification

Rule: a bug goes here if it does NOT block installing the new layers (L0, L1 bridge, L2, L3, L4, sales_cheques). A bug that blocks installation is fixed in the current phase, on the developer_18 branch, never in legacy repos.

Status values: OPEN, FIXED-IN-NEW, NEEDS-REVIEW, WONT-FIX, REVERTED.

## Blocked-installation fixes (developer_18 modules only, no legacy files touched)

These blocked installation, so per the rule above they were fixed in-phase rather than parked. All in `isky_18_realestate_developer_*` only. Full reasoning per item is in `decisions_log.md`.

| # | Module / file | Symptom | Type | Blocks new layers? | Status |
|---|---|---|---|---|---|
| 1 | L0 `unit_inventory` ← L2 `sales_crm/models/config/installment_mixin.py` | `real.estate.unit` (L0) `_inherit`s `installment.mixin`, defined in L2; L0 could not install alone | L0→L2 layering | YES | FIXED-IN-NEW |
| 2 | L0 `unit_inventory/models/__init__.py` | `core` imported before `config`; `_inherit` parent not yet built at registry-build time | import order | YES | FIXED-IN-NEW |
| 3 | L0 `unit_inventory/models/core/sequence.py` | dead class (`ssdsdsdd`) inheriting `account`'s `sequence.mixin` (undeclared dep); body called `_()` without importing it | dead code | YES | FIXED-IN-NEW (deleted) |
| 4 | L0 `unit_inventory/models/config/archive_place.py` | `One2many('sale.proposal', ...)` + dependent compute, from L0 into L2 | L0→L2 layering | YES | FIXED-IN-NEW |
| 5 | L0 ← L2 `down.payment.increase`, `installment.template`, `maintenance.template` | L0 `real.estate.unit` Many2ones to three config models defined in L2 | L0→L2 layering | YES | FIXED-IN-NEW (moved to L0) |
| 6 | L0 `security/security.xml` ← L2 `res.users.realestate_project_ids` | L0's own record rules filter on a field defined only in L2 | L0→L2 layering | YES | FIXED-IN-NEW |
| 7 | L1 `accounting/models/account_cash_flow.py` | `_inherit`s `account.cash.flow.report.handler` (Enterprise `account_reports`), undeclared in manifest | missing dependency | YES | FIXED-IN-NEW |
| 8 | L1 `accounting/views/res_config_settings_views.xml` | inherited `arkzayed_18_realestate_development`'s settings-tab container, so the "optional" bridge hard-depended on the monolith | legacy coupling | YES | FIXED-IN-NEW |
| 9 | L4 `construction/security/ir.model.access.csv` | referenced 3 groups (`group_vendor_commitment_user`, `group_progress_engineer`, `group_progress_manager`) defined in the monolith, which L4 must not depend on | legacy coupling | YES | FIXED-IN-NEW (own `security.xml`) |
| 10 | L2 `sales_crm/wizard/sales_achievement_report.py` | `_name` yields a 68-char table name, over Postgres' 63-char identifier limit | Postgres limit | YES | FIXED-IN-NEW (`_table` override) |
| 11 | L2 `sales_crm` + L3 `commission`, 10 fields | `default=lambda self: _('New')` → translation lookup reads `res.partner` before its new columns are schema-synced on a fresh install | fresh-install race | YES | FIXED-IN-NEW (`default='New'`) |
| 12 | L2 `eoi.py`, `sale_reservation.py`, `sale_proposal.py` | `commission_ids` One2many → `realestate.commission` (L3); each also had a **duplicate dead** `_build_commission_hierarchy` shadowed by a later-imported copy | L2→L3 layering + duplicate dead code | YES | FIXED-IN-NEW (live copy → L3, dead copy deleted) |
| 13 | L2 `sale_proposal.py` | `commission_achievement_ids`, `non_sales_claim_ids`, `all_commission_claim_ids` One2many → L3 | L2→L3 layering | YES | FIXED-IN-NEW |
| 14 | L2 `sale_proposal.py` | `commission_achievement_count` / `non_sales_claim_count` `@api.depends` named a field L3 adds later; depends resolution runs while L2 loads | L2→L3 layering | YES | FIXED-IN-NEW (moved with their field) |
| 15 | L2 `eoi.py`, `sale_proposal.py`, `sale_reservation.py` (6 fields) | `domain=[('job_level_id.is_*', ...)]` on Many2many registers an implicit dependency walking into L3 `job.level`; resolves to `_unknown` and hard-fails | L2→L3 layering | YES | FIXED-IN-NEW (domains removed — see note) |

Note on #15: removing those domains loses UI narrowing on salesperson pickers (dropdowns now offer more users than ideal). No stored data or business logic changed. A proper fix needs the `job_level_id` relationship resolved, which is Phase 4's scope.

## Parked — does not block new layers

| # | Module / file | Symptom | Type | Blocks new layers? | Status |
|---|---|---|---|---|---|
| 16 | `arkzayed_18_realestate_development/models/real_estate_lease_contratct.py` | same `default=lambda self: _('New')` pattern as #11; not yet observed firing | fresh-install race | not observed | OPEN (legacy) |
| 17 | L2 `sales_crm/models/core/crm_team_hierarchy.py` | `director_id`, `operation_id`, `sales_manager_id` carry the same `job_level_id.is_*` domain as #15, but as Many2one (which only warns, does not hard-fail) | L2→L3 layering | not observed | OPEN |
| 18 | L2 `sales_crm` standalone | cannot install entirely alone (#15/#17 class of coupling); never a supported configuration in Phase 2 | layering | n/a | WONT-FIX until Phase 4 |
| 19 | L1 `accounting/models/account_account.py` | `unique_change_ownership_type` partial-index constraint not applied by Odoo's schema sync (logged as ERROR, install continues) | schema | no | OPEN |
| 20 | core `crm_lead` | `unable to set NOT NULL on column 'source_id'` / `'medium_id'` during install | schema | no | OPEN |
| 21 | L1 `accounting/views/account_payment_views.xml` | CFO / Deputy-CEO approval buttons gated on `arkzayed_18_realestate_development.payment_{cfo,deputy_cfo}_group`; with the bridge installed and the monolith absent, the groups resolve to nobody and the buttons are permanently hidden | degraded behavior | no | OPEN |
| 22 | L2 `sales_crm/models/core/crm_lead.py` | `commission_ids` → `commission.commission` (`persons_commission.py`), while L3 has a near-identical `realestate.commission`. Whether these are one concept under two names is a Phase 4 question | duplicate model? | no | OPEN |
| 28 | `arkzayed_cost_distribution`: `views/cost_distribution_views.xml`, `wizard/distribution_wizard.py` (lines 26, 171, 173) | Was introduced by the Option A revert, then **resolved** when that revert was undone — the revert had been based on a misreading of which repo is the protected legacy one (see `decisions_log.md`, 2026-11-04 CORRECTION). The cost-allocation fields are restored in `arkzayed_cost_distribution/models/account_move_line.py` | consequence of Phase 2 | no | **RESOLVED** — patch re-applied to GenaricRealEstate |
| 29 | `arkzayed_18_gt_cheque_management` (module name) | Serves as the L1 generic cheque module per S1 and already satisfies S1's "no sales references" requirement in substance (no sales field definitions; one defensive `getattr(self, 'sale_proposal_id', False)` guarded by a comment). Only its **name** is client-specific. Renaming now would churn every `depends`, every qualified `ref=`, and the `report.<module>.<name>` report parser lookups while the product is still moving | naming / cosmetic | no | OPEN — **deferred: rename to a generic name once the product is stable. Not Phase 3.** |

## Legacy-owned fixes — REVERTED, awaiting re-application on developer_18

Applied during Phase 2 verification **before** the no-legacy-edits rule was set, then **all reverted** on 2026-11-04 per that rule (user chose Option A). Legacy repos are now at **zero diff** — verified with `git status`.

The complete reverted diff is preserved at **`claude/legacy_fixes_to_reapply.patch`** (793 lines, 32 files). Each fix below is mechanical — same target, corrected reference, zero logic change — and each is required for its module to import or load data at all, so all of them need re-applying to the new-branch copies when those are created.

Status `REVERTED` = the fix is known, captured in the patch, and currently **not** applied.

| # | Module / file | Symptom | Type | Blocks new layers? | Status |
|---|---|---|---|---|---|
| 23 | `arkzayed_18_realestate_development/wizard/broker_statement_wizard.py` and `arkzayed_trace_commission/wizard/trace_commission.py` | `from ...arkzayed_18_realestate_development.models.sale_proposal import COMMISSION_EXCLUDED_STATES` — that file no longer exists (absorbed into L2 before this session); neither module has imported successfully since | dangling import | blocks legacy stack only | REVERTED |
| 24 | `arkzayed_18_realestate_development` + `arkzayed_18_realestate_developer_crm`, ~45 occurrences across `security/`, `views/`, `data/`, `reports/` | unqualified `ref="model_<x>"` for models owned by other modules; only resolves when the current module owns the target | unqualified XML ref | blocks legacy stack only | REVERTED |
| 25 | `arkzayed_cost_distribution`: new `models/account_move_line.py`, `models/__init__.py`, `views/cost_distribution_views.xml` | Phase 2 required stripping the `arkzayed.cost.allocation` fields (`allocation_ids`, `distribution_state`, `distributed_amount`, `remaining_amount`) from the L1 bridge; they were put back in cost_distribution, where the bridge's own manifest docstring says they originated. If reverted they exist in **no** module | forced relocation | — | REVERTED — Option A chosen; see #28 |
| 26 | `arkzayed_18_realestate_development`: `security/security.xml`, `views/menus.xml`, `__manifest__.py`, deleted `security/construction_progress_security.xml` | counterpart of #9 — the three construction groups were removed from the monolith and the one surviving `groups=` reference requalified | legacy coupling | — | REVERTED |
| 27 | `arkzayed_cost_distribution/__manifest__.py` | added explicit `isky_18_realestate_developer_unit_inventory` (already transitive); `arkzayed_18_realestate_development` retained because its views inherit form views that exist only there (L0 has no form views yet) | manifest | — | REVERTED |

## Categories already seen in Phase 2

- Dangling imports
- Unqualified XML refs
- Table name longer than the Postgres limit
- Translated-default race condition
- Duplicate dead code
- L2 to L3 layering issues

## Fix policy

Legacy-owned files (`arkzayed_*`, `marketstandards`): never edited. Mechanical fix goes to developer_18 only.

NEEDS-REVIEW: any fix that touches legacy-owned files or changes behavior, not only syntax.

## Phase 3 step 3 / step 4 findings (2026-11-05)

30. **`installment.lines` / `maintenance.installment.lines` collected-state test was a
    substring test, not a membership test.** The originals read
    `if alloc.payment_id.state in ('paid')` and `alloc.cheque_id.state in ('done')` -
    single-quoted strings, not tuples, so `in` compared substrings. No current payment state
    (`draft, in_process, paid, canceled, rejected`) or cheque state is a proper substring of
    `'paid'`/`'done'`, so the behaviour was accidentally correct. Phase 3 step 3 replaced both
    with explicit `== 'paid'` / `== 'done'` inside
    `payment.allocation._is_collected()`. Nothing to fix; recorded because it is money math
    and the original intent was clearly a tuple.

31. **`payment.allocation.execute_data_migration()` is dead weight in a greenfield product.**
    It reads `doc.cheque_ids` / `doc.cheque_manage_ids` and writes `cheque_id` allocation keys
    directly, so with the cheque bridge absent it raises `AttributeError` when called. It is
    never called by any view, action or cron - it is a one-off data-migration helper for the
    client's existing database. The decision of 2026-11-05 ("greenfield, no migrations") means
    it should be deleted outright rather than split across the cheque bridge. Not install-
    blocking: left in place pending that call.

32. **`sale.proposal` cheque generation references two wizard models that live in the
    monolith.** `action_create_cheques()` and `action_open_combined_cheque_wizard()` call
    `env['sale.proposal.cheque.wizard']` and `env['combined.cheque.wizard']`, both defined in
    `arkzayed_18_realestate_development/wizard/`, which neither `sales_crm` nor
    `isky_18_realestate_developer_sales_cheques` depends on. Runtime `env[...]` lookups, so not
    install-blocking, but those two buttons raise `KeyError` unless the monolith is installed.
    The two wizards need carving into the cheque bridge before the cheque-generation feature
    can be called complete.

33. **FIXED 2026-11-19 — Client-prefixed config parameter inside an `isky_*` module.** The cheque code moved into
    `isky_18_realestate_developer_sales_cheques` reads
    `ir.config_parameter` key `arkzayed_18_gt_cheque_management.journal_id`
    (`sale_proposal._generate_cheques()`, `maintenance_installment_lines.action_create_cheque()`).
    This breaks the CLAUDE.md rule against client-prefixed config parameters in the generic
    modules. Phase 7 owns renaming it to a generic key; the value is written by the legacy
    cheque module's settings page, so the rename has to move both sides at once.

    **FIXED 2026-11-19.** "Both sides at once" was the blocker: the two sides sat in different
    authorisation scopes. The owner's 2026-11-19 exception made the cheque module editable and it
    was renamed to `isky_cheque_management`, so all four keys moved together onto the neutral
    **`cheque.`** namespace - `cheque.journal_id`, `cheque.debit_inc_account`,
    `cheque.credit_out_account` and `cheque.deposit_account` (the `deposite` typo corrected on
    the way, since the key was being renamed anyway and there are no stored values to carry).
    `claude/scripts/lint_client_values.py` now accepts `cheque.` as a second generic prefix, and
    the three spent per-file allowlist entries were removed, which is three legacy couplings
    gone rather than merely tolerated.

34. **FIXED-IN-NEW (S8, 2026-11-05)** — ~~RELEASE BLOCKER~~ no cheque could be created programmatically on a fresh database.
    `cheque.manage.credit_account` is `required=True`, and on a fresh install the column is
    `NOT NULL` (verified: `information_schema` reports `is_nullable = NO`). No cheque-creating
    call site anywhere supplies it - not `maintenance.action_create_cheque()`, not
    `installment_lines.make_cheque_payment()`, not `eoi`/`sale_reservation.create_cheque_payment()`,
    and not `sale_proposal._generate_cheques()`, which is the main production path. Confirmed
    against git HEAD: the original `cheque_vals` dicts never set it either, so this is
    pre-existing and not a Phase 3 regression.

    The two possible configurations are mutually exclusive, which is why no workaround exists
    (measured in `claude/logs/phase3_probe_credit.log`):

    | `…gt_cheque_management.journal_id` | result |
    |---|---|
    | set (what every creating action requires) | `cheque.manage.default_get()` runs its `res.update({… 'credit_account': None …})` and **overwrites** any value a caller or a `default_credit_account` context key supplied → `NotNullViolation` |
    | unset | a context default survives and the create succeeds, but every action refuses first with "Please configure the cheque journal" |

    Root cause: `default_get` resolves `debit_inc_account` for incoming cheques and
    `credit_out_account` for outgoing ones, then writes **both** keys unconditionally. For an
    incoming cheque `credit_account` is therefore always forced to `None`. There is no
    `credit_inc_account` parameter at all.

    Why it has not been noticed: in a long-lived database the `NOT NULL` was almost certainly
    never applied (Odoo logs a warning and leaves the column nullable when existing rows hold
    nulls), so the client's production database tolerates the null. Every **new** deployment
    starts from a fresh database, so for a generic product this is a release blocker, not a
    cosmetic issue.

    Three candidate fixes, in increasing order of correctness - **needs a decision**:
    1. Make `default_get` set only the keys it actually resolved (one line, but it is in the
       legacy `arkzayed_18_gt_cheque_management`, which CLAUDE.md puts off limits).
    2. Have the cheque-creating actions pass the customer's receivable account explicitly.
    3. Phase 7: add a generic incoming-credit-account setting next to the existing ones and
       have every creating path read it. This is the real fix and Phase 7 already owns the
       renaming of these parameters (backlog #33).

    **Fix (S8, option 3 of the three below):** a company-level setting
    `res.company.cheque_incoming_credit_account_id`, read by
    `cheque.manage._resolve_incoming_credit_account()`, which is called from the
    `cheque.manage.create()` override in `isky_18_realestate_developer_sales_cheques`. That
    override is the single choke point all 11 create call sites pass through, so no call site
    needed patching and no legacy file was touched. `default_get()` is also overridden there so
    the legacy implementation can no longer discard a caller's credit account. When the setting
    is empty the create raises `UserError` naming the setting; the NOT NULL constraint is never
    reached.

    Commit: **pending** - commits are held until the user asks (decisions log, 2026-11-04), so
    there is no hash to record yet. Update this line when the Phase 3 work is committed.

    Tests (`isky_18_realestate_developer_sales_cheques/tests/test_s8_cheque_settings.py`):
    `test_cheque_create_with_setting`, `test_cheque_create_without_setting`,
    `test_cheque_create_without_setting_raises_before_insert`,
    `test_cheque_generation_toggle_off`, `test_manual_cheque_unaffected_by_toggle`,
    `test_default_get_keeps_caller_value`, `test_default_get_falls_back_to_setting`,
    `test_cheques_enabled_defaults_on`,
    `test_all_sales_cheque_paths_covered_by_choke_point`. The last one drives
    `maintenance.action_create_cheque()` end to end, which is the path that was previously
    impossible to cover; the uncovered-path note has been removed from
    `claude/logs/phase3_maintenance_cheque_actions.log`'s test, which now asserts the full
    happy path plus the cleared-setting guard.

    **Residual gap:** the choke point lives in `sales_cheques`, so it is absent in a database
    where the legacy cheque module is installed *without* `sales_cheques` (which needs
    `sales_crm` too). In that configuration the monolith's four cheque wizards
    (`combined_cheque_wizard`, `cheque_merge_wizard`, `cheque_split_wizard`,
    `contract_change_ownership_wizard`) can still hit the NOT NULL. Closing that needs the
    setting to live at L1, which today means either editing the legacy cheque module (off
    limits per CLAUDE.md) or a new L1-level `isky` cheque-config module - a scope decision,
    see the 2026-11-05 S8 placement note in the decisions log.

    **Decision (2026-11-05): option 3** - resolved by the generic setting
    `cheque_incoming_credit_account_id` (Financials), read by every creating path, plus the
    `default_get` fix; an empty setting raises `UserError`. Implementation prompt:
    `claude/s8_cheque_settings_prompt.md`. Implemented and verified - see the S8 gate table in
    `claude/plan_status.md` for the run IDs.

35. **Residual L1 cheque gap (accepted until Phase 7).** The incoming-credit-account protection
    from #34 ships in `isky_18_realestate_developer_sales_cheques`. A database with the legacy cheque
    module but without `sales_cheques` has no protection. The monolith's four cheque wizards can still
    reach the NOT NULL constraint in that configuration. Status: OPEN-ACCEPTED. Fix in Phase 7, together
    with the setting's move to a generic L1 home and backlog #29's rename. Decision recorded in
    `decisions_log.md` (2026-11-05, 12.3 accepted).

## Phase 3 step 5 findings (2026-11-05)

35. **FIXED-IN-NEW — L2 called two L3-only methods, breaking record creation in Mode B.**
    Phase 2 moved `_build_commission_hierarchy` (reservation, contract) and
    `compute_person_hierarchy` (EOI) into L3 `isky_18_realestate_developer_commission` but left
    **12 call sites in L2** (10 and 2 respectively). Runtime attribute reads, so no install gate
    caught it; creating a reservation, contract or EOI with the commission module absent raised
    `AttributeError`. Regression from Phase 2, not a legacy defect. Fixed with
    `realestate.sales.commission.hooks` (no-op L2 bases, overridden by L3). Found by the step 5
    tests; see the decisions log entry of 2026-11-05 for the lesson about install gates not
    seeing cross-layer calls.

36. **`customer.ownership` had no sum-to-100 constraint of any kind** (no `_sql_constraints`, no
    `@api.constrains`) despite being the ownership-percentage split used by both reservations
    and contracts. Any combination of percentages was accepted. Fixed in step 5 by
    `realestate.split.line.mixin`. Recorded because it means **existing data may already
    violate the rule**: a database with historical splits that do not total 100 will raise on
    the next write to those lines. A data audit before deployment is advisable - this is not a
    migration the greenfield decision covers, since it concerns the client's live database.

37. **`action_copy_customer_ownership_ids` was duplicated verbatim** in `sale_reservation.py`
    and `sale_proposal.py` - 34 lines each, differing only in the FK key and one word of the
    error message. Consolidated into `realestate.split.parent.mixin` in step 5.

38. **`commission.commission` is declared in L2, not L3.** `sales_crm/models/core/persons_commission.py`
    defines `_name = "commission.commission"` with per-user commission percentages on a
    `crm.lead`. By the layer model this is an L3 concept sitting in L2. Not install-blocking and
    not touched by step 5; flagged for the Phase 3/L3 boundary review.

39. **`sale.proposal` has no `project_id`.** A contract reaches its project only through
    `unit_id.project_id`, or through the reservation it came from. Step 5's lock rule works
    around this with a two-route search, but any future per-project rule on contracts will hit
    the same gap. Worth considering a stored related field in a later phase.

## Phase 3 step 6 findings (2026-11-06)

40. **The UI for isky-owned models is spread across 8 modules, not just the monolith.**
    `lint_s4_views.py` counts 215 view records: `arkzayed_18_realestate_development` 177,
    `arkzayed_18_realestate_developer_crm` 27, `arkzayed_collections_report` 3,
    `arkzayed_cost_distribution` 3, `isky_base_modification` 2, `isky_contract_template` 2,
    `arkzayed_contract_npv` 1. The last two are `isky_*` modules, so the no-legacy-edit rule
    never covered them. Phase 3c owns the migration; the lint prints the live count.

41. **L0 `unit_inventory` ships no views, no window actions and no menus** for its own 41
    models. Any shared root menu placed there is hidden by Odoo until L0 owns at least one
    action, which is why Phase 3c must start with L0. Not install-blocking - the monolith
    currently supplies the UI.

42. **Two root menus will coexist during Phase 3c.** The monolith defines
    `menu_real_estate_root` "Real Estate" (101 menuitems) and
    `arkzayed_18_realestate_developer_crm` defines `menu_broker_root` "Units Inventory". The new
    L0 root cannot be introduced until enough of the migration is done to retire or re-parent
    those, or users see duplicate menus.

## Phase 4 findings (2026-11-06)

43. **`isky_18_realestate_developer_commission` (L3) had never been installable.** Its
    `models/config/sale_commission_plan.py` does `_inherit = "sale.commission.plan"`, an
    **Enterprise** model from `sale_commission`, which the manifest never declared - not even
    at git HEAD. Confirmed by checking every test database from Phases 2, 3 and S8: L3 is
    `uninstalled` in all of them, so no gate ever exercised it. Same class as the
    `account_reports` omission Phase 2 found in the L1 bridge (#7). Fixed in Phase 4 by
    declaring `sale_commission`. The module now installs and its 13 tests pass.

44. **CLOSED 2026-11-19 (was RELEASE BLOCKER) - no opportunity could be created in an L2-only database.**
    `crm.lead` has nine approval-status fields (`eoi_`/`contract_`/`reservation_` x
    `manager`/`financial`/`operations`), each defaulting to `'pending'` and each carrying an
    `@api.constrains` that demands a group from the legacy
    `arkzayed_18_realestate_developer_crm`. That module is not a dependency of `sales_crm`, so
    `has_group()` returns False for **every** user and creation is rejected nine times over.
    Found while building the Phase 4 mapping test, which had to set all nine falsy to create a
    single opportunity. Pre-existing; not caused by Phase 4.

    **CLOSED 2026-11-19, verified not re-fixed.** The group references are now in-module
    (`isky_18_realestate_developer_sales_crm.approval_manager_group` and siblings; a grep for
    the legacy module in `crm_lead.py` returns zero), and each constrain fires only on an actual
    decision - `APPROVAL_DECISIONS = ('approved', 'rejected')` - so the `'pending'` default trips
    nothing. Pinned by a passing test that asserts exactly this requirement:
    `TestPhase4Commission.test_standard_salesperson_creates_opportunity_but_cannot_approve`,
    0 failures in `claude/logs/fin2_modea.log`.

45. **The guard-pattern lint was blind to most group references.** `lint_guard_pattern.py`
    check 2 matched only xmlids spelled `group_*`, so it reported PASS while `sales_crm` held
    **40 references to 8 legacy groups** whose names end in `_group` instead:
    `operation_manager_group` (10), `operation_executive_group` (7), `lead_admin_group` (7),
    `financial_manager_group` (6), `approval_manager_group` (6), `sales_manager_group` (2),
    `finance_group` (1), `director_manager_group` (1). Pattern widened in Phase 4; the check
    now **fails**, correctly. Fixing the 40 references means moving those 8 groups into
    `sales_crm` as Phase 3 step 1 did for `group_manual_paid_installment` - that is the same
    work as open question 12.2 and S7, and is **not yet done**.

46. **`res_users.py` in `sales_crm` is a pure duplicate.** It declares only
    `job_level_id = fields.Many2one('job.level')`, identical to the declaration in
    `res_user.py`, which loads second and wins. The whole file is redundant. Also note both
    declare an L2 field whose comodel `job.level` is L3 - tolerated because a Many2one to a
    missing comodel only warns.

47. **`crm.team`'s three role fields carry domains into L3.** `crm_team_hierarchy.py` (L2)
    sets `domain=[('job_level_id.is_directory', '=', True)]` and similar on `director_id`,
    `operation_id` and `sales_manager_id`. These walk into `job.level` (L3). They survive
    because a Many2one `domain` resolves at search time, unlike the Many2many domains Phase 2
    had to strip (#15) - but with L3 absent the domain silently matches nothing.

48. **FIXED-IN-NEW (2026-11-06) — the eight CRM role/approval groups moved into `sales_crm`.**
    `operation_manager_group`, `operation_executive_group`, `lead_admin_group`,
    `financial_manager_group`, `approval_manager_group`, `sales_manager_group`, `finance_group`
    and `director_manager_group` were defined in `arkzayed_18_realestate_developer_crm` and
    referenced from **40 places** in `sales_crm`, which does not depend on it - so `has_group()`
    returned False for every user and all 40 gates denied everyone. Now defined in
    `sales_crm/security/security.xml` with the legacy implied chain preserved
    (director -> sector manager -> sales manager -> `sales_team.group_sale_salesman`), and all
    40 references repointed. **No legacy file was touched**: the legacy module references only
    its own copies. Closes #44 and #45; `lint_guard_pattern.py` check 2 passes again.

    Two things to know. `operation_executive_group` was **commented out** in the legacy
    groups.xml, so it had never existed as a record - its 7 gates were dead twice over, and
    defining it makes them live for the first time. And in a database with both modules
    installed there are now two similarly named groups; a user holding the legacy one does
    **not** hold the new one, so existing users must be re-assigned. Both recorded as
    NEEDS REVIEW in the decisions log.

49. **`sales_crm` still depends on 22 other legacy-CRM xmlids at runtime - 35 of them via
    `env.ref()`, which raises rather than failing quietly.** Found while sweeping for the group
    references. They are not groups, so moving the groups did not address them:

    | Kind | xmlids | refs |
    |---|---|---|
    | CRM lead stages | `stage_new`, `stage_qualified`, `stage_qualified_limited_budget`, `stage_unqualified`, `stage_locked`, `stage_no_answer`, `stage_call_later`, `stage_follow_up`, `stage_lead5`-`stage_lead8` | 31 |
    | Portal templates | `portal_create_lead`, `portal_my_units`, `portal_create_unit`, `unit_list_view`, `portal_my_permission_request(s)`, `portal_create_permission_request` | 9 |
    | Cron | `ir_cron_release_held_units` | 2 |
    | Report | `action_report_sales_achievement`, `report_sales_achievement` | 3 |

    Consequence: the **entire lead workflow** in L2 - qualify, unqualify, lock, follow-up, stage
    transitions - raises `ValueError: External ID not found` without the legacy CRM module. The
    portal controllers 404 or raise. This is the same class as the groups but larger, and it is
    data, not code: the stage records have to be created in `sales_crm` (or a successor) and the
    portal templates and report moved, which is Phase 3c territory for the templates and a new
    data-migration task for the stages. **Not fixed.**

50. **FIXED-IN-NEW (2026-11-06) — `customer.ownership` audit fixes.** B1 (copy action aborted on
    any non-empty template, `return` instead of `continue`), B2 (contract lines double-counted
    into the reservation total), R1 (template rows never validated), R2 (0% split accepted),
    R3 (installment lines invisible to the project lock), R4 (hardcoded precision), R5
    (multi-company totals), C1 (four cleanups). All covered by
    `tests/test_ownership_fixes.py` (15 tests). Audit report and decisions in the decisions log,
    2026-11-06.

51. **`@api.constrains` does not fire on create for a field absent from the vals.** Found while
    implementing R3: a line created with neither `reservation_id` nor `sale_proposal_id` - the
    exact invisible-to-the-lock case - slipped past `@api.constrains('reservation_id',
    'sale_proposal_id')` entirely, because Odoo validates only the fields actually being
    written. The first test run failed for this reason; fixed with a `create()` override on both
    line models that calls the check explicitly. **Worth checking elsewhere**: any constrains in
    this codebase that guards "at least one of these must be set" has the same hole. Not swept
    in this run.

52. **`unit_inventory` and `commission` grant full CRUD to every user, including portal.**
    28 ACL rows in `isky_18_realestate_developer_unit_inventory/security/ir.model.access.csv`
    and 9 in `isky_18_realestate_developer_commission` have an **empty `group_id`**, which in
    Odoo applies the permission to every user with no group restriction at all - portal and
    public users included - with `1,1,1,1` on models including `realestate.project`,
    `real.estate.unit` and `cluster`. Found while writing 12.2's ACLs, which deliberately do
    not follow that convention. Tightening those rows is an L0/L3 change that needs its own
    review of who actually reads those models (the portal controllers in `sales_crm` render
    unit pages), so it is **not** done here. Severity: security.

53. **FIXED-IN-NEW (2026-11-06) — 12.2: `sales_crm` shipped no access rules.** 52 ACL rows added
    covering all 38 models it declares; `crm.lead` excluded as core-owned. Tests in
    `tests/test_acl_12_2.py` (8, all running `with_user`). `maintenance.config.get_config()`
    now bootstraps its singleton with `sudo()`. The S7 test's in-transaction ACL workaround was
    removed. See the decisions log, 2026-11-06.

54. **An Odoo CSV cannot carry comments.** A `#` line in `ir.model.access.csv` parses as a
    single column and raises `IndexError: list index out of range` while loading the file, which
    surfaces only as "Failed to load registry". Recorded because the rationale for a security
    matrix naturally wants to live beside it, and it cannot - it has to go in the module's XML
    or a separate document.

52. **CLOSED 2026-11-19 (was RELEASE BLOCKER, priority set 2026-11-06).** `unit_inventory` (28 rows)
    and `commission` (9 rows) have an empty `group_id` in their access rules. In Odoo that grants full
    CRUD to every user, including portal and public, on models such as `realestate.project` and
    `real.estate.unit`. Not touched in 12.2 by design. Status: OPEN, release blocker. Fix goes in its
    own run with a read-only audit first: which portal or public routes render these models, and which
    rows must stay open. No client database may be deployed before this is closed.

    **CLOSED 2026-11-19.** B13 converted exactly these rows: both modules are now at **0**
    groupless-with-empty-domain rows (28 and 9 before). The 13 groupless rows left in
    `unit_inventory` all carry a domain, which in v20 is a correct restriction rather than a
    grant. `claude/scripts/lint_acl_v20.py` fails on any groupless + empty-domain row and runs in
    every gate, so they cannot return.

    The read-only audit this item demanded was also done. All 15 routes in the isky controllers
    are `auth='user'` - **no** public or none-auth route exists anywhere - and **neither** module
    grants anything to `base.group_portal` or `base.group_public`.

    On what the controllers actually touch, stated precisely because the note above guessed
    ("the portal controllers in `sales_crm` render unit pages"): they render **`broker.unit`**,
    not `real.estate.unit`, and none of the models this item names is reached at all. They do
    reach three other now-gated models - `developer.project`, `neighborhood.neighborhood`,
    `res.country.city` - and **every one of those reads is already `.sudo()`**. The only
    non-sudo controller accesses are on models granted to `base.group_user`
    (`broker.unit`, `crm.lead`, `lead.stage`, `crm.stage`, `permission.request`,
    `mail.activity.type`), so none of them depends on a gated group.

    This also closes a gap in **#86**: that sweep matched `self.env[...]`, and controllers use
    `request.env[...]`, so it had never looked at a controller. Checked here with a
    sudo-aware pattern - 0 exposed sites - so #86's 16-of-16 closure stands rather than
    resting on a pattern that could not have seen them.

---

# Reconstructed items, #55 onward (rebuilt 2026-11-09)

Items #1 to #54 above are original, restored from the 2026-11-06 snapshot. The items below were
rebuilt from `claude/recovery/reports_from_transcript.md` after the docs loss; each carries
`[RECONSTRUCTED]` and its transcript line. **Numbers quoted exactly from the reports.** Where a
report names an item number but not its text, that is said rather than invented.

**Gap, stated plainly:** items **#55 to #59** were created between 2026-11-06 and 2026-11-07 and
**no report in the pack names them**. `NOT RECOVERED: #55-#59.` They are referenced by nothing that
survives, so even their subjects are unknown.

61. `[RECONSTRUCTED]` <!-- transcript line 1048 --> **OPEN** — the progress report action and its
    parser still belong to the monolith. L4 installs standalone, but its PDF report needs the
    monolith until Phase 3c step 4 moves the action and template. A second copy was deliberately
    not added, "since that's how #49's duplicate stage rows happen".

62. `[RECONSTRUCTED]` <!-- transcript line 1048 --> **OPEN** — three models named
    `arkzayed.construction.progress` / `arkzayed.progress.*.wizard`. Renaming touches tables,
    auto-generated `model_*` xmlids and the monolith's references → Phase 7, with #29.

63. `[RECONSTRUCTED]` <!-- transcript line 1048 --> **OPEN** — the vendor supplier filter.
    `vendor_commitment.vendor_id` lost `domain=[('supplier_rank', '>', 0)]` because `supplier_rank`
    is declared by Odoo's `account`, which L4 does not depend on.

64. `[RECONSTRUCTED]` <!-- transcript line 1048 --> **OPEN, folded into #52** — #52's empty-group
    ACL rows extend to L4: `capex.scope` and `capex.cost.lines` are open to every user. The
    progress rows are correctly gated.

65. **NOT RECOVERED: #65.** Named by the Phase 8 report `[RECONSTRUCTED]` <!-- transcript line 1192 -->
    as part of "backlog #61 and #65" in Phase 3c's checklist, and the sign-client era referred to
    it as the monolith's settings tab. Its own text does not survive.

66. **NOT RECOVERED: #66.** No surviving report names it.

67. `[RECONSTRUCTED]` <!-- transcript line 1080 --> **OPEN-ACCEPTED** — the six `job.level` role
    booleans were assessed in Phase 7 and deliberately left as they are. They are the product's role
    vocabulary, not a client's; converting them to rows would force the engine's role→`crm.team`
    field mapping to become data. Recorded with the reasoning rather than skipped silently.

68. `[RECONSTRUCTED]` <!-- transcript line 1080 --> **FIXED IN PHASE 7, with a behaviour change** —
    "Residential Units Default Years" wrote one config key while both readers read another, so the
    setting never had any effect. Both sides now meet on one key and the migration prefers the value
    the user actually typed. **On a database where someone set that field, the number changes.**

69. `[RECONSTRUCTED]` <!-- transcript line 1080 --> **OPEN** — the cheque bridge reads a monolith
    group that resolves for nobody. Unlike Phase 5's two cases the group exists in no isky module,
    so placing it is a functional question.

70. `[RECONSTRUCTED]` <!-- transcript line 1192 --> **OPEN** —
    `broker.unit.parent_source_id` still references the developer's L0 hierarchy directly. Phase 8
    fixed the code's handling; the structural split needs Phase 9 (on hold), and removing it now
    would break the portal creation flow.

71. `[RECONSTRUCTED]` <!-- transcript line 1192 --> **OPEN** —
    `broker.unit.built_up_area` is declared `requied=True`, a typo, so the field is not required at
    all. Making it required is a data-entry change that wants a functional answer.

72. `[RECONSTRUCTED]` <!-- transcript line 1204 --> **OPEN** — a duplicated group from Phase 3c
    step 1: the step declared one group in L2 while the monolith kept its own copy, so members must
    be re-assigned in a database with both installed. Named again at
    <!-- transcript line 1214 --> as the reason step 2b refused to repeat the pattern ten times.

73. `[RECONSTRUCTED]` <!-- transcript line 1204 --> **FIXED IN PHASE 3c STEP 1** —
    `real.estate.unit.customer_id` carried `domain="[('is_customer','=',True)]"`, a field from a
    legacy contact module. Harmless for five phases because a Many2one domain resolves at search
    time; fatal the moment L0 shipped the form. Only the L0-only install could find it - the same
    shape as #63.

74. `[RECONSTRUCTED]` <!-- transcript line 1214 --> **FIXED** — a bug in `lint_s4_views.py` itself:
    it credited `sale.proposal`, `eoi.eoi` and `real.estate.sale.reservation` to `commission`,
    because it took the first module alphabetically declaring a `_name`. This repo deliberately
    re-declares `_name` in extending classes. The rule is now that a class whose own `_name` is in
    its `_inherit` is an extension, never the owner. The corrected figures: `sales_crm` 133 (not
    86), `commission` 38 (not 85).

75. `[RECONSTRUCTED]` <!-- transcript line 1214 --> **OPEN** — `arkzayed_collections_report` had
    been invisibly shipping a byte-identical duplicate of the monolith's collections views.

76. **NOT RECOVERED: #76.** Named in step 2a's docs line as part of "#74-#76"
    `[RECONSTRUCTED]` <!-- transcript line 1214 --> but its text does not survive.

77. **NOT RECOVERED: #77.** No surviving report names it.

78. **NOT RECOVERED: #78.** No surviving report names it.

79. `[RECONSTRUCTED]` <!-- transcript line 1491 --> **FIXED by the sign-client gate**, run
    `20261108-233645-302823` and the three gates beside it — any internal user could move a sale
    into a signed state, and `signed_client` is the first state the commission engine treats as
    eligible. The transition carried no permission: the "Sign by Client" button was the one header
    button of 23 with no `groups=`, and `write({'state': 'signed_client'})` bypassed even that.
    Measured: a salesperson with no manager or approval group set the state, the unit went to
    `sold`, and the commission record appeared.

    Two things the fix deliberately did not close at the time: the approvals-off skip, and the
    button `groups=`. **The first is FIXED 2026-11-10** - SG-D1..D4: signing moved into
    `NON_CONFIGURABLE_GATES` with one signer group (`director_manager_group`), enforced whether or
    not approvals are on; verified by `test_approvals_off_still_enforced` running as four real
    users. Note the same decision moved signing OFF the Sales Team Lead - the Director signs
    everything now. The button `groups=` still waits for Phase 9 (monolith form).

80. `[RECONSTRUCTED]` <!-- transcript line 1353 --> **CLOSED 2026-11-19** — commission is released with no check
    on collection, and the amount never follows the money. `action_confirm()` creates the journal
    entry and `action_create_payment()` the vendor payment with no read of collection or of
    `sale.commission.plan`; `commission_amount` is a plain stored Float written once at creation and
    nothing reverses it. Measured: collection taken from 30% back to 10% after confirmation, then
    paid, amount unchanged.

    Two further breaks in the same flow: the "Generate Commissions" button always raises
    `AttributeError` because `commission_achievement_ids` is declared nowhere, and the plan lookup
    is an `AccessError` for any non-manager on every explicit trigger. **Not touched by #79's fix** -
    #79 gates who may open the gate, not what happens after.

    **CLOSED 2026-11-19.** The two breaks below were fixed first; the first paragraph - the
    missing re-check - was then answered by the owner with **option A: commission reverses
    automatically** when a returned cheque drags collection below the threshold it was released
    on. Implemented across three layers through the existing `realestate.sales.commission.hooks`
    pattern, because no module sees both cheques and commission: L2 declares a no-op, L3 does the
    reversal, the bridge triggers it. draft is cancelled, `confirmed` has its journal entry
    reversed with `_reverse_moves(cancel=True)` and is then cancelled, and **`paid` is left alone
    and reported** - the money has left the company, so that is a clawback decision, not a
    database write. Four tests; gate 186 tests, 0 failed, 0 errors
    (`claude/logs/b80s_modea.log`). See the decisions log, "2026-11-19 - #80 closed: option A". Also, two of this item's own claims were corrected by measurement:

    - "**no check on collection**" is not accurate. `_auto_create_commission_achievements`
      *does* compare collection against each user's plan threshold and skips with a reason
      (`sale_proposal.py:3268`). What is missing is any **re-check after release**: `action_confirm()`
      and `action_create_payment()` never look again, and `commission_amount` is a stored Float
      nothing recomputes. The accurate statement is "released once and never revisited".
    - `commission_achievement_ids` is worse than "declared nowhere" suggests: an L2 comment says it
      moved to `commission/models/core/sale_proposal_crm_ext.py`, which declares only
      `commission_ids`. It exists in **no module**, so the move was planned and never done. The
      read sat in the chatter line **after** all the work, and the exception rolled the transaction
      back - so **this button had never created anything on any version**.

    Fixed: the log line counts through `realestate.commission.achievement` instead of the phantom
    field, and the plan + achievement lookups are `sudo()` (machinery deriving records from
    configuration, same reasoning as `_commission_build`; a salesperson holds no commission group
    per the owner's 2026-11-18 decision, so the button failed for exactly the people most likely
    to press it). Four tests in
    `isky_18_realestate_developer_commission/tests/test_80_generate_commissions.py`, including one
    that fails if the phantom field is ever read again without being declared. Gate: 177 tests,
    0 failed, 0 errors (`claude/logs/b80_modea.log`).

81. `[RECONSTRUCTED]` <!-- transcript line 1414 --> **CLOSED 2026-11-19** — a salesperson can return a collected
    cheque, and commission does not follow. `action_return`, `action_return_to_client` and the
    `under.collection.wizard` route all succeed on a cheque in `done` (Collected), with
    `cheque.manage` granting `base.group_user` full CRUD and no state guard in any of the three
    methods. Measured: collection fell 600,000 to 0.00 while the commission record stood at its full
    amount.

    Also carries the "Sign by Client" button's missing `groups=`, which cannot be added until the
    contract form leaves the monolith in Phase 9 (SC-D5 in the decisions log).

    **Partly addressed 2026-11-19, and the mechanism is now measured precisely.** The ACL half is
    gone: `cheque.manage` no longer grants `base.group_user` full CRUD - the cheque module's
    two-layer groups replaced that row, so a plain internal user cannot touch a cheque at all.

    The state half is confirmed and sharper than the item states. `action_return` builds
    accounting for **exactly two** states - `collect` (reversal entry) and `register`
    (return-account entry). From **any other state, `done` (Collected) included**, both branches
    are skipped and the method falls to its last line, writing `state = 'return_to_client'` with
    **no journal entry at all**. That is this item's measurement exactly: collection fell 600,000
    to 0.00 with the books and the commission untouched.

    **FIXED 2026-11-19 on the owner's answers.** (1) An already-collected cheque **may** be
    returned, and doing so posts a **reversing entry**: DR customer receivable / CR the account
    the collection landed in, read from `under_collection_account_id` rather than recomputed, so
    it mirrors where the money actually went. Undoing both the receive and the collect step in one
    balanced entry - which is why `_reverse_moves()` was rejected, as it would leave the amount in
    cheques-under-collection, wrong for a cheque handed back. Linked on the record as
    `collected_return_move_id`. (3) Only the **Cheque Manager** may do it - the owner correctly
    pointed out `group_cheque_manager` already exists, so no new group was needed. An outgoing
    collected cheque is **refused with a reason** rather than given a guessed entry.

    All three routes this item names are covered, because all three go through `action_return`.
    Five tests in `isky_cheque_management/tests/test_81_return_collected.py`; gate 182 tests,
    0 failed, 0 errors (`claude/logs/b81e_modea.log`).

    **The commission half is now closed too** - owner option A, see #80. A returned cheque
    reverses any commission the lost collection no longer earns, automatically, except an
    already-paid one, which is reported for a human decision.
    Three mistakes of mine are recorded there too, including that the bridge replaces
    `action_return` without calling `super()`, which made the first version of this fix dead code
    in every mode.

82. `[RECONSTRUCTED]` <!-- transcript line 1584 --> **OPEN, and the cause of the 2026-11-09 docs
    loss** — `.gitignore:6` is `*.md`, unanchored, so every markdown file in the repository is
    invisible to git at every depth. The `claude/` documents were never tracked and could not be
    recovered: `git ls-files claude/` returns 107 tracked files, none `.md`, and `.md` appears in 0
    of 18 commits across all 10 refs. 2,449 blobs scanned, zero document matches. Until the rule is
    narrowed, every rebuilt document here remains one `clean` away from deletion with no history.
    **FIXED 2026-11-10**: lines 7-8 added after line 6 - `!claude/` and `!claude/**/*.md`. Both
    checked: `claude/plan_status.md` and `claude/recovery/RECOVERY_MANIFEST.md` no longer ignored,
    a control `.md` at the repo root still ignored by line 6, and all 11 newly visible markdown
    files are under `claude/` with zero outside. Logs: `claude/logs/gitignore_before.txt` and
    `gitignore_after.txt`. The docs still need a commit to gain history - the rule change only
    makes them visible.

83. **FIXED 2026-11-18 — v20 removed single-dict `create()`; 13 overrides in the isky real-estate modules
    still take one.** Found 2026-11-17 by the first full test-suite run on Odoo 20 (gate
    `claude/logs/b13_modeb.log`, run `20261117-233043-303354`): **36 of 122 tests error** with
    `AttributeError: 'list' object has no attribute 'get'` or `TypeError: list indices must be
    integers or slices, not str`. In v20 every `create` arrives through
    `api.model_create_multi`'s wrapper (`odoo/orm/decorators.py:326-330`), which normalises a
    single dict to a list before the override runs, so an `@api.model def create(self, vals)`
    override receives `[{...}]` and every `vals.get(...)` / `vals['x']` fails.

    The 13: `sales_crm/models/core/` sale_proposal.py:1980, sale_proposal_crm_ext.py:9,
    sale_reservation.py:900, crm_lead.py:843, eoi.py:336, broker_claim.py:280,
    broker_contract.py:50, broker_unit.py:337, installment_penalty.py:31, account_payment.py:255,
    mail_message.py:8; `commission/models/core/project_commission_crm.py:58`;
    `sales_cheques/models/cheque_manage.py:853`. Each needs
    `@api.model_create_multi` + `def create(self, vals_list)` + a loop. Three more outside the
    real-estate stack (`isky_employee_custodies` ×2, `isky_hr_egypt_social_insurance` ×1) are not
    v20-migrated yet and are out of this scope.

    **This is a RUNTIME breaker, invisible to the install loop** - the same lesson as B12. Every
    one of these models fails on the first record a user creates.

    **FIXED 2026-11-18.** All 13 converted to `@api.model_create_multi` + `vals_list`, each body
    preserving its own single-record semantics by looping; see the decisions log, "2026-11-18 -
    #83". Measured: Mode B's full suite went from **3 failed + 65 errors of 122** to
    **0 failed + 0 errors** on everything outside #84/#85, with **zero new failures** (the
    before/after failure sets were diffed test-by-test, not counted). Every create override in
    the v20-migrated modules is now `@api.model_create_multi`; a grep for
    `def create(self, vals)` / `(self, values)` across `isky_18_*` returns nothing.

    Fixing it exposed **four** consequences of B13 that the crash had been masking, all logged
    in the decisions log and all fixed: two `sudo()` calls on automatic machinery
    (`_get_default_maintenance_template`, `_commission_build`), the new commission groups being
    granted to **nobody** (now wired into the sales chain by owner decision), and
    `test_phase4_commission` reading commission as a plain salesperson.

84. **FIXED 2026-11-18 — v20 removed `ir.config_parameter.get_param` / `set_param`; 49 call sites.** Found in
    the same run: 10 tests error with `AttributeError: 'ir.config_parameter' object has no
    attribute 'set_param'`. v20 replaced the pair with typed accessors -
    `get_bool/get_int/get_float/get_str` and `set_bool/set_int/set_float/set_str`
    (`odoo/addons/base/models/ir_config_parameter.py:66-130`); neither `get_param` nor `set_param`
    exists any more. 42 `get_param(` and 7 `set_param(` calls across 15 isky_18 files. The 33
    `config_parameter=` field declarations are NOT affected - core's settings machinery handles
    those. Also a runtime breaker, invisible to the install loop.

    **FIXED 2026-11-18.** All 49 converted, each accessor chosen from the key's **declared**
    `res.config.settings` field type rather than from how the call site cast it: 25 `get_int`
    (Many2one ids + Integer), 8 `get_bool`, 3 `get_float`, 6 `get_str` + 7 `set_str` (the two
    migration hooks and the tests driving them, where the transfer is type-agnostic). The
    `int(...)`/`float(...)` wrappers are gone - the accessor returns the type and falls back to
    the default on a malformed value instead of raising. See the decisions log, "2026-11-18 -
    #84". Measured: both modes went from 15 failing of 150 to **3 of 150** - exactly #85's three
    one-offs, identical in Mode A and Mode B - with **zero new failures** (sets diffed
    test-by-test). `claude/scripts/lint_client_values.py`'s key regex was widened to the new
    accessor names in the same change, so check 2 did not silently stop covering the code-side
    keys; verified by feeding it the new call sites.

    The migration **fixes a v18 bug** as an unavoidable side effect - see #87.

85. **FIXED 2026-11-18 — three one-off v20 failures from the same run**, each one test:
    `AttributeError: 'customer.ownership' object has no attribute '_inherit'` (a model reading its
    own `_inherit`, which v20 no longer exposes that way);
    `TestPhase8Broker`'s `res.partner.company_type` assertion; and `TestPhase6Settings` failing on
    `['display_name', 'id']` where it expects every isky-declared setting field to be declared.
    Each needed reading before it could be classed - and all three turned out to be **test code
    encoding v18 assumptions about the framework, not product defects**:

    - `_inherit` is no longer readable on a model instance: v20 made it a metaclass property that
      deliberately raises on a registry class (`odoo/orm/models.py:316-318`, "Please use issubclass
      instead"). The test now asks the registry via `issubclass`, which checks the real MRO rather
      than a declaration string.
    - v20 **removed `res.partner.company_type` outright** - absent from `odoo/addons/base`
      entirely. Phase 8's D2 chose the name `realestate_company_type` precisely to avoid clashing
      with it, so the test could no longer pin the decision by pointing at the avoided field. It
      now asserts the prefixed field exists and that neither `res.company` nor `res.partner`
      carries a bare `company_type` that would bring the clash back.
    - `ir.model.fields.modules` names every module that TOUCHES a model, so on v20 the ORM's own
      `display_name` and `id` came back attributed to isky modules (49 modules each) and were
      reported as settings with no section. Excluded via `odoo.orm.models.MAGIC_COLUMNS` plus
      `display_name`, leaving 51 real settings.

    **Both modes are now fully green**: 0 failed, 0 errors of 150, exit 0
    (`claude/logs/b85_modeb.log`, `b85_modea.log`), with the menu sweep at 96 window actions and
    zero failures (`b85_ui_sweep.log`) and Mode A's module states identical to the 2026-11-15
    baseline. See the decisions log, "2026-11-18 - #85".

    **FIXED in the same session (2026-11-17), part of B13:** two `TestAcl122` tests read
    `security/ir.model.access.csv`, the v18 filename (v20 is `ir.access.csv`), and parsed
    `model_id` as a `model_<name>` xmlid rather than the plain model name v20's CSV carries.
    `test_no_acl_row_grants_access_to_every_user` was also asserting the v18 meaning of a
    groupless row ("grants to everyone"); renamed to
    `test_no_acl_row_is_groupless_with_an_empty_domain`, same assertion, v20's reason.

86. **CLOSED 2026-11-19 (16 of 16) — non-sudo reads of group-gated models. Re-measured 2026-11-19: 16 CROSS-DOMAIN
    sites are the actual risk, not the flat 65.** To be clear about what this is NOT: the groups
    themselves are applied and verified green - that was B13. This item is about *call sites*
    that read a gated model without `sudo()`, which raise `AccessError` for a user who does not
    hold that model's group. A repo-wide sweep on 2026-11-18 found 37 direct
    `self.env['<gated model>'].search/browse(...)` calls with no `sudo()` across the isky_18
    modules. Two were proven broken by the test suite and fixed (see the decisions log,
    "the two ACL consequences #83 uncovered"); the other 35 are unverified either way.

    The risk is specific: before B13 these models had groupless ACL rows, which on v18 meant
    "readable by every internal user", so no call site ever needed `sudo()`. v20 made groupless
    rows grant nothing, and the two-layer conversion put real groups on them - so any of these
    35 sites reached by a user who does not hold the relevant group now raises `AccessError`.

    **Re-measured 2026-11-19, split by whether the reader already holds the group:**

    | | sites | risk |
    |---|---|---|
    | same-domain (inventory code reading inventory models, etc.) | 45 | low - the reader holds the group by construction |
    | in test files | 4 | none - not product paths |
    | **cross-domain** | **16** | **this is the item** |

    The flat count grew from 37 to 65 because gating the cheque models on 2026-11-19 pulled every
    non-sudo read of them into the same class - roughly 21 sites, so **that migration widened
    this item**. But only 4 of those are cross-domain, and the sharpened figure is what matters.

    The 16: sales → inventory (7), sales → cheque (4), sales → commission (2),
    construction → inventory (2), commission → inventory (1). Both consequences already proven
    broken and fixed (`_get_default_maintenance_template`, `_commission_build`) were
    cross-domain, which is what makes this the right cut.

    **One of the 16 is a near-certain live defect, same shape as the proven one:**
    `sales_crm/models/core/sale_proposal.py:2778`,
    `action_calculate_parking_installment` → `self.env['maintenance.template'].browse(...)` and
    then reads `monthly_installment_duration` off it. `maintenance.template` is behind
    `real_state_project_user_group`; the already-fixed sibling in `sale_reservation.py:264` read
    the *same model* and raised `AccessError` for a salesperson without the inventory group. This
    one fires when a salesperson presses Calculate Parking Installment.

    **Done 2026-11-19, proof first.** `test_86_cross_domain_access.py` (sales_crm, 9 tests) and
    its construction counterpart drove each path as the persona that hits it, and were run
    **before** any fix: **5 raised AccessError**, 2 passed.

    Fixed with `sudo()` on machinery and configuration reads - 12 read sites, plus **5
    unit-status writes** the read fixes then exposed (`block.reason` readable meant the hold
    actions failed one line later on `You are not allowed to modify 'Real Estate Unit'`; the
    decisive precedent was `_cron_check_expired_reservation`, already sudoing that exact write).

    Two sites were proven **safe and left alone**, each for a reason now pinned by a test:
    `broker.team` because `sales_team_lead_group` implies `commission_user_group`; and
    `down.payment.increase` in `sale.proposal.down_payment_id` because that field is
    `store=True` and **Odoo gives stored computes `compute_sudo=True` automatically** - whereas
    the reservation's non-stored twin runs as the user and raised. That is the general rule for
    this whole class, and it is why the sites were scattered rather than uniform.

    Two findings about the testing itself, worth more than the fixes: the parking-installment
    test **passed on its first run as a false pass** (an earlier `sudo()` write had warmed the
    cache, so the read never reached the database - every persona call now runs cold), and the
    persona guard was checking `group_ids` (direct membership) instead of `has_group`
    (effective), so it had been asserting the wrong thing.

    **The last 2 are now done too. Owner decision 2026-11-19: a salesperson may see the cheques
    of their OWN deals.** `action_show_cheques` on `eoi.eoi` and `real.estate.sale.reservation`
    searches `cheque.manage` and then returns a window action on it, so `sudo()` would have been
    theatre - the window re-checks ACLs and the user would meet the error one click later.

    Implemented as a **domain-scoped permission row** in the bridge, not a group implication:
    `group_cheque_user` is also reached from `account.group_account_invoice` and an accountant
    must see every cheque, so scoping that shared group would have broken accounting while not
    scoping it would have ignored "their own". `sales_team.group_sale_salesman` therefore gets
    its own `cru` row on `cheque.manage` narrowed to `sale_proposal_id.user_id` /
    `sale_reservation_id.user_id` / `eoi_id.user_id` being the acting user. Permission rows
    union in v20, so a salesperson who is also an accounting user still sees everything.

    A consequence by design, not an oversight: a cheque with **no** deal link is invisible to a
    plain salesperson. Both halves are pinned by tests - sees own, does not see another's.

87. **v18 BUG, FIXED ON v20 AS A SIDE EFFECT OF #84; CLIENT AUDIT TOOL READY 2026-11-18 — three Boolean settings could not be turned
    off.** On v18, `ir.config_parameter.get_param` returned the stored **string**, so a setting
    stored as `'False'` was **truthy**. Four readers took the value bare and tested it with
    `if value:`, which meant unticking the box in Settings had no effect:

    - `realestate.apply_cents_in_last_line` and `realestate.apply_to_nearer_ten`
      (`sales_crm/models/core/sale_reservation.py:1529-1530`) - installment rounding applied
      whether or not the boxes were ticked.
    - `realestate.enable_unit_hold` (`sales_crm/models/core/crm_lead.py:2334,2356`) - the Unit
      Hold feature and its release cron stayed on.
    - `realestate.enable_reservation_expiry_cron`
      (`sales_crm/models/core/sale_reservation.py:2033,2060`) - the reservation expiry cron kept
      expiring reservations, and the remaining-time compute kept running.

    The same two rounding keys were read **correctly** elsewhere in the same codebase -
    `unit_inventory/models/config/installment_mixin.py:15-17` compared `== 'True'` - which is what
    identified this as an inconsistency rather than an intended reading.

    **Fixed 2026-11-18** by #84's migration to `get_bool`, which parses through `str2bool`
    (`odoo/tools/misc.py:439`). There is no way to reproduce the old behaviour in v20 and no
    reason to. **Client impact:** on any Odoo 18 database these three features were effectively
    always-on regardless of their settings; after the v20 upgrade they will start obeying the
    stored value, so a client who believed a feature was off and left the box unticked sees the
    behaviour change - and a client who relied on the behaviour while the box was unticked loses
    it until they tick it. Worth checking each client's stored values before the upgrade lands.

    **`claude/scripts/audit_87_boolean_settings.py` does that check** (added 2026-11-18). Read-only,
    per database, prints only the settings that change with both behaviours side by side; exit 1
    when any database is affected, so it can gate an upgrade script. Verified over five paths
    including an injected bug condition - see the decisions log, "2026-11-18 - #87".

    **Not yet run against any client database.** Those are client-owned Odoo 18 systems; pointing
    the script at them is the owner's call. Until that happens the client impact is measurable but
    still unmeasured.

88. **DOWNGRADED 2026-11-19, owner: no in-place upgrade is planned — the `res.bank` → `res.partner` repoints carry stale ids IF one ever happens.**
    Found 2026-11-18 while scoping the legacy cheque module. v20 **deleted `res.bank` outright** -
    `odoo/addons/base/models/res_bank.py` no longer exists, and `res.partner.bank` survives with
    the bank institution flattened into plain fields (`bank_name`, `street`, …), so there is no
    bank record left to point a Many2one at.

    The migration repointed four such fields to `res.partner`:
    `accounting/models/account_payment.py:18` (`credit_bank_id`),
    `construction/models/core/vendor_commitment.py:31`, and
    `sales_cheques/models/sale_proposal.py` (`bank_id`, `bank_id_2`, `bank_id_3`).

    **These are stored Many2one columns.** On a fresh install - which is all the Mode A/B gates
    do - there is no data and no problem, which is why every gate is green. On an **in-place
    18 → 20 upgrade** of a client database the columns already hold `res_bank` ids, and the field
    now resolves them against `res_partner`:

    - if an id exists in `res_partner` (likely - partner tables are far larger than bank tables,
      so small bank ids almost certainly collide), the record **silently links to an unrelated
      partner**. No error, wrong data.
    - if it does not, Odoo's `ADD CONSTRAINT` for the new foreign key fails validation and the
      **upgrade errors out** - loud, and the better of the two outcomes.

    Not yet urgent: per HANDOVER the client databases run from separate repositories on Odoo 18
    and nothing from this repo is moved to them yet, so no upgrade path is defined. Recorded now
    while the cause is fresh, because by the time someone runs that upgrade the reason for these
    four one-line repoints will not be obvious.

    **Owner correction 2026-11-19:** this product line goes to a **new client, starting from an
    empty database**, so there is no 18 → 20 in-place upgrade in the plan and nothing to migrate.
    That removes the whole risk described above from the current path. Kept on the list, not
    closed, because the four repoints are still a latent trap for any FUTURE in-place upgrade of
    an existing Odoo 18 client, and the reason for four one-line comodel changes will not be
    obvious to whoever meets them then.

    It also means the `res.bank` replacement must be chosen on **correctness and
    configurability alone** - no backward-compatibility weight - which is what the 2026-11-19
    decision does.

    **What it would need, if an upgrade is ever planned:** a decision on what a bank should be
    (`res.partner`, or `res.partner.bank`, which is arguably more correct for a cheque since a
    cheque is drawn on an account), and then an upgrade script that maps the old `res_bank` rows
    to whatever that is and rewrites the four columns - not a code change. The same decision
    governs the legacy cheque module's own `bank_id` fields and the `journal_id` it adds to
    `res.bank`, so it should be taken once, for both.

89. **OPEN (minor) — `under.collection.wizard.return_entry` acts on one cheque, silently.** It
    reads `active_id` (singular) off the context and ignores the wizard's own `_target_cheques`
    helper, which resolves `active_ids` properly. So selecting several cheques and returning them
    through the wizard returns **only the first**, with no error and no warning. The same shape is
    in its sibling entries (`to_hermes_entry`, `to_adib_entry`, `return_adib_entry`), which read
    `active_id` too. Found while writing #81's wizard test, which failed on exactly this and had
    to set `active_id` to reach the code under test. Not fixed with #81: that item is about an
    already-collected cheque, and fixing multi-select means deciding what a partial failure
    halfway through a selection should do.
