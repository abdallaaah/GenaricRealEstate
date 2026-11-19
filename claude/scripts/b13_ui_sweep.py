"""B13 verification: walk the menus and open every list the UI would open, as a real
non-superuser holding only the two-layer USER groups.

Why this exists: B13's symptom was a UI access error ("You are not allowed to access
developer.project records"), and B12 is the precedent that a green install hides a runtime
breaker. `sales_crm/tests/test_acl_v20_two_layer.py` proves the ACLs grant what they say; this
proves the UI the grants are FOR actually opens - every visible menu's window action, through
`get_views` + `search_read`, which is what the web client calls.

Settings is probed as an admin, not as the User persona: `res.config.settings` is admin-only by
design (`odoo/addons/base/models/res_config.py:242`), and it is where B12 crashed.

Everything is rolled back; it leaves no records behind. Run against an installed database:

    /opt/odoo/odoo20/venv/bin/python3 /opt/odoo/odoo20/odoo-bin shell \
        -c <gre_test.conf> -d <db> --log-level=warn < claude/scripts/b13_ui_sweep.py
"""
import traceback

env = env  # noqa: F821  (provided by odoo shell)

USER_GROUPS = [
    'isky_18_realestate_developer_unit_inventory.real_state_project_user_group',
    'isky_18_realestate_developer_construction.group_progress_engineer',
    'isky_18_realestate_developer_sales_crm.commission_user_group',
    # Added 2026-11-19 with the cheque module's migration. account.group_account_invoice comes
    # FIRST on purpose and group_cheque_user is NOT listed: the cheque module makes the
    # accounting group imply it, so holding only the accounting group must be enough to both
    # reach the menus (they hang off account.menu_finance) and read the cheque models. If that
    # implication is ever dropped, the sweep loses the cheque menus and says so - which is the
    # check B13's third consequence showed was missing.
    'account.group_account_invoice',
]

groups = [env.ref('base.group_user').id]
for xmlid in USER_GROUPS:
    g = env.ref(xmlid, raise_if_not_found=False)
    if g:
        groups.append(g.id)

company = env.company
project = env['realestate.project'].create({'name': 'B13 UI Sweep', 'abbreviation': 'B13UI'})
user = env['res.users'].create({
    'name': 'b13_ui_user', 'login': 'b13_ui_user',
    'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
    'group_ids': [(6, 0, groups)],
})
user.realestate_project_ids = [(6, 0, [project.id])]
print('user %s with %d group(s)' % (user.login, len(groups)))

# 1. the menu tree the web client builds for this user
menus = env['ir.ui.menu'].with_user(user).load_menus(False)
visible = [m for m in menus.values() if isinstance(m, dict) and m.get('id')]
print('menus visible to the user: %d' % len(visible))

# 2. every window action those menus point at, opened the way the client opens it
checked, failures = 0, []
seen = set()
for menu in visible:
    # v20's load_menus returns action_model / action_id (ir_ui_menu.py:275-285)
    if menu.get('action_model') != 'ir.actions.act_window' or not menu.get('action_id'):
        continue
    act_id = menu['action_id']
    if act_id in seen:
        continue
    seen.add(act_id)
    act = env['ir.actions.act_window'].sudo().browse(act_id).exists()
    if not act:
        continue
    model = act.res_model
    if not model or model not in env:
        continue
    try:
        records = env[model].with_user(user)
        records.get_views([(False, 'list'), (False, 'form'), (False, 'search')])
        records.search_read([], ['display_name'], limit=5)
        checked += 1
    except Exception as exc:              # noqa: BLE001 - the point is to collect them
        failures.append('%s (menu %r, action %s): %s: %s'
                        % (model, menu.get('name'), act_id, type(exc).__name__, exc))

print('window actions opened as the user: %d' % checked)
if failures:
    print('FAILURES (%d):' % len(failures))
    for line in failures:
        print('  - %s' % line)
else:
    print('FAILURES: none')

# 3. Settings, which is where B12 crashed. res.config.settings is admin-only by design
# (res_config.py:242 checks read access), so this is probed as an admin, not as the User-group
# persona - the first run of this sweep proved that by being refused, correctly.
admin = env['res.users'].create({
    'name': 'b13_ui_admin', 'login': 'b13_ui_admin',
    'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
    'group_ids': [(6, 0, [env.ref('base.group_user').id, env.ref('base.group_system').id])],
})
try:
    Settings = env['res.config.settings'].with_user(admin)
    Settings.default_get(list(Settings._fields))
    Settings.create({})
    print('res.config.settings as an admin (default_get + create): OK')
except Exception:
    print('res.config.settings as an admin: FAILED')
    traceback.print_exc()

env.cr.rollback()
