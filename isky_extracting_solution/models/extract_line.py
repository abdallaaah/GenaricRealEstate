import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class ExtractLine(models.Model):
    """One مستخلص - the whole signed page, not a line of it.

    Every figure is CUMULATIVE to its date. The extract states the total executed so far, takes
    the deductions off that total, and then subtracts what was already paid to arrive at what is
    payable now. That is why `previously_paid` exists at all.

    The arithmetic follows the signed form's NUMBERS, not its labels - two of which mislead:

      * the advance recovery is a percentage of the works INCLUDING tax, even though it is
        printed below the tax-exclusive subtotal;
      * item (20) is labelled "(13+19)" but subtracts the deductions from the tax-INCLUSIVE
        total. Reading the label costs the entire VAT - 14.8M on the reference document.

    See the decisions log, 2026-11-19.
    """

    _name = 'extract.line'
    _description = 'Contractor Extract'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'extract_id, sequence, id'
    _rec_name = 'display_name'

    extract_id = fields.Many2one(
        'extract.extract', string='Agreement', required=True,
        ondelete='cascade', index=True)
    sequence = fields.Integer(string='Extract No.', required=True, default=1, copy=False)
    date = fields.Date(
        required=True, default=fields.Date.context_today,
        help="Works are measured up to this date.")
    line_type = fields.Selection([
        ('construction_works', 'Construction works'),
        ('raw_material', 'Raw material'),
    ], default='construction_works', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('approved', 'Approved'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True)

    company_id = fields.Many2one(related='extract_id.company_id', store=True)
    currency_id = fields.Many2one(related='extract_id.currency_id', store=True)
    tax_rate = fields.Float(related='extract_id.construction_work_tax', string='Tax (%)')

    # -- what the user types -------------------------------------------------------------
    works_amount_incl = fields.Monetary(
        string='Cumulative Works (incl. tax)', currency_field='currency_id', required=True,
        help="Total contractual works executed to date, INCLUDING tax - the figure the signed "
             "form carries on line (1) current / line (8).")
    material_amount = fields.Monetary(
        string='Cumulative Raw Materials', currency_field='currency_id',
        help="Cumulative value of raw materials. These carry no tax and no deductions: the "
             "amount is simply due.")

    # -- derived -------------------------------------------------------------------------
    works_amount_excl = fields.Monetary(
        string='Works (excl. tax)', currency_field='currency_id',
        compute='_compute_amounts', store=True)
    tax_amount = fields.Monetary(
        string='Tax', currency_field='currency_id',
        compute='_compute_amounts', store=True)

    extract_info_ids = fields.One2many(
        'extract.line.info', 'extract_line_id', string='Deductions', copy=True)
    advance_recovery_amount = fields.Monetary(
        string='Advance Recovery', currency_field='currency_id',
        compute='_compute_totals', store=True)
    total_deduction = fields.Monetary(
        string='Total Deductions', currency_field='currency_id',
        compute='_compute_totals', store=True)
    net_cumulative = fields.Monetary(
        string='Net Cumulative', currency_field='currency_id',
        compute='_compute_totals', store=True)

    previously_paid = fields.Monetary(
        string='Previously Paid', currency_field='currency_id',
        compute='_compute_previously_paid', store=True, readonly=False,
        help="The net of every earlier extract on this agreement. Editable, because a first "
             "extract can already carry a balance from whatever came before this system.")
    net_due = fields.Monetary(
        string='Net Payable', currency_field='currency_id',
        compute='_compute_net_due', store=True)

    amount_in_words = fields.Char(
        string='Net Payable in Words', compute='_compute_amount_in_words',
        help="The signed form carries the payable amount written out; this reproduces it.")

    @api.depends('net_due', 'currency_id')
    def _compute_amount_in_words(self):
        """Arabic by default, because this is an Egyptian form and that is the line the
        contractor signs under. Falls back to Odoo's own converter if num2words cannot handle
        the combination, rather than leaving the printed document blank."""
        for rec in self:
            try:
                from num2words import num2words
                rec.amount_in_words = num2words(
                    rec.net_due, lang='ar', to='currency',
                    currency=rec.currency_id.name or 'EGP')
            except Exception:                      # noqa: BLE001 - never block the report
                _logger.debug("num2words failed for %s; using amount_to_text", rec.net_due)
                rec.amount_in_words = (
                    rec.currency_id.amount_to_text(rec.net_due) if rec.currency_id else '')

    @api.depends('works_amount_incl', 'tax_rate')
    def _compute_amounts(self):
        for rec in self:
            divisor = 1.0 + (rec.tax_rate or 0.0) / 100.0
            rec.works_amount_excl = rec.works_amount_incl / divisor if divisor else 0.0
            rec.tax_amount = rec.works_amount_incl - rec.works_amount_excl

    @api.depends('extract_info_ids.amount', 'extract_info_ids.base',
                 'works_amount_incl', 'material_amount')
    def _compute_totals(self):
        for rec in self:
            rec.advance_recovery_amount = sum(
                rec.extract_info_ids.filtered('is_advance_recovery').mapped('amount'))
            rec.total_deduction = sum(rec.extract_info_ids.mapped('amount'))
            # (20): deductions come off the tax-INCLUSIVE total, and the materials are added
            # untouched because nothing is deducted from them.
            rec.net_cumulative = (
                rec.works_amount_incl - rec.total_deduction + rec.material_amount)

    @api.depends('extract_id', 'sequence')
    def _compute_previously_paid(self):
        for rec in self:
            earlier = rec.extract_id.extract_line_ids.filtered(
                lambda l, r=rec: l.id != r.id
                and l.state != 'cancelled'
                and (l.sequence or 0) < (r.sequence or 0))
            rec.previously_paid = sum(earlier.mapped('net_due'))

    @api.depends('net_cumulative', 'previously_paid')
    def _compute_net_due(self):
        for rec in self:
            rec.net_due = rec.net_cumulative - rec.previously_paid

    @api.depends('extract_id.name', 'sequence')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s / %s' % (rec.extract_id.name or '', rec.sequence or 0)

    @api.constrains('works_amount_incl', 'material_amount')
    def _check_amounts_positive(self):
        for rec in self:
            if rec.works_amount_incl < 0 or rec.material_amount < 0:
                raise ValidationError(_('Extract amounts cannot be negative.'))

    _sequence_uniq = models.Constraint(
        'UNIQUE (extract_id, sequence)',
        'Two extracts on the same agreement cannot share a number.',
    )
