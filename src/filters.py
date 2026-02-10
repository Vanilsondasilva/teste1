# src/filters.py
from __future__ import annotations
from typing import Dict, Any, Tuple
import pandas as pd

def apply_global_filters(df: pd.DataFrame, filters: Dict[str, Any]) -> pd.DataFrame:
    if df is None or df.empty:
        return df

    out = df.copy()

    # listas
    if filters.get("sel_grupos") and "grupos" in out.columns:
        out = out[out["grupos"].isin(filters["sel_grupos"])]

    if filters.get("sel_ativo") and "ativo_programa" in out.columns:
        out = out[out["ativo_programa"].isin(filters["sel_ativo"])]

    if filters.get("sel_anos") and "ano_entrada_programa" in out.columns:
        out = out[out["ano_entrada_programa"].isin(filters["sel_anos"])]

    if filters.get("sel_agrup") and "agrupamento_assistencial" in out.columns:
        out = out[out["agrupamento_assistencial"].isin(filters["sel_agrup"])]

    # range
    if filters.get("momento_range") and "momento_mes" in out.columns:
        a, b = filters["momento_range"]
        out = out[(out["momento_mes"] >= a) & (out["momento_mes"] <= b)]

    # boolean
    if filters.get("incluir_momento_zero") is False and "momento_mes" in out.columns:
        out = out[out["momento_mes"] != 0]

    # periodo_calc (se existir essa lógica na sua base)
    # Ex.: "Dentro do período" vs "Fora do período" depende do TP por pessoa.
    # Se você quiser aplicar isso aqui também, precisa do TP por linha.
    # (posso te entregar essa função também se você confirmar a regra atual.)

    return out
