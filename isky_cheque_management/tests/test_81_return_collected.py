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
        # The guard and the delegation live in _action_return_impl, which carries the bridge's
        # original 130-line body; action_return is now the thin wrapper that also fires the
        # commission reversal. Both halves are asserted, because the first version of this test
        # read action_return alone and broke the moment that refactor landed.
        impl = inspect.getsource(bridge.ChequeManage._action_return_impl)
        self.assertIn('_check_return_allowed', impl,
                      "the bridge's return path must call the guard")
        self.assertIn('super().action_return', impl,
                      "the bridge must delegate the Collected state to the base implementation, "
                      "which is the only one with accounting for it")

        wrapper = inspect.getsource(bridge.ChequeManage.action_return)
        self.assertIn('_commission_reverse_on_collection_drop', wrapper,
                      "every return path must trigger the commission reversal (owner option A)")
        self.assertIn('_action_return_impl', wrapper,
                      "the wrapper must run the real body, not replace it")


@tagged('post_install', '-at_install')
class Test80CommissionReversal(TransactionCase):
    """Owner decision 2026-11-19 (option A): when a returned cheque drags collection below the
    threshold a commission was released on, that commission comes back out automatically.

    The honest limit of "automatic" is tested too: an already-PAID commission is money that has
    left the company, so it is reported for a human decision rather than silently rewritten.
    """

    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.partner = self.env['res.partner'].create({
            'name': '80R Customer', 'national_id': '80R-NID-1'})
        self.plan = self.env['sale.commission.plan'].sudo().create({
            'name': '80R Plan',
            'collection': 30.0,
        })
        self.contract = self.env['sale.proposal'].create({
            'customer_id': self.partner.id, 'company_id': self.company.id,
            'user_id': self.env.user.id,
        })

    def _achievement(self, state='confirmed'):
        ach = self.env['realestate.commission.achievement'].sudo().create({
            'sale_proposal_id': self.contract.id,
            'user_id': self.env.user.id,
            'commission_amount': 5000.0,
            'commission_plan_id': self.plan.id,
        })
        ach.write({'state': state})
        return ach

    def test_a_confirmed_commission_is_reversed_when_collection_falls_short(self):
        ach = self._achievement('confirmed')
        # collection on a contract with no paid installments is 0%, below the plan's 30%
        self.contract._commission_reverse_on_collection_drop()
        self.assertEqual(ach.state, 'cancelled',
                         "a commission released on 30%% collection must come back out when "
                         "collection no longer reaches it")

    def test_a_paid_commission_is_reported_not_silently_rewritten(self):
        """Money that has left the company cannot be clawed back by software. It must be
        reported, and it must NOT be quietly cancelled."""
        ach = self._achievement('paid')
        before = len(self.contract.message_ids)
        reversed_recs, blocked = self.contract._commission_reverse_on_collection_drop()
        self.assertEqual(ach.state, 'paid', "a paid commission must be left exactly as it was")
        self.assertIn(ach, blocked)
        self.assertFalse(reversed_recs)
        self.assertGreater(len(self.contract.message_ids), before,
                           "the contract must carry a message naming what needs a decision")

    def test_a_commission_still_within_its_threshold_is_left_alone(self):
        """The reversal must be driven by the threshold, not by the return happening at all."""
        self.plan.sudo().write({'collection': 0.0})
        ach = self._achievement('confirmed')
        self.contract._commission_reverse_on_collection_drop()
        self.assertEqual(ach.state, 'confirmed',
                         "0%% threshold is still met at 0%% collection, so nothing reverses")

    def test_the_l2_hook_is_a_no_op_so_sales_crm_stands_alone(self):
        """L2 declares the hook so an L2-only database does not raise; L3 overrides it. The
        pattern that commission_hooks_mixin exists for."""
        from odoo.addons.isky_18_realestate_developer_sales_crm.models.core import (
            commission_hooks_mixin as hooks,
        )
        self.assertTrue(
            hasattr(hooks.SalesCommissionHooks, '_commission_reverse_on_collection_drop'),
            "the no-op must live in L2, or an L2-only install breaks on cheque return")
