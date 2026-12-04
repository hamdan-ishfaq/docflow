"""Run the match and control rules (src/docflow/rules) over every PO item.

The rules are plain Python so they can be unit tested; this model only feeds
them the SAP-shaped tables and stores what they return.
"""

from docflow.paths import CONFIG_DIR
from docflow.rules.engine import run
from docflow.rules.model import Tolerances


def model(dbt, session):
    dbt.config(materialized="table")
    tolerances = Tolerances.load(CONFIG_DIR / "tolerances.yaml")
    return run(session, dbt.ref("ekpo"), dbt.ref("stg_p2p_events"), tolerances)
