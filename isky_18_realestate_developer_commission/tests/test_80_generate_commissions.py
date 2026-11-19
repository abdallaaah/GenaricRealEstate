"""#80: the Generate Commissions button, which had never worked on any version.

`action_generate_commissions` read `rec.commission_achievement_ids` in its chatter line. That
field is declared in no module - an L2 comment claims it moved to this module's
`sale_proposal_crm_ext.py`, which declares only `commission_ids`, so the move was planned and
never completed. The read raised AttributeError **after** the method had done all its work, and
because the exception rolled the transaction back, the button has never created an achievement.

It also read `sale.commission.plan` and `realestate.commission.achievement` without `sudo()`, so
it was an AccessError for anyone without a commission group - which, per the owner's 2026-11-18
decision, includes every salesperson.

These tests live in the commission module because that is where the achievement model lives.
"""

from odoo.tests.common import TransactionCase, tagged
from odoo import fields

SC = 'isky_18_realestate_developer_sales_crm'


@tagged('post_install', '-at_install')
class Test80GenerateCommissions(TransactionCase):

    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.partner = self.env['res.partner'].create({
            'name': '80 Customer', 'national_id': '80-NID-1'})

    def _contract(self, user=None):
        return self.env['sale.proposal'].create({
            'customer_id': self.partner.id,
            'company_id': self.company.id,
            'user_id': (user or self.env.user).id,
        })

    def test_the_button_does_not_raise_and_posts_its_log(self):
        """The regression that matters: pressing it must complete. It never did - the phantom
        field raised AttributeError on the chatter line, after the work, and the rollback undid
        everything the method had just created."""
        contract = self._contract()
        before = len(contract.message_ids)

        contract.action_generate_commissions()      # must not raise

        self.assertGreater(
            len(contract.message_ids), before,
            "the button must post its commission-generation log; before this fix the "
            "AttributeError on commission_achievement_ids rolled the whole transaction back")

    def test_the_log_counts_achievements_through_the_model(self):
        """The count now comes from realestate.commission.achievement itself, so it reports a
        real number rather than reading a field that exists nowhere."""
        contract = self._contract()
        self.env['realestate.commission.achievement'].create({
            'sale_proposal_id': contract.id,
            'user_id': self.env.user.id,
            'commission_amount': 1234.0,
        })
        contract.action_generate_commissions()
        body = contract.message_ids[0].body or ''
        self.assertIn('1 achievement(s)', body,
                      "the log must count the achievement that exists; got: %s" % body[:200])

    def test_a_salesperson_can_press_it(self):
        """#80's second break: the plan and achievement lookups had no sudo(), and a salesperson
        holds no commission group (owner, 2026-11-18), so the button was an AccessError for
        exactly the people most likely to press it."""
        salesperson = self.env['res.users'].create({
            'name': '80 Salesperson', 'login': '80_sales',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('sales_team.group_sale_salesman').id,
                self.env.ref('%s.sales_team_lead_group' % SC).id,
            ])],
        })
        commission_user = self.env.ref('%s.commission_user_group' % SC, raise_if_not_found=False)
        if commission_user:
            self.assertNotIn(commission_user.id, salesperson.group_ids.ids,
                             "the salesperson must hold no commission group, or this proves nothing")

        contract = self._contract(user=salesperson)
        self.env.invalidate_all()
        contract.with_user(salesperson).action_generate_commissions()   # must not raise

    def test_the_phantom_field_is_still_gone(self):
        """A field used but never declared is the kind of thing that creeps back. This fails if
        any isky module reads `commission_achievement_ids` in code again without declaring it."""
        import ast
        import os

        offenders = []
        for root, dirs, files in os.walk(os.path.join(os.path.dirname(__file__), '..', '..')):
            dirs[:] = [d for d in dirs if d not in ('__pycache__', '.git')]
            top = os.path.basename(root)
            for name in files:
                if not name.endswith('.py'):
                    continue
                path = os.path.join(root, name)
                try:
                    tree = ast.parse(open(path, encoding='utf-8', errors='ignore').read())
                except SyntaxError:
                    continue
                declared = any(
                    isinstance(n, ast.Assign)
                    and any(getattr(t, 'id', None) == 'commission_achievement_ids' for t in n.targets)
                    for n in ast.walk(tree))
                if declared:
                    return      # someone declared it properly; nothing to police
                for n in ast.walk(tree):
                    if isinstance(n, ast.Attribute) and n.attr == 'commission_achievement_ids':
                        offenders.append(os.path.relpath(path))
        self.assertFalse(
            offenders,
            "commission_achievement_ids is read but declared in no module: %s" % offenders)
