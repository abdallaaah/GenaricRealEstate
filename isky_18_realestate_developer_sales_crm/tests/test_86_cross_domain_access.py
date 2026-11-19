"""#86: the cross-domain reads of group-gated models, driven as the persona that hits them.

B13 put real groups on 52 models. Before it, those models carried groupless ACL rows, which on
v18 meant "readable by every internal user", so no call site ever needed `sudo()`. v20 inverted
that, so any code reading a gated model on behalf of a user who does not hold its group now
raises AccessError at runtime.

Two such sites were already proven broken and fixed on 2026-11-18
(`_get_default_maintenance_template`, `_commission_build`). Re-measuring found 16 CROSS-DOMAIN
sites in total - the other 49 reads are same-domain, where the reader holds the group by
construction, or live in test files.

Every test here drives a real code path through `with_user(...)`. That matters twice over:
Odoo tests otherwise run as superuser, where `has_access` returns True unconditionally and every
assertion would pass whatever the ACLs said; and `test_acl_v20_two_layer.py` cannot catch this
class at all, because it asks "does group X grant operation Y on model M" - which is answered
correctly - rather than "does an ordinary user completing a normal action trip over a model they
have no reason to hold".
"""

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged
from odoo import fields

SC = 'isky_18_realestate_developer_sales_crm'
UI = 'isky_18_realestate_developer_unit_inventory'


@tagged('post_install', '-at_install')
class Test86CrossDomainAccess(TransactionCase):
    """
    A note on the `unit_id.sudo()` writes these tests justify
    ---------------------------------------------------------
    Fixing the gated READS exposed a second, larger class: 16 unit-status WRITES across the
    sales layer. Every one is deliberate, not defensive. A sales document - reservation,
    contract, lead, discount request, sale request - OWNS the unit's status transition, while
    the person driving it (salesperson, director, discount approver) has no reason to hold
    WRITE access to the inventory model. Before B13 the inventory models carried groupless ACL
    rows so these writes worked for everyone; v20 inverted that and they began raising
    "You are not allowed to modify 'Real Estate Unit'".

    The precedent was already in the code: `_cron_check_expired_reservation` has always sudoed
    exactly this write. The interactive paths were made to agree with it.

    They were found one failing test at a time, which is why the fix was finally applied as a
    class with a single `grep` sweep rather than reactively - each individual failure looked
    like a one-off until the fourth one.
    """

    def setUp(self):
        super().setUp()
        self.company = self.env.company

        # A salesperson: the sales chain only. Deliberately NOT a member of
        # real_state_project_user_group, commission_user_group or group_cheque_user - that
        # absence is the whole point of these tests.
        self.salesperson = self.env['res.users'].create({
            'name': '86 Salesperson', 'login': '86_sales',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('sales_team.group_sale_salesman').id,
                self.env.ref('%s.sales_team_lead_group' % SC).id,
            ])],
        })
        # has_group, NOT group_ids: the first version checked direct membership and so missed
        # that sales_team_lead_group IMPLIES commission_user_group (owner decision 2026-11-18).
        # The salesperson therefore does hold commission access, by design - which is why the
        # broker.team read below is safe and is asserted as safe rather than fixed.
        self.assertFalse(
            self.salesperson.has_group('%s.real_state_project_user_group' % UI),
            "the salesperson must NOT have inventory access, or these tests prove nothing")
        self.assertTrue(
            self.salesperson.has_group('%s.commission_user_group' % SC),
            "the sales chain is designed to imply commission access; if that changes, the "
            "broker.team expectation below changes with it")

        self.partner = self.env['res.partner'].create({
            'name': '86 Customer', 'national_id': '86-NID-0001'})
        self.project = self.env['realestate.project'].create({
            'name': '86 Project', 'abbreviation': '86P'})
        self.unit = self.env['real.estate.unit'].create({
            'name': '86U01', 'abbreviation': '86U01',
            'unit_type': 'residential',
            'parent_source_id': '%s,%d' % (self.project._name, self.project.id)})

    # -- helpers --------------------------------------------------------------------------
    def _as_sales(self, model):
        return self.env[model].with_user(self.salesperson)

    def _reservation(self):
        return self._as_sales('real.estate.sale.reservation').create({
            'customer_id': self.partner.id, 'company_id': self.company.id,
            'project_id': self.project.id, 'unit_id': self.unit.id})

    def _contract(self):
        return self._as_sales('sale.proposal').create({
            'customer_id': self.partner.id, 'company_id': self.company.id,
            'unit_id': self.unit.id})

    # -- sales -> inventory ---------------------------------------------------------------
    def test_salesperson_can_read_a_reservation_payment_plan(self):
        """compute_payment_plan_id reads down.payment.increase, which B13 gated behind the
        inventory group. It is an @api.depends compute, so it runs for every salesperson who so
        much as opens a reservation."""
        self.env['down.payment.increase'].create({
            'name': '86 plan', 'unit_type': 'residential'})
        res = self._reservation()
        res.invalidate_recordset()
        res.payment_plan_id          # must not raise

    def test_salesperson_can_read_a_contract_down_payment(self):
        """compute_down_payment_id, the sale.proposal twin of the above - and SAFE WITHOUT a fix,
        for a reason worth pinning: `down_payment_id` is store=True, and Odoo gives stored
        computed fields compute_sudo=True automatically, so the gated search runs as superuser.
        The reservation's payment_plan_id is NOT stored (compute_sudo=False), runs as the acting
        user, and did raise. That difference is the general rule for this whole class of site."""
        self.env['down.payment.increase'].create({
            'name': '86 plan c', 'unit_type': 'residential'})
        con = self._contract()
        # down_payment_id is store=True (unlike the reservation's payment_plan_id), so the
        # compute may already have run during create. The cache is flushed and the field forced
        # to recompute AS THE SALESPERSON, otherwise this reads a value someone else computed
        # and proves nothing.
        self.env.invalidate_all()
        con_as_sales = con.with_user(self.salesperson)
        con_as_sales.modified(['unit_id'])
        self.env.invalidate_all()
        con_as_sales.down_payment_id          # must not raise

    def test_salesperson_can_put_a_reservation_on_hold(self):
        """action_on_hold reads block.reason to find the configured hold reason."""
        self.env['block.reason'].create({
            'name': '86 hold', 'for_draft_reservation': True})
        res = self._reservation()
        res.action_hold_unit()

    def test_salesperson_can_take_an_initial_reservation(self):
        """action_initial_reservation, same block.reason read."""
        self.env['block.reason'].create({
            'name': '86 initial', 'for_initial_reservation': True})
        res = self._reservation()
        res.action_initial_reservation()

    def test_salesperson_can_calculate_parking_installments(self):
        """action_calculate_parking_installment browses maintenance.template - the SAME gated
        model whose sibling in sale_reservation._get_default_maintenance_template was proven to
        raise AccessError for this persona and fixed on 2026-11-18."""
        template = self.env['maintenance.template'].create({
            'name': '86 parking', 'monthly_installment_duration': 12,
            'monthly_installment_amount': 10.0})
        con = self._contract()
        con.sudo().write({
            'parking_installment_template_id': template.id,
            'parking_price': 1200.0,
            'monthly_parking_installment_start_date': fields.Date.today(),
        })
        # The sudo() write above pulls the template into the cache; without flushing, the
        # salesperson's read below is served from memory and never checks access - a false pass.
        self.env.invalidate_all()
        con.with_user(self.salesperson).action_calculate_parking_installment()

    # -- sales -> commission --------------------------------------------------------------
    def test_salesperson_can_trigger_the_broker_team_lookup(self):
        """broker_contract._compute_broker_team_id searches AND creates broker.team, which B13
        gated behind the commission groups - and this is SAFE WITHOUT a fix, because
        sales_team_lead_group implies commission_user_group. Kept as a test precisely because
        that safety comes from a group implication: if the implication is ever dropped, this
        fails and says so."""
        broker = self.env['res.partner'].create({'name': '86 Broker'})
        contract = self._as_sales('broker.contract').create({
            'broker_company': broker.id, 'company_id': self.company.id})
        self.env.invalidate_all()
        self.assertTrue(contract.broker_team_id, "the team must be auto-provisioned")

    # -- settings admin -> inventory ------------------------------------------------------
    def test_settings_admin_can_toggle_the_company_installments_switch(self):
        """res_company.write() guards the switch by searching realestate.project. A Settings
        administrator has no reason to hold the inventory group."""
        admin = self.env['res.users'].create({
            'name': '86 Settings Admin', 'login': '86_admin',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('base.group_system').id,
            ])],
        })
        before = self.company.installments_enabled
        self.company.with_user(admin).write({'installments_enabled': not before})

    # -- sites fixed by shape, now covered so the fix is not taken on trust -----------------
    def test_salesperson_can_terminate_a_signed_contract(self):
        """action_terminate_contract reads block.reason - the same configuration read as the
        reservation's hold actions, fixed by shape rather than by its own measured failure, so
        it gets its own test."""
        self.env['block.reason'].create({
            'name': '86 terminate', 'blocked_from_termination': True})
        con = self._contract()
        # Signing is gated on director_manager_group and the gate ignores sudo (it checks
        # has_group on the acting user), so the contract is signed by a director - not by
        # superuser, which the gate correctly refuses.
        director = self.env['res.users'].create({
            'name': '86 Director', 'login': '86_director',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('%s.director_manager_group' % SC).id,
            ])],
        })
        con.with_user(director).write({'state': 'signed_client'})
        self.env.invalidate_all()
        con.with_user(self.salesperson).action_terminate_contract()

    def test_settings_admin_can_toggle_the_commission_basis(self):
        """The commission twin of the installments guard in res_company."""
        admin = self.env['res.users'].create({
            'name': '86 Settings Admin 2', 'login': '86_admin2',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('base.group_system').id,
            ])],
        })
        current = self.company.commission_basis
        other = 'contract' if current == 'reservation' else 'reservation'
        self.company.with_user(admin).write({'commission_basis': other})
