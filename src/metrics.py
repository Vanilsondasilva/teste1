from __future__ import annotations
import pandas as pd
import numpy as np

def _to_numeric(s: pd.Series) -> pd.Series:
    s = s.astype(str).str.replace(r"[^0-9,\.-]", "", regex=True)
    has_comma = s.str.contains(",")
    has_dot = s.str.contains("\.")
    s2 = s.copy()
    s2.loc[has_comma & ~has_dot] = s2.loc[has_comma & ~has_dot].str.replace(",", ".", regex=False)
    return pd.to_numeric(s2, errors="coerce")

def ensure_numeric_cols(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["custos_num"] = _to_numeric(out["custos"]) if "custos" in out.columns else np.nan
    out["qtde_usada_num"] = _to_numeric(out["qtde_usada"]).fillna(1) if "qtde_usada" in out.columns else 1
    return out

def measures(df: pd.DataFrame, id_col: str = "__id__") -> dict:
    df = ensure_numeric_cols(df)
    custos = df["custos_num"]
    qtd = df["qtde_usada_num"]
    n_users = df[id_col].nunique(dropna=True)

    out = {
        "custo": float(custos.sum(skipna=True)),
        "qtde_usada": float(qtd.sum(skipna=True)),
        "n_usuarios": int(n_users),
        "custo_medio_unitario": float(custos.sum(skipna=True) / qtd.sum(skipna=True)) if qtd.sum(skipna=True) else None,
        "media_utilizacao_usuario": float(qtd.sum(skipna=True) / n_users) if n_users else None,
        "custo_medio_usuario": float(custos.sum(skipna=True) / n_users) if n_users else None,
        "n_internamento": None,
        "custo_medio_internamento": None,
        "media_internamento_usuario": None,
    }

    if "chv_internamento" in df.columns:
        n_int = df["chv_internamento"].nunique(dropna=True)
        out["n_internamento"] = int(n_int)
        out["custo_medio_internamento"] = float(out["custo"] / n_int) if n_int else None
        out["media_internamento_usuario"] = float(n_int / n_users) if n_users else None

    return out

def pivot_antes_depois(df: pd.DataFrame, base_total_users: int | None = None, id_col: str = "__id__") -> pd.DataFrame:
    keep = df[df["antes_depois"].isin(["Antes", "Depois"])].copy()

    rows = []
    for label in ["Antes", "Depois"]:
        part = keep[keep["antes_depois"] == label]
        m = measures(part, id_col=id_col)
        n_total = base_total_users
        custo_medio_total = (m["custo"] / n_total) if (n_total and n_total > 0) else None
        rows.append({
            "Momento": label,
            "Custos": m["custo"],
            "N. Usuários com Utilizações": m["n_usuarios"],
            "Custo Médio Usuário (com utilização)": m["custo_medio_usuario"],
            "N. Usuários Base total": n_total,
            "Custo Médio Usuários Total": custo_medio_total,
        })

    out = pd.DataFrame(rows)

    if len(out) == 2:
        diff = out.iloc[1].copy()
        diff["Momento"] = "Diferença"
        for c in ["Custos", "N. Usuários com Utilizações", "Custo Médio Usuário (com utilização)", "Custo Médio Usuários Total"]:
            diff[c] = out.iloc[1][c] - out.iloc[0][c] if pd.notna(out.iloc[0][c]) and pd.notna(out.iloc[1][c]) else None
        diff["N. Usuários Base total"] = 0 if out.iloc[0]["N. Usuários Base total"] == out.iloc[1]["N. Usuários Base total"] else None

        pct = out.iloc[1].copy()
        pct["Momento"] = "%"
        for c in ["Custos", "N. Usuários com Utilizações", "Custo Médio Usuário (com utilização)", "Custo Médio Usuários Total"]:
            denom = out.iloc[0][c]
            pct[c] = (out.iloc[1][c] / denom - 1.0) if denom not in (None, 0, np.nan) and pd.notna(denom) else None
        pct["N. Usuários Base total"] = 0.0

        out = pd.concat([out, pd.DataFrame([diff, pct])], ignore_index=True)

    return out
