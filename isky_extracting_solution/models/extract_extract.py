from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class Extract(models.Model):
    """The contract a contractor draws مستخلصات against.

    One agreed value, an advance payment paid up front, and a set of rates that every مستخلص on
    this contract inherits. The مستخلصات themselves are `extract.line`.
    """

    _name = 'extract.extract'
    _description = 'Contractor Extract Agreement'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(required=True, tracking=True)
    number = fields.Char(string='Reference', copy=False, tracking=True)
    project_name = fields.Char(tracking=True)
    partner_id = fields.Many2one(
        'res.partner', string='Contractor', required=True, tracking=True)
    extract_type = fields.Many2one('extract.type', string='Extract Type')
    date_from = fields.Date(tracking=True)
    date_to = fields.Date(tracking=True)

    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', required=True,
        default=lambda self: self.env.company.currency_id)

    contracted_total_amount = fields.Monetary(
        string='Contract Value', currency_field='currency_id', tracking=True)
    advanced_payment = fields.Monetary(
        string='Advance Payment', currency_field='currency_id', tracking=True,
        help="Paid to the contractor up front and recovered from each extract.")
    construction_work_tax = fields.Float(
        string='Tax (%)', default=14.0, digits=(16, 4), tracking=True)
    recovery_of_advance_payment = fields.Float(
        string='Advance Recovery (%)', default=15.0, digits=(16, 4), tracking=True,
        help="Applied to the works total INCLUDING tax - which is how the signed form "
             "computes it. See the decisions log, 2026-11-19.")

    state = fields.Selection([
        ('draft', 'Draft'),
        ('running', 'Running'),
        ('closed', 'Closed'),
    ], default='draft', required=True, tracking=True)

    extract_line_ids = fields.One2many('extract.line', 'extract_id', string='Extracts')
    extract_line_count = fields.Integer(compute='_compute_extract_line_count')

    total_collected = fields.Monetary(
        string='Total Paid', currency_field='currency_id',
        compute='_compute_totals', store=True,
        help="The net of every extract issued on this contract.")
    advance_recovered_total = fields.Monetary(
        string='Advance Recovered', currency_field='currency_id',
        compute='_compute_totals', store=True)
    advance_remaining = fields.Monetary(
        string='Advance Remaining', currency_field='currency_id',
        compute='_compute_totals', store=True)

    @api.depends('extract_line_ids')
    def _compute_extract_line_count(self):
        for rec in self:
            rec.extract_line_count = len(rec.extract_line_ids)

    @api.depends('extract_line_ids.net_due',
                 'extract_line_ids.advance_recovery_amount',
                 'advanced_payment')
    def _compute_totals(self):
        for rec in self:
            lines = rec.extract_line_ids
            rec.total_collected = sum(lines.mapped('net_due'))
            rec.advance_recovered_total = sum(lines.mapped('advance_recovery_amount'))
            rec.advance_remaining = rec.advanced_payment - rec.advance_recovered_total

    @api.constrains('advanced_payment', 'contracted_total_amount')
    def _constrains_advanced_payment(self):
        for rec in self:
            if rec.advanced_payment > 0 and rec.advanced_payment > rec.contracted_total_amount:
                raise ValidationError(_('Advanced payment is greater than total amount'))

    @api.constrains('construction_work_tax')
    def _constrains_tax(self):
        for rec in self:
            if rec.construction_work_tax <= -100.0:
                raise ValidationError(_(
                    'A tax rate of %(rate)s%% would make the tax-exclusive amount undefined.',
                    rate=rec.construction_work_tax))

    def action_open_extract_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Extracts'),
            'res_model': 'extract.line',
            'view_mode': 'list,form',
            'domain': [('extract_id', '=', self.id)],
            'context': {'default_extract_id': self.id},
        }

    def action_new_extract(self):
        """Open the wizard that builds the next مستخلص for this contract."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('New Extract'),
            'res_model': 'extract.line.create.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_extract_id': self.id},
        }
