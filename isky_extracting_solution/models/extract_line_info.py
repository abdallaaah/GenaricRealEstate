from odoo import api, fields, models

from .extract_deduction_type import DEDUCTION_BASES


class ExtractLineInfo(models.Model):
    """One deduction row on a مستخلص - items (14) to (18") on the signed form.

    `base` is the field that carries this module's central finding. The signed form prints all
    of these together under the tax-exclusive subtotal, but the advance recovery is actually a
    percentage of the tax-INCLUSIVE total while the rest are percentages of the tax-exclusive
    one. Storing the base per row keeps that explicit instead of hiding it in a formula.
    """

    _name = 'extract.line.info'
    _description = 'Extract Deduction'
    _order = 'sequence, id'

    extract_line_id = fields.Many2one(
        'extract.line', string='Extract', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    deduction_type_id = fields.Many2one('extract.deduction.type', string='Type')
    is_advance_recovery = fields.Boolean(
        help="Marks the advance-payment recovery row, so the agreement can total how much of "
             "the advance has been taken back.")

    base = fields.Selection(DEDUCTION_BASES, required=True, default='excl')
    rate = fields.Float(string='Rate (%)', digits=(16, 4))

    currency_id = fields.Many2one(related='extract_line_id.currency_id', store=True)
    amount = fields.Monetary(
        currency_field='currency_id', compute='_compute_amount',
        store=True, readonly=False,
        help="Computed from the rate and the base. Editable, so a one-off figure such as a "
             "site-cleaning charge can simply be typed.")

    @api.depends('base', 'rate',
                 'extract_line_id.works_amount_incl',
                 'extract_line_id.works_amount_excl')
    def _compute_amount(self):
        for rec in self:
            line = rec.extract_line_id
            if rec.base == 'incl':
                rec.amount = line.works_amount_incl * (rec.rate or 0.0) / 100.0
            elif rec.base == 'excl':
                rec.amount = line.works_amount_excl * (rec.rate or 0.0) / 100.0
            else:
                # 'fixed' - whatever was entered stands; never recomputed from a rate.
                rec.amount = rec.amount or 0.0
