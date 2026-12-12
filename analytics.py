import re
import calendar
from datetime import date, timedelta
import pandas as pd
from typing import List, Dict, Tuple, Optional

def add_months(ym: str, n: int) -> str:
    year, month = map(int, ym.split("-"))
    total = year * 12 + (month - 1) + n
    return f"{total // 12:04d}-{(total % 12) + 1:02d}"

def detect_fixed_expenses(df_all: pd.DataFrame, custom_fixed: List[Dict] = None) -> pd.DataFrame:
    """
    Identifica gastos fixos mensais (assinaturas, mensalidades, tarifas de pacote e descontos fixos)
    nos cartões de crédito, conta corrente e folha, além dos cadastrados manualmente pelo usuário.
    """
    fixed_items = []
    seen_names = set()

    # 1. Adiciona gastos fixos cadastrados manualmente pelo usuário
    if custom_fixed:
        for item in custom_fixed:
            nome_key = item["nome"].lower().strip()
            seen_names.add(nome_key)
            fixed_items.append({
                "Nome / Assinatura": item["nome"],
                "Origem / Cartão": item["banco"],
                "Categoria": item["categoria"],
                "Valor Mensal Fixo (R$)": float(item["valor"]),
                "Tipo de Recorrência": "Cadastrado pelo Usuário",
                "Frequência Detectada": "Mensal Fixo"
            })

    if df_all.empty:
        return pd.DataFrame(fixed_items)

    desp = df_all[df_all["tipo_movimentacao"] == "Despesa"].copy()

    # 2. Assinaturas / Mensalidades / Tarifas conhecidas nos dados
    known_patterns = [
        (r"vivo\s*(?:easy|lite)", "Vivo Easy (Plano Móvel)", "Assinatura Mensal no Cartão"),
        (r"tec\s*concursos", "Tec Concursos (Assinatura Estudos)", "Assinatura Mensal no Cartão"),
        (r"ifood\s*club", "iFood Club (Clube de Descontos)", "Assinatura Mensal no Cartão"),
        (r"wellhub", "Wellhub (Plano Cartão Inter)", "Assinatura Mensal no Cartão"),
        (r"spotify", "Spotify (Assinatura Música)", "Assinatura Mensal no Cartão"),
        (r"dl\*google", "Google (Assinatura no Cartão Inter)", "Assinatura Mensal no Cartão"),
        (r"google one", "Google One (Armazenamento em Nuvem)", "Assinatura Mensal no Cartão"),
        (r"anuidade diferenciada", "Anuidade Diferenciada Cartão Atacadão", "Mensalidade / Anuidade de Cartão"),
        (r"gympass", "Gympass / Wellhub (Desconto em Folha)", "Mensalidade em Folha / Benefício"),
        (r"tarifa pacote de servi", "Tarifa Pacote de Serviços BB", "Tarifa Bancária Mensal Fixa"),
        (r"netflix", "Netflix", "Assinatura Mensal no Cartão"),
        (r"amazon prime|prime video", "Amazon Prime", "Assinatura Mensal no Cartão"),
        (r"youtube", "YouTube Premium", "Assinatura Mensal no Cartão"),
    ]

    for pat, label, tipo_rec in known_patterns:
        if label.lower() in seen_names:
            continue
        matches = desp[desp["descricao"].str.contains(pat, case=False, na=False, regex=True)]
        if not matches.empty:
            latest = matches.sort_values("data", ascending=False).iloc[0]
            meses_count = matches["mes_ano"].nunique()
            seen_names.add(label.lower())
            fixed_items.append({
                "Nome / Assinatura": label,
                "Origem / Cartão": latest["banco"],
                "Categoria": latest["categoria"],
                "Valor Mensal Fixo (R$)": float(latest["valor"]),
                "Tipo de Recorrência": tipo_rec,
                "Frequência Detectada": f"{meses_count} mês(es) registrado(s)"
            })

    # 3. Detecção automática de valores idênticos em múltiplos meses no Cartão de Crédito (sem ser parcelamento)
    cards_no_parc = desp[
        (desp["conta_tipo"] == "Cartão de Crédito") &
        (~desp["descricao"].str.contains(r"\d+/\d+", regex=True))
    ]
    if not cards_no_parc.empty:
        grouped = cards_no_parc.groupby(["descricao", "banco", "categoria", "valor"])["mes_ano"].nunique().reset_index()
        recurring = grouped[grouped["mes_ano"] >= 2]
        for _, r in recurring.iterrows():
            desc_lower = r["descricao"].lower()
            if any(k in desc_lower for k in seen_names) or any(re.search(p[0], desc_lower) for p in known_patterns):
                continue
            seen_names.add(desc_lower)
            fixed_items.append({
                "Nome / Assinatura": r["descricao"],
                "Origem / Cartão": r["banco"],
                "Categoria": r["categoria"],
                "Valor Mensal Fixo (R$)": float(r["valor"]),
                "Tipo de Recorrência": "Valor Idêntico Recorrente no Cartão",
                "Frequência Detectada": f"{r['mes_ano']} meses seguidos"
            })

    return pd.DataFrame(fixed_items)


def extract_installment_plans(df_all: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, float]]:
    """
    Identifica todas as compras parceladas nos cartões de crédito (ex: 'Parcela 1/4', '- 2/3', '- 6/12'),
    calcula quantas parcelas faltam e projeta o impacto exato nos meses futuros.
    Retorna:
      - DataFrame com o resumo de cada parcelamento
      - Dicionário { 'YYYY-MM': soma_das_parcelas_naquele_mes }
    """
    if df_all.empty:
        return pd.DataFrame(), {}

    desp = df_all[
        (df_all["tipo_movimentacao"] == "Despesa") &
        (df_all["conta_tipo"] == "Cartão de Crédito")
    ].copy()

    if desp.empty:
        return pd.DataFrame(), {}

    # Captura padrões "Parcela X/Y" ou "- X/Y"
    parc_regex = re.compile(r"(?:-?\s*Parcela\s+|-+\s*)(\d+)/(\d+)\s*$", re.IGNORECASE)

    plans = {}
    monthly_committed = {}

    for _, row in desp.sort_values("data").iterrows():
        desc = row["descricao"].strip()
        m = parc_regex.search(desc)
        if not m:
            continue

        p_atual = int(m.group(1))
        p_total = int(m.group(2))
        base_name = parc_regex.sub("", desc).strip(" -")
        banco = row["banco"]
        valor = float(row["valor"])
        mes_ano = row["mes_ano"]

        # Registra a parcela já existente no próprio mês em que ocorreu
        monthly_committed[mes_ano] = monthly_committed.get(mes_ano, 0.0) + valor

        plan_key = f"{banco}|{base_name.lower()}|{p_total}"
        if plan_key not in plans or p_atual >= plans[plan_key]["p_atual"]:
            plans[plan_key] = {
                "Compra / Descrição": base_name,
                "Cartão": banco,
                "Categoria": row["categoria"],
                "Valor da Parcela (R$)": valor,
                "p_atual": p_atual,
                "p_total": p_total,
                "Última Parcela Lida": f"{p_atual}/{p_total}",
                "Mês da Última Leitura": mes_ano,
                "Parcelas Restantes": max(0, p_total - p_atual),
                "Saldo Restante a Pagar (R$)": round(max(0, p_total - p_atual) * valor, 2),
                "Status": "Ativo (Em Andamento)" if p_atual < p_total else "Quitado / Finalizado"
            }

    # Projeta as parcelas restantes nos meses seguintes ao último mês lido
    for plan in plans.values():
        restantes = plan["Parcelas Restantes"]
        ultimo_mes = plan["Mês da Última Leitura"]
        valor = plan["Valor da Parcela (R$)"]
        if restantes > 0:
            mes_fim = add_months(ultimo_mes, restantes)
            plan["Término Previsto"] = mes_fim
            for step in range(1, restantes + 1):
                m_fut = add_months(ultimo_mes, step)
                monthly_committed[m_fut] = monthly_committed.get(m_fut, 0.0) + valor
        else:
            plan["Término Previsto"] = f"{ultimo_mes} (Concluído)"

    df_plans = pd.DataFrame(list(plans.values()))
    if not df_plans.empty:
        df_plans = df_plans.drop(columns=["p_atual", "p_total"]).sort_values(
            by=["Status", "Valor da Parcela (R$)"], ascending=[True, False]
        )

    return df_plans, monthly_committed


def build_forecast_and_comparison(
    df_all: pd.DataFrame,
    custom_forecasts: Dict[str, Tuple[float, str]] = None,
    custom_fixed: List[Dict] = None,
    include_inss: bool = True,
    contracheques: Optional[List[Dict]] = None,
    beneficios_mensal: Optional[float] = None,
) -> Tuple[pd.DataFrame, Dict]:
    """
    Constrói a tabela completa de Previsão de Gastos e o comparativo 'Previsto vs Realizado'
    para os meses históricos/atuais e para os próximos 6 meses futuros.
    """
    custom_forecasts = custom_forecasts or {}
    df_fixed = detect_fixed_expenses(df_all, custom_fixed)
    df_plans, monthly_installments = extract_installment_plans(df_all)

    # Soma dos gastos fixos mensais contínuos (excluindo Anuidade Atacadão que já está nas parcelas 6/12)
    soma_assinaturas_fixas = 0.0
    if not df_fixed.empty:
        for _, r in df_fixed.iterrows():
            if "anuidade diferenciada" not in r["Nome / Assinatura"].lower():
                soma_assinaturas_fixas += float(r["Valor Mensal Fixo (R$)"])

    if df_all.empty:
        return pd.DataFrame(), {}

    desp = df_all[df_all["tipo_movimentacao"] == "Despesa"].copy()
    if not include_inss:
        desp = desp[desp["categoria"] != "Impostos & INSS (Folha)"]

    # Determina dinamicamente o primeiro mês completo (início de conta corrente) e meses fechados
    cc_df = df_all[df_all["conta_tipo"] == "Conta Corrente"] if "conta_tipo" in df_all.columns else pd.DataFrame()
    if not cc_df.empty:
        primeiro_mes_completo = str(cc_df["mes_ano"].min())
    elif not desp.empty:
        primeiro_mes_completo = str(desp["mes_ano"].min())
    else:
        primeiro_mes_completo = str(df_all["mes_ano"].min())

    meses_existentes = sorted([m for m in desp["mes_ano"].unique() if m >= primeiro_mes_completo]) if not desp.empty else []
    ultimo_mes_dados = meses_existentes[-1] if meses_existentes else date.today().strftime("%Y-%m")

    meses_fechados = [m for m in meses_existentes if m < ultimo_mes_dados]
    cur_ym = date.today().strftime("%Y-%m")
    if ultimo_mes_dados in meses_existentes and ultimo_mes_dados < cur_ym:
        df_last_m = df_all[
            (df_all["mes_ano"] == ultimo_mes_dados)
            & (df_all["arquivo_origem"] != "SISTEMA_BENEFICIOS_FIXOS")
        ]
        max_day = 0
        for raw_d in df_last_m["data"].tolist():
            try:
                max_day = max(max_day, int(str(raw_d)[8:10]))
            except (ValueError, IndexError):
                continue
        if max_day >= 25:
            meses_fechados.append(ultimo_mes_dados)

    meses_fechados = meses_fechados[-6:]
    if not meses_fechados:
        meses_fechados = list(meses_existentes)

    desp_fechados = desp[desp["mes_ano"].isin(meses_fechados)]

    # Despesas variáveis = Total dos meses fechados menos parcelas de cartão, benefícios fixos e INSS
    if not desp_fechados.empty:
        var_mask = (
            (desp_fechados["arquivo_origem"] != "SISTEMA_BENEFICIOS_FIXOS") &
            (desp_fechados["categoria"] != "Impostos & INSS (Folha)") &
            (~desp_fechados["descricao"].str.contains(r"\d+/\d+", regex=True))
        )
        var_rows = desp_fechados[var_mask]
        if not var_rows.empty:
            media_variavel = var_rows.groupby("mes_ano")["valor"].sum().mean()
            media_variavel = 0.0 if pd.isna(media_variavel) else float(media_variavel)
        else:
            media_variavel = 0.0
    else:
        media_variavel = 0.0

    # Benefícios mensais fixos (VA + VT)
    if beneficios_mensal is not None:
        benef_mensal = round(max(0.0, float(beneficios_mensal)), 2)
    else:
        benef_series = desp[desp["arquivo_origem"] == "SISTEMA_BENEFICIOS_FIXOS"].groupby("mes_ano")["valor"].sum()
        benef_mensal = float(benef_series.median()) if not benef_series.empty else 0.0
        if pd.isna(benef_mensal):
            benef_mensal = 0.0

    # INSS médio em folha (média dos últimos 3 contracheques mensais, ignorando 13º salário)
    if not include_inss:
        inss_mensal = 0.0
    else:
        inss_vals = []
        if contracheques:
            cc_sorted = sorted(contracheques, key=lambda c: str(c.get("data_pagamento", "")), reverse=True)
            inss_vals = [
                float(c["inss_desconto"])
                for c in cc_sorted
                if float(c.get("inss_desconto") or 0) > 0
                and not any(k in str(c.get("referencia", "")).lower() for k in ("13º", "13o", "13sal"))
            ][:3]
        if inss_vals:
            inss_mensal = round(sum(inss_vals) / len(inss_vals), 2)
        else:
            inss_df = df_all[
                (df_all["tipo_movimentacao"] == "Despesa")
                & (df_all["categoria"] == "Impostos & INSS (Folha)")
                & (~df_all["descricao"].str.contains(r"13º|13sal", case=False, na=False, regex=True))
            ]
            if not inss_df.empty:
                by_m = inss_df.groupby("mes_ano")["valor"].sum().sort_index(ascending=False).head(3)
                inss_mensal = round(float(by_m.mean()), 2) if not by_m.empty else 0.0
            else:
                inss_mensal = 0.0

    # Lista de meses: do primeiro mês completo até 6 meses à frente do último mês com lançamento
    meses_futuros = [add_months(ultimo_mes_dados, i) for i in range(1, 7)]
    todos_meses = sorted(list(set(meses_existentes + meses_futuros)))

    realizado_por_mes = desp.groupby("mes_ano")["valor"].sum().to_dict()

    rows = []
    for m in todos_meses:
        parcelas_mes = round(monthly_installments.get(m, 0.0), 2)
        fixos_base = round(soma_assinaturas_fixas + benef_mensal + inss_mensal, 2)
        estimativa_var = round(media_variavel, 2)
        previsto_auto = round(fixos_base + parcelas_mes + estimativa_var, 2)

        if m in custom_forecasts:
            previsto_final = round(float(custom_forecasts[m][0]), 2)
            origem_prev = f"Meta Manual ({custom_forecasts[m][1]})" if custom_forecasts[m][1] else "Meta Manual Definida"
        else:
            previsto_final = previsto_auto
            origem_prev = "Projeção Automática"

        realizado = round(realizado_por_mes.get(m, 0.0), 2)
        diferenca = round(previsto_final - realizado, 2)

        if m > ultimo_mes_dados and realizado == 0:
            status = "⏳ Mês Futuro (Apenas Previsão)"
        elif m == ultimo_mes_dados:
            if diferenca >= 0:
                status = f"🟢 Em Andamento (Restam R$ {diferenca:,.2f} da previsão)"
            else:
                status = f"🔴 Acima do Previsto em R$ {abs(diferenca):,.2f}"
        else:
            if diferenca >= 0:
                status = f"✅ Economizou R$ {diferenca:,.2f} vs Previsto"
            else:
                status = f"⚠️ Gastou R$ {abs(diferenca):,.2f} acima do Previsto"

        rows.append({
            "Mês/Ano": m,
            "Fixos + VA/VT + Folha (R$)": fixos_base,
            "Parcelas de Cartão no Mês (R$)": parcelas_mes,
            "Estimativa Variável (R$)": estimativa_var,
            "Previsto / Meta Total (R$)": previsto_final,
            "Gasto Realizado (R$)": realizado,
            "Diferença (Previsto - Realizado)": diferenca,
            "Origem da Previsão": origem_prev,
            "Status do Mês": status
        })

    summary_info = {
        "soma_assinaturas_fixas": round(soma_assinaturas_fixas, 2),
        "benef_mensal": round(benef_mensal, 2),
        "inss_mensal": round(inss_mensal, 2),
        "media_variavel": round(media_variavel, 2),
        "ultimo_mes_dados": ultimo_mes_dados,
        "meses_base_media": meses_fechados,
    }

    return pd.DataFrame(rows), summary_info


def calculate_income_division(
    df_month: pd.DataFrame,
    renda_base: float,
    division_rules: List[Dict],
    ignore_benefits_in_salary_split: bool = True
) -> pd.DataFrame:
    """
    Calcula a divisão planejada da renda (Salário Líquido ou Renda do Mês) vs o que foi
    efetivamente gasto em cada grupo no mês selecionado, aceitando regras em % ou Valor Fixo (R$).
    """
    if not df_month.empty:
        desp_mes = df_month[df_month["tipo_movimentacao"] == "Despesa"].copy()
        if ignore_benefits_in_salary_split:
            desp_mes = desp_mes[
                (desp_mes["arquivo_origem"] != "SISTEMA_BENEFICIOS_FIXOS") &
                (desp_mes["categoria"] != "Impostos & INSS (Folha)")
            ]
    else:
        desp_mes = pd.DataFrame()

    total_despesas_mes = float(desp_mes["valor"].sum()) if not desp_mes.empty else 0.0
    saldo_guardado_real = max(0.0, renda_base - total_despesas_mes)

    result_rows = []
    for rule in division_rules:
        grupo = rule["grupo"]
        modo = rule["modo"]
        val_cfg = float(rule["valor_config"])
        cats = rule["categorias"]

        if "Percentual" in modo:
            valor_planejado = round(renda_base * (val_cfg / 100.0), 2)
            pct_planejado = val_cfg
            regra_str = f"{val_cfg:.1f}% da Renda"
        else:
            valor_planejado = round(val_cfg, 2)
            pct_planejado = round((val_cfg / renda_base * 100.0), 1) if renda_base > 0 else 0.0
            regra_str = f"Fixo R$ {val_cfg:,.2f}"

        if "POUPANCA_RESERVA" in cats:
            gasto_real = round(saldo_guardado_real, 2)
            diferenca = round(gasto_real - valor_planejado, 2)
            if gasto_real >= valor_planejado:
                status = f"🟢 Meta Atingida (+R$ {diferenca:,.2f} guardado)"
            else:
                status = f"🟡 Faltam R$ {abs(diferenca):,.2f} para a meta de poupança"
        else:
            if not desp_mes.empty:
                gasto_real = round(float(desp_mes[desp_mes["categoria"].isin(cats)]["valor"].sum()), 2)
            else:
                gasto_real = 0.0
            diferenca = round(valor_planejado - gasto_real, 2)
            if gasto_real <= valor_planejado * 0.85:
                status = f"🟢 Dentro do Limite (Restam R$ {diferenca:,.2f})"
            elif gasto_real <= valor_planejado:
                status = f"🟡 No Limite (Restam R$ {diferenca:,.2f})"
            else:
                status = f"🔴 Ultrapassou R$ {abs(diferenca):,.2f}"

        pct_real = round((gasto_real / renda_base * 100.0), 1) if renda_base > 0 else 0.0

        result_rows.append({
            "Grupo de Destino": grupo,
            "Regra Definida": regra_str,
            "Ideal / Planejado (R$)": valor_planejado,
            "% Planejado": f"{pct_planejado:.1f}%",
            "Realizado no Mês (R$)": gasto_real,
            "% Real da Renda": f"{pct_real:.1f}%",
            "Saldo / Diferença (R$)": diferenca,
            "Status": status,
            "Categorias Incluídas": ", ".join(cats) if "POUPANCA_RESERVA" not in cats else "Saldo Positivo Não Gasto / Reserva"
        })

    return pd.DataFrame(result_rows)


def get_upcoming_bills(
    df_all: pd.DataFrame,
    custom_fixed: Optional[List[Dict]] = None,
    days_ahead: int = 7,
    today: Optional[date] = None,
) -> List[Dict]:
    """
    Retorna boletos importados e gastos fixos cadastrados com vencimento nos próximos
    `days_ahead` dias (incluindo boletos vencidos há até 3 dias).
    """
    ref = today or date.today()
    alerts: List[Dict] = []

    # 1. Boletos importados no banco
    if df_all is not None and not df_all.empty:
        boletos = df_all[
            (df_all["conta_tipo"].str.lower() == "boleto")
            | (df_all["banco"].str.lower() == "boleto")
        ]
        for _, r in boletos.iterrows():
            try:
                dt_venc = date.fromisoformat(str(r["data"])[:10])
            except ValueError:
                continue
            delta = (dt_venc - ref).days
            if -3 <= delta <= days_ahead:
                alerts.append({
                    "titulo": str(r["descricao"]).replace("Boleto: ", "").strip(),
                    "vencimento": dt_venc.strftime("%d/%m"),
                    "dias_restantes": delta,
                    "valor": float(r["valor"]),
                    "origem": "Boleto",
                })

    # 2. Gastos fixos manuais com dia de vencimento
    for item in (custom_fixed or []):
        dia = int(item.get("dia_vencimento") or 10)
        # Verifica no mês atual e no próximo mês (para viradas de mês)
        for month_offset in (0, 1):
            y = ref.year + (ref.month - 1 + month_offset) // 12
            m = (ref.month - 1 + month_offset) % 12 + 1
            last_day = calendar.monthrange(y, m)[1]
            dt_venc = date(y, m, min(dia, last_day))
            delta = (dt_venc - ref).days
            if 0 <= delta <= days_ahead:
                alerts.append({
                    "titulo": str(item["nome"]),
                    "vencimento": dt_venc.strftime("%d/%m"),
                    "dias_restantes": delta,
                    "valor": float(item["valor"]),
                    "origem": str(item["banco"]),
                })
                break

    alerts.sort(key=lambda x: (x["dias_restantes"], -x["valor"]))
    return alerts


def evaluate_data_checklist(
    df_all: pd.DataFrame,
    contracheques: List[Dict],
    processed_files: List[Dict],
    custom_fixed: List[Dict],
    patrimonio_metas: List[Dict],
    user_rules: Dict,
    custom_forecasts: Dict,
    configs: Dict[str, str],
    ref_month: Optional[str] = None,
) -> Dict:
    """
    Audita a completude dos arquivos, configurações, planejamento e qualidade dos dados
    para o mês de referência, retornando métricas e itens acionáveis por seção.
    """
    ref_m = ref_month or date.today().strftime("%Y-%m")
    df_valid = df_all if df_all is not None else pd.DataFrame()
    if not df_valid.empty and "mes_ano" not in df_valid.columns:
        df_valid = df_valid.copy()
        df_valid["mes_ano"] = df_valid["data"].astype(str).str.slice(0, 7)

    # 1. Arquivos e fontes do mês
    sec1_items = []
    source_specs = [
        ("bb", "Banco do Brasil (.csv)", "banco", "Banco do Brasil", "import:banco do brasil", False, "Extrato de conta corrente (Pix, débito e saldo)."),
        ("nubank", "Nubank (.csv)", "banco", "Nubank", "import:nubank", False, "Fatura do cartão e compras parceladas."),
        ("inter", "Banco Inter (.pdf)", "banco", "Banco Inter", "import:inter", False, "Fatura do cartão Inter e assinaturas."),
        ("atacadao", "Cartão Atacadão (.pdf)", "banco", "Cartão Atacadão", "import:atacadao", False, "Fatura protegida por senha e anuidade."),
        ("caixa", "Caixa Econômica (.pdf OCR)", "banco", "Caixa Econômica", "import:caixa", False, "Movimentações da conta Caixa."),
        ("mercadopago", "Mercado Pago (.pdf)", "banco", "Mercado Pago", "import:mercado pago", True, "Extrato de conta e rendimentos (quando houver)."),
        ("boletos", "Boletos Bancários (.pdf)", "conta_tipo", "Boleto", "import:boletos", True, "Alimenta alertas automáticos de vencimento."),
    ]
    for sid, title, col, match_val, action_id, optional, impact in source_specs:
        sub = df_valid[df_valid[col] == match_val] if not df_valid.empty else pd.DataFrame()
        sub_m = sub[sub["mes_ano"] == ref_m] if not sub.empty else pd.DataFrame()
        if not sub_m.empty:
            status = "ok"
            detail = f"{len(sub_m)} lançamento(s) registrado(s) em {ref_m}."
        elif not sub.empty:
            last_m = str(sub["mes_ano"].max())
            status = "info" if optional else "warn"
            detail = f"Sem dados em {ref_m} (último registro em {last_m})."
        else:
            status = "info" if optional else "pending"
            detail = "Nenhum arquivo importado até o momento."
        sec1_items.append({
            "id": sid, "title": title, "status": status, "optional": optional,
            "detail": detail, "impact": impact, "action_id": action_id, "action_label": "Importar",
        })

    # Contracheque / Salário
    cc_list = contracheques or []
    cc_m = [c for c in cc_list if str(c.get("data_pagamento", "")).startswith(ref_m)]
    if cc_m:
        cc_st, cc_det = "ok", f"Contracheque importado (ref. {cc_m[0].get('referencia', ref_m)})."
    elif cc_list:
        last_cc = max(str(c.get("data_pagamento", ""))[:7] for c in cc_list)
        cc_st, cc_det = "warn", f"Sem pagamento registrado em {ref_m} (último em {last_cc})."
    else:
        cc_st, cc_det = "pending", "Nenhum demonstrativo de pagamento importado."
    sec1_items.insert(6, {
        "id": "salario", "title": "Contracheque / Salário (.pdf)", "status": cc_st, "optional": False,
        "detail": cc_det, "impact": "Calcula INSS, FGTS, base da divisão e evita duplicar salário do BB.",
        "action_id": "import:salario", "action_label": "Importar",
    })

    # 2. Configurações, metas e contas fixas
    sec2_items = []
    ben_on = configs.get("beneficios_ativos", "1") == "1"
    try:
        va_v = float(configs.get("vale_alimentacao_valor", "0").replace(",", "."))
        vt_v = float(configs.get("vale_transporte_valor", "0").replace(",", "."))
    except ValueError:
        va_v, vt_v = 0.0, 0.0
    if not ben_on:
        ben_st, ben_det = "info", "Lançamento automático de VA/VT desativado."
    elif va_v + vt_v > 0:
        ben_st, ben_det = "ok", f"Ativo: R$ {va_v + vt_v:,.2f}/mês (VA R$ {va_v:,.2f} + VT R$ {vt_v:,.2f})."
    else:
        ben_st, ben_det = "warn", "Benefícios ativos, mas com valor total R$ 0,00."
    sec2_items.append({
        "id": "beneficios", "title": "Benefícios mensais (VA / VT)", "status": ben_st, "optional": (not ben_on),
        "detail": ben_det, "impact": "Gera créditos/consumos automáticos no dia 01 e compõe a previsão.",
        "action_id": "tab:config", "action_label": "Configurar",
    })

    pws = [p.strip() for p in configs.get("pdf_passwords", "").split(",") if p.strip()]
    sec2_items.append({
        "id": "pdf_pw", "title": "Senhas de PDF (Atacadão / Inter)",
        "status": "ok" if pws else "warn", "optional": False,
        "detail": f"{len(pws)} senha(s) salva(s)." if pws else "Nenhuma senha cadastrada.",
        "impact": "Necessária para abrir faturas protegidas automaticamente.",
        "action_id": "tab:config", "action_label": "Configurar",
    })

    try:
        sal_base = float(configs.get("salario_base_planejamento", "0").replace(",", "."))
    except ValueError:
        sal_base = 0.0
    sec2_items.append({
        "id": "sal_base", "title": "Salário base de planejamento",
        "status": "ok" if sal_base > 0 else "warn", "optional": False,
        "detail": f"R$ {sal_base:,.2f} configurado como fallback." if sal_base > 0 else "Valor não definido.",
        "impact": "Usado na Divisão do Salário quando o mês ainda não tem contracheque.",
        "action_id": "plan:divisao", "action_label": "Abrir divisão",
    })

    n_pat = len(patrimonio_metas or [])
    sec2_items.append({
        "id": "patrimonio", "title": "Metas & Patrimônio",
        "status": "ok" if n_pat > 0 else "pending", "optional": False,
        "detail": f"{n_pat} reserva(s)/meta(s) cadastrada(s)." if n_pat > 0 else "Nenhuma reserva ou meta cadastrada.",
        "impact": "Sem reservas cadastradas, o Patrimônio Total considera apenas o FGTS.",
        "action_id": "plan:patrimonio", "action_label": "Cadastrar",
    })

    n_fix = len(custom_fixed or [])
    sec2_items.append({
        "id": "fixos", "title": "Gastos fixos manuais & vencimentos",
        "status": "ok" if n_fix > 0 else "pending", "optional": False,
        "detail": f"{n_fix} conta(s) fixa(s) cadastrada(s)." if n_fix > 0 else "Nenhuma conta fixa manual cadastrada.",
        "impact": "Entra na projeção futura e dispara alertas de vencimento.",
        "action_id": "tab:cartoes", "action_label": "Cadastrar",
    })

    fc_dict = custom_forecasts or {}
    has_fc = (ref_m in fc_dict) or (len(fc_dict) > 0)
    sec2_items.append({
        "id": "orcamento", "title": "Metas manuais de orçamento",
        "status": "ok" if has_fc else "info", "optional": True,
        "detail": f"Meta manual definida para {ref_m}." if ref_m in fc_dict else ("Usando projeção automática." if not fc_dict else f"{len(fc_dict)} mês(es) com meta manual."),
        "impact": "Substitui a projeção automática no comparativo Previsto vs Realizado.",
        "action_id": "plan:previsao", "action_label": "Ajustar meta",
    })

    # 3. Qualidade e saneamento dos dados
    sec3_items = []
    scope_df = df_valid[df_valid["mes_ano"] == ref_m] if not df_valid.empty else pd.DataFrame()
    scope_lbl = ref_m
    if scope_df.empty and not df_valid.empty:
        scope_df = df_valid
        scope_lbl = "toda a base"
    uncat = scope_df[
        (scope_df["tipo_movimentacao"].isin(["Despesa", "Receita"]))
        & (scope_df["categoria"].isin(["Outros Gastos", "Outras Receitas"]))
    ] if not scope_df.empty else pd.DataFrame()
    if uncat.empty:
        unc_st, unc_det = "ok", f"Nenhum lançamento genérico em {scope_lbl}."
    else:
        unc_st = "warn"
        unc_det = f"{len(uncat)} lançamento(s) (R$ {float(uncat['valor'].sum()):,.2f}) em {scope_lbl} sem categoria específica."
    sec3_items.append({
        "id": "uncat", "title": "Lançamentos em Outros Gastos / Receitas", "status": unc_st, "optional": False,
        "detail": unc_det, "impact": "Melhora a precisão dos gráficos por categoria e da Divisão do Salário.",
        "action_id": "extrato:Outros Gastos", "action_label": "Revisar extrato",
    })

    n_rules = len(user_rules or {})
    sec3_items.append({
        "id": "regras", "title": "Regras customizadas de categorização",
        "status": "ok" if n_rules > 0 else "info", "optional": True,
        "detail": f"{n_rules} regra(s) salva(s)." if n_rules > 0 else "Nenhuma regra personalizada salva.",
        "impact": "Automatiza a classificação de novos extratos e transferências.",
        "action_id": "dialog:rule", "action_label": "Criar regra",
    })

    bb_m = df_valid[(df_valid["banco"] == "Banco do Brasil") & (df_valid["mes_ano"] == ref_m)] if not df_valid.empty else pd.DataFrame()
    dup_sal = bb_m[
        (bb_m["tipo_movimentacao"] == "Receita")
        & (bb_m["descricao"].str.contains("sal[aá]rio|transfer[eê]ncia recebida", case=False, na=False, regex=True))
    ] if not bb_m.empty else pd.DataFrame()
    if not cc_m and not bb_m.empty:
        rec_st, rec_det = "warn", f"Há extrato do BB em {ref_m}, mas o contracheque do mês ainda não foi importado."
    elif cc_m and not dup_sal.empty:
        rec_st, rec_det = "warn", f"{len(dup_sal)} possível(is) repasse(s) de salário no BB ainda como Receita em {ref_m}."
    else:
        rec_st, rec_det = "ok", f"Sem duplicidade detectada entre BB e Contracheque em {ref_m}."
    sec3_items.append({
        "id": "reconciliacao", "title": "Reconciliação Salário (BB × Contracheque)", "status": rec_st, "optional": False,
        "detail": rec_det, "impact": "Evita contar o salário líquido em dobro nas receitas do mês.",
        "action_id": "sync", "action_label": "Sincronizar",
    })

    err_files = [f for f in (processed_files or []) if f.get("status") != "OK"]
    sec3_items.append({
        "id": "integridade", "title": "Integridade dos arquivos processados",
        "status": "ok" if not err_files else "pending", "optional": False,
        "detail": f"{len(processed_files or [])} arquivo(s) processado(s) sem erro." if not err_files else f"{len(err_files)} arquivo(s) com falha.",
        "impact": "Garante que nenhum extrato ou fatura falhou silenciosamente.",
        "action_id": "tab:config", "action_label": "Ver arquivos",
    })

    sections = [
        {"id": "arquivos", "title": "1. Arquivos e fontes do mês", "items": sec1_items},
        {"id": "config_planejamento", "title": "2. Configurações, metas e contas fixas", "items": sec2_items},
        {"id": "qualidade", "title": "3. Qualidade e saneamento dos dados", "items": sec3_items},
    ]

    req_items = [it for sec in sections for it in sec["items"] if not it["optional"]]
    ok_count = sum(1 for it in req_items if it["status"] == "ok")
    warn_count = sum(1 for it in req_items if it["status"] == "warn")
    pending_count = sum(1 for it in req_items if it["status"] == "pending")
    total_req = len(req_items)
    score_pct = int(round((ok_count / total_req) * 100)) if total_req else 100

    src_req = [it for it in sec1_items if not it["optional"]]
    sources_ok = sum(1 for it in src_req if it["status"] == "ok")

    return {
        "ref_month": ref_m,
        "score_pct": score_pct,
        "ok_count": ok_count,
        "warn_count": warn_count,
        "pending_count": pending_count,
        "total_required": total_req,
        "sources_ok": sources_ok,
        "sources_required": len(src_req),
        "sections": sections,
    }
