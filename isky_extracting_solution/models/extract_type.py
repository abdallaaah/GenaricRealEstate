from odoo import fields, models


class ExtractType(models.Model):
    """جاري / ختامي and whatever else a client calls their extract stages."""

    _name = 'extract.type'
    _description = 'Extract Type'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
