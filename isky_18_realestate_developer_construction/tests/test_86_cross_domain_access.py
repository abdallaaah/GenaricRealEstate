"""#86, construction side: the progress report reads inventory models.

This test lives here rather than in sales_crm because it references
`group_progress_engineer`, and sales_crm does not depend on construction - referencing it from
there would make `env.ref` fail and `has_group` silently answer False for every user.
`claude/scripts/lint_guard_pattern.py` check 2 caught exactly that when the test was first
written in the wrong module.
"""

from odoo.tests.common import TransactionCase, tagged

UI = 'isky_18_realestate_developer_unit_inventory'
CN = 'isky_18_realestate_developer_construction'


@tagged('post_install', '-at_install')
class Test86ConstructionCrossDomain(TransactionCase):

    def test_a_progress_engineer_can_render_the_progress_report(self):
        """`_get_units` searches real.estate.unit and the header browses realestate.project and
        real.estate.building, all gated behind the inventory group by B13. A progress engineer
        holds the construction groups and has no reason to hold inventory - but cannot render
        the report without the units it reports on."""
        # The report model is still named after the monolith (backlog #61/#62); using its real
        # name rather than the one it ought to have.
        name = 'report.arkzayed_18_realestate_development.report_progress'
        if name not in self.env:
            self.skipTest('the progress report model is not present in this build')

        company = self.env.company
        engineer = self.env['res.users'].create({
            'name': '86 Engineer', 'login': '86_eng',
            'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('%s.group_progress_engineer' % CN).id,
            ])],
        })
        self.assertFalse(
            engineer.has_group('%s.real_state_project_user_group' % UI),
            "the engineer must NOT have inventory access, or this test proves nothing")

        project = self.env['realestate.project'].create({
            'name': '86 CN Project', 'abbreviation': '86C'})
        self.env['real.estate.unit'].create({
            'name': '86CU01', 'abbreviation': '86CU01', 'unit_type': 'residential',
            'parent_source_id': '%s,%d' % (project._name, project.id)})

        # Cold cache, or the engineer's read is served from memory and never checks access -
        # the false pass that the parking-installment test produced on its first run.
        self.env.invalidate_all()
        self.env[name].with_user(engineer)._get_units({'project_id': project.id})
