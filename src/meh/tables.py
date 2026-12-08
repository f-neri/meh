from collections.abc import Mapping

import pandas as pd
from itables import show as _show

TABLE_DEFAULTS = {
    "scrollX": True,
    "paging": False,
}


def show_table(
    data: pd.DataFrame,
    *,
    options: Mapping | None = None,
    **kwargs,
) -> None:
    """Display a DataFrame using the shared standard table settings."""
    table_options = {
        **TABLE_DEFAULTS,
        **(options or {}),
        **kwargs,
    }

    _show(data, **table_options)
