import streamlit as st
from src.state import init_state
from src.mapping import suggest_mapping, BENEF_CONCEPTS, FICHA_CONCEPTS

init_state()

st.title("🧭 Mapeamento de Colunas")

pid = st.session_state.active_project_id
rid = st.session_state.active_round_id
store = st.session_state.store

if not pid or not rid:
    st.warning("Primeiro selecione **Projeto e Rodada** em **📁 Projetos**.")
    st.stop()

if st.session_state.benef_df is None or st.session_state.ficha_df is None:
    st.warning("Primeiro faça o **Upload** das duas bases (e salve a rodada).")
    st.stop()

benef_cols = list(st.session_state.benef_df.columns)
ficha_cols = list(st.session_state.ficha_df.columns)

st.subheader("Sugestões automáticas (você confirma)")
st.caption("Você pode selecionar **vários identificadores** e escolher qual usar na Configuração.")

col1, col2 = st.columns(2)

def _best_default(options, prefer):
    for p in prefer:
        if p in options:
            return p
    return options[0] if options else None

with col1:
    st.markdown("### Beneficiários")
    sug_b = suggest_mapping(benef_cols, BENEF_CONCEPTS)

    prefer_b = ["CPF_U", "Carteirinha", "ID_PESSOA", "CPF", "ID_USUARIO"]
    default_b = [x for x in prefer_b if x in benef_cols][:2] or benef_cols[:1]
    sel_ids_b = st.multiselect("identifier (pode selecionar mais de um)", options=benef_cols, default=default_b)

    mapping_b = {"identifier": sel_ids_b}

    for concept in ["data_inclusao", "data_inativacao"]:
        opts = ["(não tenho / não usar)"] + [c for c, _ in sug_b.get(concept, [])] + benef_cols
        opts = list(dict.fromkeys(opts))

        if concept == "data_inclusao":
            default = _best_default(opts, ["DATA INCLUSAO", "DATA_INCLUSAO"])
        else:
            default = _best_default(opts, ["DATA INATIVACAO", "DATA_INATIVACAO"])

        idx = opts.index(default) if default in opts else 0
        sel = st.selectbox(f"{concept}", options=opts, index=idx)
        mapping_b[concept] = None if sel == "(não tenho / não usar)" else sel

with col2:
    st.markdown("### Ficha Médica")
    sug_f = suggest_mapping(ficha_cols, FICHA_CONCEPTS)

    prefer_f = ["CPF_U", "ID_USUARIO", "ID_PESSOA_USUARIO", "CPF", "ID_PESSOA"]
    default_f = [x for x in prefer_f if x in ficha_cols][:3] or ficha_cols[:1]
    sel_ids_f = st.multiselect("identifier (pode selecionar mais de um)", options=ficha_cols, default=default_f)

    mapping_f = {"identifier": sel_ids_f}

    prefer_map = {
        "atendimento": ["ATENDIMENTO", "DATA_ATENDIMENTO", "DATA"],
        "custos": ["CUSTOS", "VALOR", "CUSTO"],
        "codigo_servico": ["CODIGO_SERVICO", "COD_SERVICO", "CODIGO"],
        "agrupamento_assistencial": ["AGRUPAMENTO_ASSISTENCIAL_G", "AGRUPAMENTO_ASSISTENCIAL", "AGRUPAMENTO"],
        "chv_internamento": ["CHV_INTERNAMENTO", "INTERNAMENTO", "CHAVE_INTERNAMENTO"],
        "descricao_servico": ["DESCRICAO_SERVICO", "DESCRICAO", "SERVICO"],
    }

    for concept in ["atendimento", "custos", "codigo_servico", "agrupamento_assistencial", "chv_internamento", "descricao_servico"]:
        opts = ["(não tenho / não usar)"] + [c for c, _ in sug_f.get(concept, [])] + ficha_cols
        opts = list(dict.fromkeys(opts))

        default = _best_default(opts, prefer_map.get(concept, []))
        idx = opts.index(default) if default in opts else 0
        sel = st.selectbox(f"{concept}", options=opts, index=idx, key=f"map_f_{concept}")
        mapping_f[concept] = None if sel == "(não tenho / não usar)" else sel

if st.button("Salvar mapeamento"):
    st.session_state.benef_mapping = mapping_b
    st.session_state.ficha_mapping = mapping_f

    store.save_config(
        pid, rid,
        mapping={"benef_mapping": mapping_b, "ficha_mapping": mapping_f},
        analysis_config=None,
        filters=None,
    )
    st.success("Mapeamento salvo na rodada. Próximo passo: **Configuração**.")
