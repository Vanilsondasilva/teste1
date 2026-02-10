import streamlit as st
import pandas as pd
import plotly.express as px
from src.state import init_state

init_state()

st.title("📈 Comparar Rodadas (Dentro x Fora)")

pid = st.session_state.active_project_id
rid = st.session_state.active_round_id
store = st.session_state.store

if not pid:
    st.warning("Selecione um projeto em **📁 Projetos**.")
    st.stop()

rounds = store.list_rounds(pid)
if len(rounds) < 2:
    st.info("Você precisa de pelo menos **2 rodadas** no projeto para comparar.")
    st.stop()

labels = [f"{r['name']} • ({r['round_id']}) • {r.get('competencia','')}" for r in rounds]
rid_by = {lab: r["round_id"] for lab, r in zip(labels, rounds)}

c1, c2 = st.columns(2)
with c1:
    a_lab = st.selectbox("Rodada A", options=labels, index=max(0, len(labels) - 2))
with c2:
    b_lab = st.selectbox("Rodada B", options=labels, index=max(0, len(labels) - 1))

rid_a = rid_by[a_lab]
rid_b = rid_by[b_lab]

outs_a = store.load_outputs(pid, rid_a)
outs_b = store.load_outputs(pid, rid_b)

def _show_section(title: str, df_a: pd.DataFrame | None, df_b: pd.DataFrame | None):
    st.subheader(title)

    if df_a is None or df_b is None:
        st.warning("Faltam outputs nesta rodada. Abra **Resultados** e rode para gerar os resumos.")
        return

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Rodada A**")
        st.dataframe(df_a, use_container_width=True)
        try:
            fig = px.bar(df_a[df_a["Momento"].isin(["Antes","Depois"])], x="Momento", y="Custos")
            st.plotly_chart(fig, use_container_width=True)
        except Exception:
            pass

    with c2:
        st.markdown("**Rodada B**")
        st.dataframe(df_b, use_container_width=True)
        try:
            fig = px.bar(df_b[df_b["Momento"].isin(["Antes","Depois"])], x="Momento", y="Custos")
            st.plotly_chart(fig, use_container_width=True)
        except Exception:
            pass

    # Delta simples
    try:
        a = df_a.set_index("Momento")["Custos"]
        b = df_b.set_index("Momento")["Custos"]
        delta = (b - a).reset_index()
        delta.columns = ["Momento", "Delta_Custos (B - A)"]
        st.markdown("**Diferença (B - A)**")
        st.dataframe(delta, use_container_width=True)
    except Exception:
        pass

_show_section("📌 DENTRO do período (metodologia)", outs_a.get("resumo_dentro"), outs_b.get("resumo_dentro"))
_show_section("📌 FORA do período (auditoria)", outs_a.get("resumo_fora"), outs_b.get("resumo_fora"))
