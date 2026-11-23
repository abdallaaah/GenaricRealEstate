from odoo import fields, models

#: How a deduction's amount is derived. This selection is the whole point of the model: the
#: reference مستخلص applies its percentages to two DIFFERENT bases, and reading the form's
#: labels instead of its arithmetic gets it wrong by the entire VAT. See the decisions log,
#: 2026-11-19.
DEDUCTION_BASES = [
    ('excl', 'Percentage of works excluding tax'),
    ('incl', 'Percentage of works including tax'),
    ('fixed', 'Fixed amount'),
]


class ExtractDeductionType(models.Model):
    """A reusable deduction definition - the statutory set a مستخلص is drawn against.

    Holding these as records rather than as fields keeps the list open: a project that owes a
    levy this one does not can add it without a code change, which is why the wizard offers them
    as a ticked list.
    """

    _name = 'extract.deduction.type'
    _description = 'Extract Deduction Type'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    base = fields.Selection(DEDUCTION_BASES, required=True, default='excl')
    rate = fields.Float(
        string='Rate (%)', digits=(16, 4),
        help="Ignored when the base is a fixed amount.")
    amount = fields.Float(
        string='Default Amount',
        help="Used only when the base is a fixed amount.")
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', default=lambda self: self.env.company, required=True)

    _rate_sign = models.Constraint(
        'CHECK (rate >= 0)',
        'A deduction rate cannot be negative.',
    )
