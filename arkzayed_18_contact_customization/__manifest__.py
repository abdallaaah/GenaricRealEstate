# -*- coding: utf-8 -*-
{
    'name': "Arkzayed Contact Customization",
    'summary': "Contact Customization",
    'description': """Contact Customization""",
    'author': "iSkyDev",
    'website': "https://www.iskydev.com",
    'category': 'Uncategorized',
    'version': '0.2',
    # any module necessary for this one to work correctly
    'depends': ['base','contacts', 'account', 'sale', 'purchase'],

    # always loaded
    'data': [
        'views/res_partner_views.xml',
        'views/res_company_views.xml',
        # v20 (B2): portal.xml disabled — it gated sale/purchase portal category divs
        # (portal_client_category / portal_vendor_category) that Odoo 20 removed when it
        # rebuilt the portal home as a Python-built card grid. Re-enable only after the
        # gating is reimplemented for v20 (owner decision 2026-11-15: disable for now).
        # 'views/portal.xml',
        'views/res_config_settings_views.xml',
    ],
    # only loaded in demonstration mode
    'demo': [],

    'application': True,
    'installable': True,
}