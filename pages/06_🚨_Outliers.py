import streamlit as st
import pandas as pd
from src.state import init_state
from src.outliers import detect_outliers_user_cost, explain_outlier

init_state()

st.title("🚨 Outliers (quem são e por quê)")

df = st.session_state.consolidated_df
if df is None:
    st.warning("Primeiro rode a análise em **Resultados**.")
    st.stop()

method = st.selectbox("Método", options=["iqr", "mad"], index=0)
k = st.slider("Sensibilidade (k)", min_value=1.0, max_value=5.0, value=1.5, step=0.1)

out = detect_outliers_user_cost(df, method=method, k=k)
st.session_state.outliers_df = out

st.subheader("Lista de outliers (custo total por beneficiário)")
st.dataframe(out.head(300), use_container_width=True)

only = out[out["is_outlier"] == True].copy()
if only.empty:
    st.info("Nenhum outlier detectado com os parâmetros atuais.")
    st.stop()

options = (
    only["__id__"]
    .dropna()
    .astype(str)
    .drop_duplicates()
    .tolist()
)

st.subheader("Explicação do outlier selecionado")
user_id = st.selectbox("Selecione um outlier", options=options, key="outlier_user_select")

exp = explain_outlier(df, user_id)
if not exp:
    st.warning("Não foi possível gerar explicação.")
    st.stop()

tab1, tab2, tab3, tab4 = st.tabs(
    ["Top itens (linhas)", "Por Agrupamento", "Por Serviço", "Por Internamento"]
)

def _df_to_csv_bytes(dfx: pd.DataFrame) -> bytes:
    return dfx.to_csv(index=False).encode("utf-8")

with tab1:
    st.markdown("**Top itens de custo (linhas)**")

    top_itens = exp.get("top_itens")
    if isinstance(top_itens, pd.DataFrame) and not top_itens.empty:
        # ✅ Evita o grid interativo do Streamlit (fonte do clientWidth null)
        view = top_itens.copy()

        # Garantir que tudo seja serializável/estável para render
        for c in view.columns:
            if pd.api.types.is_datetime64_any_dtype(view[c]):
                view[c] = view[c].dt.strftime("%d/%m/%Y")
        view = view.fillna("")

        # Tabela estática (muito mais estável)
        st.table(view)

        st.download_button(
            "Baixar Top itens (CSV)",
            data=_df_to_csv_bytes(top_itens),
            file_name=f"outlier_{user_id}_top_itens.csv",
            mime="text/csv"
        )
    else:
        st.info("Sem dados para exibir.")

with tab2:
    st.markdown("**Top por Agrupamento Assistencial**")
    t = exp.get("top_agrupamento")
    if isinstance(t, pd.DataFrame) and not t.empty:
        st.dataframe(t, use_container_width=True)
    else:
        st.info("Sem coluna de agrupamento assistencial (ou sem dados).")

with tab3:
    st.markdown("**Top por Serviço**")
    t = exp.get("top_servico")
    if isinstance(t, pd.DataFrame) and not t.empty:
        st.dataframe(t, use_container_width=True)
    else:
        st.info("Sem coluna de serviço (ou sem dados).")

with tab4:
    st.markdown("**Top por Internamento**")
    t = exp.get("top_internamento")
    if isinstance(t, pd.DataFrame) and not t.empty:
        st.dataframe(t, use_container_width=True)
    else:
        st.info("Sem coluna de internamento (ou sem dados).")
