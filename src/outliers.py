from __future__ import annotations
import pandas as pd

def detect_outliers_user_cost(consolidated: pd.DataFrame, id_col: str = "__id__", method: str = "iqr", k: float = 1.5) -> pd.DataFrame:
    df = consolidated.copy()
    if "custos_num" not in df.columns:
        df["custos_num"] = pd.to_numeric(df.get("custos"), errors="coerce")

    agg = df.groupby(id_col, dropna=True)["custos_num"].sum(min_count=1).reset_index()
    agg = agg.rename(columns={"custos_num": "custo_total"})
    x = agg["custo_total"].dropna()

    if x.empty:
        agg["is_outlier"] = False
        agg["limiar"] = None
        return agg

    if method == "iqr":
        q1 = x.quantile(0.25)
        q3 = x.quantile(0.75)
        iqr = q3 - q1
        upper = q3 + k * iqr
        agg["limiar"] = float(upper)
        agg["is_outlier"] = agg["custo_total"] > upper
    else:
        med = x.median()
        mad = (x - med).abs().median()
        if mad == 0:
            agg["limiar"] = None
            agg["is_outlier"] = False
        else:
            rz = 0.6745 * (agg["custo_total"] - med) / mad
            agg["limiar"] = float(k)
            agg["robust_z"] = rz
            agg["is_outlier"] = rz > k

    return agg.sort_values(["is_outlier", "custo_total"], ascending=[False, False])

def explain_outlier(consolidated: pd.DataFrame, user_id: str, id_col: str = "__id__") -> dict:
    df = consolidated[consolidated[id_col].astype(str) == str(user_id)].copy()
    if df.empty:
        return {}

    if "custos_num" not in df.columns:
        df["custos_num"] = pd.to_numeric(df.get("custos"), errors="coerce")

    top_rows = df.sort_values("custos_num", ascending=False).head(15)

    def top_by(col: str):
        if col not in df.columns:
            return None
        g = df.groupby(col, dropna=True)["custos_num"].sum(min_count=1).reset_index()
        return g.sort_values("custos_num", ascending=False).head(15)

    return {
        "top_itens": top_rows[[c for c in [
            "atendimento", "custos", "custos_num", "antes_depois", "momento_mes",
            "agrupamento_assistencial", "codigo_servico", "descricao_servico", "chv_internamento"
        ] if c in top_rows.columns]],
        "top_servico": top_by("codigo_servico"),
        "top_agrupamento": top_by("agrupamento_assistencial"),
        "top_internamento": top_by("chv_internamento"),
    }
