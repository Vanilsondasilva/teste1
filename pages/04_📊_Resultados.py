import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import json
from datetime import datetime
from pathlib import Path

from src.state import init_state
from src.mapping import apply_mapping
from src.compute import consolidate, compute_momento_mes
from src.metrics import pivot_antes_depois, ensure_numeric_cols
from src.prediction import calculate_linear_trend

init_state()

st.title("📊 Resultados (Antes vs Depois)")

# ---------------------------------------------------------------------
# Contexto: Projeto/Rodada
# ---------------------------------------------------------------------
pid = st.session_state.active_project_id
rid = st.session_state.active_round_id
store = st.session_state.store

if not pid or not rid:
    st.warning("Primeiro selecione **Projeto e Rodada** em **📁 Projetos**.")
    st.stop()

st.caption(f"Projeto ativo: **{pid}**  |  Rodada ativa: **{rid}**")

# ---------------------------------------------------------------------
# Pré-requisitos
# ---------------------------------------------------------------------
if st.session_state.benef_df is None or st.session_state.ficha_df is None:
    st.warning("Primeiro faça o **Upload** (e salve as bases na rodada).")
    st.stop()
if st.session_state.benef_mapping is None or st.session_state.ficha_mapping is None:
    st.warning("Primeiro faça o **Mapeamento**.")
    st.stop()
if st.session_state.analysis_config is None:
    st.warning("Primeiro faça a **Configuração**.")
    st.stop()

cfg = st.session_state.analysis_config
benef_id = cfg["benef_id"]
ficha_id = cfg["ficha_id"]

# ---------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------
def now_iso():
    return datetime.now().isoformat(timespec="seconds")

def series_from_any(df: pd.DataFrame, candidates: list[str]) -> pd.Series:
    for c in candidates:
        if c in df.columns:
            return df[c]
    return pd.Series(dtype="object")

def uniq_sorted(series: pd.Series):
    if series is None or series.dropna().empty:
        return []
    vals = series.dropna().astype(str).unique().tolist()
    return sorted(vals)

# ---------------------------------------------------------------------
# Carregar filtros SALVOS (auditáveis) da rodada
# ---------------------------------------------------------------------
saved_cfg = store.load_config(pid, rid)
saved_filters = saved_cfg.get("filters") or {}
saved_at = saved_filters.get("_saved_at")

# keys de widgets (mantidas estáveis)
k_periodo = "res_periodo_calc"
k_m0 = "res_incluir_momento_zero"
k_slider = "res_momento_range"

# chaves dos multiselects (mantidas estáveis)
k_sel_grupos = "flt_grupos_sel"
k_sel_ativo = "flt_ativo_sel"
k_sel_anos = "flt_anos_sel"
k_sel_agrup = "flt_agrup_sel"

# ---------------------------------------------------------------------
# Consolidação / Momento Mês
# (consolidado pode ser salvo ao rodar; filtros/outputs serão salvos só se você clicar)
# ---------------------------------------------------------------------
if st.session_state.consolidated_df is None:
    st.info("Clique em **Rodar análise** para consolidar e calcular Momento Mês.")
else:
    st.success("Base consolidada já está pronta nesta sessão.")

if st.button("Rodar análise (consolidar + Momento Mês)"):
    b = st.session_state.benef_df

    ficha_map = {k: v for k, v in st.session_state.ficha_mapping.items() if k != "identifier"}
    f = apply_mapping(st.session_state.ficha_df, ficha_map)

    merged = consolidate(b, f, id_col_benef=benef_id, id_col_ficha=ficha_id)

    match_rate = merged["data_inclusao_dt"].notna().mean() if "data_inclusao_dt" in merged.columns else None
    if match_rate is not None:
        st.caption(f"Taxa de match (Ficha → Beneficiários): **{match_rate:.1%}**")

    merged = compute_momento_mes(merged)
    merged = ensure_numeric_cols(merged)

    st.session_state.consolidated_df = merged

    # opcional: salvar consolidado já (isso não “fecha” auditoria; só evita retrabalho)
    store.save_outputs(pid, rid, consolidated_df=merged)

    st.success("Consolidado pronto e salvo (consolidated.parquet).")

df = st.session_state.consolidated_df
if df is None:
    st.stop()

# ---------------------------------------------------------------------
# Helper: multiselect com botões (sem conflito com session_state)
# ---------------------------------------------------------------------
def multiselect_with_all(label: str, options: list, key_prefix: str, sel_key: str):
    if sel_key not in st.session_state:
        st.session_state[sel_key] = options[:]  # default = todos

    b1, b2 = st.columns(2)
    with b1:
        st.button(
            "Selecionar todos",
            key=f"{key_prefix}_btn_all",
            on_click=lambda: st.session_state.__setitem__(sel_key, options[:]),
        )
    with b2:
        st.button(
            "Limpar",
            key=f"{key_prefix}_btn_clear",
            on_click=lambda: st.session_state.__setitem__(sel_key, []),
        )

    sel = st.multiselect(label, options=options, default=st.session_state[sel_key], key=sel_key)
    effective = options if len(sel) == 0 else sel  # vazio = sem filtro => todos
    return effective, sel

# ---------------------------------------------------------------------
# Defaults dos filtros (se existir filtro auditável salvo, usamos como “ponto de partida”)
# Só definimos se o widget ainda não existe na sessão
# ---------------------------------------------------------------------
if k_periodo not in st.session_state and saved_filters.get("periodo_calc"):
    st.session_state[k_periodo] = saved_filters["periodo_calc"]
if k_m0 not in st.session_state and "incluir_momento_zero" in saved_filters:
    st.session_state[k_m0] = bool(saved_filters["incluir_momento_zero"])
if k_slider not in st.session_state and "momento_range" in saved_filters:
    st.session_state[k_slider] = tuple(saved_filters["momento_range"])

# seeds dos multiselects
if k_sel_grupos not in st.session_state and isinstance(saved_filters.get("sel_grupos"), list):
    st.session_state[k_sel_grupos] = saved_filters["sel_grupos"]
if k_sel_ativo not in st.session_state and isinstance(saved_filters.get("sel_ativo"), list):
    st.session_state[k_sel_ativo] = saved_filters["sel_ativo"]
if k_sel_anos not in st.session_state and isinstance(saved_filters.get("sel_anos"), list):
    st.session_state[k_sel_anos] = saved_filters["sel_anos"]
if k_sel_agrup not in st.session_state and isinstance(saved_filters.get("sel_agrup"), list):
    st.session_state[k_sel_agrup] = saved_filters["sel_agrup"]

# ---------------------------------------------------------------------
# FILTROS
# ---------------------------------------------------------------------
st.subheader("Filtros rápidos")

periodo_calc = st.radio(
    "Período para cálculo (metodologia)",
    options=["Dentro do período", "Fora do período", "Ambos (mostrar 2 resumos)"],
    index=0,
    horizontal=True,
    key=k_periodo,
)

incluir_momento_zero = st.checkbox("Incluir Momento 0", value=False, key=k_m0)

c1, c2, c3, c4, c5 = st.columns(5)

with c1:
    grupos = uniq_sorted(series_from_any(df, ["grupos"]))
    sel_grupos_eff, sel_grupos_raw = multiselect_with_all("GRUPOS", grupos, "flt_grupos", k_sel_grupos)

with c2:
    ativo = uniq_sorted(series_from_any(df, ["ativo_programa"]))
    sel_ativo_eff, sel_ativo_raw = multiselect_with_all("ATIVO_PROGRAMA", ativo, "flt_ativo", k_sel_ativo)

with c3:
    anos = uniq_sorted(series_from_any(df, ["ano_entrada_programa"]))
    sel_anos_eff, sel_anos_raw = multiselect_with_all("ANO_ENTRADA_PROGRAMA", anos, "flt_anos", k_sel_anos)

with c4:
    # ✅ AGRUPAMENTO_ASSISTENCIAL com fallback
    # preferimos o campo mapeado (normalizado) e caímos para colunas brutas se necessário
    ag_series = series_from_any(
        df,
        ["agrupamento_assistencial", "AGRUPAMENTO_ASSISTENCIAL_G", "AGRUPAMENTO_ASSISTENCIAL"],
    )
    ag = uniq_sorted(ag_series)

    if len(ag) == 0:
        st.warning("⚠️ Não encontrei a coluna de **Agrupamento Assistencial** na base consolidada. "
                   "Verifique o mapeamento do conceito `agrupamento_assistencial`.")
        sel_agrup_eff, sel_agrup_raw = ([], [])
    else:
        sel_agrup_eff, sel_agrup_raw = multiselect_with_all("AGRUPAMENTO_ASSISTENCIAL", ag, "flt_agrup", k_sel_agrup)

with c5:
    mm = series_from_any(df, ["momento_mes"])
    mn, mx = (-24, 24) if mm.dropna().empty else (int(mm.min()), int(mm.max()))
    if k_slider not in st.session_state:
        st.session_state[k_slider] = (mn, mx)
    sel_range = st.slider(
        "Momento Mês (restrição global)",
        min_value=mn,
        max_value=mx,
        value=st.session_state[k_slider],
        key=k_slider,
    )

# ---------------------------------------------------------------------
# “Rascunho” de filtros (exploratório) + comparação com filtros salvos
# ---------------------------------------------------------------------
draft_filters = {
    "periodo_calc": periodo_calc,
    "incluir_momento_zero": bool(incluir_momento_zero),
    "momento_range": [int(sel_range[0]), int(sel_range[1])],
    "sel_grupos": list(sel_grupos_raw),
    "sel_ativo": list(sel_ativo_raw),
    "sel_anos": list(sel_anos_raw),
    "sel_agrup": list(sel_agrup_raw),
}

# para comparar “igual/diferente”, ignoramos _saved_at
saved_cmp = dict(saved_filters) if isinstance(saved_filters, dict) else {}
saved_cmp.pop("_saved_at", None)

dirty = (draft_filters != saved_cmp)

# Barra de status + ações
a1, a2, a3 = st.columns([1.4, 1.4, 2.2])
with a1:
    if dirty:
        st.warning("Alterações **não salvas** (exploratório)")
    else:
        st.success("Filtros **auditáveis** (salvos)")

with a2:
    if saved_at:
        st.caption(f"Último save: {saved_at}")
    else:
        st.caption("Nenhum filtro auditável salvo ainda.")

with a3:
    if st.button("💾 Salvar versão auditável da rodada (filtros + outputs)"):
        # marca save
        to_save = dict(draft_filters)
        to_save["_saved_at"] = now_iso()

        # salvar filtros auditáveis
        store.save_config(pid, rid, mapping=None, analysis_config=None, filters=to_save)

        st.success("Filtros salvos como auditáveis. Agora vou salvar também os outputs desta rodada.")
        st.session_state["_force_saved_msg"] = True

    if st.button("↩️ Reverter para filtros salvos"):
        # limpa keys dos widgets para recarregar do saved_filters
        for k in [k_periodo, k_m0, k_slider, k_sel_grupos, k_sel_ativo, k_sel_anos, k_sel_agrup]:
            if k in st.session_state:
                del st.session_state[k]
        st.rerun()

# ---------------------------------------------------------------------
# APLICA FILTROS BASE
# ---------------------------------------------------------------------
filt = df.copy()

# Mantém só elegíveis
if "tempo_programa_status" in filt.columns:
    filt = filt[filt["tempo_programa_status"] == "OK"]

if "grupos" in filt.columns and len(sel_grupos_eff) > 0:
    filt = filt[filt["grupos"].isin(sel_grupos_eff)]
if "ativo_programa" in filt.columns and len(sel_ativo_eff) > 0:
    filt = filt[filt["ativo_programa"].isin(sel_ativo_eff)]
if "ano_entrada_programa" in filt.columns and len(sel_anos_eff) > 0:
    filt = filt[filt["ano_entrada_programa"].isin(sel_anos_eff)]

# Agrupamento: aplica se achamos opções
if len(sel_agrup_eff) > 0 and len(ag) > 0:
    # aplica no campo que existir
    if "agrupamento_assistencial" in filt.columns:
        filt = filt[filt["agrupamento_assistencial"].astype(str).isin(sel_agrup_eff)]
    elif "AGRUPAMENTO_ASSISTENCIAL_G" in filt.columns:
        filt = filt[filt["AGRUPAMENTO_ASSISTENCIAL_G"].astype(str).isin(sel_agrup_eff)]
    elif "AGRUPAMENTO_ASSISTENCIAL" in filt.columns:
        filt = filt[filt["AGRUPAMENTO_ASSISTENCIAL"].astype(str).isin(sel_agrup_eff)]

# Restrição global adicional
if "momento_mes" in filt.columns:
    mmv = filt["momento_mes"].fillna(0)
    filt = filt[(mmv >= sel_range[0]) & (mmv <= sel_range[1])]

# ---------------------------------------------------------------------
# DENTRO / FORA do período por TP (metodologia)
# ---------------------------------------------------------------------
def apply_period_mask(df_in: pd.DataFrame, mode: str) -> pd.DataFrame:
    df2 = df_in.copy()

    if "tempo_programa" not in df2.columns or "momento_mes" not in df2.columns:
        return df2

    mmv = df2["momento_mes"].fillna(0).astype(int)
    tpv = df2["tempo_programa"].fillna(0).astype(int)

    inside = (mmv.abs() <= tpv)
    if not incluir_momento_zero:
        inside = inside & (mmv != 0)

    if mode == "Dentro do período":
        return df2[inside]
    if mode == "Fora do período":
        return df2[~inside]
    return df2  # Ambos

base_total_users = (
    st.session_state.benef_df[benef_id].astype(str).nunique()
    if benef_id in st.session_state.benef_df.columns
    else None
)

def render_summary(title: str, df_block: pd.DataFrame):
    st.subheader(title)
    res = pivot_antes_depois(df_block, base_total_users=base_total_users, id_col="__id__")
    st.dataframe(res, use_container_width=True)

    try:
        chart_df = res[res["Momento"].isin(["Antes", "Depois"])].copy()
        fig = px.bar(chart_df, x="Momento", y="Custos")
        st.plotly_chart(fig, use_container_width=True)
    except Exception:
        pass

    return res

# ---------------------------------------------------------------------
# RESULTADOS (sempre calculamos dentro/fora para a tela, mas só salvamos outputs quando você clicar)
# ---------------------------------------------------------------------
inside_df = apply_period_mask(filt, "Dentro do período")
outside_df = apply_period_mask(filt, "Fora do período")

# Render conforme seleção
if periodo_calc == "Ambos (mostrar 2 resumos)":
    render_summary("Resumo (DENTRO do período da metodologia)", inside_df)
    render_summary("Resumo (FORA do período — fora da metodologia)", outside_df)

    st.subheader("Amostra (DENTRO)")
    st.dataframe(inside_df.head(200), use_container_width=True)

    st.subheader("Amostra (FORA)")
    st.dataframe(outside_df.head(200), use_container_width=True)

    view_df = inside_df
else:
    view_df = inside_df if periodo_calc == "Dentro do período" else outside_df
    render_summary("Resumo Antes vs Depois", view_df)

    st.subheader("Amostra da base consolidada")
    st.dataframe(view_df.head(200), use_container_width=True)

# ---------------------------------------------------------------------
# Tendência / Previsão (sempre baseada em DENTRO)
# ---------------------------------------------------------------------
st.divider()
st.subheader("🔮 Tendência e Previsão de Custos (base: DENTRO do período)")

trend_stats = calculate_linear_trend(inside_df)

if trend_stats:
    c1, c2 = st.columns([1, 2])

    with c1:
        # Mostra sempre a previsão ajustada (não-negativa)
        st.metric("Previsão Próximo Mês (ajustada)", f"R$ {trend_stats['prediction']:,.2f}")

        # Se clampou, explicita o bruto
        if trend_stats.get("was_clamped"):
            st.warning(
                f"A regressão estimou **valor negativo** para o próximo mês "
                f"(Previsão bruta: R$ {trend_stats['prediction_raw']:,.2f}). "
                f"Por regra de negócio, o app limita o custo previsto a **R$ 0,00**."
            )
        else:
            st.caption(f"Previsão bruta: R$ {trend_stats['prediction_raw']:,.2f}")

        st.write(f"**Tendência:** {'📈 Aumento' if trend_stats['slope'] > 0 else '📉 Queda'}")
        st.caption(f"Variação de R$ {trend_stats['slope']:,.2f} por mês.")

    with c2:
        with st.expander("📝 Memória de Cálculo (Auditável)"):
            st.markdown(f"""
            - **Número de meses analisados (n):** {trend_stats['n']}
            - **Soma dos Meses (Σx):** {trend_stats['sum_x']:.0f}
            - **Soma dos Custos (Σy):** {trend_stats['sum_y']:,.2f}
            - **Equação da Reta:** `{trend_stats['formula']}`
            - **Próximo mês (x):** {trend_stats['next_month']}
            - **Previsão bruta (y):** R$ {trend_stats['prediction_raw']:,.2f}
            - **Previsão ajustada (não-negativa):** R$ {trend_stats['prediction']:,.2f}
            """)

            # tabela mensal usada na regressão
            mt = trend_stats.get("monthly_table", [])
            if mt:
                st.markdown("**Tabela usada na regressão (Custos por mês)**")
                st.dataframe(pd.DataFrame(mt), use_container_width=True)

    # Gráfico: série real + reta de tendência (usando intercept/slope)
    if "custos_num" in inside_df.columns and "momento_mes" in inside_df.columns:
        monthly_data = (
            inside_df[inside_df["momento_mes"] > 0]
            .groupby("momento_mes")["custos_num"]
            .sum()
            .reset_index()
        )

        if not monthly_data.empty:
            fig_trend = go.Figure()
            fig_trend.add_trace(
                go.Scatter(
                    x=monthly_data["momento_mes"],
                    y=monthly_data["custos_num"],
                    name="Real",
                    mode="markers+lines",
                )
            )

            x_min = int(monthly_data["momento_mes"].min())
            x_max = int(trend_stats["next_month"])
            x_range = np.array([x_min, x_max], dtype=float)
            y_trend = (trend_stats["slope"] * x_range) + trend_stats["intercept"]

            fig_trend.add_trace(
                go.Scatter(
                    x=x_range,
                    y=y_trend,
                    name="Tendência",
                    line=dict(dash="dash", color="red"),
                )
            )

            st.plotly_chart(fig_trend, use_container_width=True)

else:
    st.info("Dados insuficientes para calcular tendência (mínimo 2 meses pós-entrada dentro do período).")

# ---------------------------------------------------------------------
# Se você clicou para salvar auditável, agora salvamos os outputs também
# (isso vira a “versão oficial” daquela rodada e alimenta o Comparar Rodadas)
# ---------------------------------------------------------------------
if st.session_state.get("_force_saved_msg"):
    res_dentro = pivot_antes_depois(inside_df, base_total_users=base_total_users, id_col="__id__")
    res_fora = pivot_antes_depois(outside_df, base_total_users=base_total_users, id_col="__id__")

    store.save_outputs(
        pid,
        rid,
        consolidated_df=st.session_state.consolidated_df,
        resumo_dentro=res_dentro,
        resumo_fora=res_fora,
        trend_json=trend_stats if trend_stats else None,
    )
    st.success("✅ Outputs salvos na rodada (resumo_dentro, resumo_fora, trend). Agora o **Comparar Rodadas** funciona com esta versão auditável.")
    st.session_state["_force_saved_msg"] = False
