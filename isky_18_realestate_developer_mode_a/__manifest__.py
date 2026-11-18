# -*- coding: utf-8 -*-
{
    'name': 'iSky 18 Real Estate Developer - Mode A (Financial)',
    'version': '1.0',
    'category': 'Real Estate',
    'summary': 'Install profile: the full real-estate product WITH accounting (Mode A).',
    'description': """
Mode A — Financial operating mode
=================================

An install-profile ("bundle") module. It has no models or views of its own; its only job is to
pull in the full real-estate feature set PLUS the accounting layer so the product runs in **Mode A**.

In Mode A the sales pipeline is coupled to accounting: payments post journal entries, the
user-edited exchange rate is honoured, and the revenue-split collection entry is produced
(supplement S2). This is the same feature set as Mode B, with the accounting bridges added.

The mode is structural, not a setting: this bundle depends on the L1 accounting module
(isky_18_realestate_developer_accounting). Once L1 and L2 (sales_crm) are both installed, the
auto-install bridge isky_18_realestate_developer_sales_accounting activates automatically, which IS
Mode A. The cheque bridge isky_18_realestate_developer_sales_cheques (also auto_install) joins
automatically when the cheque module is present.

Install exactly ONE of the mode bundles. For the non-financial mode, install
isky_18_realestate_developer_mode_b instead.
""",
    'author': 'iSky',
    'depends': [
        # ---- the non-accounting feature set (same as Mode B) ----
        # L0 — property/unit master data
        'isky_18_realestate_developer_unit_inventory',
        # L2 — sales pipeline
        'isky_18_realestate_developer_sales_crm',
        # L3 — commission
        'isky_18_realestate_developer_commission',
        # L4 — construction
        'isky_18_realestate_developer_construction',
        # ---- the accounting layer (what makes this Mode A) ----
        # L1 — the optional accounting bridge. Its presence + sales_crm triggers the
        # sales_accounting auto-install bridge below, which switches the product to Mode A.
        'isky_18_realestate_developer_accounting',
        # The Mode-A sales<->accounting bridge (supplement S2). auto_install on (L1 + L2); listed
        # here explicitly to make the Mode-A intent unambiguous.
        'isky_18_realestate_developer_sales_accounting',
        # NOTE: the cheque bridge isky_18_realestate_developer_sales_cheques (supplement S1) is NOT
        # listed explicitly. It is auto_install on (arkzayed_18_gt_cheque_management + L2); it will
        # auto-join Mode A once the cheque module is present. It is omitted here so Mode A is not
        # hard-blocked while that (legacy) cheque module is migrated to v20.
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
