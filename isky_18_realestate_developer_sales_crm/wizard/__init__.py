from . import crm_lead_reassign
# v20 (B5): disabled — extends crm.lead2opportunity.partner (removed in v20) and overrides
# _action_convert/_action_merge (gone). Re-enable after reimplementing on the v20 convert flow.
# from . import crm_lead_to_opportunity
from . import qualified_stage
from . import unqualified_stage
from . import sales_achievement_report
