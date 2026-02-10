import streamlit as st
from src.state import init_state
from src.io import read_table

init_state()

st.title("📥 Upload")

pid = st.session_state.active_project_id
rid = st.session_state.active_round_id
store = st.session_state.store

if not pid or not rid:
    st.warning("Primeiro selecione **Projeto e Rodada** em **📁 Projetos**.")
    st.stop()

st.caption(f"Projeto ativo: **{pid}**  |  Rodada ativa: **{rid}**")

# Se já existem inputs em disco, mostra status
if store.has_inputs(pid, rid):
    st.success("✅ Esta rodada já tem bases salvas em disco. Você pode só seguir para Mapeamento/Config/Resultados.")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Recarregar bases salvas para a sessão"):
            inp = store.load_inputs(pid, rid)
            st.session_state.benef_df = inp["benef_df"]
            st.session_state.ficha_df = inp["ficha_df"]
            st.success("Bases recarregadas.")
    with c2:
        if st.button("⚠️ Limpar bases desta rodada (apagar do disco)"):
            paths = store.round_paths(pid, rid)
            for fname in ["beneficiarios.parquet", "ficha.parquet", "inputs_hash.json"]:
                p = paths.inputs / fname
                if p.exists():
                    p.unlink()
            st.session_state.benef_df = None
            st.session_state.ficha_df = None
            st.success("Bases removidas desta rodada. Faça novo upload.")
    st.divider()

col1, col2 = st.columns(2)

with col1:
    st.subheader("Base de Beneficiários")
    f_benef = st.file_uploader("Envie a base de beneficiários (.csv ou .xlsx)", type=["csv", "xlsx", "xls"], key="u_benef")
    if f_benef is not None:
        df = read_table(f_benef)
        st.session_state.benef_df = df
        st.success(f"Carregada: {f_benef.name} • {df.shape[0]} linhas • {df.shape[1]} colunas")
        st.dataframe(df.head(30), use_container_width=True)

with col2:
    st.subheader("Ficha Médica")
    f_ficha = st.file_uploader("Envie a ficha médica (.csv ou .xlsx)", type=["csv", "xlsx", "xls"], key="u_ficha")
    if f_ficha is not None:
        df = read_table(f_ficha)
        st.session_state.ficha_df = df
        st.success(f"Carregada: {f_ficha.name} • {df.shape[0]} linhas • {df.shape[1]} colunas")
        st.dataframe(df.head(30), use_container_width=True)

st.divider()
if st.session_state.benef_df is not None and st.session_state.ficha_df is not None:
    if st.button("💾 Salvar bases desta Rodada (persistir em disco)"):
        store.save_inputs(pid, rid, st.session_state.benef_df, st.session_state.ficha_df)
        st.success("Bases salvas na rodada (parquet). Próximo passo: **Mapeamento**.")
else:
    st.warning("Envie as duas bases para continuar.")
