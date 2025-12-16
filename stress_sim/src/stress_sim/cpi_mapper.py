import pandas as pd

def map_households_to_cpi(df_households: pd.DataFrame,
                          cpi_long: pd.DataFrame,
                          prefer_state_combined: bool = True):
    """
    Map each household to CPI state-level 'combined' series if available,
    else fall back to a NATIONAL combined series (median across states per date).

    Returns:
      mapper: [lead_id, state, cpi_state_mapped, cpi_segment]
      cpi_combined: CPI rows filtered to 'combined' segment (+ NATIONAL if needed)
    """
    hh = df_households.copy()
    if "state" not in hh.columns:
        raise ValueError("Expected 'state' column in households")

    cpi = cpi_long.copy()
    cpi["date"] = pd.to_datetime(cpi["date"], dayfirst=True)
    if "segment" in cpi.columns:
        cpi_combined = cpi[cpi["segment"].str.lower() == "combined"].copy()
    else:
        cpi_combined = cpi.copy()
        cpi_combined["segment"] = "combined"

    has_state = "state" in cpi_combined.columns
    if has_state:
        avail_states = set(cpi_combined["state"].dropna().astype(str).str.strip().unique())
    else:
        avail_states = set()

    hh["_cpi_state"] = hh["state"].astype(str).str.strip()
    if not avail_states:
        hh["_cpi_state_mapped"] = "NATIONAL"
        cpi_combined["_cpi_state_mapped"] = "NATIONAL"
    else:
        hh["_cpi_state_mapped"] = hh["_cpi_state"].apply(
            lambda s: s if s in avail_states else "NATIONAL"
        )
        if "NATIONAL" not in avail_states:
            nat = cpi_combined.groupby("date", as_index=False)["cpi_value"].median()
            nat["state"] = "NATIONAL"
            nat["segment"] = "combined"
            cpi_combined = pd.concat([cpi_combined, nat], ignore_index=True)
        cpi_combined["_cpi_state_mapped"] = cpi_combined["state"].astype(str)

    mapper = hh[["lead_id", "state"]].copy()
    mapper["cpi_state_mapped"] = hh["_cpi_state_mapped"]
    mapper["cpi_segment"] = "combined"
    return mapper, cpi_combined
