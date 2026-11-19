from odoo import _, fields, models


class ContractCommission(models.Model):
    """Contract side of the commission hierarchy.

    realestate.commission is this module's own model (L3) - the sale.proposal model lives in L2 and must
    not depend on it, so the field and the engine hook live here.

    Phase 4: the hand-written hierarchy builder that used to be in this file is gone. All four
    documents now share realestate.commission.hierarchy.engine; see the decisions log,
    2026-11-06 (D2, D3) for what changed and why.
    """
    # _name is required alongside a list _inherit when extending an existing model:
    # without it Odoo treats the class as a new anonymous model and the inherited
    # Many2many relations collide on their table names.
    _name = 'sale.proposal'
    _inherit = ['sale.proposal', 'realestate.commission.hierarchy.engine']

    _commission_fk = 'sale_proposal_id'

    commission_ids = fields.One2many(
        'realestate.commission',
        'sale_proposal_id',
        string='Commission'
    )

    def _commission_reverse_on_collection_drop(self):
        """Owner decision 2026-11-19 (option A): a commission released on a collection
        percentage the contract no longer meets comes back out automatically.

        Returns (reversed, blocked) - the achievements cancelled, and the ones that could not be
        touched automatically.

        **The honest limit of "automatic".** An achievement already **paid** cannot be undone by
        software: the money has left the company, so reversing it is a clawback, a real-world
        decision about a person's pay. Those are left alone and reported loudly on the contract's
        chatter instead of being silently rewritten. Everything short of that reverses cleanly:

        - `draft`  - nothing was posted, so it is simply cancelled.
        - `confirmed` - its journal entry is reversed with Odoo's own `_reverse_moves(cancel=True)`
          (the right tool here, unlike the cheque case, because we do want that exact entry
          undone), then cancelled.

        `action_cancel` is deliberately NOT reused: it refuses anything with a posted entry and
        tells a human to cancel it first, which is correct for someone clicking Cancel and wrong
        for this path, whose whole job is to undo the entry too.
        """
        self.ensure_one()
        collection = self._get_installment_collection_percentage()
        Achievement = self.env['realestate.commission.achievement'].sudo()
        achievements = Achievement.search([
            ('sale_proposal_id', '=', self.id),
            ('state', '!=', 'cancelled'),
        ])

        reversed_recs = Achievement.browse()
        blocked = Achievement.browse()
        for achievement in achievements:
            threshold = achievement.commission_plan_id.collection or 0.0
            if round(collection, 2) >= round(threshold, 2):
                continue        # still earned at the new collection level
            already_paid = (
                achievement.state == 'paid'
                or achievement.paid_outside_system
                or (achievement.payment_id and achievement.payment_id.state == 'posted')
            )
            if already_paid:
                blocked |= achievement
                continue
            entry = achievement.journal_entry_id
            if entry and entry.state == 'posted':
                entry._reverse_moves(cancel=True)
            achievement.write({'state': 'cancelled'})
            reversed_recs |= achievement

        if reversed_recs:
            self.message_post(body=_(
                "<b>Commission reversed</b> - collection is now %(pct).2f%%, below the plan "
                "threshold these were released on:<br/>%(list)s",
                pct=collection,
                list='<br/>'.join(
                    '%s - %s' % (a.user_id.name, a.commission_amount) for a in reversed_recs),
            ))
        if blocked:
            self.message_post(body=_(
                "<b>Commission needs attention</b> - collection is now %(pct).2f%% and these "
                "commissions are below their plan threshold, but have already been PAID and so "
                "cannot be reversed automatically. They need a decision:<br/>%(list)s",
                pct=collection,
                list='<br/>'.join(
                    '%s - %s' % (a.user_id.name, a.commission_amount) for a in blocked),
            ))
        return reversed_recs, blocked

    def _commission_is_eligible(self):
        """Commission is calculated on this document only when the project's effective basis
        selects it - that is what stops the reservation and the contract both calculating."""
        self.ensure_one()
        return self._commission_basis_allows('contract')

    # Explicit entry points: see _commission_build() for why these cannot be left to the MRO.
    def _build_commission_hierarchy(self):
        return self._commission_build()
