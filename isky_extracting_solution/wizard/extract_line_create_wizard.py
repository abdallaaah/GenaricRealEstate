from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models.extract_deduction_type import DEDUCTION_BASES


class ExtractLineCreateWizard(models.TransientModel):
    """Builds the next مستخلص from the agreement's form.

    Three typed values and a ticked list of deductions - everything else on the extract is
    derived. The deductions arrive pre-filled from `extract.deduction.type` so the statutory set
    does not have to be retyped each month, with a tick to include each one and an editable rate
    for the cases where a project differs.
    """

    _name = 'extract.line.create.wizard'
    _description = 'Create Extract'

    extract_id = fields.Many2one(
        'extract.extract', string='Agreement', required=True,
        default=lambda self: self.env.context.get('default_extract_id'))
    currency_id = fields.Many2one(related='extract_id.currency_id')
    date = fields.Date(required=True, default=fields.Date.context_today)

    works_amount_incl = fields.Monetary(
        string='Cumulative Works (incl. tax)', currency_field='currency_id', required=True,
        help="Total contractual works executed to date, INCLUDING tax.")
    material_amount = fields.Monetary(
        string='Cumulative Raw Materials', currency_field='currency_id',
        help="Carries no tax and no deductions - the amount is simply due.")

    deduction_ids = fields.One2many(
        'extract.line.create.wizard.deduction', 'wizard_id', string='Deductions')

    # -- read-only previews, so the figures are visible before anything is created --------
    works_amount_excl = fields.Monetary(
        string='Works (excl. tax)', currency_field='currency_id', compute='_compute_preview')
    tax_amount = fields.Monetary(
        string='Tax', currency_field='currency_id', compute='_compute_preview')
    total_deduction = fields.Monetary(
        string='Total Deductions', currency_field='currency_id', compute='_compute_preview')
    previously_paid = fields.Monetary(
        string='Previously Paid', currency_field='currency_id', compute='_compute_preview',
        readonly=False, store=False)
    net_due = fields.Monetary(
        string='Net Payable', currency_field='currency_id', compute='_compute_preview')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        agreement = self.env['extract.extract'].browse(
            res.get('extract_id') or self.env.context.get('default_extract_id'))
        if not agreement.exists():
            return res
        res.setdefault('extract_id', agreement.id)
        if 'deduction_ids' in fields_list:
            res['deduction_ids'] = self._default_deduction_commands(agreement)
        return res

    @api.model
    def _default_deduction_commands(self, agreement):
        """The advance recovery first - taken from the AGREEMENT, not from the type table,
        because its rate is a term of that contract - then every active deduction type."""
        commands = [(0, 0, {
            'name': _('Recovery of Advance Payment'),
            'base': 'incl',
            'rate': agreement.recovery_of_advance_payment,
            'is_advance_recovery': True,
            'selected': bool(agreement.advanced_payment),
            'sequence': 1,
        })]
        types = self.env['extract.deduction.type'].search([
            ('company_id', '=', agreement.company_id.id),
        ])
        for index, dtype in enumerate(types, start=2):
            commands.append((0, 0, {
                'name': dtype.name,
                'deduction_type_id': dtype.id,
                'base': dtype.base,
                'rate': dtype.rate,
                'fixed_amount': dtype.amount,
                'selected': False,
                'sequence': index,
            }))
        return commands

    @api.depends('works_amount_incl', 'material_amount', 'extract_id',
                 'deduction_ids.selected', 'deduction_ids.rate',
                 'deduction_ids.base', 'deduction_ids.amount')
    def _compute_preview(self):
        for rec in self:
            rate = rec.extract_id.construction_work_tax or 0.0
            divisor = 1.0 + rate / 100.0
            excl = rec.works_amount_incl / divisor if divisor else 0.0
            rec.works_amount_excl = excl
            rec.tax_amount = rec.works_amount_incl - excl
            rec.total_deduction = sum(
                d._preview_amount(rec.works_amount_incl, excl)
                for d in rec.deduction_ids.filtered('selected'))
            rec.previously_paid = sum(
                rec.extract_id.extract_line_ids
                .filtered(lambda l: l.state != 'cancelled').mapped('net_due'))
            rec.net_due = (
                rec.works_amount_incl - rec.total_deduction + rec.material_amount
                - rec.previously_paid)

    def action_create_extract(self):
        self.ensure_one()
        agreement = self.extract_id
        selected = self.deduction_ids.filtered('selected')

        self._check_advance_cap(selected)

        existing = agreement.extract_line_ids.mapped('sequence')
        line = self.env['extract.line'].create({
            'extract_id': agreement.id,
            'sequence': (max(existing) + 1) if existing else 1,
            'date': self.date,
            'works_amount_incl': self.works_amount_incl,
            'material_amount': self.material_amount,
            'extract_info_ids': [(0, 0, self._deduction_vals(d)) for d in selected],
        })
        if self.previously_paid:
            line.previously_paid = self.previously_paid
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'extract.line',
            'res_id': line.id,
            'view_mode': 'form',
        }

    @api.model
    def _deduction_vals(self, wizard_line):
        """Vals for one deduction row on the created extract.

        `amount` is passed ONLY for a fixed-amount row. extract.line.info.amount is a stored
        computed field with readonly=False, and writing a value at create time overrides the
        compute permanently - so passing the wizard's 0.0 froze every percentage row at zero.
        Caught by the acceptance test, which is exactly the figure it exists to protect.
        """
        vals = {
            'name': wizard_line.name,
            'deduction_type_id': wizard_line.deduction_type_id.id,
            'is_advance_recovery': wizard_line.is_advance_recovery,
            'base': wizard_line.base,
            'rate': wizard_line.rate,
            'sequence': wizard_line.sequence,
        }
        if wizard_line.base == 'fixed':
            vals['amount'] = wizard_line.fixed_amount
        return vals

    def _check_advance_cap(self, selected):
        """Warn - do not silently cap - when the advance would be over-recovered.

        The owner's call: the system says so rather than quietly shrinking the figure, because
        the right answer when it happens is usually to correct the rate, not to take less.
        """
        self.ensure_one()
        agreement = self.extract_id
        if not agreement.advanced_payment:
            return
        excl = self.works_amount_excl
        recovery_now = sum(
            d._preview_amount(self.works_amount_incl, excl)
            for d in selected.filtered('is_advance_recovery'))
        if not recovery_now:
            return
        # Every figure here is cumulative, so this extract's recovery IS the running total.
        if recovery_now > agreement.advanced_payment:
            raise UserError(_(
                "This extract would recover %(now)s of the advance payment, but only "
                "%(advance)s was ever advanced.\n\n"
                "Check the recovery rate on the agreement (%(rate)s%%) or the works figure "
                "before continuing.",
                now='{:,.2f}'.format(recovery_now),
                advance='{:,.2f}'.format(agreement.advanced_payment),
                rate=agreement.recovery_of_advance_payment,
            ))


class ExtractLineCreateWizardDeduction(models.TransientModel):
    _name = 'extract.line.create.wizard.deduction'
    _description = 'Create Extract - Deduction'
    _order = 'sequence, id'

    wizard_id = fields.Many2one(
        'extract.line.create.wizard', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    selected = fields.Boolean(string='Apply')
    name = fields.Char(required=True)
    deduction_type_id = fields.Many2one('extract.deduction.type')
    is_advance_recovery = fields.Boolean()
    base = fields.Selection(DEDUCTION_BASES, required=True, default='excl')
    rate = fields.Float(string='Rate (%)', digits=(16, 4))
    currency_id = fields.Many2one(related='wizard_id.currency_id')

    fixed_amount = fields.Monetary(
        string='Fixed Amount', currency_field='currency_id',
        help="Used only when the base is a fixed amount - a site-cleaning charge, say. Kept "
             "separate from the computed Amount so toggling a row off does not erase what was "
             "typed here.")
    amount = fields.Monetary(
        string='Amount', currency_field='currency_id',
        compute='_compute_amount', readonly=True,
        help="What this row actually deducts. Zero while the row is not applied, so the "
             "column always shows what the extract would really take.")

    @api.depends('selected', 'base', 'rate', 'fixed_amount',
                 'wizard_id.works_amount_incl', 'wizard_id.works_amount_excl')
    def _compute_amount(self):
        for rec in self:
            if not rec.selected:
                # The column follows the toggle, so the figures on screen are the figures that
                # will be deducted - rather than a rate sitting next to an amount nobody takes.
                rec.amount = 0.0
            else:
                rec.amount = rec._preview_amount(
                    rec.wizard_id.works_amount_incl, rec.wizard_id.works_amount_excl)

    def _preview_amount(self, works_incl, works_excl):
        """What this row would deduct if applied. One place, used by the row's own Amount, by
        the wizard's footer totals and by the advance cap check, so none of the three can drift
        from the others."""
        self.ensure_one()
        if self.base == 'incl':
            return works_incl * (self.rate or 0.0) / 100.0
        if self.base == 'excl':
            return works_excl * (self.rate or 0.0) / 100.0
        return self.fixed_amount or 0.0
