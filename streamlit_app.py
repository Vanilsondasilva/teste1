import streamlit as st
from src.state import init_state

st.set_page_config(page_title="Ao Seu Lado • Análise Financeira", layout="wide")
init_state()

st.title("Ao Seu Lado • Análise Financeira (sem Excel)")
st.caption("Upload → Mapeamento → Configuração → Resultados → Grupos → Outliers → Exportar")
st.info(
    "Comece em **Upload**.\n\n"
    "O app sugere mapeamento mesmo com nomes variáveis e permite mapear **vários identificadores** "
    "(CPF_U, Carteirinha, ID_USUARIO etc.) para você escolher a chave na Configuração."
)
