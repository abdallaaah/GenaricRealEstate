# -*- coding: utf-8 -*-
##############################################################################
#
#    Globalteckz Pvt Ltd
#    Copyright (C) 2013-Today(www.globalteckz.com).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################
{
    # Forked from Globalteckz's cheque management module; their copyright notice above is kept
    # deliberately, as the AGPL requires. See the LICENSE note in the decisions log: the file
    # header states AGPL v3 while the manifest below has always declared "Other proprietary",
    # and that contradiction is NOT resolved here - it needs a decision from the owner.
    'name': 'iSky Cheque Management',
    'version': '1.0',
    'author': 'iSky (fork of Globalteckz cheque management)',
    'category': 'Accounting',
    'summary': 'Incoming and outgoing cheque management: registers, portfolios, '
               'collection and bounce handling, and the journal entries behind them.',
    'description': """
iSky Cheque Management
======================

A **generic** cheque module: nothing in it is specific to any industry or client. It tracks
incoming and outgoing cheques through their lifecycle (draft, confirmed, under collection,
cashed, bounced, returned, transferred), groups them into portfolios, and posts the journal
entries each transition implies.

Other products extend it rather than the reverse - the real-estate layer, for example, adds its
own link from a cheque to a contract in a separate bridge module. This module has no knowledge of
those extensions.

Configuration lives in Accounting settings under the `cheque.` parameter namespace: the incoming
debit account, the outgoing credit account, the deposit account and the cheque journal.
""",
    'depends': ['base', 'account', 'attachment_indexation', 'project'],
    'license': 'Other proprietary',
    'images': ['static/description/banner.png'],
    'data': [
        'security/cheque_security.xml',
        'security/ir.access.csv',

        'data/ir_sequence.xml',

        'report/report_wizard_view.xml',
        'report/cheque_report.xml',

        'wizard/cheque_wizard.xml',

        'views/ir_sequence_data.xml',
        'views/return_reason.xml',
        'views/cheque_portfolio_views.xml',
        'views/cheque_manage.xml',
        'views/res_config.xml',
        'views/res_company_views.xml',
        'views/account_account_views.xml',
        'views/res_partner_views.xml',

        'report/outgoing_check_report.xml',
        'report/incoming_check_report.xml',
        'report/cheque_outgoing_report.xml',


        'wizard/under_collected_wizard.xml',
        # Phase 2b: cash-in-out statement. journal_entries_report.xml and
        # journal_entries_template.xml were never registered, so
        # account_cash_in_out_report did not exist as an xmlid and the button that
        # referenced it was broken unconditionally.
        'report/journal_entries_report.xml',
        'report/journal_entries_template.xml',
        'views/account_move_views.xml',
    ],
    'qweb' : [
    ],
    'test': [
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
