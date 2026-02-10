# pages/04_👥_Grupos.py
from __future__ import annotations

import re
import pandas as pd
import streamlit as st

from src.state import init_state
from src.metrics import ensure_numeric_cols, measures
from src.filters import apply_global_filters


init_state()

st.title("👥 Resultados por Grupos (TP exato) e Drilldown")

# ------------------------------------------------------------
# Contexto de Projeto/Rodada + base consolidada
# ------------------------------------------------------------
store = st.session_state.get("store")
cur = st.session_state.get("current", None)

if store is None or cur is None or not cur.get("project_id") or not cur.get("round_id"):
    st.warning("Selecione um **Projeto/Rodada** na página 📁 Projetos.")
    st.stop()

pid, rid = cur["project_id"], cur["round_id"]

df = st.session_state.get("consolidated_df", None)
if df is None:
    outs = store.load_outputs(pid, rid)
    df = outs.get("consolidated_df")

if df is None or df.empty:
    st.warning("Primeiro rode a análise em **Resultados** (gera consolidated.parquet) ou carregue outputs da rodada.")
    st.stop()

df = ensure_numeric_cols(df)

# ------------------------------------------------------------
# Carrega e aplica filtros globais da rodada (filters.json)
# ------------------------------------------------------------
cfg = store.load_config(pid, rid)
filters = cfg.get("filters") or {}

df_f = apply_global_filters(df, filters)

with st.expander("🔧 Filtros globais aplicados (da rodada)", expanded=False):
    st.json(filters)
st.caption(f"Linhas: {len(df):,} → {len(df_f):,} após filtros globais.".replace(",", "."))

if df_f.empty:
    st.warning("Após aplicar os filtros globais, não restaram registros. Ajuste os filtros em 📊 Resultados.")
    st.stop()

# ------------------------------------------------------------
# Seleção de Grupo
# ------------------------------------------------------------
if "grupos" not in df_f.columns:
    st.error("Coluna `grupos` não existe no consolidated. Verifique o pipeline/mapeamento.")
    st.stop()

grupos = sorted([g for g in df_f["grupos"].dropna().astype(str).unique().tolist()])
if not grupos:
    st.warning("Não há grupos (TP_XX) disponíveis após os filtros.")
    st.stop()

g_sel = st.selectbox("Grupo (TP)", options=grupos, index=0, key="grp_sel")

def parse_tp(group_label: str) -> int | None:
    # Espera formato TP_XX
    m = re.search(r"TP_(\d{1,3})", str(group_label).upper())
    return int(m.group(1)) if m else None

tp = parse_tp(g_sel)

# ------------------------------------------------------------
# Janela (Automática ou Custom)
# ------------------------------------------------------------
janela = st.selectbox("Janela", options=["Automática do TP", "Custom"], index=0, key="grp_janela")

# garantir momento_mes
if "momento_mes" not in df_f.columns:
    st.error("Coluna `momento_mes` não existe no consolidated. Verifique o cálculo do momento.")
    st.stop()

df_f["momento_mes"] = pd.to_numeric(df_f["momento_mes"], errors="coerce").fillna(0).astype(int)

if janela == "Custom":
    mm = df_f["momento_mes"].dropna()
    mn, mx = (-24, 24) if mm.empty else (int(mm.min()), int(mm.max()))

    # evita listas gigantescas por default
    before_default = list(range(-3, 0))
    after_default = list(range(1, 4))

    before = st.multiselect(
        "Meses (Antes) – negativos",
        options=list(range(mn, 0)),
        default=[x for x in before_default if mn <= x <= -1],
        key="grp_before",
    )
    after = st.multiselect(
        "Meses (Depois) – positivos",
        options=list(range(1, mx + 1)),
        default=[x for x in after_default if 1 <= x <= mx],
        key="grp_after",
    )
else:
    if tp is None or tp <= 0:
        st.warning("Grupo inválido para janela automática (esperado TP_XX com XX>=1).")
        st.stop()
    before = list(range(-tp, 0))
    after = list(range(1, tp + 1))
    st.caption(f"TP={tp} → Antes: {before} • Depois: {after}")

if not before or not after:
    st.warning("Janela inválida: selecione pelo menos 1 mês no Antes e 1 mês no Depois.")
    st.stop()

# ------------------------------------------------------------
# Subconjunto do grupo + janela
# ------------------------------------------------------------
sub = df_f[df_f["grupos"].astype(str) == str(g_sel)].copy()
if sub.empty:
    st.warning("Esse grupo não tem registros após filtros globais.")
    st.stop()

sub = sub[sub["momento_mes"].isin(list(before) + list(after))].copy()
if sub.empty:
    st.warning("Esse grupo não tem registros dentro da janela escolhida.")
    st.stop()

# Reclassifica antes/depois conforme janela selecionada (sem depender do antes_depois original)
sub.loc[sub["momento_mes"].isin(before), "antes_depois"] = "Antes"
sub.loc[sub["momento_mes"].isin(after), "antes_depois"] = "Depois"

# ------------------------------------------------------------
# Resumo do Grupo
# ------------------------------------------------------------
st.subheader("Resumo do Grupo (após filtros globais + janela)")

id_col = "__id__" if "__id__" in sub.columns else ("ID_PESSOA_USUARIO" if "ID_PESSOA_USUARIO" in sub.columns else None)
if id_col is None:
    st.error("Não encontrei coluna de identificação (__id__ ou ID_PESSOA_USUARIO).")
    st.stop()

rows = []
for lab in ["Antes", "Depois"]:
    part = sub[sub["antes_depois"] == lab]
    m = measures(part, id_col=id_col)
    rows.append({
        "Momento": lab,
        "Custos": m.get("custo", 0.0),
        "Qtde Usada": m.get("qtde_usada", 0.0),
        "N. Usuários": m.get("n_usuarios", 0),
        "Custo Médio Usuário": m.get("custo_medio_usuario", 0.0),
        "Custo Médio Unitário": m.get("custo_medio_unitario", 0.0),
        "N. Internamento": m.get("n_internamento", 0),
        "Custo Médio Internamento": m.get("custo_medio_internamento", 0.0),
    })

st.dataframe(pd.DataFrame(rows), use_container_width=True)

# Métricas rápidas
def _safe(v):
    try:
        return float(v)
    except Exception:
        return 0.0

c_before = _safe(pd.DataFrame(rows).query("Momento=='Antes'")["Custos"].values[0])
c_after = _safe(pd.DataFrame(rows).query("Momento=='Depois'")["Custos"].values[0])
delta = c_after - c_before
pct = (delta / c_before) if c_before else None

m1, m2, m3, m4 = st.columns(4)
m1.metric("Custos Antes", f"R$ {c_before:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
m2.metric("Custos Depois", f"R$ {c_after:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
m3.metric("Δ (Depois − Antes)", f"R$ {delta:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
m4.metric("%", f"{pct*100:.1f}%" if pct is not None else "—")

# ------------------------------------------------------------
# Drilldown
# ------------------------------------------------------------
st.subheader("Drilldown (custos por dimensão)")

c1, c2, c3 = st.columns(3)

with c1:
    if "agrupamento_assistencial" in sub.columns:
        agg = (
            sub.groupby(["antes_depois", "agrupamento_assistencial"], dropna=True)["custos_num"]
            .sum(min_count=1)
            .reset_index()
            .sort_values("custos_num", ascending=False)
        )
        st.dataframe(agg, use_container_width=True, height=350)
    else:
        st.info("Sem coluna de agrupamento assistencial mapeada.")

with c2:
    if "codigo_servico" in sub.columns:
        svc = (
            sub.groupby(["antes_depois", "codigo_servico"], dropna=True)["custos_num"]
            .sum(min_count=1)
            .reset_index()
            .sort_values("custos_num", ascending=False)
            .head(50)
        )
        st.dataframe(svc, use_container_width=True, height=350)
    else:
        st.info("Sem coluna de código de serviço mapeada.")

with c3:
    if "chv_internamento" in sub.columns:
        inte = (
            sub.groupby(["antes_depois", "chv_internamento"], dropna=True)["custos_num"]
            .sum(min_count=1)
            .reset_index()
            .sort_values("custos_num", ascending=False)
            .head(50)
        )
        st.dataframe(inte, use_container_width=True, height=350)
    else:
        st.info("Sem coluna de internamento mapeada.")

# ------------------------------------------------------------
# Amostra
# ------------------------------------------------------------
st.subheader("Amostra (subconjunto aplicado)")
st.dataframe(sub.head(200), use_container_width=True)
