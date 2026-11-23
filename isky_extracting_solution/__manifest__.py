{
    'name': "iSky Contractor Extracts",
    'summary': "Progress payments (مستخلصات) between a developer and its contractor",
    'description': """
Contractor Extracts
===================

An agreed contract value is drawn down by progress payments - **مستخلصات** - as work completes.
Each extract states the works executed **cumulatively to date**, takes the statutory deductions
off that total, recovers a slice of the advance payment, and then subtracts whatever was already
paid to arrive at what is payable now.

Two details of the Egyptian form are easy to get wrong, and this module follows the arithmetic
rather than the labels:

* the **advance recovery** is a percentage of the works **including** tax, even though the paper
  form prints it under the tax-exclusive subtotal;
* the **net cumulative** line subtracts the deductions from the tax-**inclusive** total, despite
  being labelled as though it came off the exclusive one.

Raw materials are carried separately: cumulative, with no tax and no deductions.

No accounting entries are produced in this phase.
    """,
    'author': "iSky",
    'category': 'Operations/Construction',
    'version': '0.1',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/extract_security.xml',
        'security/ir.access.csv',
        'data/extract_deduction_type_data.xml',
        # the report must load BEFORE the view, which references its action by xmlid
        'report/extract_report.xml',
        'views/views.xml',
        'wizard/extract_line_create_wizard_views.xml',
    ],
    'installable': True,
    'application': True,
}
