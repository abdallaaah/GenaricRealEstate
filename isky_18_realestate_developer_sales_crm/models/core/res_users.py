from odoo import models, fields,api

class ResUsers(models.Model):

    _inherit = 'res.users'

    # v20/B6: job_level_id was duplicated here and in res_user.py. Deduped — the single
    # canonical definition now lives in res_user.py alongside the other user fields.
