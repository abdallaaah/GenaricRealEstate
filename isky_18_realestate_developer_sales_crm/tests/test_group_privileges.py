"""Who can hold what, after the 2026-11-24 privilege restructure.

Groups sharing a `privilege_id` render as ONE single-select dropdown, so they are mutually
exclusive. Nine groups shared `privilege_sales` while only four were a rank ladder, and twelve
shared the project privilege while only two were - which meant a Financial Manager could not
also be a Sales Manager, and an Admin of real-estate projects could not tick an installment as
paid.

These tests pin the two owner decisions that resolved it: the three approvers stay mutually
exclusive, and the Director approves automatically.
"""

from odoo.tests.common import TransactionCase, tagged

SC = 'isky_18_realestate_developer_sales_crm'
UI = 'isky_18_realestate_developer_unit_inventory'


@tagged('post_install', '-at_install')
class TestGroupPrivileges(TransactionCase):

    def _g(self, xmlid):
        return self.env.ref(xmlid)

    def test_the_sales_privilege_holds_only_the_rank_ladder(self):
        """Anything else in that dropdown is silently exclusive with a rank."""
        ladder = {
            self._g('%s.sales_team_lead_group' % SC),
            self._g('%s.sales_manager_group' % SC),
            self._g('%s.operation_manager_group' % SC),
            self._g('%s.director_manager_group' % SC),
        }
        privilege = self._g('%s.privilege_sales' % SC)
        self.assertEqual(
            set(privilege.group_ids), ladder,
            "privilege_sales must hold the four ranks and nothing else - a capability in here "
            "becomes mutually exclusive with being a Sales Manager or a Director")

    def test_a_director_approves_automatically(self):
        """Owner, 2026-11-24. Before this, the Director sat at the top of the ladder with no
        approval rights at all, because the approver groups were in the same dropdown."""
        director = self._g('%s.director_manager_group' % SC)
        user = self.env['res.users'].create({
            'name': 'GP Director', 'login': 'gp_director',
            'group_ids': [(4, self.env.ref('base.group_user').id), (4, director.id)],
        })
        for approver in ('approval_manager_group', 'financial_manager_group',
                         'operation_executive_group'):
            self.assertTrue(
                user.has_group('%s.%s' % (SC, approver)),
                "a Director must satisfy the %s gate" % approver)

    def test_the_three_approvers_stay_mutually_exclusive(self):
        """Also the owner's decision: separation of duties is deliberate, so they share one
        privilege - just not the one the rank ladder uses."""
        privilege = self._g('%s.privilege_approvals' % SC)
        self.assertEqual(
            {g.id for g in privilege.group_ids},
            {self._g('%s.approval_manager_group' % SC).id,
             self._g('%s.financial_manager_group' % SC).id,
             self._g('%s.operation_executive_group' % SC).id},
            "the three approvers belong together in their own single-select privilege")

    def test_a_financial_manager_can_still_be_a_sales_manager(self):
        """The concrete breakage that started this: picking Financial Manager used to strip the
        whole sales ladder, and with it commission_admin_group, which Sales Manager implies."""
        user = self.env['res.users'].create({
            'name': 'GP Both', 'login': 'gp_both',
            'group_ids': [
                (4, self.env.ref('base.group_user').id),
                (4, self._g('%s.sales_manager_group' % SC).id),
                (4, self._g('%s.financial_manager_group' % SC).id),
            ],
        })
        self.assertTrue(user.has_group('%s.sales_manager_group' % SC))
        self.assertTrue(user.has_group('%s.financial_manager_group' % SC))
        self.assertTrue(
            user.has_group('%s.commission_user_group' % SC),
            "the sales rank must still carry its commission access")

    def test_project_capabilities_are_no_longer_exclusive_with_admin(self):
        """Ten capability flags used to share the project dropdown with Admin/User."""
        user = self.env['res.users'].create({
            'name': 'GP Admin', 'login': 'gp_admin',
            'group_ids': [
                (4, self.env.ref('base.group_user').id),
                (4, self._g('%s.real_state_project_admin_group' % UI).id),
                (4, self._g('%s.group_manual_paid_installment' % SC).id),
            ],
        })
        self.assertTrue(user.has_group('%s.real_state_project_admin_group' % UI))
        self.assertTrue(
            user.has_group('%s.group_manual_paid_installment' % SC),
            "an Admin must be able to tick installments as paid - these are different things")

    def test_every_privilege_is_a_ladder_or_a_declared_exclusive_set(self):
        """The rule itself, asserted against the installed records rather than the files, so it
        holds however the XML is reorganised. claude/scripts/lint_group_privileges.py checks the
        same thing before a database exists."""
        declared_exclusive = {'Real Estate Approvals'}
        for privilege in self.env['res.groups.privilege'].search([]):
            groups = privilege.group_ids.filtered(
                lambda g: g.id in self.env['res.groups'].search(
                    [('privilege_id', '=', privilege.id)]).ids)
            if len(groups) < 2 or privilege.name in declared_exclusive:
                continue
            if not any(m.startswith('isky_') for m in
                       (privilege.get_external_id().get(privilege.id) or '').split('.')[:1]):
                continue        # only police our own privileges
            for group in groups:
                siblings = groups - group
                on_ladder = bool(group.implied_ids & siblings) or any(
                    group in s.implied_ids for s in siblings)
                self.assertTrue(
                    on_ladder,
                    "%r shares privilege %r without being on its ladder, so it is silently "
                    "mutually exclusive with every sibling"
                    % (group.name, privilege.name))
