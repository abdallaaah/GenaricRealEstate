# the hierarchy engine must load before the models that _inherit it
from . import commission_hierarchy_engine
from . import crm_lead_commission_ext
from . import commission
# v20/B8: broker_contract + broker_team (broker.contract, broker.contract.line, broker.team,
# broker.team.member) moved to isky_18_realestate_developer_sales_crm (L2) — sale.proposal
# references them and L2 is set up before L3. commission still uses them via its dependency.
from . import broker_visit
# v20/B9: broker_claim (broker.claim) also moved to sales_crm (L2) — sale.proposal.broker_claim_id /
# ambassador_claim_id reference it and L2 is set up before L3. commission keeps broker_claim views/menu.
from . import account_payment_commission_ext
from . import eoi_commission_hierarchy_ext
from . import sale_reservation_crm_ext
from . import sale_proposal_crm_ext
from . import realestate_commission_achievement
from . import hr_employee
from . import project_commission
from . import project_commission_crm
from . import developer_project_commission_ext
