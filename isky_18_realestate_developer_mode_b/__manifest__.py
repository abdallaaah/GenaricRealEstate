# -*- coding: utf-8 -*-
{
    'name': 'iSky 18 Real Estate Developer - Mode B (Non-Financial)',
    'version': '1.0',
    'category': 'Real Estate',
    'summary': 'Install profile: the full real-estate product WITHOUT accounting (Mode B).',
    'description': """
Mode B — Non-Financial operating mode
=====================================

An install-profile ("bundle") module. It has no models or views of its own; its only job is to
pull in the non-accounting real-estate feature set so the product runs in **Mode B**.

In Mode B there is NO accounting coupling: no journal entries are created and nothing is posted to
account.move. Installments and EOIs are settled with a manual "Paid" status (date + user), per
supplement S2.

The mode is structural, not a setting: because this bundle does NOT depend on the L1 accounting
module (isky_18_realestate_developer_accounting), the auto-install bridge
isky_18_realestate_developer_sales_accounting never activates, so the product stays in Mode B.

Install exactly ONE of the mode bundles. For the financial mode, install
isky_18_realestate_developer_mode_a instead.
""",
    'author': 'iSky',
    'depends': [
        # L0 — property/unit master data
        'isky_18_realestate_developer_unit_inventory',
        # L2 — sales pipeline (Lead -> EOI -> Reservation -> Contract -> Installments -> ...)
        'isky_18_realestate_developer_sales_crm',
        # L3 — commission (broker contracts/teams/claims, achievements)
        'isky_18_realestate_developer_commission',
        # L4 — construction progress / capex / vendor commitments
        'isky_18_realestate_developer_construction',
        # NOTE: deliberately NO isky_18_realestate_developer_accounting (L1). Its absence is what
        # keeps the product in Mode B (the sales_accounting bridge is auto_install on L1+L2).
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
