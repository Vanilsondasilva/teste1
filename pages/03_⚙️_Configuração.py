import streamlit as st
import pandas as pd
from src.state import init_state
from src.compute import compute_ultima_competencia_ref, compute_tempo_programa
from src.mapping import apply_mapping

init_state()

st.title("⚙️ Configuração")

if st.session_state.benef_df is None or st.session_state.ficha_df is None:
    st.warning("Primeiro faça o **Upload**.")
    st.stop()
if st.session_state.benef_mapping is None or st.session_state.ficha_mapping is None:
    st.warning("Primeiro faça o **Mapeamento**.")
    st.stop()

st.subheader("1) Última competência disponível (referência para Tempo de Programa)")
last_comp = st.date_input(
    "Informe a **última competência disponível (fechada)** (qualquer dia do mês).",
    value=pd.Timestamp.today().date()
)
ultima_ref = compute_ultima_competencia_ref(pd.Timestamp(last_comp))
st.caption(f"Competência de referência (normalizada): **{ultima_ref.date()}** (sem -1)")

st.subheader("2) Escolha do Identificador (chave de análise)")
benef_ids = st.session_state.benef_mapping.get("identifier", [])
ficha_ids = st.session_state.ficha_mapping.get("identifier", [])

c1, c2 = st.columns(2)
with c1:
    benef_id = st.selectbox("Identificador na Base de Beneficiários", options=benef_ids)
with c2:
    ficha_id = st.selectbox("Identificador na Ficha Médica", options=ficha_ids)

st.caption("Recomendação prática: se existir `CPF_U` nos dois, use `CPF_U`.")

st.subheader("3) Preparar Beneficiários (Tempo de Programa / Grupos por TP)")
if st.button("Calcular Tempo de Programa e Grupos"):
    b_map = {k: v for k, v in st.session_state.benef_mapping.items() if k != "identifier"}
    b = apply_mapping(st.session_state.benef_df, b_map)

    b2 = compute_tempo_programa(b, ultima_ref)

    st.session_state.benef_df = b2
    st.session_state.analysis_config = {
        "ultima_comp_ref": str(ultima_ref.date()),
        "benef_id": benef_id,
        "ficha_id": ficha_id,
    }
    st.success("OK! Beneficiários preparados (Grupo = TP exato). Próximo passo: **Resultados**.")
    st.dataframe(b2.head(30), use_container_width=True)

st.info("Em **Resultados**, o sistema fará o join (Ficha → Beneficiários) usando o identificador escolhido.")
