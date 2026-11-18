# the basis fields are read by the hierarchy engine's eligibility check
from . import commission_basis
# v20/B6: job.level moved to isky_18_realestate_developer_sales_crm (L2) where its field and
# consumers live; commission (L3) keeps its job_level_id fields and job.level views/menus.
from . import commission_category
from . import sale_commission_plan
from . import res_config_settings
from . import tax_rates
