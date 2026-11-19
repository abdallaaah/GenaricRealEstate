"""#81: returning a cheque that was already Collected.

`action_return` built accounting for exactly two states - `collect` and `register`. From any
other state, **`done` (Collected) included**, both branches were skipped and the method fell to
its last line, writing `state = 'return_to_client'` with no journal entry at all. Backlog #81
measured the consequence: collection fell 600,000 to 0.00 with the books untouched.

Owner decisions 2026-11-19: returning a collected cheque posts a **reversing entry**, and only a
**Cheque Manager** may do it.

All three routes #81 names go through `action_return` - the button, `action_return_to_client`,
and `under.collection.wizard.return_entry` - so they are fixed together and the wizard route is
exercised here too.
"""

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged
from odoo import fields

CM = 'isky_cheque_management'


@tagged('post_install', '-at_install')
class Test81ReturnCollected(TransactionCase):

    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.journal = self.env['account.journal'].search(
            [('type', 'in', ('bank', 'cash')), ('company_id', '=', self.company.id)], limit=1)
        self.assertTrue(self.journal, "a bank/cash journal is required")
        recv = self.env['account.account'].search(
            [('account_type', '=', 'asset_receivable'), ('company_ids', 'in', self.company.ids)],
            limit=1)
        self.assertTrue(recv, "a receivable account is required")
        self.under_collection = self.env['account.account'].search(
            [('company_ids', 'in', self.company.ids)], limit=1)
        self.payer = self.env['res.partner'].create({
            'name': '81 Payer',
            'property_account_down_payment_receivable_id': recv.id,
        })
        self.receivable = recv

        def _user(login, manager):
            groups = [self.env.ref('base.group_user').id,
                      self.env.ref('%s.group_cheque_user' % CM).id]
            if manager:
                groups.append(self.env.ref('%s.group_cheque_manager' % CM).id)
            return self.env['res.users'].create({
                'name': login, 'login': login,
                'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
                'group_ids': [(6, 0, groups)],
            })
        self.clerk = _user('81_clerk', manager=False)
        self.manager = _user('81_manager', manager=True)
        # The sales_cheques bridge refuses any return without a reason. Three of this file's
        # tests first passed by catching THAT error instead of the manager guard, because Odoo's
        # ValidationError subclasses UserError - so every test below sets a reason and asserts on
        # the guard's own message.
        self.reason = self.env['return.reason'].create({'name': '81 Reason'})

    def _collected_cheque(self):
        """A cheque sitting in `done`, with the collection account recorded as the real flow
        would leave it."""
        cheque = self.env['cheque.manage'].create({
            'cheq_type': 'incoming',
            'company_id': self.company.id,
            'journal_id': self.journal.id,
            'credit_account': self.under_collection.id,
            'debit_account': self.under_collection.id,
            'amount': 600000.0,
            'payer': self.payer.id,
            'cheque_no': '81-0001',
            'cheque_date': fields.Date.today(),
            'return_reason_id': self.reason.id,
        })
        cheque.write({
            'state': 'done',
            'under_collection_account_id': self.journal.default_account_id.id,
        })
        return cheque

    # -- the guard (owner decision 3) ------------------------------------------------------
    def test_a_cheque_clerk_cannot_return_a_collected_cheque(self):
        cheque = self._collected_cheque()
        with self.assertRaisesRegex(UserError, 'Cheque Manager'):
            cheque.with_user(self.clerk).action_return()
        self.assertEqual(cheque.state, 'done',
                         "the refusal must leave the cheque collected, not half-returned")

    # -- the reversing entry (owner decision 1) -------------------------------------------
    def test_a_manager_returning_a_collected_cheque_posts_a_reversing_entry(self):
        cheque = self._collected_cheque()
        before = self.env['account.move'].search_count([])

        cheque.with_user(self.manager).action_return()

        self.assertEqual(cheque.state, 'return',
                         "a cheque returned after collection is Returned, not Returned From Bank")
        self.assertEqual(self.env['account.move'].search_count([]), before + 1,
                         "exactly one reversing entry must be posted - #81's symptom was NONE")

        move = cheque.collected_return_move_id
        self.assertTrue(move, "the posted entry must be linked on the cheque")
        self.assertTrue(cheque.move_line_ids,
                        "the entry's lines must be traceable back to the cheque")
        self.assertEqual(move.state, 'posted', "the reversing entry must be posted, not draft")
        self.assertEqual(sum(move.line_ids.mapped('debit')),
                         sum(move.line_ids.mapped('credit')),
                         "debits must equal credits")

        # the money comes back out of where it landed, and the customer owes it again
        debit = move.line_ids.filtered(lambda l: l.debit > 0)
        credit = move.line_ids.filtered(lambda l: l.credit > 0)
        self.assertEqual(debit.account_id, self.receivable,
                         "the amount must go back onto the customer's receivable")
        self.assertEqual(credit.account_id, self.journal.default_account_id,
                         "the credit must be the account the collection actually landed in, "
                         "read from under_collection_account_id")
        self.assertEqual(debit.debit, 600000.0)
        self.assertEqual(debit.partner_id, self.payer,
                         "every receivable line needs its partner, or aged reports break")

    def test_the_wizard_route_is_covered_by_the_same_guard(self):
        """#81 names three routes; all of them call action_return, so the wizard inherits both
        the guard and the entry rather than needing its own copy."""
        cheque = self._collected_cheque()
        # `return_entry` reads **active_id** (singular) straight off the context and does not
        # use the wizard's own `_target_cheques` helper at all - so both keys are set here. Two
        # earlier versions of this test failed on that: one added the context at call time
        # instead of create time, the next set only `active_ids`.
        wizard = self.env['under.collection.wizard'].with_user(self.clerk).with_context(
            active_id=cheque.id, active_ids=cheque.ids, active_model='cheque.manage',
        ).create({'date': fields.Date.today()})
        with self.assertRaisesRegex(UserError, 'Cheque Manager'):
            wizard.return_entry()

    def test_an_outgoing_collected_cheque_is_refused_rather_than_guessed(self):
        """Reversing an outgoing collection is a different entry, and inventing it would be
        inventing accounting policy - so it refuses with a reason instead."""
        cheque = self._collected_cheque()
        cheque.write({'cheq_type': 'outgoing'})
        with self.assertRaisesRegex(UserError, 'not supported'):
            cheque.with_user(self.manager).action_return()

    def test_the_bridge_override_routes_through_the_guard(self):
        """The bridge replaces action_return wholesale without calling super(), so the generic
        guard and the Collected branch were dead code in every mode that installs it - which is
        all of them. This fails if that regresses."""
        import inspect

        from odoo.addons.isky_18_realestate_developer_sales_cheques.models import (
            cheque_manage as bridge,
        )
        source = inspect.getsource(bridge.ChequeManage.action_return)
        self.assertIn('_check_return_allowed', source,
                      "the bridge's override must call the guard")
        self.assertIn('super().action_return', source,
                      "the bridge must delegate the Collected state to the base implementation, "
                      "which is the only one with accounting for it")
