"""The signed مستخلص is the specification, so it is the test.

Arabella / Rafts of Ark, مستخلص رقم 1: contract EGP 311,250,000, advance 15%, tax 14%.

Two figures on that form are printed under misleading labels, and both are pinned here, because
getting either wrong is worth millions:

  * the advance recovery is 15% of the works INCLUDING tax (18,124,237.67), not of the
    tax-exclusive subtotal (which would be 15,898,454.10);
  * the net cumulative subtracts the deductions from the tax-INCLUSIVE total, even though the
    line is labelled "(13+19)". Reading the label loses the entire VAT - 14.8M here.

Three of the printed deduction lines are each rounded UP by exactly 1.00 by hand, so the paper
totals are 3.00 EGP above the arithmetic. The implied bases differ from one another
(105,989,721 / 105,989,915 / 105,989,693), which is what proves it is a person rounding rather
than a different rule. These tests assert the ARITHMETIC and name the gap rather than bending
the code to reproduce someone's pen.
"""

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged

M = 'isky_extracting_solution'

# the document, to the cent
CONTRACT_VALUE = 311_250_000.00
ADVANCE = 46_687_500.00          # 15% of the contract
WORKS_INCL = 120_828_251.14      # line (1) current / line (8)
PREVIOUSLY_PAID = 40_310_751.00  # line (21)

DOC_WORKS_EXCL = 105_989_693.98  # (6)
DOC_TAX = 14_838_557.16          # (7)
DOC_ADVANCE_RECOVERY = 18_124_237.67   # (15)
SITE_CLEANING = 210_700.00       # (18")


@tagged('post_install', '-at_install')
class TestExtractArithmetic(TransactionCase):

    def setUp(self):
        super().setUp()
        self.contractor = self.env['res.partner'].create({'name': 'Rafts of Ark'})
        self.agreement = self.env['extract.extract'].create({
            'name': 'Arabella - Excavation and Replacement',
            'partner_id': self.contractor.id,
            'contracted_total_amount': CONTRACT_VALUE,
            'advanced_payment': ADVANCE,
            'construction_work_tax': 14.0,
            'recovery_of_advance_payment': 15.0,
        })

    def _wizard(self, works_incl=WORKS_INCL, materials=0.0):
        wizard = self.env['extract.line.create.wizard'].with_context(
            default_extract_id=self.agreement.id,
        ).create({
            'extract_id': self.agreement.id,
            'date': fields.Date.today(),
            'works_amount_incl': works_incl,
            'material_amount': materials,
        })
        # the document's five deductions: the advance recovery plus four statutory lines
        wizard.deduction_ids.filtered('is_advance_recovery').selected = True
        for xmlid, rate in (('deduction_social_insurance', 3.60),
                            ('deduction_authority_fees', 0.45),
                            ('deduction_syndicate', 0.15)):
            dtype = self.env.ref('%s.%s' % (M, xmlid))
            row = wizard.deduction_ids.filtered(lambda d, t=dtype: d.deduction_type_id == t)
            row.write({'selected': True, 'rate': rate})
        cleaning = wizard.deduction_ids.filtered(
            lambda d: d.deduction_type_id == self.env.ref('%s.deduction_site_cleaning' % M))
        # fixed_amount, not amount: the wizard's `amount` became a computed column so it could
        # follow the toggle, and the typed figure for a fixed row lives in `fixed_amount`.
        cleaning.write({'selected': True, 'fixed_amount': SITE_CLEANING})
        return wizard

    def test_the_signed_document_reproduces(self):
        wizard = self._wizard()
        wizard.previously_paid = PREVIOUSLY_PAID
        action = wizard.action_create_extract()
        line = self.env['extract.line'].browse(action['res_id'])
        line.previously_paid = PREVIOUSLY_PAID

        self.assertAlmostEqual(line.works_amount_excl, DOC_WORKS_EXCL, places=2,
                               msg="line (6): works excluding tax")
        self.assertAlmostEqual(line.tax_amount, DOC_TAX, places=2,
                               msg="line (7): the 14% tax")

        advance = line.extract_info_ids.filtered('is_advance_recovery')
        self.assertAlmostEqual(
            advance.amount, DOC_ADVANCE_RECOVERY, places=2,
            msg="line (15): the advance recovery is 15% of the INCLUSIVE total. If this reads "
                "15,898,454.10 the code has taken it off the exclusive subtotal instead.")

        # (19)(20)(22): the paper shows 22,786,507.82 / 98,041,743.32 / 57,730,992.32.
        # The 3.00 difference is the hand-rounding described in this module's docstring.
        #
        # delta, not places=2: each deduction row is stored as a Monetary and rounded to the
        # currency before being summed, so the total lands a cent away from summing the
        # unrounded figures. That is ordinary currency rounding, and the test allows it rather
        # than the code being bent to produce a prettier number.
        self.assertAlmostEqual(line.total_deduction, 22_786_504.82, delta=0.02)
        self.assertAlmostEqual(line.net_cumulative, 98_041_746.32, delta=0.02)
        self.assertAlmostEqual(line.net_due, 57_730_995.32, delta=0.02)

    def test_the_net_cumulative_comes_off_the_inclusive_total(self):
        """The single most expensive thing to get wrong: line (20) is labelled '(13+19)' but
        does not use (13). Taking it off the exclusive subtotal would give 83,203,186.16."""
        wizard = self._wizard()
        line = self.env['extract.line'].browse(
            wizard.action_create_extract()['res_id'])
        self.assertAlmostEqual(
            line.net_cumulative, line.works_amount_incl - line.total_deduction, places=2)
        self.assertNotAlmostEqual(
            line.net_cumulative, line.works_amount_excl - line.total_deduction, places=2)

    def test_raw_materials_carry_no_tax_and_no_deductions(self):
        """Owner's rule: materials are cumulative and simply due. Adding them must move the net
        by exactly their own value and change nothing else."""
        plain = self.env['extract.line'].browse(
            self._wizard().action_create_extract()['res_id'])
        with_materials = self.env['extract.line'].browse(
            self._wizard(materials=1_000_000.0).action_create_extract()['res_id'])

        self.assertAlmostEqual(with_materials.tax_amount, plain.tax_amount, places=2,
                               msg="materials must not be taxed")
        self.assertAlmostEqual(with_materials.total_deduction, plain.total_deduction, places=2,
                               msg="materials must not be deducted from")
        self.assertAlmostEqual(
            with_materials.net_cumulative - plain.net_cumulative, 1_000_000.0, places=2,
            msg="materials pass straight through to the net")

    def test_over_recovering_the_advance_warns(self):
        """Owner's rule: warn, do not silently cap."""
        self.agreement.advanced_payment = 1_000_000.0      # far below a 15% recovery
        wizard = self._wizard()
        with self.assertRaisesRegex(UserError, 'advance payment'):
            wizard.action_create_extract()

    def test_previously_paid_defaults_from_earlier_extracts_and_stays_editable(self):
        first = self.env['extract.line'].browse(
            self._wizard(works_incl=50_000_000.0).action_create_extract()['res_id'])
        self.assertEqual(first.sequence, 1)

        second = self.env['extract.line'].browse(
            self._wizard(works_incl=80_000_000.0).action_create_extract()['res_id'])
        self.assertEqual(second.sequence, 2)
        self.assertAlmostEqual(second.previously_paid, first.net_due, places=2,
                               msg="the second extract must net off the first")

        second.previously_paid = 123.0
        self.assertAlmostEqual(second.previously_paid, 123.0, places=2,
                               msg="it has to stay editable - a first extract can carry a "
                                   "balance from a system that came before this one")


@tagged('post_install', '-at_install')
class TestExtractReport(TransactionCase):
    """The printed مستخلص. A report that raises is only discovered when someone presses Print,
    so it is rendered here."""

    def setUp(self):
        super().setUp()
        partner = self.env['res.partner'].create({'name': 'Rafts of Ark'})
        self.agreement = self.env['extract.extract'].create({
            'name': 'Arabella - Excavation',
            'partner_id': partner.id,
            'project_name': 'Sheikh Zayed',
            'contracted_total_amount': CONTRACT_VALUE,
            'advanced_payment': ADVANCE,
            'construction_work_tax': 14.0,
            'recovery_of_advance_payment': 15.0,
        })
        self.line = self.env['extract.line'].create({
            'extract_id': self.agreement.id,
            'sequence': 1,
            'date': fields.Date.today(),
            'works_amount_incl': WORKS_INCL,
            'extract_info_ids': [
                (0, 0, {'name': 'Recovery of Advance Payment', 'base': 'incl',
                        'rate': 15.0, 'is_advance_recovery': True}),
                (0, 0, {'name': 'Social Insurance', 'base': 'excl', 'rate': 3.60}),
                (0, 0, {'name': 'General Site Cleaning', 'base': 'fixed',
                        'amount': SITE_CLEANING}),
            ],
        })

    def test_the_report_renders(self):
        report = self.env['ir.actions.report']._render_qweb_html(
            '%s.report_extract_line' % M, self.line.ids)[0]
        html = report.decode() if isinstance(report, bytes) else report

        # the figures a signatory checks first
        self.assertIn('مستخلص', html)
        self.assertIn('(22)', html, "the form's own numbering must survive into the print")
        self.assertIn('18,124,237.67', html.replace('&nbsp;', ' '),
                      "the advance recovery must print at its inclusive-base value")

    def test_the_report_states_each_deduction_base(self):
        """The paper form's one real ambiguity is which base a percentage uses. The print says
        so on every row, so the next person does not have to rediscover it."""
        report = self.env['ir.actions.report']._render_qweb_html(
            '%s.report_extract_line' % M, self.line.ids)[0]
        html = report.decode() if isinstance(report, bytes) else report
        self.assertIn('من الشامل للضريبة', html)
        self.assertIn('من غير الشامل', html)
        self.assertIn('مبلغ مقطوع', html)

    def test_the_payable_is_written_out(self):
        self.assertTrue(self.line.amount_in_words,
                        "the signed form carries the amount in words; so must the print")


@tagged('post_install', '-at_install')
class TestWizardDeductionAmounts(TransactionCase):
    """The Amount column on the wizard must follow the toggle and the rate.

    It used to sit at 0.00 on every row: `amount` was a plain field, and the arithmetic lived
    only in the footer totals, so the grid showed rates next to amounts nobody was taking.
    """

    def setUp(self):
        super().setUp()
        partner = self.env['res.partner'].create({'name': 'Rafts of Ark'})
        self.agreement = self.env['extract.extract'].create({
            'name': 'Arabella - Excavation',
            'partner_id': partner.id,
            'contracted_total_amount': CONTRACT_VALUE,
            'advanced_payment': ADVANCE,
            'construction_work_tax': 14.0,
            'recovery_of_advance_payment': 15.0,
        })
        self.wizard = self.env['extract.line.create.wizard'].with_context(
            default_extract_id=self.agreement.id,
        ).create({
            'extract_id': self.agreement.id,
            'date': fields.Date.today(),
            'works_amount_incl': WORKS_INCL,
        })

    def _row(self, xmlid=None, advance=False):
        if advance:
            return self.wizard.deduction_ids.filtered('is_advance_recovery')
        dtype = self.env.ref('%s.%s' % (M, xmlid))
        return self.wizard.deduction_ids.filtered(
            lambda d, t=dtype: d.deduction_type_id == t)

    def test_the_amount_follows_the_toggle(self):
        row = self._row(advance=True)
        row.selected = False
        self.assertAlmostEqual(row.amount, 0.0, places=2,
                               msg="an unapplied row must show nothing, not a phantom figure")
        row.selected = True
        self.assertAlmostEqual(row.amount, DOC_ADVANCE_RECOVERY, places=2,
                               msg="applying the row must fill its amount in")

    def test_the_amount_follows_the_rate_and_the_base(self):
        row = self._row('deduction_social_insurance')
        row.selected = True
        self.assertAlmostEqual(row.amount, DOC_WORKS_EXCL * 0.036, places=2)
        row.rate = 7.20
        self.assertAlmostEqual(row.amount, DOC_WORKS_EXCL * 0.072, places=2,
                               msg="doubling the rate must double the amount")
        row.base = 'incl'
        self.assertAlmostEqual(row.amount, WORKS_INCL * 0.072, places=2,
                               msg="switching the base must switch which total it is taken of")

    def test_the_amount_follows_the_works_figure(self):
        row = self._row(advance=True)
        row.selected = True
        self.wizard.works_amount_incl = WORKS_INCL / 2.0
        self.assertAlmostEqual(row.amount, DOC_ADVANCE_RECOVERY / 2.0, places=2,
                               msg="the grid must track the works figure as it is typed")

    def test_toggling_a_fixed_row_does_not_erase_what_was_typed(self):
        """Why `fixed_amount` is a separate field: the computed Amount goes to zero when a row
        is switched off, and the typed figure has to survive that."""
        row = self._row('deduction_site_cleaning')
        row.write({'selected': True, 'fixed_amount': SITE_CLEANING})
        self.assertAlmostEqual(row.amount, SITE_CLEANING, places=2)

        row.selected = False
        self.assertAlmostEqual(row.amount, 0.0, places=2)
        self.assertAlmostEqual(row.fixed_amount, SITE_CLEANING, places=2,
                               msg="the typed figure must survive the toggle")

        row.selected = True
        self.assertAlmostEqual(row.amount, SITE_CLEANING, places=2,
                               msg="switching it back on must restore the amount")

    def test_the_grid_and_the_footer_agree(self):
        """One source of truth: the row's Amount, the footer total and the advance cap all go
        through _preview_amount, so they cannot drift."""
        for advance in (True, False):
            self._row(advance=True).selected = True
        self._row('deduction_social_insurance').selected = True
        self.assertAlmostEqual(
            self.wizard.total_deduction,
            sum(self.wizard.deduction_ids.mapped('amount')), places=2)
