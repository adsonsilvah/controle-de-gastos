import os
from typing import List, Dict
from .base import Transaction
from .nubank import NubankParser
from .bb import BancoDoBrasilParser
from .atacadao import AtacadaoParser
from .mercadopago import MercadoPagoParser
from .caixa import CaixaParser
from .boleto import BoletoParser
from .salario import SalarioParser
from .inter import BancoInterParser
import database

def detect_and_parse(file_path: str, passwords: List[str] = None, user_rules: dict = None) -> List[Transaction]:
    """
    Detecta automaticamente o formato do arquivo e extrai as transações.
    """
    path_lower = file_path.lower()
    passwords = passwords or [""]
    
    # 1. Detecção por pasta/nome (só retorna se extrair transações; senão segue para fallback por conteúdo)
    if "nubank" in path_lower and path_lower.endswith(".csv"):
        txs = NubankParser.parse(file_path, user_rules=user_rules)
        if txs:
            return txs
    elif "inter" in path_lower and path_lower.endswith(".pdf"):
        txs = BancoInterParser.parse(file_path, passwords=passwords, user_rules=user_rules)
        if txs:
            return txs
    elif ("banco do brasil" in path_lower or "/bb/" in path_lower) and path_lower.endswith(".csv"):
        txs = BancoDoBrasilParser.parse(file_path, user_rules=user_rules)
        if txs:
            return txs
    elif any(k in path_lower for k in ("salario", "salário", "contracheque", "demonstrativo")) and path_lower.endswith(".pdf"):
        txs, meta = SalarioParser.parse_full(file_path, user_rules=user_rules)
        if txs:
            if meta:
                database.save_contracheque(meta)
            return txs
    elif ("atacadao" in path_lower or "atacadão" in path_lower) and path_lower.endswith(".pdf"):
        txs = AtacadaoParser.parse(file_path, passwords=passwords, user_rules=user_rules)
        if txs:
            return txs
    elif "caixa" in path_lower and path_lower.endswith(".pdf"):
        txs = CaixaParser.parse(file_path, user_rules=user_rules)
        if txs:
            return txs
    elif ("mercado pago" in path_lower or "mercadopago" in path_lower) and path_lower.endswith(".pdf"):
        txs = MercadoPagoParser.parse(file_path, user_rules=user_rules)
        if txs:
            return txs

    # 2. Detecção por conteúdo do arquivo caso o caminho/nome não seja específico
    if path_lower.endswith(".csv"):
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                head = f.read(1024)
            if "date,title,amount" in head:
                txs = NubankParser.parse(file_path, user_rules=user_rules)
                if txs:
                    return txs
            elif "Tipo Lançamento" in head or "Lançamento" in head or "Extrato conta corrente" in file_path:
                txs = BancoDoBrasilParser.parse(file_path, user_rules=user_rules)
                if txs:
                    return txs
        except Exception:
            pass

    if path_lower.endswith(".pdf"):
        # Tenta Demonstrativo de Pagamento (Salário)
        try:
            txs, meta = SalarioParser.parse_full(file_path, user_rules=user_rules)
            if txs and meta:
                database.save_contracheque(meta)
                return txs
        except Exception:
            pass

        # Tenta Banco Inter (fatura cartão)
        try:
            ts = BancoInterParser.parse(file_path, passwords=passwords, user_rules=user_rules)
            if ts:
                return ts
        except Exception:
            pass

        # Tenta Atacadão (se precisar de senha)
        try:
            ts = AtacadaoParser.parse(file_path, passwords=passwords, user_rules=user_rules)
            if ts:
                return ts
        except Exception:
            pass

        # Tenta Mercado Pago
        try:
            ts = MercadoPagoParser.parse(file_path, user_rules=user_rules)
            if ts:
                return ts
        except Exception:
            pass

        # Tenta Boleto
        try:
            ts = BoletoParser.parse(file_path, user_rules=user_rules)
            if ts:
                return ts
        except Exception:
            pass

        # Tenta Caixa por OCR (último por ser mais pesado)
        try:
            ts = CaixaParser.parse(file_path, user_rules=user_rules)
            if ts:
                return ts
        except Exception:
            pass

    return []

def scan_and_ingest_all(base_folder: str = "dados", force_reload: bool = False, passwords: List[str] = None) -> Dict:
    """
    Varre a pasta base e processa arquivos novos ou alterados, inserindo no banco SQLite
    e executando a reconciliação de salários e benefícios mensais fixos (VA e VT).
    """
    database.init_db()
    
    saved_pw = database.get_config("pdf_passwords", "")
    active_passwords = list(set((passwords or []) + [p.strip() for p in saved_pw.split(",") if p.strip()] + [""]))
    
    user_rules = database.get_user_rules()
    
    report = {
        "arquivos_verificados": 0,
        "arquivos_novos": 0,
        "transacoes_inseridas": 0,
        "erros": []
    }
    
    all_files = []
    if os.path.isdir(base_folder):
        for root_dir, _, filenames in os.walk(base_folder):
            for fname in filenames:
                if fname.lower().endswith((".csv", ".pdf")):
                    all_files.append(os.path.join(root_dir, fname))

    all_files = sorted(set(all_files))
    report["arquivos_verificados"] = len(all_files)
    
    for fpath in all_files:
        try:
            stat = os.stat(fpath)
            mtime = stat.st_mtime
            size = stat.st_size
            
            if not force_reload and database.is_file_processed(fpath, mtime, size):
                continue
                
            report["arquivos_novos"] += 1
            print(f"[Ingestão] Processando: {fpath}...")
            
            txs = detect_and_parse(fpath, passwords=active_passwords, user_rules=user_rules)
            inserted = database.save_transactions(txs)
            report["transacoes_inseridas"] += inserted
            
            database.mark_file_processed(fpath, mtime, size, len(txs), status="OK")
            print(f"[Ingestão] Concluído: {fpath} ({len(txs)} encontradas, {inserted} novas inseridas)")
        except Exception as e:
            report["erros"].append(f"{fpath}: {str(e)}")
            print(f"[Ingestão] Erro em {fpath}: {e}")

    # Reconcilia salários (BB vs Contracheque) e garante benefícios fixos mensais (VA e VT no dia 01)
    database.reconcile_salaries_and_benefits()
            
    return report
