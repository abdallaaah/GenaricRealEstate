# Proposal — migrate the four `child_ids` xpaths to Odoo 20

**Status:** PROPOSAL ONLY. No code changed. Needs owner approval + a widened authorisation
(current 2026-11-15 grant covers one xpath; this needs four, plus a decision on the removed `title`
field and on where the "Representative" block re-attaches).

**File:** `arkzayed_18_contact_customization/views/res_partner_views.xml`, view
`view_partner_form_inherit` (res.partner), branch `v20_migration`.
**Base reference:** `/opt/odoo/odoo20/odoo/addons/base/views/res_partner_views.xml`, record
`view_partner_form`, inline `child_ids` sub-form (`<form string="Contact / Address">`).
All proposed anchors were lxml-checked against that base arch and resolve to **exactly 1** element.

## What changed in v20 (the cause)

v18 contact sub-form: `form > sheet > group > group > field[name]`.
v20 contact sub-form: `form > sheet > div.d-flex > group.w-100 > h3 > field[name='name']`, with
`email`, `phone`, and `function` as siblings inside that same `group.w-100` (each wrapped in its own
`<div class="d-flex ...">`). The `group/group` nesting is gone, and the `title` field was **dropped
from the sub-form entirely**.

---

## The four xpaths

### ① Line 83 — hide the standard Name for a "representative" contact  → **REPOINT**

- **Old:** `//field[@name='child_ids']/form/sheet/group/group/field[@name='name']` · `position="attributes"` · sets `invisible="type == 'representative'"`
- **v20 match:** 0
- **Proposed new:** `//field[@name='child_ids']/form/sheet/div/group/h3/field[@name='name']` (verified = 1)
- **Change:** anchor path only. `position`, the `<attribute name="invisible">type == 'representative'</attribute>` body — unchanged.
- **Risk:** low. Faithful 1:1.

### ② Line 87 — hide `title` for non-contact address types  → **DROP (field removed by v20)**

- **Old:** `//field[@name='child_ids']/form/sheet/group/group/field[@name='title']` · `position="attributes"` · sets `invisible="type == 'invoice' or type == 'delivery' or type == 'other'"`
- **v20 match:** 0 — **`title` is no longer rendered anywhere in the v20 contact sub-form** (`//field[@name='child_ids']/form//field[@name='title']` = 0).
- **Proposed:** **delete this xpath.** There is nothing to make invisible; the customisation is moot. Re-adding a `title` field would be a new feature, not a migration, and is out of scope.
- **Owner decision needed:** confirm "drop" (recommended). If the business still wants a salutation/title on contacts, that's a separate request.

### ③ Line 91 — hide `function` (job title) for non-contact address types  → **REPOINT, likely redundant**

- **Old:** `//field[@name='child_ids']/form/sheet/group/group/field[@name='function']` · `position="attributes"` · sets `invisible="type == 'invoice' or type == 'delivery' or type == 'other'"`
- **v20 match:** 0
- **Proposed new:** `//field[@name='child_ids']/form/sheet/div/group/div/field[@name='function']` (verified = 1)
- **Note — the customisation may now be unnecessary.** v20 base already wraps `function` (its label and its div) in `invisible="type != 'contact'"`, i.e. it shows **only** for `type == 'contact'`. The old rule showed it for `contact` **and** `representative`. Two faithful options:
  - **③a (recommended): drop this xpath.** Accept v20 base behaviour (`function` visible only for `contact`). Simplest; one fewer fragile anchor. The only behavioural delta is that `function` would no longer show on a `representative` row — and the representative overlay (④) replaces the name/detail area for that type anyway.
  - **③b: repoint and keep.** Keep the old invisible on the field so `representative` rows still show `function`. Note this *widens* visibility back out, and combines with the base div's own `invisible`, so the field shows only when BOTH conditions allow (type == contact). Net effect is nearly identical to ③a — which is why ③a is cleaner.

### ④ Line 95 — insert the "Representative" block after Name  → **REPOINT + PLACEMENT DECISION**

- **Old:** `//field[@name='child_ids']/form/sheet/group/group/field[@name='name']` · `position="after"` · inserts 4 fields: a second `name` labelled "Representative Name" (`invisible="type != 'representative'"`), `representative_id`, `representative_expiry_date`, `representative_attachment` (all `invisible="type != 'representative'"`).
- **v20 match:** 0. In v20 the `name` field sits **inside an `<h3>`**, so `position="after"` the name field would drop Many2one inputs *inside the heading* — wrong layout.
- **Owner decision needed — where should the block go?** Options:
  - **④a (recommended): anchor after the `<h3>`, not after the `name` field.**
    New expr: `//field[@name='child_ids']/form/sheet/div/group/h3` · `position="after"`.
    The block lands directly under the name heading, inside `group.w-100`, next to email/phone — closest match to the old "right under the name" intent, and valid markup.
  - **④b: append to the whole name group.**
    New expr: `//field[@name='child_ids']/form/sheet/div/group[hasclass('w-100')]` · `position="inside"`.
    The block appends at the end of the name/email/phone group.
  - Either keeps all four inserted fields and their `invisible="type != 'representative'"` untouched.
- **Interaction with ①:** ① hides the base `name` for representatives and ④ supplies the custom "Representative Name" — these must both land for the feature to read correctly. Keep them as a pair.

---

## Recommended consolidated change (if owner approves)

Replace the current lines 83–100 block with:

```xml
<!-- ① name: hide standard Name for representative contacts (repointed to v20 h3 anchor) -->
<xpath expr="//field[@name='child_ids']/form/sheet/div/group/h3/field[@name='name']"
       position="attributes">
    <attribute name="invisible">type == 'representative'</attribute>
</xpath>
<!-- ② title xpath DROPPED: field removed from the v20 contact sub-form -->
<!-- ③ function xpath DROPPED: v20 base already restricts function to type == 'contact' -->
<!-- ④ representative block: inserted after the name <h3> (valid v20 placement) -->
<xpath expr="//field[@name='child_ids']/form/sheet/div/group/h3" position="after">
    <field name="name" string="Representative Name" invisible="type != 'representative'"/>
    <field name="representative_id" invisible="type != 'representative'"/>
    <field name="representative_expiry_date" invisible="type != 'representative'"/>
    <field name="representative_attachment" invisible="type != 'representative'"/>
</xpath>
```

Net: **4 old xpaths → 2 new xpaths** (①, ④), **2 dropped** (②, ③a). This is the smallest faithful
migration. If you prefer to preserve ③ exactly, say so and I'll use ③b instead (3 xpaths).

## Open questions for the owner

1. **② title** — confirm drop? (recommended; field is gone from v20)
2. **③ function** — drop (③a, recommended) or repoint-and-keep (③b)?
3. **④ representative block** — after the `<h3>` (④a, recommended) or inside the name group (④b)?

Nothing will be edited until you pick 2/3/4 and confirm the widened authorisation. The rest of the
view (lines 8–82, 101–117: address/customer-code/documents/extra-phones/portal/resale pages and the
search view) was not affected by the v20 change and stays as-is.
