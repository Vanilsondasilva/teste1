import streamlit as st
from src.state import init_state

init_state()

store = st.session_state.store

st.title("📁 Projetos e Rodadas")
st.caption("Cada **Projeto** pode ter várias **Rodadas** (execuções comparáveis). As bases completas ficam salvas por rodada.")

# --------- Criar projeto ----------
with st.expander("➕ Criar novo Projeto", expanded=False):
    name = st.text_input("Nome do Projeto", value="Ao Seu Lado • Unimed 975")
    unimed = st.text_input("Unimed (opcional)", value="975")
    tags = st.text_input("Tags (opcional, separadas por vírgula)", value="ao_seu_lado, financeiro")
    desc = st.text_area("Descrição (opcional)", value="")
    if st.button("Criar Projeto"):
        pid = store.create_project(
            name=name,
            unimed=unimed,
            tags=[t.strip() for t in tags.split(",") if t.strip()],
            description=desc
        )
        st.success(f"Projeto criado: {pid}")

# --------- Selecionar projeto ----------
projects = store.list_projects()
if not projects:
    st.info("Crie um projeto para começar.")
    st.stop()

proj_labels = [f"{p['name']}  •  ({p['project_id']})" for p in projects]
proj_by_label = {label: p["project_id"] for label, p in zip(proj_labels, projects)}

default_pid = st.session_state.active_project_id or projects[-1]["project_id"]
default_label = next((l for l, pid in proj_by_label.items() if pid == default_pid), proj_labels[-1])

sel_label = st.selectbox("Projeto ativo", options=proj_labels, index=proj_labels.index(default_label))
active_pid = proj_by_label[sel_label]
st.session_state.active_project_id = active_pid

# --------- Rodadas ----------
rounds = store.list_rounds(active_pid)
st.subheader("Rodadas do Projeto")

if rounds:
    round_labels = [f"{r['name']}  •  ({r['round_id']})  •  {r.get('competencia','')}" for r in rounds]
    rid_by_label = {label: r["round_id"] for label, r in zip(round_labels, rounds)}

    default_rid = st.session_state.active_round_id or rounds[-1]["round_id"]
    default_rlabel = next((l for l, rid in rid_by_label.items() if rid == default_rid), round_labels[-1])

    sel_rlabel = st.selectbox("Rodada ativa", options=round_labels, index=round_labels.index(default_rlabel))
    active_rid = rid_by_label[sel_rlabel]
else:
    st.info("Ainda não há rodadas. Crie a primeira abaixo.")
    active_rid = None

# --------- Criar rodada ----------
with st.expander("➕ Criar nova Rodada", expanded=True):
    rname = st.text_input("Nome da Rodada", value="Rodada 1")
    competencia = st.text_input("Competência alvo (ex.: 2025-11)", value="")
    notes = st.text_area("Notas (opcional)", value="")
    copiar = st.checkbox("Copiar Config/Mapping/Filtros de uma rodada anterior", value=False)

    copy_from = None
    if copiar and rounds:
        copy_opts = [f"{r['name']} ({r['round_id']})" for r in rounds]
        sel = st.selectbox("Copiar de", options=copy_opts, index=len(copy_opts)-1)
        copy_from = sel.split("(")[-1].replace(")", "").strip()

    if st.button("Criar Rodada"):
        rid = store.create_round(
            project_id=active_pid,
            name=rname,
            competencia=competencia,
            notes=notes,
            copy_from_round_id=copy_from
        )
        st.success(f"Rodada criada: {rid}")
        active_rid = rid

# --------- Set current ----------
if active_rid:
    if st.button("✅ Definir esta Rodada como ativa"):
        st.session_state.active_round_id = active_rid
        store.set_current(active_pid, active_rid)
        # força re-hidratação
        st.session_state.hydrated_from_disk = False
        st.success("Rodada ativa definida. Vá para Upload/Mapeamento/Config/Resultados.")
else:
    st.warning("Selecione ou crie uma rodada para continuar.")
