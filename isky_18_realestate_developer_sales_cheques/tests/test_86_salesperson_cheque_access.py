"""The last piece of #86, and the generic-module hook that came with it.

Owner decision 2026-11-19: a salesperson may see the cheques of **their own** deals. The scope
matters - "their own" is why this is a domain-scoped permission row rather than a group
implication. `group_cheque_user` is also reached from `account.group_account_invoice`, and an
accountant must see every cheque; scoping that shared group would have broken accounting, while
not scoping it would have ignored the instruction.

So `sales_team.group_sale_salesman` gets its own `cru` row on `cheque.manage`, narrowed to
cheques whose deal belongs to the acting user. Permission rows union in v20, so a salesperson who
is also an accounting user still sees everything - that falls out of the semantics rather than
needing a special case.

The row lives in this bridge because its domain names `sale_proposal_id` /
`sale_reservation_id` / `eoi_id`, which this bridge adds to `cheque.manage`. Putting it in
`isky_cheque_management` would be the leak the `_scan_waived` test below exists to prevent.
"""

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged

SC = 'isky_18_realestate_developer_sales_crm'


@tagged('post_install', '-at_install')
class Test86SalespersonChequeAccess(TransactionCase):

    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.journal = self.env['account.journal'].search(
            [('type', 'in', ('bank', 'cash')), ('company_id', '=', self.company.id)], limit=1)
        self.account = self.env['account.account'].search([('active', '=', True)], limit=1)
        self.partner = self.env['res.partner'].create({
            'name': '86C Customer', 'national_id': '86C-NID-1'})

        def _salesperson(login):
            return self.env['res.users'].create({
                'name': login, 'login': login,
                'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
                'group_ids': [(6, 0, [
                    self.env.ref('base.group_user').id,
                    self.env.ref('sales_team.group_sale_salesman').id,
                    self.env.ref('%s.sales_team_lead_group' % SC).id,
                ])],
            })
        self.mine = _salesperson('86c_mine')
        self.theirs = _salesperson('86c_theirs')

    def _cheque_on_a_contract_of(self, user):
        """A cheque attached to a contract owned by `user`."""
        contract = self.env['sale.proposal'].create({
            'customer_id': self.partner.id, 'company_id': self.company.id,
            'user_id': user.id})
        return self.env['cheque.manage'].create({
            'cheq_type': 'incoming',
            'company_id': self.company.id,
            'journal_id': self.journal.id,
            'credit_account': self.account.id,
            'amount': 1000.0,
            'payer': self.partner.id,
            'sale_proposal_id': contract.id,
        })

    # -- the owner's decision, both halves ------------------------------------------------
    def test_a_salesperson_sees_the_cheques_of_their_own_deal(self):
        cheque = self._cheque_on_a_contract_of(self.mine)
        self.env.invalidate_all()
        # read as the owner of the deal: must work, and must find the cheque by search too
        self.assertEqual(cheque.with_user(self.mine).amount, 1000.0)
        found = self.env['cheque.manage'].with_user(self.mine).search(
            [('id', '=', cheque.id)])
        self.assertEqual(found, cheque.with_user(self.mine),
                         "the cheque must be reachable by search, not just by direct read")

    def test_a_salesperson_does_not_see_another_salespersons_deal(self):
        """The 'their own' half of the instruction. Without it, granting access at all would
        have let every salesperson read every cheque in the database."""
        cheque = self._cheque_on_a_contract_of(self.theirs)
        self.env.invalidate_all()
        found = self.env['cheque.manage'].with_user(self.mine).search([('id', '=', cheque.id)])
        self.assertFalse(found, "another salesperson's cheque must not be visible")
        with self.assertRaises(AccessError):
            cheque.with_user(self.mine).amount

    def test_the_show_cheques_button_works_for_the_deals_owner(self):
        """action_show_cheques was the one part of #86 left undone pending this decision: it
        searches cheque.manage AND returns a window action on it, so sudo() would only have
        moved the error one click later."""
        # action_show_cheques lives on real.estate.sale.reservation and eoi.eoi - NOT on
        # sale.proposal, which is what the first version of this test wrongly used.
        reservation = self.env['real.estate.sale.reservation'].create({
            'customer_id': self.partner.id, 'company_id': self.company.id,
            'user_id': self.mine.id})
        self.env['cheque.manage'].create({
            'cheq_type': 'incoming', 'company_id': self.company.id,
            'journal_id': self.journal.id, 'credit_account': self.account.id,
            'amount': 500.0, 'payer': self.partner.id,
            'sale_reservation_id': reservation.id,
        })
        self.env.invalidate_all()
        action = reservation.with_user(self.mine).action_show_cheques()
        self.assertEqual(action.get('res_model'), 'cheque.manage')

        eoi = self.env['eoi.eoi'].create({
            'customer_id': self.partner.id, 'company_id': self.company.id,
            'user_id': self.mine.id})
        self.env['cheque.manage'].create({
            'cheq_type': 'incoming', 'company_id': self.company.id,
            'journal_id': self.journal.id, 'credit_account': self.account.id,
            'amount': 250.0, 'payer': self.partner.id, 'eoi_id': eoi.id,
        })
        self.env.invalidate_all()
        self.assertEqual(
            eoi.with_user(self.mine).action_show_cheques().get('res_model'), 'cheque.manage',
            "the EOI button is the second of the two sites #86 left pending this decision")

    # -- the generic module must not know real estate exists -------------------------------
    def test_the_scan_waiver_is_a_hook_not_a_field_the_generic_module_knows(self):
        """`isky_cheque_management` used to reach for `sale_proposal_id` through getattr. The
        generic base now answers False and this bridge supplies the real-estate rule, so the
        generic module names nothing from the real-estate layer (owner, 2026-11-19)."""
        import ast
        import inspect

        from odoo.addons.isky_cheque_management.models import cheque_manage as generic

        # Parsed, not grepped. A grep would trip over this module's own prose - including the
        # docstring on _scan_waived that explains which field name was removed - and a test that
        # fails on its own documentation is worse than no test.
        tree = ast.parse(inspect.getsource(generic))
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
                doc = ast.get_docstring(node, clean=False)
                if doc:
                    docstrings.add(doc)

        leaks = {'sale_proposal_id', 'is_old_contract', 'sale_reservation_id', 'eoi_id'}
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in leaks:
                self.fail("isky_cheque_management reads the bridge's field %r in code"
                          % node.attr)
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value in leaks and node.value not in docstrings:
                    self.fail("isky_cheque_management names the bridge's field %r as a string"
                              % node.value)

        # and the hook actually carries the rule, here
        cheque = self._cheque_on_a_contract_of(self.mine)
        self.assertFalse(cheque._scan_waived(),
                         "a normal contract requires a scan")
        cheque.sale_proposal_id.sudo().is_old_contract = True
        cheque.invalidate_recordset()
        self.assertTrue(cheque._scan_waived(),
                        "a contract migrated from the client's previous system waives the scan")
