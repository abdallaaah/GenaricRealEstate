# the installments gate mixin must load before the models that _inherit it
# S7: the audit model and the gate helper, before the models that use them
from . import approval_audit
from . import approval_gate_mixin
from . import commission_hooks_mixin
from . import installments_gate_mixin
from . import split_line_mixin
# v20/B8: broker cluster moved here from isky_18_realestate_developer_commission (L3). sale.proposal
# (this module) carries broker_contract_id and 29 broker.contract refs, and L2 is set up before L3,
# so the models must live here. broker_team before broker_contract (the latter references it).
from . import broker_team
from . import broker_contract
# v20/B9: broker_claim (broker.claim) moved here from commission (L3) — sale.proposal references it
# and L2 is set up before L3. It is self-contained (only core + L2 comodels). commission keeps its view/menu.
from . import broker_claim
from . import real_estate_unit_contract_ext
from . import account_move_crm_ext
from . import res_currency
from . import crm_team
from . import crm_team_hierarchy
from . import crm_team_member
from . import res_partner
from . import res_partner_crm_ext
from . import res_users
from . import res_user
from . import loan_line
from . import eoi
from . import eoi_payment
from . import sale_reservation
from . import reservation_payment
from . import sale_proposal
from . import sale_proposal_crm_ext
from . import archive_place_ext
from . import customer_ownership
from . import offer
from . import sale_request
from . import installment_lines
from . import maintenance_installment_lines
from . import discount_request
from . import installment_penalty
from . import payment_allocation
from . import revenue_share2
from . import account_payment
from . import broker_unit
from . import counter
from . import attachment_type
from . import documents_document
from . import project_sale_phase
from . import persons_commission
from . import crm_lead
from . import crm_stage
from . import lead_stage
# v20 (B5): disabled — extends crm.lead2opportunity.partner, the single-lead convert wizard
# that Odoo 20 removed (single-lead convert is now crm.lead.convert_opportunity; mass wizard
# is standalone with a new API). Re-enable after reimplementing on the v20 convert flow.
# from . import crm_lead2opportunity_partner_inherit
from . import hr_employee_crm_ext
from . import mail_activity
from . import mail_message
from . import user_notification
from . import activity_schedule
from . import permission_request
from . import meeting_report
