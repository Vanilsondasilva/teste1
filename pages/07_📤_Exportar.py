import streamlit as st
import pandas as pd
from src.state import init_state

init_state()

st.title("📤 Exportar")

df = st.session_state.consolidated_df
if df is None:
    st.warning("Primeiro rode a análise em **Resultados**.")
    st.stop()

def to_csv_bytes(dataframe: pd.DataFrame) -> bytes:
    return dataframe.to_csv(index=False).encode("utf-8")

st.download_button(
    "Baixar base consolidada (CSV)",
    data=to_csv_bytes(df),
    file_name="base_consolidada.csv",
    mime="text/csv"
)

if st.session_state.outliers_df is not None:
    st.download_button(
        "Baixar outliers (CSV)",
        data=to_csv_bytes(st.session_state.outliers_df),
        file_name="outliers.csv",
        mime="text/csv"
    )
