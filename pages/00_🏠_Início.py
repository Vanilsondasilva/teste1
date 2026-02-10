import streamlit as st
from src.state import init_state

init_state()

st.title("🏠 Início")
st.write(
    "Fluxo sugerido:\n"
    "1) **Upload**\n"
    "2) **Mapeamento**\n"
    "3) **Configuração**\n"
    "4) **Resultados / Grupos / Outliers**\n"
    "5) **Exportar**"
)
