import streamlit as st
from src.storage import ProjectStore

KEYS = [
    "benef_df",
    "ficha_df",
    "benef_mapping",
    "ficha_mapping",
    "analysis_config",
    "consolidated_df",
    "outliers_df",
    # contexto persistente
    "active_project_id",
    "active_round_id",
    "current",  # <-- ADICIONADO (compat com páginas que usam current)
    "hydrated_from_disk",
]

def _sync_current():
    """Garante que st.session_state.current exista e esteja alinhado com active_*."""
    pid = st.session_state.get("active_project_id")
    rid = st.session_state.get("active_round_id")
    st.session_state["current"] = {"project_id": pid, "round_id": rid}

def init_state():
    # defaults
    for k in KEYS:
        st.session_state.setdefault(k, None)

    # store singleton na sessão
    if "store" not in st.session_state or st.session_state.store is None:
        st.session_state.store = ProjectStore()

    # 1) Se já existe current na sessão (alguma página pode ter setado), usa ele
    cur_ss = st.session_state.get("current") or {}
    if st.session_state.active_project_id is None and cur_ss.get("project_id"):
        st.session_state.active_project_id = cur_ss.get("project_id")
    if st.session_state.active_round_id is None and cur_ss.get("round_id"):
        st.session_state.active_round_id = cur_ss.get("round_id")

    # 2) Se ainda não tem active_*, tenta carregar do disco
    cur_disk = st.session_state.store.get_current() or {}
    if st.session_state.active_project_id is None and cur_disk.get("project_id"):
        st.session_state.active_project_id = cur_disk["project_id"]
    if st.session_state.active_round_id is None and cur_disk.get("round_id"):
        st.session_state.active_round_id = cur_disk["round_id"]

    # 3) Sempre sincroniza o current
    _sync_current()

    # hidratar só uma vez por sessão
    if not st.session_state.hydrated_from_disk:
        pid = st.session_state.active_project_id
        rid = st.session_state.active_round_id

        if pid and rid:
            # inputs
            if st.session_state.benef_df is None or st.session_state.ficha_df is None:
                inp = st.session_state.store.load_inputs(pid, rid)
                st.session_state.benef_df = inp.get("benef_df")
                st.session_state.ficha_df = inp.get("ficha_df")

            # configs
            cfg = st.session_state.store.load_config(pid, rid) or {}
            mapping = cfg.get("mapping") or {}
            if mapping:
                st.session_state.benef_mapping = mapping.get("benef_mapping")
                st.session_state.ficha_mapping = mapping.get("ficha_mapping")

            if cfg.get("analysis_config") and st.session_state.analysis_config is None:
                st.session_state.analysis_config = cfg["analysis_config"]

            # outputs
            outs = st.session_state.store.load_outputs(pid, rid) or {}
            if st.session_state.consolidated_df is None and outs.get("consolidated_df") is not None:
                st.session_state.consolidated_df = outs["consolidated_df"]
            if st.session_state.outliers_df is None and outs.get("outliers_df") is not None:
                st.session_state.outliers_df = outs["outliers_df"]

        st.session_state.hydrated_from_disk = True

def reset_all():
    for k in KEYS:
        st.session_state[k] = None
    st.session_state.hydrated_from_disk = False
