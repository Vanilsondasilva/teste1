from __future__ import annotations
import pandas as pd

def read_table(uploaded_file) -> pd.DataFrame:
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        try:
            return pd.read_csv(uploaded_file, sep=";", dtype=str)
        except Exception:
            return pd.read_csv(uploaded_file, sep=",", dtype=str)
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return pd.read_excel(uploaded_file, dtype=str)
    raise ValueError("Formato não suportado. Use .csv ou .xlsx")
