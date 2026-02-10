# pages/05_🔎_Beneficiário.py
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Tuple, Optional

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.state import init_state


# ----------------------------
# Helpers
# ----------------------------
def _now_tag() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _safe_int(x, default=0) -> int:
    try:
        if pd.isna(x):
            return default
        return int(x)
    except Exception:
        return default


def _fmt_money(v: float) -> str:
    try:
        return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "R$ 0,00"


def _derive_tp(user_df: pd.DataFrame) -> int:
    """
    TP (tempo de programa) do beneficiário.
    Prioridade:
      1) coluna tempo_programa (max)
      2) parse do campo grupos (TP_XX)
    """
    if "tempo_programa" in user_df.columns:
        s = pd.to_numeric(user_df["tempo_programa"], errors="coerce")
        if s.notna().any():
            return max(1, int(s.max()))

    if "grupos" in user_df.columns:
        # ex.: TP_01, TP_12
        vals = user_df["grupos"].dropna().astype(str).unique().tolist()
        for v in vals:
            v2 = v.upper().strip()
            if v2.startswith("TP_"):
                try:
                    return max(1, int(v2.split("_")[1]))
                except Exception:
                    pass

    return 1


def _split_periods(user_df: pd.DataFrame, tp: int) -> Dict[str, pd.DataFrame]:
    """
    Retorna recortes:
      - dentro_antes: -tp..-1
      - dentro_depois: +1..+tp
      - dentro: união dos dois acima
      - momento_zero: 0
      - fora: < -tp ou > +tp  (momento zero fica separado)
    """
    df = user_df.copy()

    if "momento_mes" not in df.columns:
        df["momento_mes"] = 0

    mm = pd.to_numeric(df["momento_mes"], errors="coerce").fillna(0).astype(int)

    dentro_antes = df[(mm <= -1) & (mm >= -tp)]
    dentro_depois = df[(mm >= 1) & (mm <= tp)]
    momento_zero = df[mm == 0]
    fora = df[(mm < -tp) | (mm > tp)]

    dentro = pd.concat([dentro_antes, dentro_depois], ignore_index=True)

    return {
        "dentro_antes": dentro_antes,
        "dentro_depois": dentro_depois,
        "dentro": dentro,
        "momento_zero": momento_zero,
        "fora": fora,
    }


def _summary_av(df_antes: pd.DataFrame, df_depois: pd.DataFrame, id_col: str = "__id__") -> pd.DataFrame:
    """
    Resumo Antes vs Depois para um único beneficiário.
    """
    def _block(x: pd.DataFrame, momento: str) -> Dict[str, Any]:
        custos = float(pd.to_numeric(x.get("custos_num", 0), errors="coerce").fillna(0).sum())
        # usuarios com utilizacao: considera custo > 0 ou linhas > 0
        if id_col in x.columns:
            users_util = int(x.loc[pd.to_numeric(x.get("custos_num", 0), errors="coerce").fillna(0) > 0, id_col].nunique())
        else:
            users_util = 0
        base_total = int(x[id_col].nunique()) if id_col in x.columns else 1
        cm_user_util = (custos / users_util) if users_util > 0 else 0.0
        cm_users_total = (custos / base_total) if base_total > 0 else 0.0
        return {
            "Momento": momento,
            "Custos": custos,
            "N. Usuários com Utilizações": users_util,
            "Custo Médio Usuário (com utilização)": cm_user_util,
            "N. Usuários Base total": base_total,
            "Custo Médio Usuários Total": cm_users_total,
        }

    a = _block(df_antes, "Antes")
    d = _block(df_depois, "Depois")

    diff = {
        "Momento": "Diferença",
        "Custos": d["Custos"] - a["Custos"],
        "N. Usuários com Utilizações": d["N. Usuários com Utilizações"] - a["N. Usuários com Utilizações"],
        "Custo Médio Usuário (com utilização)": d["Custo Médio Usuário (com utilização)"] - a["Custo Médio Usuário (com utilização)"],
        "N. Usuários Base total": d["N. Usuários Base total"] - a["N. Usuários Base total"],
        "Custo Médio Usuários Total": d["Custo Médio Usuários Total"] - a["Custo Médio Usuários Total"],
    }

    pct = {
        "Momento": "%",
        "Custos": (diff["Custos"] / a["Custos"]) if a["Custos"] else np.nan,
        "N. Usuários com Utilizações": (diff["N. Usuários com Utilizações"] / a["N. Usuários com Utilizações"]) if a["N. Usuários com Utilizações"] else np.nan,
        "Custo Médio Usuário (com utilização)": (diff["Custo Médio Usuário (com utilização)"] / a["Custo Médio Usuário (com utilização)"]) if a["Custo Médio Usuário (com utilização)"] else np.nan,
        "N. Usuários Base total": np.nan,
        "Custo Médio Usuários Total": (diff["Custo Médio Usuários Total"] / a["Custo Médio Usuários Total"]) if a["Custo Médio Usuários Total"] else np.nan,
    }

    out = pd.DataFrame([a, d, diff, pct])
    return out


def _drivers(before: pd.DataFrame, after: pd.DataFrame, by_cols, topn=12, value_col="custos_num") -> pd.DataFrame:
    """
    Tabela de drivers (antes/depois/delta/%delta) agregada por colunas.
    """
    def _agg(x: pd.DataFrame) -> pd.DataFrame:
        if x.empty:
            return pd.DataFrame(columns=list(by_cols) + ["custos", "qtde", "linhas"])
        custos = pd.to_numeric(x.get(value_col, 0), errors="coerce").fillna(0)
        qtde = pd.to_numeric(x.get("qtde_usada_num", 0), errors="coerce").fillna(0)

        g = x.assign(_custos=custos, _qtde=qtde).groupby(list(by_cols), dropna=False).agg(
            custos=("_custos", "sum"),
            qtde=("_qtde", "sum"),
            linhas=("_custos", "size"),
        ).reset_index()
        return g

    b = _agg(before).rename(columns={"custos": "custos_antes", "qtde": "qtde_antes", "linhas": "linhas_antes"})
    a = _agg(after).rename(columns={"custos": "custos_depois", "qtde": "qtde_depois", "linhas": "linhas_depois"})

    out = b.merge(a, on=list(by_cols), how="outer")
    for c in ["custos_antes", "custos_depois", "qtde_antes", "qtde_depois", "linhas_antes", "linhas_depois"]:
        out[c] = pd.to_numeric(out[c], errors="coerce").fillna(0)

    out["delta_custos"] = out["custos_depois"] - out["custos_antes"]
    out["delta_qtde"] = out["qtde_depois"] - out["qtde_antes"]

    out["pct_delta_custos"] = np.where(out["custos_antes"] > 0, out["delta_custos"] / out["custos_antes"], np.nan)
    out["pct_delta_qtde"] = np.where(out["qtde_antes"] > 0, out["delta_qtde"] / out["qtde_antes"], np.nan)

    out = out.sort_values("delta_custos", ascending=False)

    # Top aumentos e top reduções
    top_up = out.head(topn)
    top_down = out.tail(topn).sort_values("delta_custos", ascending=True)

    final = pd.concat([top_up, top_down], ignore_index=True)
    return final


def _save_case_audit(store, pid: str, rid: str, payload: Dict[str, Any], tables: Dict[str, pd.DataFrame]):
    """
    Salva auditoria da investigação dentro da rodada atual:
      data/projects/<pid>/rounds/<rid>/audit/cases/<timestamp>_<id>/...
    """
    paths = store.round_paths(pid, rid)
    root = paths.audit / "cases" / f"{_now_tag()}_{str(payload.get('id','id'))}"
    root.mkdir(parents=True, exist_ok=True)

    # json principal
    with open(root / "case.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)

    # tabelas (parquet)
    for name, df in tables.items():
        if df is None:
            continue
        try:
            df.to_parquet(root / f"{name}.parquet", index=False)
        except Exception:
            # fallback csv
            df.to_csv(root / f"{name}.csv", index=False, encoding="utf-8")


# ----------------------------
# UI
# ----------------------------
init_state()

st.title("🔎 Beneficiário (Drill-down) — Antes vs Depois + Drivers")

store = st.session_state.get("store")
cur = st.session_state.get("current", None)
if store is None or cur is None or not cur.get("project_id") or not cur.get("round_id"):
    st.warning("Selecione um **Projeto/Rodada** na página 📁 Projetos.")
    st.stop()

pid, rid = cur["project_id"], cur["round_id"]

# Carrega base consolidada: primeiro da sessão; se não existir, tenta do disco
df = st.session_state.get("consolidated_df", None)
if df is None:
    outs = store.load_outputs(pid, rid)
    df = outs.get("consolidated_df")

if df is None or len(df) == 0:
    st.warning("Não encontrei a base consolidada desta rodada. Vá em 📊 Resultados e clique em **Rodar análise** (ou gere o consolidated.parquet).")
    st.stop()

# Garantir colunas numéricas esperadas
if "custos_num" not in df.columns and "custos" in df.columns:
    df["custos_num"] = pd.to_numeric(df["custos"], errors="coerce").fillna(0)
if "qtde_usada_num" not in df.columns and "QTDADE USADA" in df.columns:
    df["qtde_usada_num"] = pd.to_numeric(df["QTDADE USADA"], errors="coerce").fillna(0)
if "momento_mes" in df.columns:
    df["momento_mes"] = pd.to_numeric(df["momento_mes"], errors="coerce").fillna(0).astype(int)
else:
    df["momento_mes"] = 0

# Identificador
id_candidates = [c for c in ["__id__", "ID_PESSOA_USUARIO", "ID_USUARIO"] if c in df.columns]
if not id_candidates:
    st.error("Não encontrei colunas de identificação do beneficiário (__id__/ID_PESSOA_USUARIO/ID_USUARIO).")
    st.stop()

id_col = "__id__" if "__id__" in df.columns else id_candidates[0]
name_col = "USUARIO" if "USUARIO" in df.columns else None

# Sidebar / filtros do indivíduo
st.subheader("Seleção do beneficiário")

c1, c2 = st.columns([2, 1])

with c1:
    q = st.text_input(
        "Buscar por ID ou Nome",
        value="",
        placeholder="Ex.: 0810000004616301 ou AGATHA",
        key="ben_q",
    ).strip()

with c2:
    modo_base = st.selectbox(
        "Base para análise",
        options=["Dentro do período (metodologia)", "Fora do período", "Ambos (comparar)"],
        index=0,
        key="ben_modo_base",
    )

# lista de opções para selectbox (limitada pra performance)
mini = df[[id_col] + ([name_col] if name_col else [])].drop_duplicates()
mini[id_col] = mini[id_col].astype(str)

if name_col:
    mini[name_col] = mini[name_col].astype(str)

if q:
    if name_col:
        m = mini[id_col].str.contains(q, case=False, na=False) | mini[name_col].str.contains(q, case=False, na=False)
    else:
        m = mini[id_col].str.contains(q, case=False, na=False)
    mini2 = mini[m].head(2000)
else:
    mini2 = mini.head(2000)

mini2 = mini2.sort_values(by=[name_col] if name_col else [id_col])

def _label(row):
    if name_col:
        return f"{row[id_col]} — {row[name_col]}"
    return f"{row[id_col]}"

options = mini2.apply(_label, axis=1).tolist()
if not options:
    st.info("Nenhum beneficiário encontrado com esse filtro.")
    st.stop()

sel = st.selectbox("Escolha o beneficiário", options=options, key="ben_sel")

sel_id = sel.split(" — ")[0].strip()

user_df = df[df[id_col].astype(str) == str(sel_id)].copy()
if user_df.empty:
    st.error("Não encontrei linhas para este beneficiário na base consolidada.")
    st.stop()

# TP individual
tp = _derive_tp(user_df)

# Recortes (Dentro/Fora)
parts = _split_periods(user_df, tp=tp)
dentro_antes, dentro_depois = parts["dentro_antes"], parts["dentro_depois"]
fora = parts["fora"]
mz = parts["momento_zero"]

# Header do indivíduo
nm = user_df[name_col].dropna().astype(str).iloc[0] if name_col and user_df[name_col].dropna().shape[0] else ""
grp = user_df["grupos"].dropna().astype(str).iloc[0] if "grupos" in user_df.columns and user_df["grupos"].dropna().shape[0] else ""
ativo = user_df["ativo_programa"].dropna().astype(str).iloc[0] if "ativo_programa" in user_df.columns and user_df["ativo_programa"].dropna().shape[0] else ""

st.caption(f"**ID:** `{sel_id}`  |  **Nome:** {nm or '-'}  |  **Grupo:** {grp or '-'}  |  **Ativo:** {ativo or '-'}  |  **TP (meses):** {tp}")

# ----------------------------
# Resumo
# ----------------------------
st.divider()
st.subheader("Resumo Antes vs Depois (por beneficiário)")

res_dentro = _summary_av(dentro_antes, dentro_depois, id_col=id_col)
st.dataframe(res_dentro, use_container_width=True)

m1, m2, m3, m4 = st.columns(4)
custos_a = float(res_dentro.loc[res_dentro["Momento"] == "Antes", "Custos"].values[0])
custos_d = float(res_dentro.loc[res_dentro["Momento"] == "Depois", "Custos"].values[0])
delta = custos_d - custos_a
pct = (delta / custos_a) if custos_a else np.nan

m1.metric("Custos Antes (dentro)", _fmt_money(custos_a))
m2.metric("Custos Depois (dentro)", _fmt_money(custos_d))
m3.metric("Δ (Depois − Antes)", _fmt_money(delta))
m4.metric("%", f"{(pct*100):.1f}%" if pd.notna(pct) else "—")

# Opcional: Fora do período
if modo_base in ["Fora do período", "Ambos (comparar)"]:
    st.subheader("Resumo Fora do período (apenas contexto)")
    # Fora não tem antes/depois (é "fora"), então mostramos total e distribuição por momento
    total_fora = float(pd.to_numeric(fora.get("custos_num", 0), errors="coerce").fillna(0).sum())
    st.write(f"**Custo total fora do período (excluindo momento zero):** {_fmt_money(total_fora)}")
    if not fora.empty:
        g_f = fora.groupby("momento_mes")["custos_num"].sum().reset_index().sort_values("momento_mes")
        fig_f = px.bar(g_f, x="momento_mes", y="custos_num", title="Custos por Momento (Fora do período)")
        st.plotly_chart(fig_f, use_container_width=True)
    else:
        st.info("Sem registros fora do período para este beneficiário.")

# ----------------------------
# Linha do tempo
# ----------------------------
st.divider()
st.subheader("Linha do tempo (custos por Momento Mês)")

# ----------------------------
# Linha do tempo (respeita base selecionada)
# ----------------------------
if modo_base == "Dentro do período (metodologia)":
    df_t = parts["dentro"].copy()
elif modo_base == "Fora do período":
    df_t = parts["fora"].copy()
else:
    # Ambos
    df_t = user_df.copy()

timeline = df_t.groupby("momento_mes").agg(
    custos=("custos_num", "sum"),
    qtde=("qtde_usada_num", "sum"),
    linhas=("custos_num", "size"),
).reset_index().sort_values("momento_mes")


fig_t = go.Figure()
fig_t.add_trace(go.Scatter(
    x=timeline["momento_mes"], y=timeline["custos"],
    mode="lines+markers", name="Custos"
))
fig_t.update_layout(
    xaxis_title="Momento Mês",
    yaxis_title="Custos",
    height=380
)
st.plotly_chart(fig_t, use_container_width=True)

if not mz.empty:
    mz_total = float(pd.to_numeric(mz.get("custos_num", 0), errors="coerce").fillna(0).sum())
    st.caption(f"Momento zero (separado): {_fmt_money(mz_total)}")

# ----------------------------
# Drivers
# ----------------------------
st.divider()
st.subheader("Drivers (o que mais explica aumento/redução) — Dentro do período")

tabs = st.tabs(["Por Agrupamento Assistencial", "Por Agrup Estatístico", "Por Serviço", "Por CID", "Internamentos"])

with tabs[0]:
    if "agrupamento_assistencial" in user_df.columns:
        d = _drivers(dentro_antes, dentro_depois, by_cols=["agrupamento_assistencial"], topn=10)
        st.dataframe(d, use_container_width=True)
    else:
        st.info("Coluna agrupamento_assistencial não encontrada.")

with tabs[1]:
    cols = [c for c in ["AGRUP_ESTATISTICO_G", "GRUPO_ESTATISTICO_G"] if c in user_df.columns]
    if cols:
        d = _drivers(dentro_antes, dentro_depois, by_cols=[cols[0]], topn=12)
        st.dataframe(d, use_container_width=True)
    else:
        st.info("Colunas AGRUP_ESTATISTICO_G/GRUPO_ESTATISTICO_G não encontradas.")

with tabs[2]:
    if "descricao_servico" in user_df.columns:
        d = _drivers(dentro_antes, dentro_depois, by_cols=["descricao_servico"], topn=12)
        st.dataframe(d, use_container_width=True)

        # novos / sumiram
        bset = set(dentro_antes["descricao_servico"].dropna().astype(str).str.upper().unique())
        aset = set(dentro_depois["descricao_servico"].dropna().astype(str).str.upper().unique())
        novos = sorted(list(aset - bset))[:40]
        sumiram = sorted(list(bset - aset))[:40]

        cA, cB = st.columns(2)
        with cA:
            st.caption("Serviços que aparecem **só no Depois** (amostra)")
            st.write(novos if novos else "—")
        with cB:
            st.caption("Serviços que aparecem **só no Antes** (amostra)")
            st.write(sumiram if sumiram else "—")
    else:
        st.info("Coluna descricao_servico não encontrada.")

with tabs[3]:
    if "CODIGO_CID" in user_df.columns:
        # Junta CID + descrição se existir
        if "DESCRICAO_CID" in user_df.columns:
            tmp_b = dentro_antes.copy()
            tmp_a = dentro_depois.copy()
            tmp_b["CID"] = tmp_b["CODIGO_CID"].astype(str) + " — " + tmp_b["DESCRICAO_CID"].astype(str)
            tmp_a["CID"] = tmp_a["CODIGO_CID"].astype(str) + " — " + tmp_a["DESCRICAO_CID"].astype(str)
            d = _drivers(tmp_b, tmp_a, by_cols=["CID"], topn=12)
        else:
            d = _drivers(dentro_antes, dentro_depois, by_cols=["CODIGO_CID"], topn=12)

        st.dataframe(d, use_container_width=True)
    else:
        st.info("Coluna CODIGO_CID não encontrada.")

with tabs[4]:
    if "chv_internamento" in user_df.columns:
        iu = user_df[user_df["chv_internamento"].notna()].copy()
        if iu.empty:
            st.info("Sem internamentos vinculados (chv_internamento) para este beneficiário.")
        else:
            # resumo por internamento
            iu["DATA INTERNAÇÃO"] = iu.get("DATA INTERNAÇÃO", pd.Series([None]*len(iu)))
            iu["DATA ALTA"] = iu.get("DATA ALTA", pd.Series([None]*len(iu)))

            g = iu.groupby("chv_internamento").agg(
                custos=("custos_num", "sum"),
                linhas=("custos_num", "size"),
                dt_int=("DATA INTERNAÇÃO", "min"),
                dt_alta=("DATA ALTA", "max"),
                momento_min=("momento_mes", "min"),
                momento_max=("momento_mes", "max"),
            ).reset_index().sort_values("custos", ascending=False)

            st.dataframe(g, use_container_width=True)

            # detalhar um internamento
            sel_int = st.selectbox(
                "Detalhar internamento (chave)",
                options=g["chv_internamento"].astype(str).tolist(),
                key="ben_int_sel",
            )
            det = iu[iu["chv_internamento"].astype(str) == str(sel_int)].copy()
            det = det.sort_values(["atendimento_dt"] if "atendimento_dt" in det.columns else ["momento_mes"])

            st.caption("Top serviços dentro do internamento (por custo)")
            if "descricao_servico" in det.columns:
                top_srv = det.groupby("descricao_servico")["custos_num"].sum().sort_values(ascending=False).head(30).reset_index()
                st.dataframe(top_srv, use_container_width=True)
            st.caption("Amostra de linhas do internamento")
            st.dataframe(det.head(200), use_container_width=True)
    else:
        st.info("Coluna chv_internamento não encontrada.")

# ----------------------------
# Salvar Auditoria
# ----------------------------
st.divider()
st.subheader("Salvar investigação (auditável)")

colA, colB = st.columns([1, 2])
with colA:
    do_save = st.button("💾 Salvar investigação desta pessoa", key="ben_save_btn")

with colB:
    st.caption(
        "Salva um snapshot em `audit/cases/` com: filtros desta tela, TP do beneficiário, resumo dentro, drivers e tabelas principais."
    )

if do_save:
    payload = {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "project_id": pid,
        "round_id": rid,
        "id": str(sel_id),
        "nome": nm,
        "grupo": grp,
        "ativo_programa": ativo,
        "tp": tp,
        "modo_base": modo_base,
        "counts": {
            "rows_user_total": int(len(user_df)),
            "rows_dentro_antes": int(len(dentro_antes)),
            "rows_dentro_depois": int(len(dentro_depois)),
            "rows_fora": int(len(fora)),
            "rows_momento_zero": int(len(mz)),
        },
    }

    # tabelas para auditoria
    tables = {
        "resumo_dentro": res_dentro,
        "timeline": timeline,
    }

    # Drivers úteis (se colunas existirem)
    if "agrupamento_assistencial" in user_df.columns:
        tables["drivers_agrup_assistencial"] = _drivers(dentro_antes, dentro_depois, ["agrupamento_assistencial"], topn=10)

    if "AGRUP_ESTATISTICO_G" in user_df.columns:
        tables["drivers_agrup_estatistico"] = _drivers(dentro_antes, dentro_depois, ["AGRUP_ESTATISTICO_G"], topn=12)

    if "descricao_servico" in user_df.columns:
        tables["drivers_servicos"] = _drivers(dentro_antes, dentro_depois, ["descricao_servico"], topn=12)

    if "CODIGO_CID" in user_df.columns:
        if "DESCRICAO_CID" in user_df.columns:
            tmp_b = dentro_antes.copy()
            tmp_a = dentro_depois.copy()
            tmp_b["CID"] = tmp_b["CODIGO_CID"].astype(str) + " — " + tmp_b["DESCRICAO_CID"].astype(str)
            tmp_a["CID"] = tmp_a["CODIGO_CID"].astype(str) + " — " + tmp_a["DESCRICAO_CID"].astype(str)
            tables["drivers_cid"] = _drivers(tmp_b, tmp_a, ["CID"], topn=12)
        else:
            tables["drivers_cid"] = _drivers(dentro_antes, dentro_depois, ["CODIGO_CID"], topn=12)

    _save_case_audit(store, pid, rid, payload, tables)
    st.success("Investigação salva na pasta audit/cases da rodada atual.")
