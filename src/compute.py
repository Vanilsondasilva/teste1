from __future__ import annotations
import math
import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta

NOT_ELIGIBLE = "DATA DE INCLUSÃO NÃO PERMITE CÁLCULO ANTES E DEPOIS"

def _parse_date_series(s: pd.Series) -> pd.Series:
    s2 = s.copy()
    s2 = s2.replace({"": None, " ": None, "nan": None, "NaN": None})
    return pd.to_datetime(s2, errors="coerce", dayfirst=True, infer_datetime_format=True)

def months_diff(a: pd.Timestamp, b: pd.Timestamp) -> int:
    # Diferença em competências (mês/ano): b - a
    return (b.year - a.year) * 12 + (b.month - a.month)

def compute_ultima_competencia_ref(last_competencia: pd.Timestamp) -> pd.Timestamp:
    """
    Normaliza a última competência informada para o 1º dia do mês.
    Ex.: 2025-11-30 -> 2025-11-01
    """
    return pd.Timestamp(year=last_competencia.year, month=last_competencia.month, day=1)

def compute_tempo_programa(df_benef: pd.DataFrame, ultima_comp_ref: pd.Timestamp) -> pd.DataFrame:
    """
    Nova regra (aprovada):
    - Para ATIVOS: fim = ULTIMA_COMPETENCIA_REF (sem -1)
      elegível se mês_inclusão < fim  => TP >= 1
    - Para INATIVOS: fim = mês_inativação
      elegível se mês_inclusão < mês_inativação => TP >= 1
    """
    df = df_benef.copy()

    di = _parse_date_series(df.get("data_inclusao"))
    df["data_inclusao_dt"] = di

    if "data_inativacao" in df.columns:
        din = _parse_date_series(df.get("data_inativacao"))
    else:
        din = pd.Series([pd.NaT] * len(df))
    df["data_inativacao_dt"] = din

    di_m = di.dt.to_period("M").dt.to_timestamp()
    din_m = din.dt.to_period("M").dt.to_timestamp()

    fim_ref = pd.Timestamp(year=ultima_comp_ref.year, month=ultima_comp_ref.month, day=1)

    tempo = []
    status = []
    for i in range(len(df)):
        if pd.isna(di_m.iloc[i]):
            tempo.append(np.nan)
            status.append("SEM DATA INCLUSÃO")
            continue

        inc = di_m.iloc[i]

        # Se tem inativação, o fim é a competência da inativação
        if not pd.isna(din_m.iloc[i]):
            fim = din_m.iloc[i]
            # precisa ter pelo menos 1 mês completo comparável => inc < fim
            if inc >= fim:
                tempo.append(np.nan)
                status.append(NOT_ELIGIBLE)
                continue
            tempo.append(months_diff(inc, fim))
            status.append("OK")
            continue

        # Ativo: fim = ultima competência de referência (sem -1)
        if inc >= fim_ref:
            tempo.append(np.nan)
            status.append(NOT_ELIGIBLE)
            continue

        tempo.append(months_diff(inc, fim_ref))
        status.append("OK")

    df["tempo_programa"] = tempo
    df["tempo_programa_status"] = status

    def grupo(tp, ok):
        if ok != "OK" or pd.isna(tp):
            return "Não Elegível"
        tp = int(tp)
        # Cada tempo vira um grupo (coorte por duração)
        return f"TP_{tp:02d}"

    df["grupos"] = [grupo(tp, ok) for tp, ok in zip(df["tempo_programa"], df["tempo_programa_status"])]
    df["ano_entrada_programa"] = df["data_inclusao_dt"].dt.year.apply(lambda y: f"Inclusão em: {int(y)}" if not pd.isna(y) else "")
    df["ativo_programa"] = df["data_inativacao_dt"].apply(lambda x: "Ativo" if pd.isna(x) else "Inativo")
    return df

def compute_momento_mes(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    att = _parse_date_series(df.get("atendimento"))
    df["atendimento_dt"] = att

    inc = df.get("data_inclusao_dt")
    if inc is None:
        inc = _parse_date_series(df.get("data_inclusao"))
        df["data_inclusao_dt"] = inc

    momento = []
    antes_depois = []
    for a, i in zip(att, inc):
        if pd.isna(a) or pd.isna(i):
            momento.append(np.nan)
            antes_depois.append("")
            continue

        if a.year == i.year and a.month == i.month:
            m = 0
        else:
            days = (a - i).days
            m = 0 if days == 0 else int(math.copysign(math.ceil(abs(days) / 30.0), days))

        momento.append(m)

        if m == 0:
            antes_depois.append("Momento zero")
        elif m < 0:
            antes_depois.append("Antes")
        else:
            antes_depois.append("Depois")

    df["momento_mes"] = momento
    df["antes_depois"] = antes_depois
    return df

def consolidate(benef: pd.DataFrame, ficha: pd.DataFrame, id_col_benef: str, id_col_ficha: str) -> pd.DataFrame:
    b = benef.copy()
    f = ficha.copy()

    if id_col_benef not in b.columns:
        raise ValueError(f"Identificador não encontrado na base de beneficiários: {id_col_benef}")
    if id_col_ficha not in f.columns:
        raise ValueError(f"Identificador não encontrado na ficha médica: {id_col_ficha}")

    b["__id__"] = b[id_col_benef].astype(str).str.strip()
    f["__id__"] = f[id_col_ficha].astype(str).str.strip()

    cols_from_b = [
        "__id__", "data_inclusao_dt", "data_inativacao_dt",
        "tempo_programa", "tempo_programa_status", "grupos",
        "ano_entrada_programa", "ativo_programa"
    ]
    cols_from_b = [c for c in cols_from_b if c in b.columns]
    return f.merge(b[cols_from_b], on="__id__", how="left")
