import csv
import os

from odoo.tests.common import TransactionCase, tagged

SC = 'isky_18_realestate_developer_sales_crm'

# The repo root, from this file: .../<module>/tests/<this file>
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# The three two-layer pairs the owner's B13 decision names: user group -> admin group.
# Written as (module, user_xmlid, admin_xmlid) so a pair can be skipped when its module is
# absent from the build (Mode B has no accounting; a sales_crm-only run has no construction).
TWO_LAYER_PAIRS = (
    ('isky_18_realestate_developer_unit_inventory',
     'real_state_project_user_group', 'real_state_project_admin_group'),
    ('isky_18_realestate_developer_construction',
     'group_progress_engineer', 'group_progress_manager'),
    (SC, 'commission_user_group', 'commission_admin_group'),
)

# ir.access.operation is a subset of 'crud' (see odoo/addons/base/models/ir_access.py:16).
# These are the ORM operation names each letter grants.
OPERATION_OF_LETTER = {'c': 'create', 'r': 'read', 'u': 'write', 'd': 'unlink'}
ALL_OPERATIONS = ('create', 'read', 'write', 'unlink')


def read_acl_rows():
    """Every ACL row in every isky module, as dicts with the fields this file cares about.

    Read from the files rather than from a hardcoded model list so the test tracks the B13
    decision instead of a snapshot of it: a model added to a CSV is covered the moment it is
    added, and a row whose group or operation changes changes what is asserted.
    """
    rows = []
    for module in sorted(os.listdir(REPO)):
        if not module.startswith('isky_'):
            continue
        path = os.path.join(REPO, module, 'security', 'ir.access.csv')
        if not os.path.exists(path):
            continue
        with open(path, encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle):
                if not (row.get('id') or '').strip():
                    continue
                rows.append({
                    'module': module,
                    'id': row['id'].strip(),
                    'model': (row.get('model_id') or '').strip(),
                    'group': (row.get('group_id/id') or '').strip(),
                    'operation': (row.get('operation') or '').strip(),
                    'domain': (row.get('domain') or '').strip(),
                })
    return rows


@tagged('post_install', '-at_install')
class TestAclV20TwoLayer(TransactionCase):
    """B13: the v20 ir.access conversion actually grants what it says it grants.

    v20 changed the semantics (`odoo/addons/base/models/ir_access.py:131,358`): a row WITH a
    group is a permission, a row with NO group is a restriction that grants nothing. The v18
    security merge kept the v18 empty-group rows, which had meant "grant to everyone", so 36
    models became fully inaccessible. The owner's 2026-11-15 decision replaced them with a
    two-layer group per domain: User = read-only, Admin = full crud, Admin implies User.

    Why this has to be a runtime test, not an install check: the install succeeded on
    2026-11-15 with the broken ACLs in place and said nothing - B12 is the same lesson, a
    runtime breaker that a green install hid. And Odoo tests run as superuser, where
    `has_access` returns True unconditionally (`odoo/orm/models.py:3469`), so an assertion made
    without `with_user(...)` would pass whatever the ACLs said. Every check below therefore runs
    as a real user. `has_access` is used rather than `check_access`, which is `@api.private`.

    The rows are read from the CSVs at runtime; `claude/scripts/lint_acl_v20.py` is the
    file-level half of the same gate.
    """

    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.base_group = self.env.ref('base.group_user')
        # A project assigned to the "everything" user below: the inventory models carry
        # assigned-project permission domains (`[('id','in',user.realestate_project_ids.ids)]`),
        # so without one those rows resolve false and would read as a missing grant.
        self.project = self.env['realestate.project'].create(
            {'name': 'B13 ACL Project', 'abbreviation': 'B13A'})
        self.rows = read_acl_rows()
        self.assertTrue(self.rows, 'no isky ACL rows found - the repo path is wrong')

    # -- helpers ---------------------------------------------------------------------------

    def _user(self, login, groups):
        return self.env['res.users'].create({
            'name': login, 'login': login,
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.base_group.id] + [g.id for g in groups])],
        })

    def _group(self, module, xmlid):
        """The group record, or None when its module is not in this build."""
        return self.env.ref('%s.%s' % (module, xmlid), raise_if_not_found=False)

    def _installed_pairs(self):
        """(module, user_xmlid, user_group, admin_xmlid, admin_group) for each pair in the build."""
        for module, user_xmlid, admin_xmlid in TWO_LAYER_PAIRS:
            user_group = self._group(module, user_xmlid)
            admin_group = self._group(module, admin_xmlid)
            if user_group and admin_group:
                yield module, user_xmlid, user_group, admin_xmlid, admin_group

    def _rows_for_group(self, group_xmlid):
        """Unconditional (empty-domain) rows granting to this group, by model.

        Domain-bearing permission rows are excluded here on purpose: their grant depends on the
        record data the domain names, so a model-level verdict for them is not a statement about
        the ACL. Those models are covered by `test_every_acl_model_is_reachable` instead.
        """
        out = {}
        for row in self.rows:
            if row['domain'] or not row['group']:
                continue
            if row['group'].split('.')[-1] == group_xmlid and row['model'] in self.env:
                out[row['model']] = row['operation']
        return out

    # -- the two-layer rule ----------------------------------------------------------------

    def test_user_group_grants_exactly_its_csv_operations(self):
        """A user holding ONLY the User group gets the operations its row names, and no others.

        For the 38 models on the plain two-layer pattern that is read and nothing else; the one
        deliberate exception is `arkzayed.construction.progress`, whose engineer row is `cru`,
        and the test reads that from the CSV rather than assuming.
        """
        checked = 0
        for module, user_xmlid, user_group, _admin_xmlid, _admin_group in self._installed_pairs():
            granted = self._rows_for_group(user_xmlid)
            if not granted:
                continue
            user = self._user('b13_user_%s' % module[-12:], [user_group])
            for model, operation in sorted(granted.items()):
                allowed = {OPERATION_OF_LETTER[letter] for letter in operation}
                records = self.env[model].with_user(user).browse()
                for op in ALL_OPERATIONS:
                    self.assertEqual(
                        records.has_access(op), op in allowed,
                        "%s: user group %s has row '%s' on %s, so %s should be %s"
                        % (module, user_group.name, operation, model, op, op in allowed))
                checked += 1
        self.assertTrue(checked, 'no unconditional User-group rows were exercised')

    def test_admin_group_grants_crud_through_the_implication(self):
        """A user holding ONLY the Admin group gets every operation its row names.

        This is also the `implied_ids` proof: the admin rows are `crud`, and read arrives both
        from the row itself and from the implied User group - if the implication were missing the
        admin would still read, so the implication is asserted structurally as well, below.
        """
        checked = 0
        for module, _user_xmlid, _user_group, admin_xmlid, admin_group in self._installed_pairs():
            granted = self._rows_for_group(admin_xmlid)
            if not granted:
                continue
            user = self._user('b13_admin_%s' % module[-12:], [admin_group])
            for model, operation in sorted(granted.items()):
                allowed = {OPERATION_OF_LETTER[letter] for letter in operation}
                records = self.env[model].with_user(user).browse()
                for op in sorted(allowed):
                    self.assertTrue(
                        records.has_access(op),
                        "%s: admin group %s has row '%s' on %s but cannot %s"
                        % (module, admin_group.name, operation, model, op))
                checked += 1
        self.assertTrue(checked, 'no unconditional Admin-group rows were exercised')

    def test_admin_group_implies_user_group(self):
        """The second half of the owner's rule: Admin implies User."""
        pairs = list(self._installed_pairs())
        self.assertTrue(pairs, 'none of the three two-layer pairs is in this build')
        for module, _user_xmlid, user_group, _admin_xmlid, admin_group in pairs:
            self.assertIn(
                user_group, admin_group.all_implied_ids,
                "%s: %s must imply %s" % (module, admin_group.name, user_group.name))

    # -- the B13 symptom itself ------------------------------------------------------------

    def test_every_acl_model_is_reachable(self):
        """No model named in an isky CSV is inaccessible to everyone.

        This is the exact failure B13 exists to fix ("You are not allowed to access
        developer.project records"). The persona holds EVERY group the CSVs reference - not just
        the three two-layer pairs, because some models are granted through a single-purpose group
        of their own (`vendor.commitment` through `group_vendor_commitment_user`, which the first
        run of this test flagged by scoping the persona too narrowly) - and has a project
        assigned, so the assigned-project domains resolve true. If such a user still cannot read
        a model, that model grants nothing to anybody.
        """
        groups = self.env['res.groups']
        for row in self.rows:
            if not row['group']:
                continue
            xmlid = row['group'] if '.' in row['group'] else '%s.%s' % (row['module'], row['group'])
            group = self.env.ref(xmlid, raise_if_not_found=False)
            if group:
                groups |= group
        user = self._user('b13_everything', groups)
        user.realestate_project_ids = [(6, 0, [self.project.id])]
        unreachable = []
        for model in sorted({row['model'] for row in self.rows if row['model'] in self.env}):
            if self.env[model]._abstract or self.env[model]._transient:
                continue
            if not self.env[model].with_user(user).browse().has_access('read'):
                unreachable.append(model)
        self.assertFalse(
            unreachable,
            'these models grant read to nobody - the B13 symptom: %s' % ', '.join(unreachable))

    def test_plain_internal_user_is_not_granted_the_two_layer_models(self):
        """The grants are real grants, not a no-op: without the group there is no access.

        Models whose rows include a grant to `base.group_user` are excluded - those are
        deliberately open to every internal user and say nothing about the two-layer rule.
        """
        open_to_everyone = {
            row['model'] for row in self.rows
            if row['group'].split('.')[-1] == 'group_user' and row['group'].startswith('base.')
        }
        gated = {}
        for _mod, user_xmlid, _ug, admin_xmlid, _ag in self._installed_pairs():
            gated.update(self._rows_for_group(user_xmlid))
            gated.update(self._rows_for_group(admin_xmlid))
        targets = sorted(set(gated) - open_to_everyone)
        self.assertTrue(targets, 'no gated models to check')
        user = self._user('b13_plain', [])
        leaked = [
            model for model in targets
            if self.env[model].with_user(user).browse().has_access('read')
        ]
        self.assertFalse(
            leaked,
            'a plain internal user reads these without any group: %s' % ', '.join(leaked))

    # -- the invariant, read back from the database ----------------------------------------

    def test_no_model_is_granted_nothing(self):
        """Read from the loaded `ir.access` records, not the files.

        The file-level version of this check is `claude/scripts/lint_acl_v20.py`; this one
        catches the same shape arriving from anywhere else - another module, a data file, a
        hand-edited record - for the models these modules own.
        """
        our_models = {row['model'] for row in self.rows if row['model'] in self.env}
        Access = self.env['ir.access']
        granted_nothing = []
        for model in sorted(our_models):
            if self.env[model]._abstract or self.env[model]._transient:
                continue
            accesses = Access.search([('model_id.model', '=', model)])
            if accesses and all(not a.group_id and not (a.domain or '').strip()
                                for a in accesses):
                granted_nothing.append(model)
        self.assertFalse(
            granted_nothing,
            'every ir.access row on these models is groupless with an empty domain, which in '
            'v20 grants nothing: %s' % ', '.join(granted_nothing))

    def test_every_csv_group_xmlid_resolves(self):
        """A typo in `group_id/id` is an install failure; name it here instead."""
        missing = []
        for row in self.rows:
            if not row['group']:
                continue
            xmlid = row['group'] if '.' in row['group'] else '%s.%s' % (row['module'], row['group'])
            if not self.env.ref(xmlid, raise_if_not_found=False):
                missing.append('%s -> %s' % (row['id'], xmlid))
        self.assertFalse(missing, 'unresolved group xmlids: %s' % ', '.join(missing))
