# Why `sales_crm` pulls in `arkzayed_18_contact_customization`

Read-only investigation on worktree `v20_migration`. No install, edit, commit, or DB change. All commands exited 0.

## 1. Direct answers (step 6)

- **Is `sales_crm` itself declaring it?** **YES.** `arkzayed_18_contact_customization` is a *direct* entry in `isky_18_realestate_developer_sales_crm/__manifest__.py` `depends` (line 45).
- **Which module first brings it in?** `isky_18_realestate_developer_sales_crm` itself — there is no intermediary. The chain is one link long.
- **Can `sales_crm` install without it?** **NO.** sales_crm structurally depends on fields that *only* contact_customization defines on `res.partner`. The hardest case is a `related` field:
  `models/core/sale_reservation.py:50` — `customer_passport_number = fields.Char(related='customer_id.passport_number', ...)`. A `related=` path to a non-existent field raises at registry load, so removing the dependency breaks installation, not just behavior. 12 sales_crm files reference `national_id` alone.

## 2. The chain and classification

```
isky_18_realestate_developer_sales_crm
  └─ arkzayed_18_contact_customization
     (declared at isky_18_realestate_developer_sales_crm/__manifest__.py:45)
```

| Link | Declared at | Classification | Evidence |
|---|---|---|---|
| `sales_crm` → `contact_customization` | `__manifest__.py:45` | **REQUIRED** | sales_crm consumes res.partner fields defined only by contact_customization: `passport_number` (related field, sale_reservation.py:50), `national_id` (sale_reservation.py:48; 12 files total), `customer_code`, `is_customer` (crm_lead.py:1563), `is_resale_seller` (broker_unit.py:303), `address_1`/`address_2` (eoi.py:195-196). |

Fields `contact_customization` adds to `res.partner` (used as the dependency surface): `national_id`, `national_id_attachment`, `passport_number`, `customer_code`, `cr`, `is_customer`, `is_broker`, `is_resale_seller`, `is_resale_buyer`, `is_vendor`, `is_developer`, `is_ambassador`, `is_facility_company`, `representative_id`, `company_profile`, `contact_default_account_*`, and others (~48 total).

Note: `nationality` and `is_broker` are *also* (re)defined by sales_crm's own `res_partner.py` inherit, so those two names are not by themselves proof of the dependency — but `passport_number`/`national_id`/`customer_code`/`is_customer`/`is_resale_seller` are defined only in contact_customization, which settles it.

## 3. Closure file

Full transitive closure of `sales_crm` (54 modules): [sales_crm_closure_v20.txt](sales_crm_closure_v20.txt). Only two custom modules appear in it — `isky_18_realestate_developer_sales_crm` and `isky_18_realestate_developer_unit_inventory` — plus `arkzayed_18_contact_customization`. Everything else is Odoo core/enterprise.

## 4. Manifest lines that could not be parsed

None. The closure script parsed every manifest in the chain with `ast.literal_eval` — `## MISSING: none`, `## PARSE_ERRORS: none`.

## Stop condition

Not triggered. The only non-`isky_` link in the chain is `arkzayed_18_contact_customization`, which **is present in the worktree** (`/opt/odoo/odoo18/odoo/custom/general_v20/arkzayed_18_contact_customization`). No chain link routed through a module outside `isky_*` that was missing from the worktree.
