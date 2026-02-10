from __future__ import annotations

import numpy as np
import pandas as pd


def calculate_linear_trend(df: pd.DataFrame) -> dict | None:
    """
    Regressão linear simples sobre custos mensais (pós-entrada),
    usando os dados já filtrados (ex.: DENTRO do período).

    Retorna:
      - prediction_raw: previsão "crua" (pode ser negativa)
      - prediction: previsão ajustada (não negativa) => max(0, prediction_raw)
      - was_clamped: se houve clamp para 0
      - slope/intercept e memória de cálculo
    """
    if df is None or df.empty:
        return None

    if "momento_mes" not in df.columns or "custos_num" not in df.columns:
        return None

    # Série mensal: somente meses pós-entrada (momento_mes > 0)
    tmp = df.copy()
    tmp = tmp[tmp["momento_mes"].notna()]
    tmp["momento_mes"] = tmp["momento_mes"].astype(int)

    tmp = tmp[tmp["momento_mes"] > 0]
    if tmp.empty:
        return None

    # custos_num pode ter NaN
    tmp = tmp[tmp["custos_num"].notna()]
    if tmp.empty:
        return None

    monthly = (
        tmp.groupby("momento_mes", as_index=False)["custos_num"]
        .sum()
        .sort_values("momento_mes")
    )

    # precisa de pelo menos 2 pontos
    if monthly.shape[0] < 2:
        return None

    x = monthly["momento_mes"].to_numpy(dtype=float)
    y = monthly["custos_num"].to_numpy(dtype=float)

    # Regressão linear y = a*x + b
    # a = slope, b = intercept
    slope, intercept = np.polyfit(x, y, 1)

    next_month = int(monthly["momento_mes"].max() + 1)
    prediction_raw = float(slope * next_month + intercept)

    # clamp para custo não-negativo
    prediction = max(0.0, prediction_raw)
    was_clamped = prediction_raw < 0

    # Memória de cálculo (auditável)
    n = int(len(x))
    sum_x = float(x.sum())
    sum_y = float(y.sum())
    sum_xy = float((x * y).sum())
    sum_x2 = float((x * x).sum())

    formula = f"y = ({slope:.6f})*x + ({intercept:.6f})"

        # tabela mensal (para auditoria/expander) — força python int/float
    monthly_table = []
    for _, row in monthly.iterrows():
        monthly_table.append(
            {
                "Mes": int(row["momento_mes"]),
                "Custos": float(row["custos_num"]),
            }
        )


    return {
        "n": n,
        "sum_x": sum_x,
        "sum_y": sum_y,
        "sum_xy": sum_xy,
        "sum_x2": sum_x2,
        "slope": float(slope),
        "intercept": float(intercept),
        "formula": formula,
        "next_month": next_month,
        "prediction_raw": float(prediction_raw),
        "prediction": float(prediction),
        "was_clamped": bool(was_clamped),
        "monthly_table": monthly_table,
    }
