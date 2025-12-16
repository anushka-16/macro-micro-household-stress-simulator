import pandas as pd
from typing import Dict

def load_annex_priors(path: str) -> pd.DataFrame:
    """Load national expense-share priors; fallback to defaults if missing."""
    try:
        priors = pd.read_csv(path)
        share_cols = [c for c in priors.columns if c.startswith("share_")]
        if not share_cols:
            raise ValueError("No share_* columns in annex priors")
        return priors.iloc[[0]].reset_index(drop=True)
    except Exception:
        return pd.DataFrame([{
            "share_housing": 0.23, "share_food": 0.36, "share_health": 0.10,
            "share_education": 0.07, "share_transport": 0.14, "share_other": 0.10,
            "source_count": 0
        }])

def expand_priors_row(row: pd.Series) -> Dict[str, float]:
    return {
        "housing": float(row.get("share_housing", 0.0)),
        "food": float(row.get("share_food", 0.0)),
        "health": float(row.get("share_health", 0.0)),
        "education": float(row.get("share_education", 0.0)),
        "transport": float(row.get("share_transport", 0.0)),
        "other": float(row.get("share_other", 0.0)),
    }
