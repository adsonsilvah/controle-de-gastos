import io
import os
import importlib
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import database
import analytics

importlib.reload(database)
importlib.reload(analytics)
from parsers import scan_and_ingest_all

# ==========================================================
# CONFIGURAÇÃO DA PÁGINA E ESTILO
# ==========================================================
st.set_page_config(
    page_title="Finanças",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1280px;
    }
    [data-testid="stMetric"] {
        background-color: rgba(128, 128, 128, 0.06);
        border: 1px solid rgba(128, 128, 128, 0.14);
        border-radius: 10px;
        padding: 14px 16px;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.82rem;
        opacity: 0.78;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        border-bottom: 1px solid rgba(128, 128, 128, 0.18);
    }
    .stTabs [data-baseweb="tab"] {
        padding: 8px 16px;
        font-weight: 500;
    }
    hr {
        margin: 1.2rem 0;
        opacity: 0.25;
    }
</style>
""", unsafe_allow_html=True)

ALL_CATEGORIES = [
    "Supermercado & Feira",
    "Alimentação & Restaurante",
    "Transporte & Combustível",
    "E-commerce & Compras",
    "Moradia & Contas",
    "Educação",
    "Lazer & Bem-Estar",
    "Saúde & Farmácia",
    "Casa & Construção",
    "Serviços & Recargas",
    "Impostos & INSS (Folha)",
    "Tarifas & Encargos",
    "Transferência / Fatura",
    "Salário & Proventos",
    "Benefícios (VA / VT)",
    "Rendimentos & Investimentos",
    "Estornos & Devoluções",
    "Outras Receitas",
    "Outros Gastos",
]

COLOR_INCOME = "#0f766e"
COLOR_EXPENSE = "#dc2626"
COLOR_PLAN = "#334155"


def fmt_brl(val: float) -> str:
    return f"R$ {val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def clean_plotly(fig: go.Figure, height: int = 340) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(t=12, b=12, l=8, r=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title=None),
        xaxis=dict(showgrid=False, title=None),
        yaxis=dict(gridcolor="rgba(128,128,128,0.14)", title=None),
    )
    return fig


# ==========================================================
# DADOS
# ==========================================================
database.init_db()


def get_db_mtime() -> float:
    return os.path.getmtime(database.DB_PATH) if os.path.exists(database.DB_PATH) else 0.0


@st.cache_data(ttl=60)
def load_data(mtime: float = 0.0) -> pd.DataFrame:
    raw_data = database.get_all_transactions()
    if not raw_data:
        return pd.DataFrame()
    df = pd.DataFrame(raw_data)
    df["data_dt"] = pd.to_datetime(df["data"])
    df["mes_ano"] = df["data_dt"].dt.strftime("%Y-%m")
    return df


@st.cache_data(ttl=60)
def load_contracheques(mtime: float = 0.0) -> pd.DataFrame:
    rows = database.get_all_contracheques()
    return pd.DataFrame(rows) if rows else pd.DataFrame()


df_all = load_data(get_db_mtime())

# ==========================================================
# BARRA LATERAL MINIMALISTA
# ==========================================================
with st.sidebar:
    st.markdown("### Finanças")

    if not df_all.empty:
        meses_disponiveis = sorted(df_all["mes_ano"].unique(), reverse=True)
        mes_selecionado = st.selectbox("Período", ["Todos"] + list(meses_disponiveis))

        with st.expander("Filtros", expanded=False):
            bancos_disponiveis = sorted(df_all["banco"].unique())
            bancos_selecionados = st.multiselect("Instituição", bancos_disponiveis, default=bancos_disponiveis)

            tipos_conta = sorted(df_all["conta_tipo"].unique())
            tipos_conta_selecionados = st.multiselect("Tipo de conta", tipos_conta, default=tipos_conta)

            ignorar_transferencias = st.checkbox("Ocultar transferências e faturas", value=True)
            incluir_inss_despesas = st.checkbox("Incluir INSS nas despesas", value=True)
    else:
        mes_selecionado = "Todos"
        bancos_selecionados = []
        tipos_conta_selecionados = []
        ignorar_transferencias = True
        incluir_inss_despesas = True

    st.divider()
    if st.button("Sincronizar dados", width="stretch"):
        with st.spinner("Sincronizando..."):
            rep = scan_and_ingest_all("dados")
            st.cache_data.clear()
            st.toast(f"{rep['transacoes_inseridas']} novas transações importadas.")
            st.rerun()

# ==========================================================
# APLICAÇÃO DOS FILTROS
# ==========================================================
df_filtered = df_all.copy()
if not df_filtered.empty:
    if mes_selecionado != "Todos":
        df_filtered = df_filtered[df_filtered["mes_ano"] == mes_selecionado]
    if bancos_selecionados:
        df_filtered = df_filtered[df_filtered["banco"].isin(bancos_selecionados)]
    if tipos_conta_selecionados:
        df_filtered = df_filtered[df_filtered["conta_tipo"].isin(tipos_conta_selecionados)]
    if not incluir_inss_despesas:
        df_filtered = df_filtered[df_filtered["categoria"] != "Impostos & INSS (Folha)"]
    df_calculos = (
        df_filtered[df_filtered["tipo_movimentacao"].isin(["Despesa", "Receita"])]
        if ignorar_transferencias
        else df_filtered.copy()
    )
else:
    df_calculos = pd.DataFrame()

# ==========================================================
# ABAS PRINCIPAIS (5 ABAS DIRETAS)
# ==========================================================
tab_resumo, tab_plan, tab_cartoes, tab_extrato, tab_config = st.tabs([
    "Resumo",
    "Planejamento",
    "Cartões & Fixos",
    "Extrato",
    "Configurações",
])

# ----------------------------------------------------------
# 1. RESUMO
# ----------------------------------------------------------
with tab_resumo:
    if df_filtered.empty:
        st.info("Nenhuma transação encontrada. Use 'Sincronizar dados' na barra lateral.")
    else:
        total_receitas = df_calculos[df_calculos["tipo_movimentacao"] == "Receita"]["valor"].sum()
        total_despesas = df_calculos[df_calculos["tipo_movimentacao"] == "Despesa"]["valor"].sum()
        saldo_liquido = total_receitas - total_despesas
        total_cartoes = df_filtered[
            (df_filtered["conta_tipo"] == "Cartão de Crédito")
            & (df_filtered["tipo_movimentacao"] == "Despesa")
        ]["valor"].sum()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Receitas", fmt_brl(total_receitas))
        c2.metric("Despesas", fmt_brl(total_despesas))
        c3.metric("Saldo", fmt_brl(saldo_liquido))
        c4.metric("Cartões", fmt_brl(total_cartoes))

        st.write("")
        col_left, col_right = st.columns(2)

        with col_left:
            st.markdown("##### Evolução mensal")
            df_mes = df_all[df_all["tipo_movimentacao"].isin(["Despesa", "Receita"])]
            if not incluir_inss_despesas:
                df_mes = df_mes[df_mes["categoria"] != "Impostos & INSS (Folha)"]
            if not df_mes.empty:
                mensal = df_mes.groupby(["mes_ano", "tipo_movimentacao"])["valor"].sum().reset_index()
                fig_mes = px.bar(
                    mensal,
                    x="mes_ano",
                    y="valor",
                    color="tipo_movimentacao",
                    barmode="group",
                    color_discrete_map={"Receita": COLOR_INCOME, "Despesa": COLOR_EXPENSE},
                )
                fig_mes.update_traces(hovertemplate="<b>%{x}</b><br>%{fullData.name}: R$ %{y:,.2f}<extra></extra>")
                st.plotly_chart(clean_plotly(fig_mes), width="stretch")

        with col_right:
            st.markdown("##### Despesas por categoria")
            df_cat = df_calculos[df_calculos["tipo_movimentacao"] == "Despesa"]
            if not df_cat.empty:
                cat_agg = (
                    df_cat.groupby("categoria")["valor"]
                    .sum()
                    .reset_index()
                    .sort_values("valor", ascending=True)
                )
                fig_cat = px.bar(
                    cat_agg,
                    x="valor",
                    y="categoria",
                    orientation="h",
                    color_discrete_sequence=[COLOR_PLAN],
                )
                fig_cat.update_traces(
                    text=cat_agg["valor"].apply(fmt_brl),
                    textposition="outside",
                    hovertemplate="<b>%{y}</b><br>R$ %{x:,.2f}<extra></extra>",
                )
                fig_cat = clean_plotly(fig_cat)
                fig_cat.update_xaxes(showticklabels=False, showgrid=False)
                fig_cat.update_yaxes(showgrid=False)
                st.plotly_chart(fig_cat, width="stretch")
            else:
                st.caption("Sem despesas no período.")

        with st.expander("Detalhamento por banco e categorias"):
            d1, d2 = st.columns(2)
            with d1:
                df_banco = df_calculos[df_calculos["tipo_movimentacao"] == "Despesa"]
                if not df_banco.empty:
                    banco_tbl = (
                        df_banco.groupby("banco")["valor"]
                        .sum()
                        .reset_index()
                        .sort_values("valor", ascending=False)
                        .rename(columns={"banco": "Instituição", "valor": "Total (R$)"})
                    )
                    st.dataframe(
                        banco_tbl.style.format({"Total (R$)": "R$ {:,.2f}"}),
                        hide_index=True,
                        width="stretch",
                    )
            with d2:
                if not df_cat.empty:
                    cat_tbl = (
                        df_cat.groupby("categoria")
                        .agg(Qtd=("valor", "count"), Total=("valor", "sum"))
                        .reset_index()
                        .sort_values("Total", ascending=False)
                    )
                    cat_tbl["%"] = (cat_tbl["Total"] / cat_tbl["Total"].sum() * 100).round(1).astype(str) + "%"
                    st.dataframe(
                        cat_tbl.rename(columns={"categoria": "Categoria", "Total": "Total (R$)"})
                        .style.format({"Total (R$)": "R$ {:,.2f}"}),
                        hide_index=True,
                        width="stretch",
                    )

# ----------------------------------------------------------
# 2. PLANEJAMENTO (PREVISÃO + DIVISÃO DO SALÁRIO)
# ----------------------------------------------------------
with tab_plan:
    sub_plan = st.radio(
        "Modo",
        ["Previsão mensal", "Divisão do salário"],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.write("")

    if sub_plan == "Previsão mensal":
        custom_forecasts = database.get_custom_forecasts()
        custom_fixed = database.get_custom_fixed_expenses()
        df_forecast, fc_info = analytics.build_forecast_and_comparison(
            df_all,
            custom_forecasts=custom_forecasts,
            custom_fixed=custom_fixed,
            include_inss=incluir_inss_despesas,
            contracheques=database.get_all_contracheques(),
            beneficios_mensal=database.get_benefits_monthly_total(),
        )

        if df_forecast.empty:
            st.info("Sem dados suficientes para projeção.")
        else:
            meses_fc = df_forecast["Mês/Ano"].tolist()
            ultimo_fc = fc_info.get("ultimo_mes_dados")
            default_idx = meses_fc.index(ultimo_fc) if ultimo_fc in meses_fc else 0
            mes_foco = st.selectbox("Mês de referência", meses_fc, index=default_idx)
            row_foco = df_forecast[df_forecast["Mês/Ano"] == mes_foco].iloc[0]

            prev_val = float(row_foco["Previsto / Meta Total (R$)"])
            real_val = float(row_foco["Gasto Realizado (R$)"])
            dif_val = float(row_foco["Diferença (Previsto - Realizado)"])

            k1, k2, k3 = st.columns(3)
            k1.metric("Previsto", fmt_brl(prev_val), help=row_foco["Origem da Previsão"])
            k2.metric("Realizado", fmt_brl(real_val))
            k3.metric("Economia" if dif_val >= 0 else "Acima do previsto", fmt_brl(abs(dif_val)))

            st.write("")
            fig_fc = go.Figure()
            fig_fc.add_trace(go.Bar(
                x=df_forecast["Mês/Ano"],
                y=df_forecast["Previsto / Meta Total (R$)"],
                name="Previsto",
                marker_color=COLOR_PLAN,
                hovertemplate="<b>%{x}</b><br>Previsto: R$ %{y:,.2f}<extra></extra>",
            ))
            fig_fc.add_trace(go.Bar(
                x=df_forecast["Mês/Ano"],
                y=df_forecast["Gasto Realizado (R$)"],
                name="Realizado",
                marker_color=COLOR_EXPENSE,
                hovertemplate="<b>%{x}</b><br>Realizado: R$ %{y:,.2f}<extra></extra>",
            ))
            fig_fc.update_layout(barmode="group")
            st.plotly_chart(clean_plotly(fig_fc, height=340), width="stretch")

            with st.expander("Ajustar meta manual"):
                fc1, fc2, fc3 = st.columns(3)
                mes_meta = fc1.selectbox("Mês", meses_fc, index=meses_fc.index(mes_foco), key="meta_mes_sel")
                val_def = float(df_forecast[df_forecast["Mês/Ano"] == mes_meta]["Previsto / Meta Total (R$)"].iloc[0])
                val_meta = fc2.number_input("Valor previsto (R$)", min_value=0.0, value=val_def, step=100.0)
                obs_meta = fc3.text_input("Observação", placeholder="Opcional")
                b1, b2 = st.columns(2)
                if b1.button("Salvar meta", width="stretch"):
                    database.set_custom_forecast(mes_meta, val_meta, obs_meta)
                    st.rerun()
                if b2.button("Restaurar automático", width="stretch"):
                    database.delete_custom_forecast(mes_meta)
                    st.rerun()

            with st.expander("Tabela mensal completa"):
                st.dataframe(
                    df_forecast[[
                        "Mês/Ano",
                        "Previsto / Meta Total (R$)",
                        "Gasto Realizado (R$)",
                        "Diferença (Previsto - Realizado)",
                        "Parcelas de Cartão no Mês (R$)",
                        "Status do Mês",
                    ]].rename(columns={
                        "Mês/Ano": "Mês",
                        "Previsto / Meta Total (R$)": "Previsto",
                        "Gasto Realizado (R$)": "Realizado",
                        "Diferença (Previsto - Realizado)": "Diferença",
                        "Parcelas de Cartão no Mês (R$)": "Parcelas",
                        "Status do Mês": "Status",
                    }).style.format({
                        "Previsto": "R$ {:,.2f}",
                        "Realizado": "R$ {:,.2f}",
                        "Diferença": "R$ {:+,.2f}",
                        "Parcelas": "R$ {:,.2f}",
                    }),
                    hide_index=True,
                    width="stretch",
                )

    else:
        if not df_all.empty:
            cc_m = df_all[df_all["conta_tipo"] == "Conta Corrente"]["mes_ano"]
            min_plan_m = str(cc_m.min()) if not cc_m.empty else ""
            all_m = sorted(df_all["mes_ano"].unique(), reverse=True)
            meses_plan = [m for m in all_m if not min_plan_m or m >= min_plan_m] or all_m
        else:
            meses_plan = [datetime.now().strftime("%Y-%m")]
        default_m = meses_plan[0]

        p1, p2, p3 = st.columns([1, 1, 1])
        mes_plan = p1.selectbox("Mês", meses_plan, index=meses_plan.index(default_m))

        df_cc_plan = load_contracheques(get_db_mtime())
        sal_padrao = float(database.get_config("salario_base_planejamento", "3000.00").replace(",", "."))
        if not df_cc_plan.empty:
            cc_match = df_cc_plan[df_cc_plan["data_pagamento"].str.startswith(mes_plan)]
            if not cc_match.empty:
                sal_padrao = round(float(cc_match["salario_liquido"].sum()), 2)

        renda_base = p2.number_input("Renda base (R$)", min_value=100.0, value=sal_padrao, step=50.0)
        vavt_total = database.get_benefits_monthly_total()
        incluir_va_vt = p3.checkbox(f"Incluir VA/VT (+{fmt_brl(vavt_total)})", value=False, disabled=(vavt_total <= 0))

        renda_efetiva = renda_base + (vavt_total if incluir_va_vt else 0.0)
        regras_div = database.get_income_division()
        df_mes_plan = df_all[df_all["mes_ano"] == mes_plan] if not df_all.empty else pd.DataFrame()

        df_div = analytics.calculate_income_division(
            df_mes_plan,
            renda_base=renda_efetiva,
            division_rules=regras_div,
            ignore_benefits_in_salary_split=(not incluir_va_vt),
        )

        st.write("")
        cols_b = st.columns(len(df_div))
        for i, (_, row_b) in enumerate(df_div.iterrows()):
            ideal = float(row_b["Ideal / Planejado (R$)"])
            real = float(row_b["Realizado no Mês (R$)"])
            pct_uso = min(1.0, real / ideal) if ideal > 0 else 0.0
            with cols_b[i]:
                st.metric(
                    row_b["Grupo de Destino"],
                    fmt_brl(real),
                    delta=f"Meta: {fmt_brl(ideal)}",
                    delta_color="off",
                )
                st.progress(pct_uso)
                st.caption(row_b["Status"])

        st.write("")
        with st.expander("Configurar divisão (% ou R$)"):
            with st.form("form_divisao_renda"):
                novos_valores = []
                for idx, r_div in enumerate(regras_div):
                    cd1, cd2, cd3 = st.columns([2, 1, 1])
                    cd1.markdown(f"**{r_div['grupo']}**")
                    modo_sel = cd2.selectbox(
                        "Modo",
                        ["Percentual (%)", "Valor Fixo (R$)"],
                        index=0 if "Percentual" in r_div["modo"] else 1,
                        key=f"modo_div_{idx}",
                    )
                    val_sel = cd3.number_input(
                        "Valor",
                        min_value=0.0,
                        value=float(r_div["valor_config"]),
                        step=5.0 if "Percentual" in r_div["modo"] else 50.0,
                        key=f"val_div_{idx}",
                    )
                    novos_valores.append((r_div["grupo"], modo_sel, val_sel))

                if st.form_submit_button("Salvar divisão", width="stretch"):
                    for grp_name, m_s, v_s in novos_valores:
                        database.update_income_division(grp_name, m_s, v_s)
                    database.set_config("salario_base_planejamento", f"{renda_base:.2f}")
                    st.rerun()

# ----------------------------------------------------------
# 3. CARTÕES & FIXOS
# ----------------------------------------------------------
with tab_cartoes:
    custom_fixed_list = database.get_custom_fixed_expenses()
    df_fixed_exp = analytics.detect_fixed_expenses(df_all, custom_fixed_list)
    df_installments, _ = analytics.extract_installment_plans(df_all)

    soma_fixos = float(df_fixed_exp["Valor Mensal Fixo (R$)"].sum()) if not df_fixed_exp.empty else 0.0
    parcelas_ativas = (
        df_installments[df_installments["Status"].str.contains("Ativo")]
        if not df_installments.empty
        else pd.DataFrame()
    )
    soma_parcelas = float(parcelas_ativas["Valor da Parcela (R$)"].sum()) if not parcelas_ativas.empty else 0.0
    saldo_parcelas = float(parcelas_ativas["Saldo Restante a Pagar (R$)"].sum()) if not parcelas_ativas.empty else 0.0

    ck1, ck2, ck3 = st.columns(3)
    ck1.metric("Gastos fixos / mês", fmt_brl(soma_fixos))
    ck2.metric("Parcelas ativas / mês", fmt_brl(soma_parcelas))
    ck3.metric("Restante em parcelas", fmt_brl(saldo_parcelas))

    st.write("")
    h1, h2 = st.columns([3, 1])
    h1.markdown("##### Parcelamentos")
    mostrar_quitados = h2.checkbox("Mostrar quitados", value=False)

    df_inst_show = df_installments if mostrar_quitados else parcelas_ativas
    if not df_inst_show.empty:
        st.dataframe(
            df_inst_show[[
                "Compra / Descrição",
                "Cartão",
                "Última Parcela Lida",
                "Valor da Parcela (R$)",
                "Saldo Restante a Pagar (R$)",
                "Término Previsto",
            ]].rename(columns={
                "Compra / Descrição": "Descrição",
                "Última Parcela Lida": "Parcela",
                "Valor da Parcela (R$)": "Valor (R$)",
                "Saldo Restante a Pagar (R$)": "Restante (R$)",
                "Término Previsto": "Término",
            }).style.format({
                "Valor (R$)": "R$ {:,.2f}",
                "Restante (R$)": "R$ {:,.2f}",
            }),
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("Nenhum parcelamento ativo.")

    st.write("")
    st.markdown("##### Assinaturas e gastos fixos")
    if not df_fixed_exp.empty:
        st.dataframe(
            df_fixed_exp[[
                "Nome / Assinatura",
                "Origem / Cartão",
                "Categoria",
                "Valor Mensal Fixo (R$)",
            ]].rename(columns={
                "Nome / Assinatura": "Nome",
                "Origem / Cartão": "Origem",
                "Valor Mensal Fixo (R$)": "Valor / mês (R$)",
            }).style.format({"Valor / mês (R$)": "R$ {:,.2f}"}),
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("Nenhum gasto fixo identificado.")

    with st.expander("Adicionar ou remover gasto fixo"):
        gf1, gf2 = st.columns(2)
        with gf1:
            with st.form("form_novo_fixo"):
                f_nome = st.text_input("Nome", placeholder="Ex: Internet, Spotify")
                f_banco = st.selectbox(
                    "Origem",
                    ["Banco Inter", "Nubank", "Cartão Atacadão", "Banco do Brasil", "Caixa Econômica", "Mercado Pago"],
                )
                f_val = st.number_input("Valor mensal (R$)", min_value=0.0, step=5.0)
                f_cat = st.selectbox("Categoria", ALL_CATEGORIES, index=ALL_CATEGORIES.index("Serviços & Recargas"))
                if st.form_submit_button("Adicionar", width="stretch"):
                    if f_nome.strip() and f_val > 0:
                        database.add_custom_fixed_expense(f_nome.strip(), f_banco, f_val, f_cat)
                        st.rerun()
        with gf2:
            if custom_fixed_list:
                del_opts = {f"{x['nome']} ({fmt_brl(x['valor'])})": x["id"] for x in custom_fixed_list}
                del_sel = st.selectbox("Remover gasto manual", list(del_opts.keys()))
                if st.button("Remover", width="stretch"):
                    database.delete_custom_fixed_expense(del_opts[del_sel])
                    st.rerun()
            else:
                st.caption("Nenhum gasto fixo manual cadastrado.")

# ----------------------------------------------------------
# 4. EXTRATO
# ----------------------------------------------------------
with tab_extrato:
    f1, f2, f3 = st.columns([2, 1, 1])
    busca_texto = f1.text_input("Buscar", placeholder="Descrição ou valor...")
    todas_cats = ["Todas"] + sorted(df_all["categoria"].unique().tolist()) if not df_all.empty else ["Todas"]
    filtro_cat = f2.selectbox("Categoria", todas_cats)
    filtro_tipo = f3.selectbox("Tipo", ["Todos", "Despesa", "Receita", "Transferência / Fatura"])

    df_view = df_filtered.copy()
    if not df_view.empty:
        if busca_texto:
            df_view = df_view[
                df_view["descricao"].str.contains(busca_texto, case=False, na=False)
                | df_view["valor"].astype(str).str.contains(busca_texto, na=False)
            ]
        if filtro_cat != "Todas":
            df_view = df_view[df_view["categoria"] == filtro_cat]
        if filtro_tipo != "Todos":
            df_view = df_view[df_view["tipo_movimentacao"] == filtro_tipo]

    st.caption(f"{len(df_view)} transações")

    show_cols = ["data", "banco", "descricao", "categoria", "tipo_movimentacao", "valor"]
    renamed = {
        "data": "Data",
        "banco": "Origem",
        "descricao": "Descrição",
        "categoria": "Categoria",
        "tipo_movimentacao": "Tipo",
        "valor": "Valor (R$)",
    }

    if not df_view.empty:
        df_export = df_view[show_cols].rename(columns=renamed)
        st.dataframe(
            df_export.style.format({"Valor (R$)": "R$ {:,.2f}"}),
            hide_index=True,
            width="stretch",
            height=460,
        )

        e1, e2, _ = st.columns([1, 1, 3])
        csv_buf = df_export.to_csv(index=False).encode("utf-8")
        e1.download_button(
            "Baixar CSV",
            data=csv_buf,
            file_name=f"extrato_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            width="stretch",
        )
        excel_buf = io.BytesIO()
        with pd.ExcelWriter(excel_buf, engine="openpyxl") as writer:
            df_export.to_excel(writer, index=False, sheet_name="Extrato")
        e2.download_button(
            "Baixar Excel",
            data=excel_buf.getvalue(),
            file_name=f"extrato_{datetime.now().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    else:
        st.caption("Nenhuma transação encontrada para os filtros aplicados.")

    with st.expander("Regras de categorização"):
        r1, r2 = st.columns(2)
        with r1:
            with st.form("form_regra"):
                termo = st.text_input("Palavra-chave", placeholder="Ex: Uber, Mercado Livre")
                cat_esc = st.selectbox("Categoria", ALL_CATEGORIES)
                tipo_esc = st.selectbox("Tipo", ["Despesa", "Receita", "Transferência / Fatura"])
                if st.form_submit_button("Salvar regra", width="stretch"):
                    if termo.strip():
                        database.save_user_rule(termo.strip(), cat_esc, tipo_esc)
                        st.cache_data.clear()
                        st.rerun()
        with r2:
            regras_salvas = database.get_user_rules()
            if regras_salvas:
                st.dataframe(
                    pd.DataFrame([{"Termo": k, "Categoria": v[0], "Tipo": v[1]} for k, v in regras_salvas.items()]),
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.caption("Nenhuma regra manual cadastrada.")

        if not df_all.empty:
            st.divider()
            tx_opts = {
                f"{r['data']} · {r['descricao']} ({fmt_brl(r['valor'])}) [{r['categoria']}]": r["id"]
                for _, r in df_all.head(100).iterrows()
            }
            u1, u2, u3 = st.columns([3, 2, 1])
            tx_sel = u1.selectbox("Alterar uma transação", list(tx_opts.keys()))
            nova_cat = u2.selectbox("Nova categoria", ALL_CATEGORIES, key="select_single_cat")
            u3.write("")
            u3.write("")
            if u3.button("Salvar", width="stretch"):
                database.update_transaction_category(tx_opts[tx_sel], nova_cat)
                st.cache_data.clear()
                st.rerun()

# ----------------------------------------------------------
# 5. CONFIGURAÇÕES (IMPORTAÇÃO, SALÁRIO/VA/VT E SISTEMA)
# ----------------------------------------------------------
with tab_config:
    cfg_left, cfg_right = st.columns(2)

    with cfg_left:
        st.markdown("##### Importar arquivo")
        uploaded_file = st.file_uploader("Extrato, fatura ou contracheque (PDF/CSV)", type=["pdf", "csv"])
        if uploaded_file is not None:
            banco_dest = st.selectbox(
                "Pasta de destino",
                ["inter", "salario", "banco do brasil", "nubank", "atacadao", "caixa", "mercado pago", "boletos", "outro"],
            )
            if st.button("Importar", width="stretch"):
                with st.spinner("Processando..."):
                    target_dir = os.path.join("dados", banco_dest)
                    os.makedirs(target_dir, exist_ok=True)
                    with open(os.path.join(target_dir, uploaded_file.name), "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    scan_and_ingest_all("dados")
                    st.cache_data.clear()
                    st.success("Arquivo importado.")
                    st.rerun()

        st.divider()
        st.markdown("##### Benefícios mensais (VA / VT)")
        va_atual = float(database.get_config("vale_alimentacao_valor", "460.00").replace(",", "."))
        vt_atual = float(database.get_config("vale_transporte_valor", "250.00").replace(",", "."))
        benef_ativo = database.get_config("beneficios_ativos", "1") == "1"

        b1, b2 = st.columns(2)
        novo_va = b1.number_input("Vale-Alimentação (R$)", min_value=0.0, value=va_atual, step=10.0)
        novo_vt = b2.number_input("Vale-Transporte (R$)", min_value=0.0, value=vt_atual, step=10.0)
        novo_ativo = st.checkbox("Lançar automaticamente todo dia 01", value=benef_ativo)
        if st.button("Salvar benefícios"):
            database.set_config("vale_alimentacao_valor", f"{novo_va:.2f}")
            database.set_config("vale_transporte_valor", f"{novo_vt:.2f}")
            database.set_config("beneficios_ativos", "1" if novo_ativo else "0")
            database.reconcile_salaries_and_benefits()
            st.cache_data.clear()
            st.success("Benefícios atualizados.")
            st.rerun()

    with cfg_right:
        st.markdown("##### Contracheques & FGTS")
        df_cc = load_contracheques(get_db_mtime())
        if not df_cc.empty:
            s1, s2 = st.columns(2)
            s1.metric("Líquido acumulado", fmt_brl(df_cc["salario_liquido"].sum()))
            s2.metric("FGTS acumulado", fmt_brl(df_cc["fgts_deposito"].sum()))
            st.dataframe(
                df_cc[["referencia", "salario_bruto", "total_descontos", "salario_liquido", "fgts_deposito"]]
                .rename(columns={
                    "referencia": "Mês",
                    "salario_bruto": "Bruto",
                    "total_descontos": "Descontos",
                    "salario_liquido": "Líquido",
                    "fgts_deposito": "FGTS",
                })
                .style.format({
                    "Bruto": "R$ {:,.2f}",
                    "Descontos": "R$ {:,.2f}",
                    "Líquido": "R$ {:,.2f}",
                    "FGTS": "R$ {:,.2f}",
                }),
                hide_index=True,
                width="stretch",
            )
        else:
            st.caption("Nenhum contracheque importado.")

        st.divider()
        st.markdown("##### Sistema")
        senhas_atuais = database.get_config("pdf_passwords", "")
        nova_senha = st.text_input("Senhas de PDFs (separadas por vírgula)", senhas_atuais)
        sc1, sc2 = st.columns(2)
        if sc1.button("Salvar senhas", width="stretch"):
            database.set_config("pdf_passwords", nova_senha)
            st.success("Senhas salvas.")
        if sc2.button("Reprocessar banco", type="primary", width="stretch"):
            database.clear_all_data()
            with st.spinner("Reprocessando..."):
                scan_and_ingest_all("dados", force_reload=True)
            st.cache_data.clear()
            st.rerun()

    with st.expander("Arquivos processados"):
        conn = database.get_connection()
        c = conn.cursor()
        c.execute("SELECT caminho, status, total_transacoes, processado_em FROM arquivos_processados ORDER BY caminho ASC")
        files_processed = [dict(r) for r in c.fetchall()]
        conn.close()
        if files_processed:
            st.dataframe(
                pd.DataFrame(files_processed).rename(columns={
                    "caminho": "Arquivo",
                    "status": "Status",
                    "total_transacoes": "Transações",
                    "processado_em": "Processado em",
                }),
                hide_index=True,
                width="stretch",
            )
        else:
            st.caption("Nenhum arquivo processado.")
