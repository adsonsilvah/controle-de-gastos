import os
import re
import sys
import shutil
import subprocess
from datetime import datetime
from typing import Optional

import pandas as pd
import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from PySide6.QtCore import Qt, QDate, QThread, Signal
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

import database
import analytics
from parsers import scan_and_ingest_all

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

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

IMPORT_FOLDERS = [
    "inter",
    "salario",
    "banco do brasil",
    "nubank",
    "atacadao",
    "caixa",
    "mercado pago",
    "boletos",
    "outro",
]

COLOR_INCOME = "#0f766e"
COLOR_EXPENSE = "#dc2626"
COLOR_PLAN = "#334155"

THEME_PALETTES = {
    "light": {
        "bg": "#f8fafc",
        "surface": "#ffffff",
        "surface_alt": "#f1f5f9",
        "border": "#e2e8f0",
        "border_input": "#cbd5e1",
        "text": "#0f172a",
        "text_sec": "#1e293b",
        "muted": "#64748b",
        "accent": "#0f766e",
        "accent_hover": "#115e59",
        "income": "#0f766e",
        "expense": "#dc2626",
        "plan_bar": "#334155",
        "sel_bg": "#ccfbf1",
        "alert_bg": "#fffbeb",
        "alert_border": "#fcd34d",
        "alert_text": "#92400e",
        "danger_hover": "#fef2f2",
        "danger_border": "#fca5a5",
        "seg_bg": "#0f172a",
        "seg_text": "#ffffff",
    },
    "dark": {
        "bg": "#0f172a",
        "surface": "#1e293b",
        "surface_alt": "#263348",
        "border": "#334155",
        "border_input": "#475569",
        "text": "#f1f5f9",
        "text_sec": "#e2e8f0",
        "muted": "#94a3b8",
        "accent": "#14b8a6",
        "accent_hover": "#0d9488",
        "income": "#2dd4bf",
        "expense": "#f87171",
        "plan_bar": "#64748b",
        "sel_bg": "#134e4a",
        "alert_bg": "#451a03",
        "alert_border": "#b45309",
        "alert_text": "#fde68a",
        "danger_hover": "#450a0a",
        "danger_border": "#ef4444",
        "seg_bg": "#14b8a6",
        "seg_text": "#0f172a",
    },
}


def build_stylesheet(theme: str) -> str:
    p = THEME_PALETTES[theme]
    return f"""
QMainWindow, QWidget {{
    background-color: {p['bg']};
    color: {p['text']};
    font-family: "Inter", "Cantarell", "DejaVu Sans", sans-serif;
    font-size: 13px;
}}
QFrame#TopBar {{
    background-color: {p['surface']};
    border-bottom: 1px solid {p['border']};
}}
QFrame#Card {{
    background-color: {p['surface']};
    border: 1px solid {p['border']};
    border-radius: 10px;
}}
QFrame#AlertBanner {{
    background-color: {p['alert_bg']};
    border: 1px solid {p['alert_border']};
    border-radius: 10px;
}}
QLabel {{
    background-color: transparent;
}}
QLabel#AppTitle {{
    font-size: 17px;
    font-weight: 700;
    color: {p['text']};
}}
QLabel#SectionTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {p['text_sec']};
}}
QLabel#MetricLabel {{
    font-size: 12px;
    color: {p['muted']};
    font-weight: 500;
}}
QLabel#MetricValue {{
    font-size: 21px;
    font-weight: 700;
    color: {p['text']};
}}
QLabel#Muted {{
    color: {p['muted']};
    font-size: 12px;
}}
QTabWidget::pane {{
    border: none;
    background-color: {p['bg']};
    padding-top: 8px;
}}
QTabBar::tab {{
    background: transparent;
    color: {p['muted']};
    padding: 9px 18px;
    font-weight: 600;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {p['text']};
    border-bottom: 2px solid {p['accent']};
}}
QTabBar::tab:hover {{
    color: {p['text']};
}}
QPushButton {{
    background-color: {p['surface']};
    border: 1px solid {p['border_input']};
    border-radius: 7px;
    padding: 6px 14px;
    font-weight: 500;
    color: {p['text']};
}}
QPushButton:hover {{
    background-color: {p['surface_alt']};
}}
QPushButton#PrimaryButton {{
    background-color: {p['accent']};
    border: 1px solid {p['accent']};
    color: #ffffff;
    font-weight: 600;
}}
QPushButton#PrimaryButton:hover {{
    background-color: {p['accent_hover']};
}}
QPushButton#DangerButton {{
    background-color: {p['surface']};
    border: 1px solid {p['danger_border']};
    color: {p['expense']};
}}
QPushButton#DangerButton:hover {{
    background-color: {p['danger_hover']};
}}
QPushButton#SegmentBtn {{
    border-radius: 6px;
    padding: 6px 16px;
}}
QPushButton#SegmentBtn:checked {{
    background-color: {p['seg_bg']};
    color: {p['seg_text']};
    border-color: {p['seg_bg']};
}}
QComboBox, QLineEdit, QDoubleSpinBox, QDateEdit, QSpinBox {{
    background-color: {p['surface']};
    color: {p['text']};
    border: 1px solid {p['border_input']};
    border-radius: 7px;
    padding: 5px 10px;
    min-height: 20px;
}}
QComboBox:focus, QLineEdit:focus, QDoubleSpinBox:focus, QDateEdit:focus, QSpinBox:focus {{
    border-color: {p['accent']};
}}
QComboBox QAbstractItemView {{
    background-color: {p['surface']};
    color: {p['text']};
    selection-background-color: {p['sel_bg']};
}}
QTableWidget {{
    background-color: {p['surface']};
    alternate-background-color: {p['bg']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    gridline-color: {p['border']};
    selection-background-color: {p['sel_bg']};
    selection-color: {p['text']};
}}
QHeaderView::section {{
    background-color: {p['surface_alt']};
    color: {p['muted']};
    font-weight: 600;
    font-size: 12px;
    padding: 7px 10px;
    border: none;
    border-bottom: 1px solid {p['border']};
}}
QProgressBar {{
    border: none;
    background-color: {p['border']};
    border-radius: 4px;
    height: 8px;
    text-align: center;
}}
QProgressBar::chunk {{
    background-color: {p['accent']};
    border-radius: 4px;
}}
"""


def detect_initial_theme() -> str:
    saved = database.get_config("tema", "")
    if saved in ("light", "dark"):
        return saved
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip().lower()
        if "dark" in out:
            return "dark"
    except Exception:
        pass
    return "light"


def fmt_brl(val: float) -> str:
    return f"R$ {val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def collect_importable_files(src_dir: str) -> list[str]:
    """Lista recursivamente arquivos .pdf e .csv em uma pasta."""
    found = []
    for root_dir, _, filenames in os.walk(src_dir):
        for fname in filenames:
            if fname.lower().endswith((".pdf", ".csv")):
                found.append(os.path.join(root_dir, fname))
    return sorted(found)


def import_folder_to_dados(
    src_dir: str,
    dest_name: str,
    base_dados: str = "dados",
    overwrite: bool = True,
) -> dict:
    """Copia arquivos .pdf e .csv de uma pasta externa para dados/<dest_name>/."""
    fallback = os.path.basename(os.path.normpath(src_dir)) or "importados"
    safe_name = re.sub(r"[\\/]+", "_", (dest_name or "").strip()).strip(".") or fallback
    dest_dir = os.path.join(base_dados, safe_name)
    files = collect_importable_files(src_dir)
    copied = 0
    skipped = 0

    for full_src in files:
        rel = os.path.relpath(full_src, src_dir)
        full_dst = os.path.join(dest_dir, rel)
        if os.path.abspath(full_src) == os.path.abspath(full_dst):
            skipped += 1
            continue
        if not overwrite and os.path.exists(full_dst):
            skipped += 1
            continue
        os.makedirs(os.path.dirname(full_dst), exist_ok=True)
        shutil.copy2(full_src, full_dst)
        copied += 1

    return {"dest_dir": dest_dir, "found": len(files), "copied": copied, "skipped": skipped}


class SyncWorker(QThread):
    finished = Signal(dict)
    failed = Signal(str)

    def __init__(self, force_reload: bool = False):
        super().__init__()
        self.force_reload = force_reload

    def run(self):
        try:
            if self.force_reload:
                database.clear_all_data()
            rep = scan_and_ingest_all("dados", force_reload=self.force_reload)
            self.finished.emit(rep)
        except Exception as exc:
            self.failed.emit(str(exc))


class MetricCard(QFrame):
    def __init__(self, title: str, value: str = "R$ 0,00", subtitle: str = ""):
        super().__init__()
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        self.lbl_title = QLabel(title)
        self.lbl_title.setObjectName("MetricLabel")
        self.lbl_value = QLabel(value)
        self.lbl_value.setObjectName("MetricValue")
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setObjectName("Muted")
        self.lbl_sub.setVisible(bool(subtitle))

        layout.addWidget(self.lbl_title)
        layout.addWidget(self.lbl_value)
        layout.addWidget(self.lbl_sub)

    def set_data(self, value: str, subtitle: str = "", value_color: Optional[str] = None):
        self.lbl_value.setText(value)
        if value_color:
            self.lbl_value.setStyleSheet(f"color: {value_color};")
        else:
            self.lbl_value.setStyleSheet("")
        self.lbl_sub.setText(subtitle)
        self.lbl_sub.setVisible(bool(subtitle))


class ChartCanvas(FigureCanvas):
    def __init__(self, width: float = 5.5, height: float = 3.4):
        self.fig = Figure(figsize=(width, height), dpi=100, facecolor="#ffffff")
        super().__init__(self.fig)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.ax = self.fig.add_subplot(111)

    def reset_axes(self, theme: str = "light"):
        p = THEME_PALETTES[theme]
        self.fig.clear()
        self.fig.set_facecolor(p["surface"])
        self.ax = self.fig.add_subplot(111)
        self.ax.set_facecolor(p["surface"])
        self.ax.spines["top"].set_visible(False)
        self.ax.spines["right"].set_visible(False)
        self.ax.spines["left"].set_color(p["border"])
        self.ax.spines["bottom"].set_color(p["border"])
        self.ax.tick_params(colors=p["muted"], labelsize=9)


class NumericTableItem(QTableWidgetItem):
    def __init__(self, text: str, sort_val: float):
        super().__init__(text)
        self._sort_val = sort_val
        self.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, other):
        if isinstance(other, NumericTableItem):
            return self._sort_val < other._sort_val
        return super().__lt__(other)


def setup_table(table: QTableWidget, headers: list[str]):
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.setSelectionMode(QTableWidget.SingleSelection)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.setSortingEnabled(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setStretchLastSection(True)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)


class FinanzasWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Finanças")
        self.resize(1240, 780)
        self.setMinimumSize(960, 620)

        database.init_db()
        self.theme = detect_initial_theme()
        self.df_all = pd.DataFrame()
        self.df_cc = pd.DataFrame()
        self.df_forecast = pd.DataFrame()
        self.sync_worker: Optional[SyncWorker] = None
        self._building = True
        self._notified_startup = False

        self._build_ui()
        self._apply_theme(self.theme, redraw=False)
        self._building = False
        self.reload_data()
        self._maybe_notify_upcoming_bills()

    # ==========================================================
    # CONSTRUÇÃO DA INTERFACE
    # ==========================================================
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Barra superior compacta
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        tb_layout = QHBoxLayout(top_bar)
        tb_layout.setContentsMargins(20, 10, 20, 10)
        tb_layout.setSpacing(12)

        lbl_title = QLabel("Finanças")
        lbl_title.setObjectName("AppTitle")
        tb_layout.addWidget(lbl_title)
        tb_layout.addSpacing(12)

        tb_layout.addWidget(QLabel("Período:"))
        self.cmb_period = QComboBox()
        self.cmb_period.setMinimumWidth(115)
        self.cmb_period.currentIndexChanged.connect(self.refresh_views)
        tb_layout.addWidget(self.cmb_period)

        self.chk_hide_transfers = QCheckBox("Ocultar transferências")
        self.chk_hide_transfers.setChecked(True)
        self.chk_hide_transfers.stateChanged.connect(self.refresh_views)
        tb_layout.addWidget(self.chk_hide_transfers)

        self.chk_inss = QCheckBox("Incluir INSS")
        self.chk_inss.setChecked(True)
        self.chk_inss.stateChanged.connect(self.refresh_views)
        tb_layout.addWidget(self.chk_inss)

        tb_layout.addStretch()

        self.btn_theme = QPushButton("Escuro")
        self.btn_theme.clicked.connect(self.toggle_theme)
        tb_layout.addWidget(self.btn_theme)

        btn_manual = QPushButton("+ Lançar")
        btn_manual.clicked.connect(self.open_manual_entry_dialog)
        tb_layout.addWidget(btn_manual)

        btn_import = QPushButton("Importar arquivo")
        btn_import.clicked.connect(lambda: self.import_file_dialog())
        tb_layout.addWidget(btn_import)

        btn_import_folder = QPushButton("Importar pasta")
        btn_import_folder.clicked.connect(lambda: self.import_folder_dialog())
        tb_layout.addWidget(btn_import_folder)

        self.btn_sync = QPushButton("Sincronizar")
        self.btn_sync.setObjectName("PrimaryButton")
        self.btn_sync.clicked.connect(lambda: self.start_sync(force_reload=False))
        tb_layout.addWidget(self.btn_sync)

        root.addWidget(top_bar)

        # Conteúdo com 5 abas
        content_wrap = QWidget()
        cw_layout = QVBoxLayout(content_wrap)
        cw_layout.setContentsMargins(20, 12, 20, 12)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_tab_resumo(), "Resumo")
        self.tabs.addTab(self._build_tab_planejamento(), "Planejamento")
        self.tabs.addTab(self._build_tab_cartoes(), "Cartões && Fixos")
        self.tabs.addTab(self._build_tab_extrato(), "Extrato")
        self.tabs.addTab(self._build_tab_checklist(), "Checklist")
        self.tabs.addTab(self._build_tab_config(), "Configurações")

        cw_layout.addWidget(self.tabs)
        root.addWidget(content_wrap)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

    # ----------------------------------------------------------
    # ABA 1: RESUMO
    # ----------------------------------------------------------
    def _build_tab_resumo(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(14)

        # Banner discreto de vencimentos (oculto quando não há contas próximas)
        self.alert_banner = QFrame()
        self.alert_banner.setObjectName("AlertBanner")
        ab_lay = QHBoxLayout(self.alert_banner)
        ab_lay.setContentsMargins(14, 10, 14, 10)
        self.lbl_alert_bills = QLabel("")
        self.lbl_alert_bills.setWordWrap(True)
        self.lbl_alert_bills.setStyleSheet("color: #92400e; font-weight: 500;")
        ab_lay.addWidget(self.lbl_alert_bills, 1)
        self.alert_banner.setVisible(False)
        layout.addWidget(self.alert_banner)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_receitas = MetricCard("Receitas")
        self.kpi_despesas = MetricCard("Despesas")
        self.kpi_saldo = MetricCard("Saldo")
        self.kpi_cartoes = MetricCard("Cartões")
        for card in (self.kpi_receitas, self.kpi_despesas, self.kpi_saldo, self.kpi_cartoes):
            kpi_row.addWidget(card)
        layout.addLayout(kpi_row)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)

        card_left = QFrame()
        card_left.setObjectName("Card")
        cl_lay = QVBoxLayout(card_left)
        cl_lay.setContentsMargins(14, 12, 14, 12)
        lbl_l = QLabel("Evolução mensal")
        lbl_l.setObjectName("SectionTitle")
        cl_lay.addWidget(lbl_l)
        self.chart_monthly = ChartCanvas()
        self.chart_monthly.setCursor(Qt.PointingHandCursor)
        self.chart_monthly.mpl_connect("button_press_event", self._on_monthly_chart_click)
        self._monthly_bar_targets = []
        cl_lay.addWidget(self.chart_monthly)

        card_right = QFrame()
        card_right.setObjectName("Card")
        cr_lay = QVBoxLayout(card_right)
        cr_lay.setContentsMargins(14, 12, 14, 12)
        lbl_r = QLabel("Despesas por categoria")
        lbl_r.setObjectName("SectionTitle")
        cr_lay.addWidget(lbl_r)
        self.chart_categories = ChartCanvas()
        self.chart_categories.setCursor(Qt.PointingHandCursor)
        self.chart_categories.mpl_connect("button_press_event", self._on_category_chart_click)
        self._category_bar_targets = []
        cr_lay.addWidget(self.chart_categories)

        charts_row.addWidget(card_left, 1)
        charts_row.addWidget(card_right, 1)
        layout.addLayout(charts_row, 1)
        return w

    # ----------------------------------------------------------
    # ABA 2: PLANEJAMENTO
    # ----------------------------------------------------------
    def _build_tab_planejamento(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(12)

        seg_row = QHBoxLayout()
        self.btn_seg_prev = QPushButton("Previsão mensal")
        self.btn_seg_prev.setObjectName("SegmentBtn")
        self.btn_seg_prev.setCheckable(True)
        self.btn_seg_prev.setChecked(True)

        self.btn_seg_div = QPushButton("Divisão do salário")
        self.btn_seg_div.setObjectName("SegmentBtn")
        self.btn_seg_div.setCheckable(True)

        self.btn_seg_pat = QPushButton("Metas && Patrimônio")
        self.btn_seg_pat.setObjectName("SegmentBtn")
        self.btn_seg_pat.setCheckable(True)

        self.btn_seg_prev.clicked.connect(lambda: self._switch_plan_mode(0))
        self.btn_seg_div.clicked.connect(lambda: self._switch_plan_mode(1))
        self.btn_seg_pat.clicked.connect(lambda: self._switch_plan_mode(2))

        seg_row.addWidget(self.btn_seg_prev)
        seg_row.addWidget(self.btn_seg_div)
        seg_row.addWidget(self.btn_seg_pat)
        seg_row.addStretch()
        layout.addLayout(seg_row)

        self.plan_stack = QStackedWidget()
        self.plan_stack.addWidget(self._build_sub_previsao())
        self.plan_stack.addWidget(self._build_sub_divisao())
        self.plan_stack.addWidget(self._build_sub_patrimonio())
        layout.addWidget(self.plan_stack, 1)
        return w

    def _switch_plan_mode(self, idx: int):
        self.btn_seg_prev.setChecked(idx == 0)
        self.btn_seg_div.setChecked(idx == 1)
        self.btn_seg_pat.setChecked(idx == 2)
        self.plan_stack.setCurrentIndex(idx)

    def _build_sub_previsao(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Mês de referência:"))
        self.cmb_fc_month = QComboBox()
        self.cmb_fc_month.setMinimumWidth(115)
        self.cmb_fc_month.currentIndexChanged.connect(self._update_forecast_kpis)
        ctrl.addWidget(self.cmb_fc_month)
        ctrl.addStretch()
        btn_meta = QPushButton("Ajustar meta manual")
        btn_meta.clicked.connect(self.open_forecast_dialog)
        ctrl.addWidget(btn_meta)
        layout.addLayout(ctrl)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_fc_prev = MetricCard("Previsto")
        self.kpi_fc_real = MetricCard("Realizado")
        self.kpi_fc_diff = MetricCard("Diferença")
        kpi_row.addWidget(self.kpi_fc_prev)
        kpi_row.addWidget(self.kpi_fc_real)
        kpi_row.addWidget(self.kpi_fc_diff)
        layout.addLayout(kpi_row)

        card_chart = QFrame()
        card_chart.setObjectName("Card")
        cc_lay = QVBoxLayout(card_chart)
        cc_lay.setContentsMargins(14, 10, 14, 10)
        self.chart_forecast = ChartCanvas(height=2.6)
        cc_lay.addWidget(self.chart_forecast)
        layout.addWidget(card_chart, 2)

        self.tbl_forecast = QTableWidget()
        setup_table(self.tbl_forecast, ["Mês", "Previsto", "Realizado", "Diferença", "Parcelas", "Status"])
        layout.addWidget(self.tbl_forecast, 2)
        return w

    def _build_sub_divisao(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Mês:"))
        self.cmb_div_month = QComboBox()
        self.cmb_div_month.setMinimumWidth(110)
        self.cmb_div_month.currentIndexChanged.connect(self._on_div_month_changed)
        ctrl.addWidget(self.cmb_div_month)

        ctrl.addSpacing(10)
        ctrl.addWidget(QLabel("Renda base (R$):"))
        self.spn_renda_base = QDoubleSpinBox()
        self.spn_renda_base.setRange(100.0, 500000.0)
        self.spn_renda_base.setSingleStep(50.0)
        self.spn_renda_base.setDecimals(2)
        self.spn_renda_base.setValue(3000.0)
        self.spn_renda_base.valueChanged.connect(self._refresh_division_cards)
        ctrl.addWidget(self.spn_renda_base)

        self.chk_div_vavt = QCheckBox("Incluir VA/VT")
        self.chk_div_vavt.stateChanged.connect(self._refresh_division_cards)
        ctrl.addWidget(self.chk_div_vavt)

        ctrl.addStretch()
        btn_cfg_div = QPushButton("Configurar divisão")
        btn_cfg_div.clicked.connect(self.open_division_dialog)
        ctrl.addWidget(btn_cfg_div)
        layout.addLayout(ctrl)

        self.div_cards_container = QWidget()
        self.div_cards_grid = QGridLayout(self.div_cards_container)
        self.div_cards_grid.setContentsMargins(0, 0, 0, 0)
        self.div_cards_grid.setSpacing(12)
        layout.addWidget(self.div_cards_container)
        layout.addStretch()
        return w

    def _build_sub_patrimonio(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_pat_total = MetricCard("Patrimônio total")
        self.kpi_pat_fgts = MetricCard("FGTS (Contracheques)")
        self.kpi_pat_metas = MetricCard("Progresso das metas")
        kpi_row.addWidget(self.kpi_pat_total)
        kpi_row.addWidget(self.kpi_pat_fgts)
        kpi_row.addWidget(self.kpi_pat_metas)
        layout.addLayout(kpi_row)

        ctrl = QHBoxLayout()
        lbl = QLabel("Reservas, investimentos e metas")
        lbl.setObjectName("SectionTitle")
        ctrl.addWidget(lbl)
        ctrl.addStretch()
        btn_add = QPushButton("+ Adicionar")
        btn_add.clicked.connect(lambda: self.open_patrimonio_dialog())
        btn_rem = QPushButton("Remover")
        btn_rem.clicked.connect(self.open_remove_patrimonio_dialog)
        ctrl.addWidget(btn_add)
        ctrl.addWidget(btn_rem)
        layout.addLayout(ctrl)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.pat_cards_container = QWidget()
        self.pat_cards_grid = QGridLayout(self.pat_cards_container)
        self.pat_cards_grid.setContentsMargins(0, 0, 0, 0)
        self.pat_cards_grid.setSpacing(12)
        self.pat_cards_grid.setAlignment(Qt.AlignTop)
        scroll.setWidget(self.pat_cards_container)
        layout.addWidget(scroll, 1)
        return w

    # ----------------------------------------------------------
    # ABA 3: CARTÕES & FIXOS
    # ----------------------------------------------------------
    def _build_tab_cartoes(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(12)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_fixos = MetricCard("Gastos fixos / mês")
        self.kpi_parcelas = MetricCard("Parcelas ativas / mês")
        self.kpi_restante = MetricCard("Restante em parcelas")
        kpi_row.addWidget(self.kpi_fixos)
        kpi_row.addWidget(self.kpi_parcelas)
        kpi_row.addWidget(self.kpi_restante)
        layout.addLayout(kpi_row)

        h_parc = QHBoxLayout()
        lbl_p = QLabel("Parcelamentos")
        lbl_p.setObjectName("SectionTitle")
        h_parc.addWidget(lbl_p)
        h_parc.addStretch()
        self.chk_show_paid = QCheckBox("Mostrar quitados")
        self.chk_show_paid.stateChanged.connect(self._refresh_cards_tab)
        h_parc.addWidget(self.chk_show_paid)
        layout.addLayout(h_parc)

        self.tbl_installments = QTableWidget()
        setup_table(self.tbl_installments, ["Descrição", "Cartão", "Parcela", "Valor / mês", "Restante", "Término"])
        layout.addWidget(self.tbl_installments, 1)

        h_fix = QHBoxLayout()
        lbl_f = QLabel("Assinaturas e gastos fixos")
        lbl_f.setObjectName("SectionTitle")
        h_fix.addWidget(lbl_f)
        h_fix.addStretch()
        btn_add_fix = QPushButton("Adicionar")
        btn_add_fix.clicked.connect(self.open_add_fixed_dialog)
        btn_rem_fix = QPushButton("Remover manual")
        btn_rem_fix.clicked.connect(self.open_remove_fixed_dialog)
        h_fix.addWidget(btn_add_fix)
        h_fix.addWidget(btn_rem_fix)
        layout.addLayout(h_fix)

        self.tbl_fixed = QTableWidget()
        setup_table(self.tbl_fixed, ["Nome", "Origem", "Categoria", "Valor / mês"])
        layout.addWidget(self.tbl_fixed, 1)
        return w

    # ----------------------------------------------------------
    # ABA 4: EXTRATO
    # ----------------------------------------------------------
    def _build_tab_extrato(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(10)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Buscar descrição ou valor...")
        self.txt_search.textChanged.connect(self._refresh_extrato_tab)
        bar.addWidget(self.txt_search, 2)

        self.cmb_ext_cat = QComboBox()
        self.cmb_ext_cat.currentIndexChanged.connect(self._refresh_extrato_tab)
        bar.addWidget(self.cmb_ext_cat, 1)

        self.cmb_ext_tipo = QComboBox()
        self.cmb_ext_tipo.addItems(["Todos", "Despesa", "Receita", "Transferência / Fatura"])
        self.cmb_ext_tipo.currentIndexChanged.connect(self._refresh_extrato_tab)
        bar.addWidget(self.cmb_ext_tipo, 1)

        btn_edit_cat = QPushButton("Alterar categoria")
        btn_edit_cat.clicked.connect(self.edit_selected_tx_category)
        bar.addWidget(btn_edit_cat)

        btn_del_tx = QPushButton("Excluir")
        btn_del_tx.setObjectName("DangerButton")
        btn_del_tx.clicked.connect(self.delete_selected_tx)
        bar.addWidget(btn_del_tx)

        btn_rule = QPushButton("Nova regra")
        btn_rule.clicked.connect(self.open_rule_dialog)
        bar.addWidget(btn_rule)

        btn_csv = QPushButton("Exportar CSV")
        btn_csv.clicked.connect(self.export_extrato_csv)
        bar.addWidget(btn_csv)

        layout.addLayout(bar)

        self.lbl_ext_count = QLabel("")
        self.lbl_ext_count.setObjectName("Muted")
        layout.addWidget(self.lbl_ext_count)

        self.tbl_extrato = QTableWidget()
        setup_table(self.tbl_extrato, ["Data", "Origem", "Descrição", "Categoria", "Tipo", "Valor"])
        layout.addWidget(self.tbl_extrato, 1)
        return w

    # ----------------------------------------------------------
    # ABA 5: CHECKLIST DE DADOS
    # ----------------------------------------------------------
    def _build_tab_checklist(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(12)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Mês de referência:"))
        self.cmb_chk_month = QComboBox()
        self.cmb_chk_month.setMinimumWidth(110)
        self.cmb_chk_month.currentIndexChanged.connect(self._refresh_checklist_tab)
        ctrl.addWidget(self.cmb_chk_month)
        ctrl.addStretch()

        btn_reval = QPushButton("Revalidar")
        btn_reval.clicked.connect(self.reload_data)
        ctrl.addWidget(btn_reval)

        btn_imp_pasta_chk = QPushButton("Importar pasta")
        btn_imp_pasta_chk.clicked.connect(lambda: self.import_folder_dialog())
        ctrl.addWidget(btn_imp_pasta_chk)

        btn_sync_chk = QPushButton("Sincronizar pasta dados/")
        btn_sync_chk.setObjectName("PrimaryButton")
        btn_sync_chk.clicked.connect(lambda: self.start_sync(force_reload=False))
        ctrl.addWidget(btn_sync_chk)
        layout.addLayout(ctrl)

        k_row = QHBoxLayout()
        k_row.setSpacing(12)
        self.kpi_chk_score = MetricCard("Completude do mês")
        self.kpi_chk_pending = MetricCard("Pendências")
        self.kpi_chk_files = MetricCard("Fontes no mês")
        for c in (self.kpi_chk_score, self.kpi_chk_pending, self.kpi_chk_files):
            k_row.addWidget(c)
        layout.addLayout(k_row)

        self.pb_chk_progress = QProgressBar()
        self.pb_chk_progress.setRange(0, 100)
        self.pb_chk_progress.setTextVisible(False)
        self.pb_chk_progress.setFixedHeight(8)
        layout.addWidget(self.pb_chk_progress)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        self.chk_sections_layout = QVBoxLayout(inner)
        self.chk_sections_layout.setContentsMargins(0, 2, 0, 8)
        self.chk_sections_layout.setSpacing(12)
        scroll.setWidget(inner)
        layout.addWidget(scroll, 1)
        return w

    # ----------------------------------------------------------
    # ABA 6: CONFIGURAÇÕES
    # ----------------------------------------------------------
    def _build_tab_config(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setContentsMargins(0, 8, 0, 8)
        grid.setSpacing(14)

        # Card Benefícios VA / VT
        card_ben = QFrame()
        card_ben.setObjectName("Card")
        cb_lay = QVBoxLayout(card_ben)
        cb_lay.setContentsMargins(16, 14, 16, 14)
        lbl_b = QLabel("Benefícios mensais (VA / VT)")
        lbl_b.setObjectName("SectionTitle")
        cb_lay.addWidget(lbl_b)

        form_b = QFormLayout()
        self.spn_va = QDoubleSpinBox()
        self.spn_va.setRange(0.0, 10000.0)
        self.spn_va.setSingleStep(10.0)
        self.spn_vt = QDoubleSpinBox()
        self.spn_vt.setRange(0.0, 10000.0)
        self.spn_vt.setSingleStep(10.0)
        self.chk_ben_active = QCheckBox("Lançar automaticamente todo dia 01")
        form_b.addRow("Vale-Alimentação (R$):", self.spn_va)
        form_b.addRow("Vale-Transporte (R$):", self.spn_vt)
        form_b.addRow("", self.chk_ben_active)
        cb_lay.addLayout(form_b)

        btn_save_ben = QPushButton("Salvar benefícios")
        btn_save_ben.clicked.connect(self.save_benefits)
        cb_lay.addWidget(btn_save_ben, alignment=Qt.AlignLeft)
        cb_lay.addStretch()

        # Card Sistema
        card_sys = QFrame()
        card_sys.setObjectName("Card")
        cs_lay = QVBoxLayout(card_sys)
        cs_lay.setContentsMargins(16, 14, 16, 14)
        lbl_s = QLabel("Sistema")
        lbl_s.setObjectName("SectionTitle")
        cs_lay.addWidget(lbl_s)

        form_s = QFormLayout()
        self.txt_pdf_pw = QLineEdit()
        self.txt_pdf_pw.setPlaceholderText("Senhas separadas por vírgula")
        self.chk_notify_bills = QCheckBox("Notificar vencimentos (próximos 7 dias) no GNOME ao abrir")
        self.chk_notify_bills.stateChanged.connect(self.save_notify_pref)
        form_s.addRow("Senhas de PDF:", self.txt_pdf_pw)
        form_s.addRow("", self.chk_notify_bills)
        cs_lay.addLayout(form_s)

        sys_btns = QHBoxLayout()
        btn_save_pw = QPushButton("Salvar senhas")
        btn_save_pw.clicked.connect(self.save_pdf_passwords)
        btn_backup = QPushButton("Fazer backup")
        btn_backup.clicked.connect(self.backup_db_dialog)
        btn_restore = QPushButton("Restaurar backup")
        btn_restore.clicked.connect(self.restore_db_dialog)
        btn_rebuild = QPushButton("Reprocessar banco")
        btn_rebuild.setObjectName("DangerButton")
        btn_rebuild.clicked.connect(self.confirm_rebuild_db)
        sys_btns.addWidget(btn_save_pw)
        sys_btns.addWidget(btn_backup)
        sys_btns.addWidget(btn_restore)
        sys_btns.addWidget(btn_rebuild)
        sys_btns.addStretch()
        cs_lay.addLayout(sys_btns)
        cs_lay.addStretch()

        # Card Contracheques & FGTS
        card_cc = QFrame()
        card_cc.setObjectName("Card")
        cc_lay = QVBoxLayout(card_cc)
        cc_lay.setContentsMargins(16, 14, 16, 14)
        lbl_cc = QLabel("Contracheques & FGTS")
        lbl_cc.setObjectName("SectionTitle")
        cc_lay.addWidget(lbl_cc)
        self.lbl_cc_summary = QLabel("")
        self.lbl_cc_summary.setObjectName("Muted")
        cc_lay.addWidget(self.lbl_cc_summary)
        self.tbl_cc = QTableWidget()
        setup_table(self.tbl_cc, ["Mês", "Bruto", "Descontos", "Líquido", "FGTS"])
        self.tbl_cc.setMinimumHeight(170)
        cc_lay.addWidget(self.tbl_cc)

        # Card Arquivos Processados
        card_files = QFrame()
        card_files.setObjectName("Card")
        cf_lay = QVBoxLayout(card_files)
        cf_lay.setContentsMargins(16, 14, 16, 14)
        lbl_cf = QLabel("Arquivos processados")
        lbl_cf.setObjectName("SectionTitle")
        cf_lay.addWidget(lbl_cf)
        self.tbl_files = QTableWidget()
        setup_table(self.tbl_files, ["Arquivo", "Status", "Transações", "Processado em"])
        self.tbl_files.setMinimumHeight(170)
        cf_lay.addWidget(self.tbl_files)

        grid.addWidget(card_ben, 0, 0)
        grid.addWidget(card_sys, 0, 1)
        grid.addWidget(card_cc, 1, 0)
        grid.addWidget(card_files, 1, 1)

        scroll.setWidget(inner)
        return scroll

    # ==========================================================
    # CARREGAMENTO E ATUALIZAÇÃO DE DADOS
    # ==========================================================
    def reload_data(self):
        raw = database.get_all_transactions()
        if raw:
            self.df_all = pd.DataFrame(raw)
            self.df_all["data_dt"] = pd.to_datetime(self.df_all["data"])
            self.df_all["mes_ano"] = self.df_all["data_dt"].dt.strftime("%Y-%m")
        else:
            self.df_all = pd.DataFrame()

        cc_rows = database.get_all_contracheques()
        self.df_cc = pd.DataFrame(cc_rows) if cc_rows else pd.DataFrame()

        self._building = True
        cur_period = self.cmb_period.currentText()
        self.cmb_period.clear()
        meses = sorted(self.df_all["mes_ano"].unique(), reverse=True) if not self.df_all.empty else []
        self.cmb_period.addItems(["Todos"] + list(meses))
        if cur_period and self.cmb_period.findText(cur_period) >= 0:
            self.cmb_period.setCurrentText(cur_period)

        cur_cat = self.cmb_ext_cat.currentText()
        self.cmb_ext_cat.clear()
        cats = ["Todas"] + (sorted(self.df_all["categoria"].unique().tolist()) if not self.df_all.empty else [])
        self.cmb_ext_cat.addItems(cats)
        if cur_cat and self.cmb_ext_cat.findText(cur_cat) >= 0:
            self.cmb_ext_cat.setCurrentText(cur_cat)

        self.spn_va.setValue(float(database.get_config("vale_alimentacao_valor", "460.00").replace(",", ".")))
        self.spn_vt.setValue(float(database.get_config("vale_transporte_valor", "250.00").replace(",", ".")))
        self.chk_ben_active.setChecked(database.get_config("beneficios_ativos", "1") == "1")
        self.txt_pdf_pw.setText(database.get_config("pdf_passwords", ""))
        self.chk_notify_bills.setChecked(database.get_config("notificar_vencimentos", "1") == "1")

        vavt_total = database.get_benefits_monthly_total()
        self.chk_div_vavt.setText(f"Incluir VA/VT (+{fmt_brl(vavt_total)})")
        self.chk_div_vavt.setEnabled(vavt_total > 0)
        if vavt_total == 0:
            self.chk_div_vavt.setChecked(False)

        cur_chk_m = self.cmb_chk_month.currentText()
        chk_months = sorted({datetime.now().strftime("%Y-%m"), *meses}, reverse=True)
        self.cmb_chk_month.clear()
        self.cmb_chk_month.addItems(chk_months)
        if cur_chk_m and cur_chk_m in chk_months:
            self.cmb_chk_month.setCurrentText(cur_chk_m)

        cur_div_m = self.cmb_div_month.currentText()
        if not self.df_all.empty and "conta_tipo" in self.df_all.columns:
            cc_m = self.df_all[self.df_all["conta_tipo"] == "Conta Corrente"]["mes_ano"]
            min_plan_m = str(cc_m.min()) if not cc_m.empty else ""
            meses_plan = [m for m in meses if not min_plan_m or m >= min_plan_m] or meses[:1]
        else:
            meses_plan = [datetime.now().strftime("%Y-%m")]
        self.cmb_div_month.clear()
        self.cmb_div_month.addItems(meses_plan)
        if cur_div_m and cur_div_m in meses_plan:
            self.cmb_div_month.setCurrentText(cur_div_m)
        else:
            cc_meses = set()
            if not self.df_cc.empty and "data_pagamento" in self.df_cc.columns:
                cc_meses = {str(d)[:7] for d in self.df_cc["data_pagamento"] if d}
            match_cc = [m for m in meses_plan if m in cc_meses]
            if match_cc:
                self.cmb_div_month.setCurrentText(match_cc[0])
            elif meses_plan:
                self.cmb_div_month.setCurrentText(meses_plan[0])
        self._building = False

        self._on_div_month_changed()
        self.refresh_views()
        self._refresh_config_tab()
        self.status_bar.showMessage(f"{len(self.df_all)} transações carregadas · Banco local SQLite")

    def _get_filtered_dfs(self):
        if self.df_all.empty:
            return pd.DataFrame(), pd.DataFrame()
        df_f = self.df_all.copy()
        period = self.cmb_period.currentText()
        if period and period != "Todos":
            df_f = df_f[df_f["mes_ano"] == period]
        if not self.chk_inss.isChecked():
            df_f = df_f[df_f["categoria"] != "Impostos & INSS (Folha)"]
        df_calc = (
            df_f[df_f["tipo_movimentacao"].isin(["Despesa", "Receita"])]
            if self.chk_hide_transfers.isChecked()
            else df_f.copy()
        )
        return df_f, df_calc

    def refresh_views(self):
        if self._building:
            return
        self._refresh_resumo_tab()
        self._refresh_forecast_tab()
        self._refresh_division_cards()
        self._refresh_patrimonio_tab()
        self._refresh_cards_tab()
        self._refresh_extrato_tab()
        self._refresh_checklist_tab()

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: RESUMO
    # ----------------------------------------------------------
    def toggle_theme(self):
        next_theme = "dark" if self.theme == "light" else "light"
        database.set_config("tema", next_theme)
        self._apply_theme(next_theme, redraw=True)

    def _apply_theme(self, theme: str, redraw: bool = True):
        self.theme = theme
        p = THEME_PALETTES[theme]
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(theme))
        self.btn_theme.setText("Claro" if theme == "dark" else "Escuro")
        self.lbl_alert_bills.setStyleSheet(f"color: {p['alert_text']}; font-weight: 500;")
        if redraw:
            self.refresh_views()

    def _p(self) -> dict:
        return THEME_PALETTES[self.theme]

    def _refresh_resumo_tab(self):
        self._refresh_bills_banner()
        p = self._p()
        df_f, df_c = self._get_filtered_dfs()
        if df_f.empty:
            for c in (self.kpi_receitas, self.kpi_despesas, self.kpi_saldo, self.kpi_cartoes):
                c.set_data("R$ 0,00")
            self.chart_monthly.reset_axes(self.theme)
            self.chart_monthly.draw()
            self.chart_categories.reset_axes(self.theme)
            self.chart_categories.draw()
            return

        receitas = float(df_c[df_c["tipo_movimentacao"] == "Receita"]["valor"].sum())
        despesas = float(df_c[df_c["tipo_movimentacao"] == "Despesa"]["valor"].sum())
        saldo = receitas - despesas
        cartoes = float(
            df_f[(df_f["conta_tipo"] == "Cartão de Crédito") & (df_f["tipo_movimentacao"] == "Despesa")]["valor"].sum()
        )

        # Comparativo com o mês anterior quando um mês específico está selecionado
        period = self.cmb_period.currentText()
        sub_rec = sub_desp = sub_saldo = sub_cart = ""
        if period and period != "Todos":
            prev_m = analytics.add_months(period, -1)
            df_prev = self.df_all[self.df_all["mes_ano"] == prev_m]
            if not self.chk_inss.isChecked():
                df_prev = df_prev[df_prev["categoria"] != "Impostos & INSS (Folha)"]
            if not df_prev.empty:
                df_prev_c = (
                    df_prev[df_prev["tipo_movimentacao"].isin(["Despesa", "Receita"])]
                    if self.chk_hide_transfers.isChecked()
                    else df_prev
                )
                p_rec = float(df_prev_c[df_prev_c["tipo_movimentacao"] == "Receita"]["valor"].sum())
                p_desp = float(df_prev_c[df_prev_c["tipo_movimentacao"] == "Despesa"]["valor"].sum())
                p_saldo = p_rec - p_desp
                p_cart = float(
                    df_prev[(df_prev["conta_tipo"] == "Cartão de Crédito") & (df_prev["tipo_movimentacao"] == "Despesa")]["valor"].sum()
                )
                sub_rec = self._fmt_pct_delta(receitas, p_rec, prev_m)
                sub_desp = self._fmt_pct_delta(despesas, p_desp, prev_m)
                sub_saldo = self._fmt_val_delta(saldo, p_saldo, prev_m)
                sub_cart = self._fmt_pct_delta(cartoes, p_cart, prev_m)
        else:
            n_meses = df_f["mes_ano"].nunique()
            sub_rec = sub_desp = sub_saldo = sub_cart = f"{n_meses} meses · clique nas barras para filtrar"

        self.kpi_receitas.set_data(fmt_brl(receitas), sub_rec, value_color=p["income"])
        self.kpi_despesas.set_data(fmt_brl(despesas), sub_desp, value_color=p["expense"])
        self.kpi_saldo.set_data(fmt_brl(saldo), sub_saldo, value_color=p["income"] if saldo >= 0 else p["expense"])
        self.kpi_cartoes.set_data(fmt_brl(cartoes), sub_cart)

        # Gráfico 1: Evolução mensal
        self.chart_monthly.reset_axes(self.theme)
        self._monthly_bar_targets = []
        df_mes = self.df_all[self.df_all["tipo_movimentacao"].isin(["Despesa", "Receita"])]
        if not self.chk_inss.isChecked():
            df_mes = df_mes[df_mes["categoria"] != "Impostos & INSS (Folha)"]
        if not df_mes.empty:
            piv = df_mes.pivot_table(index="mes_ano", columns="tipo_movimentacao", values="valor", aggfunc="sum", fill_value=0)
            months = piv.index.tolist()
            x = list(range(len(months)))
            w = 0.36
            rec_vals = piv["Receita"].tolist() if "Receita" in piv.columns else [0] * len(months)
            desp_vals = piv["Despesa"].tolist() if "Despesa" in piv.columns else [0] * len(months)

            rec_bars = self.chart_monthly.ax.bar([i - w / 2 for i in x], rec_vals, width=w, label="Receita", color=p["income"])
            desp_bars = self.chart_monthly.ax.bar([i + w / 2 for i in x], desp_vals, width=w, label="Despesa", color=p["expense"])
            for bar, m_str in zip(rec_bars, months):
                self._monthly_bar_targets.append((bar, m_str))
            for bar, m_str in zip(desp_bars, months):
                self._monthly_bar_targets.append((bar, m_str))
            self.chart_monthly.ax.set_xticks(x)
            self.chart_monthly.ax.set_xticklabels(months)
            self.chart_monthly.ax.yaxis.grid(True, linestyle="--", alpha=0.25, color=p["muted"])
            self.chart_monthly.ax.set_axisbelow(True)
            leg = self.chart_monthly.ax.legend(
                frameon=False,
                loc="lower right",
                bbox_to_anchor=(1.0, 1.02),
                ncol=2,
            )
            for txt in leg.get_texts():
                txt.set_color(p["text"])
        self.chart_monthly.fig.tight_layout()
        self.chart_monthly.draw()

        # Gráfico 2: Despesas por categoria
        self.chart_categories.reset_axes(self.theme)
        self._category_bar_targets = []
        df_cat = df_c[df_c["tipo_movimentacao"] == "Despesa"]
        if not df_cat.empty:
            cat_agg = df_cat.groupby("categoria")["valor"].sum().sort_values(ascending=True).tail(10)
            cats = cat_agg.index.tolist()
            bars = self.chart_categories.ax.barh(cats, cat_agg.values.tolist(), color=p["plan_bar"], height=0.62)
            for bar, cat_name in zip(bars, cats):
                self._category_bar_targets.append((bar, cat_name))
            max_v = float(cat_agg.max()) if len(cat_agg) else 1.0
            self.chart_categories.ax.set_xlim(0, max_v * 1.28)
            for bar, val in zip(bars, cat_agg.values):
                self.chart_categories.ax.text(
                    val + max_v * 0.02,
                    bar.get_y() + bar.get_height() / 2,
                    fmt_brl(float(val)),
                    va="center",
                    fontsize=8.5,
                    color=p["text_sec"],
                )
            self.chart_categories.ax.xaxis.set_visible(False)
            self.chart_categories.ax.spines["bottom"].set_visible(False)
        self.chart_categories.fig.tight_layout()
        self.chart_categories.draw()

    @staticmethod
    def _fmt_pct_delta(curr: float, prev: float, prev_label: str) -> str:
        if prev <= 0:
            return f"sem base em {prev_label}"
        pct = ((curr - prev) / prev) * 100.0
        sign = "+" if pct >= 0 else ""
        return f"{sign}{pct:.1f}% vs {prev_label}".replace(".", ",")

    @staticmethod
    def _fmt_val_delta(curr: float, prev: float, prev_label: str) -> str:
        diff = curr - prev
        sign = "+" if diff >= 0 else "-"
        return f"{sign}{fmt_brl(abs(diff))} vs {prev_label}"

    def _on_monthly_chart_click(self, event):
        if event.inaxes != self.chart_monthly.ax:
            return
        for bar, m_str in self._monthly_bar_targets:
            if bar.contains(event)[0]:
                if self.cmb_period.currentText() == m_str:
                    self.cmb_period.setCurrentText("Todos")
                    self.status_bar.showMessage("Período redefinido para Todos.", 3000)
                elif self.cmb_period.findText(m_str) >= 0:
                    self.cmb_period.setCurrentText(m_str)
                    self.status_bar.showMessage(f"Período filtrado para {m_str}.", 3000)
                return

    def _on_category_chart_click(self, event):
        if event.inaxes != self.chart_categories.ax:
            return
        for bar, cat_name in self._category_bar_targets:
            if bar.contains(event)[0]:
                self.txt_search.clear()
                if self.cmb_ext_cat.findText(cat_name) >= 0:
                    self.cmb_ext_cat.setCurrentText(cat_name)
                self.cmb_ext_tipo.setCurrentText("Despesa")
                self.tabs.setCurrentIndex(3)
                self.status_bar.showMessage(f"Extrato filtrado por categoria: {cat_name}", 4000)
                return

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: PREVISÃO
    # ----------------------------------------------------------
    def _refresh_forecast_tab(self):
        self.df_forecast, fc_info = analytics.build_forecast_and_comparison(
            self.df_all,
            custom_forecasts=database.get_custom_forecasts(),
            custom_fixed=database.get_custom_fixed_expenses(),
            include_inss=self.chk_inss.isChecked(),
            contracheques=self.df_cc.to_dict("records") if not self.df_cc.empty else [],
            beneficios_mensal=database.get_benefits_monthly_total(),
        )
        cur_m = self.cmb_fc_month.currentText()
        self.cmb_fc_month.blockSignals(True)
        self.cmb_fc_month.clear()
        if not self.df_forecast.empty:
            meses_fc = self.df_forecast["Mês/Ano"].tolist()
            self.cmb_fc_month.addItems(meses_fc)
            ultimo_fc = fc_info.get("ultimo_mes_dados")
            if cur_m in meses_fc:
                self.cmb_fc_month.setCurrentText(cur_m)
            elif ultimo_fc and ultimo_fc in meses_fc:
                self.cmb_fc_month.setCurrentText(ultimo_fc)
            else:
                self.cmb_fc_month.setCurrentText(meses_fc[0])
        self.cmb_fc_month.blockSignals(False)

        self._update_forecast_kpis()

        p = self._p()
        self.chart_forecast.reset_axes(self.theme)
        if not self.df_forecast.empty:
            months = self.df_forecast["Mês/Ano"].tolist()
            x = list(range(len(months)))
            w = 0.36
            self.chart_forecast.ax.bar(
                [i - w / 2 for i in x],
                self.df_forecast["Previsto / Meta Total (R$)"].tolist(),
                width=w,
                label="Previsto",
                color=p["plan_bar"],
            )
            self.chart_forecast.ax.bar(
                [i + w / 2 for i in x],
                self.df_forecast["Gasto Realizado (R$)"].tolist(),
                width=w,
                label="Realizado",
                color=p["expense"],
            )
            self.chart_forecast.ax.set_xticks(x)
            self.chart_forecast.ax.set_xticklabels(months, rotation=20)
            self.chart_forecast.ax.yaxis.grid(True, linestyle="--", alpha=0.25, color=p["muted"])
            self.chart_forecast.ax.set_axisbelow(True)
            leg = self.chart_forecast.ax.legend(
                frameon=False,
                loc="lower right",
                bbox_to_anchor=(1.0, 1.02),
                ncol=2,
            )
            for txt in leg.get_texts():
                txt.set_color(p["text"])
        self.chart_forecast.fig.tight_layout()
        self.chart_forecast.draw()

        self.tbl_forecast.setSortingEnabled(False)
        self.tbl_forecast.setRowCount(len(self.df_forecast))
        for r_idx, (_, r) in enumerate(self.df_forecast.iterrows()):
            self.tbl_forecast.setItem(r_idx, 0, QTableWidgetItem(str(r["Mês/Ano"])))
            self.tbl_forecast.setItem(r_idx, 1, NumericTableItem(fmt_brl(r["Previsto / Meta Total (R$)"]), float(r["Previsto / Meta Total (R$)"])))
            self.tbl_forecast.setItem(r_idx, 2, NumericTableItem(fmt_brl(r["Gasto Realizado (R$)"]), float(r["Gasto Realizado (R$)"])))
            dif = float(r["Diferença (Previsto - Realizado)"])
            dif_item = NumericTableItem(fmt_brl(dif), dif)
            dif_item.setForeground(QColor(COLOR_INCOME if dif >= 0 else COLOR_EXPENSE))
            self.tbl_forecast.setItem(r_idx, 3, dif_item)
            self.tbl_forecast.setItem(r_idx, 4, NumericTableItem(fmt_brl(r["Parcelas de Cartão no Mês (R$)"]), float(r["Parcelas de Cartão no Mês (R$)"])))
            self.tbl_forecast.setItem(r_idx, 5, QTableWidgetItem(str(r["Status do Mês"])))
        self.tbl_forecast.setSortingEnabled(True)

    def _update_forecast_kpis(self):
        if self.df_forecast.empty:
            return
        m = self.cmb_fc_month.currentText()
        match = self.df_forecast[self.df_forecast["Mês/Ano"] == m]
        if match.empty:
            return
        row = match.iloc[0]
        prev_v = float(row["Previsto / Meta Total (R$)"])
        real_v = float(row["Gasto Realizado (R$)"])
        dif_v = float(row["Diferença (Previsto - Realizado)"])
        self.kpi_fc_prev.set_data(fmt_brl(prev_v), str(row["Origem da Previsão"]))
        self.kpi_fc_real.set_data(fmt_brl(real_v))
        self.kpi_fc_diff.lbl_title.setText("Economia" if dif_v >= 0 else "Acima do previsto")
        self.kpi_fc_diff.set_data(fmt_brl(abs(dif_v)), value_color=COLOR_INCOME if dif_v >= 0 else COLOR_EXPENSE)

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: DIVISÃO DO SALÁRIO
    # ----------------------------------------------------------
    def _on_div_month_changed(self):
        if self._building:
            return
        mes = self.cmb_div_month.currentText()
        sal_padrao = float(database.get_config("salario_base_planejamento", "3000.00").replace(",", "."))
        if not self.df_cc.empty and mes:
            cc_match = self.df_cc[self.df_cc["data_pagamento"].str.startswith(mes)]
            if not cc_match.empty:
                sal_padrao = round(float(cc_match["salario_liquido"].sum()), 2)
        self.spn_renda_base.blockSignals(True)
        self.spn_renda_base.setValue(sal_padrao)
        self.spn_renda_base.blockSignals(False)
        self._refresh_division_cards()

    def _refresh_division_cards(self):
        if self._building:
            return
        while self.div_cards_grid.count():
            item = self.div_cards_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        mes = self.cmb_div_month.currentText()
        incluir_vavt = self.chk_div_vavt.isChecked()
        renda_efetiva = self.spn_renda_base.value() + (database.get_benefits_monthly_total() if incluir_vavt else 0.0)
        df_mes = self.df_all[self.df_all["mes_ano"] == mes] if not self.df_all.empty else pd.DataFrame()
        df_div = analytics.calculate_income_division(
            df_mes,
            renda_base=renda_efetiva,
            division_rules=database.get_income_division(),
            ignore_benefits_in_salary_split=(not incluir_vavt),
        )

        for idx, (_, row) in enumerate(df_div.iterrows()):
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 14, 16, 14)
            cl.setSpacing(6)

            ideal = float(row["Ideal / Planejado (R$)"])
            real = float(row["Realizado no Mês (R$)"])
            pct = int(min(100, (real / ideal) * 100)) if ideal > 0 else 0

            lbl_name = QLabel(str(row["Grupo de Destino"]))
            lbl_name.setObjectName("SectionTitle")
            lbl_val = QLabel(f"{fmt_brl(real)}  /  {fmt_brl(ideal)}")
            lbl_val.setObjectName("MetricValue")
            lbl_val.setStyleSheet("font-size: 17px;")

            pb = QProgressBar()
            pb.setValue(pct)
            pb.setTextVisible(False)
            if "🔴" in str(row["Status"]):
                pb.setStyleSheet("QProgressBar::chunk { background-color: #dc2626; border-radius: 4px; }")

            lbl_st = QLabel(f"{row['Regra Definida']} · {row['Status']}")
            lbl_st.setObjectName("Muted")
            lbl_st.setWordWrap(True)

            cl.addWidget(lbl_name)
            cl.addWidget(lbl_val)
            cl.addWidget(pb)
            cl.addWidget(lbl_st)

            self.div_cards_grid.addWidget(card, idx // 2, idx % 2)

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: METAS & PATRIMÔNIO
    # ----------------------------------------------------------
    def _refresh_patrimonio_tab(self):
        while self.pat_cards_grid.count():
            item = self.pat_cards_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        items = database.get_patrimonio_metas()
        fgts_total = float(self.df_cc["fgts_deposito"].sum()) if not self.df_cc.empty else 0.0
        guardado_itens = sum(float(x["valor_atual"]) for x in items)
        patrimonio_total = guardado_itens + fgts_total

        metas_com_alvo = [x for x in items if float(x["valor_meta"]) > 0]
        soma_meta_atual = sum(float(x["valor_atual"]) for x in metas_com_alvo)
        soma_meta_alvo = sum(float(x["valor_meta"]) for x in metas_com_alvo)

        self.kpi_pat_total.set_data(
            fmt_brl(patrimonio_total),
            f"{fmt_brl(guardado_itens)} em reservas/metas + FGTS",
            value_color=COLOR_INCOME,
        )
        self.kpi_pat_fgts.set_data(fmt_brl(fgts_total), "Acumulado nos contracheques")
        if soma_meta_alvo > 0:
            pct_global = min(100.0, (soma_meta_atual / soma_meta_alvo) * 100.0)
            self.kpi_pat_metas.set_data(
                f"{pct_global:.0f}%",
                f"{fmt_brl(soma_meta_atual)} de {fmt_brl(soma_meta_alvo)}",
            )
        else:
            self.kpi_pat_metas.set_data("—", "Sem metas com alvo definido")

        if not items:
            empty_lbl = QLabel("Nenhuma reserva ou meta cadastrada ainda. Clique em '+ Adicionar' para começar.")
            empty_lbl.setObjectName("Muted")
            self.pat_cards_grid.addWidget(empty_lbl, 0, 0)
            return

        for idx, it in enumerate(items):
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 14, 16, 14)
            cl.setSpacing(6)

            top_r = QHBoxLayout()
            lbl_name = QLabel(it["nome"])
            lbl_name.setObjectName("SectionTitle")
            lbl_tipo = QLabel(it["tipo"])
            lbl_tipo.setObjectName("Muted")
            btn_upd = QPushButton("Atualizar")
            btn_upd.setFixedHeight(26)
            btn_upd.clicked.connect(lambda checked=False, row_item=it: self.open_patrimonio_dialog(row_item))
            top_r.addWidget(lbl_name)
            top_r.addSpacing(6)
            top_r.addWidget(lbl_tipo)
            top_r.addStretch()
            top_r.addWidget(btn_upd)
            cl.addLayout(top_r)

            atual = float(it["valor_atual"])
            meta = float(it["valor_meta"])
            if meta > 0:
                pct = int(min(100, (atual / meta) * 100))
                lbl_val = QLabel(f"{fmt_brl(atual)}  /  {fmt_brl(meta)}")
                lbl_val.setObjectName("MetricValue")
                lbl_val.setStyleSheet("font-size: 17px;")
                pb = QProgressBar()
                pb.setValue(pct)
                pb.setTextVisible(False)
                rest = max(0.0, meta - atual)
                sub_txt = "Meta atingida!" if rest == 0 else f"{pct}% concluído · faltam {fmt_brl(rest)}"
                lbl_sub = QLabel(sub_txt)
                lbl_sub.setObjectName("Muted")
                cl.addWidget(lbl_val)
                cl.addWidget(pb)
                cl.addWidget(lbl_sub)
            else:
                lbl_val = QLabel(fmt_brl(atual))
                lbl_val.setObjectName("MetricValue")
                lbl_val.setStyleSheet(f"font-size: 18px; color: {COLOR_INCOME};")
                cl.addWidget(lbl_val)

            self.pat_cards_grid.addWidget(card, idx // 2, idx % 2)

    def open_patrimonio_dialog(self, existing: Optional[dict] = None):
        dlg = QDialog(self)
        dlg.setWindowTitle("Atualizar item" if existing else "Nova reserva ou meta")
        dlg.setMinimumWidth(380)
        lay = QFormLayout(dlg)

        txt_nome = QLineEdit(existing["nome"] if existing else "")
        txt_nome.setPlaceholderText("Ex: Reserva de emergência, Caixinha, Viagem")
        if existing:
            txt_nome.setReadOnly(True)

        cmb_tipo = QComboBox()
        cmb_tipo.addItems(["Reserva / Conta", "Investimento", "Meta"])
        if existing and existing["tipo"] in ("Reserva / Conta", "Investimento", "Meta"):
            cmb_tipo.setCurrentText(existing["tipo"])

        spn_atual = QDoubleSpinBox()
        spn_atual.setRange(0.0, 10000000.0)
        spn_atual.setDecimals(2)
        spn_atual.setSingleStep(100.0)
        spn_atual.setPrefix("R$ ")
        spn_atual.setValue(float(existing["valor_atual"]) if existing else 0.0)

        spn_meta = QDoubleSpinBox()
        spn_meta.setRange(0.0, 10000000.0)
        spn_meta.setDecimals(2)
        spn_meta.setSingleStep(500.0)
        spn_meta.setPrefix("R$ ")
        spn_meta.setValue(float(existing["valor_meta"]) if existing else 0.0)

        lay.addRow("Nome:", txt_nome)
        lay.addRow("Tipo:", cmb_tipo)
        lay.addRow("Valor atual:", spn_atual)
        lay.addRow("Meta (opcional, 0 = sem meta):", spn_meta)

        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted and txt_nome.text().strip():
            database.upsert_patrimonio_meta(
                txt_nome.text().strip(),
                cmb_tipo.currentText(),
                spn_atual.value(),
                spn_meta.value(),
            )
            self._refresh_patrimonio_tab()
            self._refresh_checklist_tab()
            self.status_bar.showMessage(f"'{txt_nome.text().strip()}' salvo.", 4000)

    def open_remove_patrimonio_dialog(self):
        items = database.get_patrimonio_metas()
        if not items:
            QMessageBox.information(self, "Metas & Patrimônio", "Nenhum item cadastrado.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Remover item")
        lay = QFormLayout(dlg)
        cmb = QComboBox()
        id_map = {}
        for it in items:
            label = f"{it['nome']} ({fmt_brl(it['valor_atual'])})"
            id_map[label] = it["id"]
            cmb.addItem(label)
        lay.addRow("Selecione:", cmb)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted:
            database.delete_patrimonio_meta(id_map[cmb.currentText()])
            self._refresh_patrimonio_tab()
            self._refresh_checklist_tab()

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: CARTÕES & FIXOS
    # ----------------------------------------------------------
    def _refresh_cards_tab(self):
        custom_fixed = database.get_custom_fixed_expenses()
        df_fixed = analytics.detect_fixed_expenses(self.df_all, custom_fixed)
        df_inst, _ = analytics.extract_installment_plans(self.df_all)

        soma_fixos = float(df_fixed["Valor Mensal Fixo (R$)"].sum()) if not df_fixed.empty else 0.0
        ativas = df_inst[df_inst["Status"].str.contains("Ativo")] if not df_inst.empty else pd.DataFrame()
        soma_parc = float(ativas["Valor da Parcela (R$)"].sum()) if not ativas.empty else 0.0
        restante = float(ativas["Saldo Restante a Pagar (R$)"].sum()) if not ativas.empty else 0.0

        self.kpi_fixos.set_data(fmt_brl(soma_fixos))
        self.kpi_parcelas.set_data(fmt_brl(soma_parc))
        self.kpi_restante.set_data(fmt_brl(restante))

        df_show = df_inst if self.chk_show_paid.isChecked() else ativas
        self.tbl_installments.setSortingEnabled(False)
        self.tbl_installments.setRowCount(len(df_show))
        for r_idx, (_, r) in enumerate(df_show.iterrows()):
            self.tbl_installments.setItem(r_idx, 0, QTableWidgetItem(str(r["Compra / Descrição"])))
            self.tbl_installments.setItem(r_idx, 1, QTableWidgetItem(str(r["Cartão"])))
            self.tbl_installments.setItem(r_idx, 2, QTableWidgetItem(str(r["Última Parcela Lida"])))
            self.tbl_installments.setItem(r_idx, 3, NumericTableItem(fmt_brl(r["Valor da Parcela (R$)"]), float(r["Valor da Parcela (R$)"])))
            self.tbl_installments.setItem(r_idx, 4, NumericTableItem(fmt_brl(r["Saldo Restante a Pagar (R$)"]), float(r["Saldo Restante a Pagar (R$)"])))
            self.tbl_installments.setItem(r_idx, 5, QTableWidgetItem(str(r["Término Previsto"])))
        self.tbl_installments.setSortingEnabled(True)

        self.tbl_fixed.setSortingEnabled(False)
        self.tbl_fixed.setRowCount(len(df_fixed))
        for r_idx, (_, r) in enumerate(df_fixed.iterrows()):
            self.tbl_fixed.setItem(r_idx, 0, QTableWidgetItem(str(r["Nome / Assinatura"])))
            self.tbl_fixed.setItem(r_idx, 1, QTableWidgetItem(str(r["Origem / Cartão"])))
            self.tbl_fixed.setItem(r_idx, 2, QTableWidgetItem(str(r["Categoria"])))
            self.tbl_fixed.setItem(r_idx, 3, NumericTableItem(fmt_brl(r["Valor Mensal Fixo (R$)"]), float(r["Valor Mensal Fixo (R$)"])))
        self.tbl_fixed.setSortingEnabled(True)

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: EXTRATO
    # ----------------------------------------------------------
    def _get_extrato_view(self) -> pd.DataFrame:
        df_f, _ = self._get_filtered_dfs()
        if df_f.empty:
            return pd.DataFrame()
        df_v = df_f.copy()
        q = self.txt_search.text().strip()
        if q:
            df_v = df_v[
                df_v["descricao"].str.contains(q, case=False, na=False)
                | df_v["valor"].astype(str).str.contains(q, na=False)
            ]
        cat = self.cmb_ext_cat.currentText()
        if cat and cat != "Todas":
            df_v = df_v[df_v["categoria"] == cat]
        tipo = self.cmb_ext_tipo.currentText()
        if tipo and tipo != "Todos":
            df_v = df_v[df_v["tipo_movimentacao"] == tipo]
        return df_v

    def _refresh_extrato_tab(self):
        if self._building:
            return
        df_v = self._get_extrato_view()
        self.lbl_ext_count.setText(f"{len(df_v)} transações")

        self.tbl_extrato.setSortingEnabled(False)
        self.tbl_extrato.setRowCount(len(df_v))
        for r_idx, (_, r) in enumerate(df_v.iterrows()):
            data_item = QTableWidgetItem(str(r["data"]))
            data_item.setData(Qt.UserRole, str(r["id"]))
            self.tbl_extrato.setItem(r_idx, 0, data_item)
            self.tbl_extrato.setItem(r_idx, 1, QTableWidgetItem(str(r["banco"])))
            self.tbl_extrato.setItem(r_idx, 2, QTableWidgetItem(str(r["descricao"])))
            self.tbl_extrato.setItem(r_idx, 3, QTableWidgetItem(str(r["categoria"])))
            self.tbl_extrato.setItem(r_idx, 4, QTableWidgetItem(str(r["tipo_movimentacao"])))

            val = float(r["valor"])
            v_item = NumericTableItem(fmt_brl(val), val)
            if r["tipo_movimentacao"] == "Receita":
                v_item.setForeground(QColor(COLOR_INCOME))
            elif r["tipo_movimentacao"] == "Despesa":
                v_item.setForeground(QColor(COLOR_EXPENSE))
            self.tbl_extrato.setItem(r_idx, 5, v_item)
        self.tbl_extrato.setSortingEnabled(True)

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: CONFIGURAÇÕES
    # ----------------------------------------------------------
    def _refresh_config_tab(self):
        if not self.df_cc.empty:
            liq = float(self.df_cc["salario_liquido"].sum())
            fgts = float(self.df_cc["fgts_deposito"].sum())
            self.lbl_cc_summary.setText(f"Líquido acumulado: {fmt_brl(liq)}  ·  FGTS acumulado: {fmt_brl(fgts)}")
            self.tbl_cc.setSortingEnabled(False)
            self.tbl_cc.setRowCount(len(self.df_cc))
            for idx, (_, r) in enumerate(self.df_cc.iterrows()):
                self.tbl_cc.setItem(idx, 0, QTableWidgetItem(str(r["referencia"])))
                self.tbl_cc.setItem(idx, 1, NumericTableItem(fmt_brl(r["salario_bruto"]), float(r["salario_bruto"])))
                self.tbl_cc.setItem(idx, 2, NumericTableItem(fmt_brl(r["total_descontos"]), float(r["total_descontos"])))
                self.tbl_cc.setItem(idx, 3, NumericTableItem(fmt_brl(r["salario_liquido"]), float(r["salario_liquido"])))
                self.tbl_cc.setItem(idx, 4, NumericTableItem(fmt_brl(r["fgts_deposito"]), float(r["fgts_deposito"])))
            self.tbl_cc.setSortingEnabled(True)
        else:
            self.lbl_cc_summary.setText("Nenhum contracheque importado.")
            self.tbl_cc.setRowCount(0)

        files = database.get_processed_files()

        self.tbl_files.setSortingEnabled(False)
        self.tbl_files.setRowCount(len(files))
        for idx, f in enumerate(files):
            self.tbl_files.setItem(idx, 0, QTableWidgetItem(str(f["caminho"])))
            self.tbl_files.setItem(idx, 1, QTableWidgetItem(str(f["status"])))
            self.tbl_files.setItem(idx, 2, NumericTableItem(str(f["total_transacoes"]), float(f["total_transacoes"])))
            self.tbl_files.setItem(idx, 3, QTableWidgetItem(str(f["processado_em"])))
        self.tbl_files.setSortingEnabled(True)

    # ----------------------------------------------------------
    # ATUALIZAÇÃO: CHECKLIST DE DADOS
    # ----------------------------------------------------------
    def _refresh_checklist_tab(self):
        if self._building:
            return
        ref_m = self.cmb_chk_month.currentText() or datetime.now().strftime("%Y-%m")
        cc_list = self.df_cc.to_dict("records") if not self.df_cc.empty else []
        res = analytics.evaluate_data_checklist(
            df_all=self.df_all,
            contracheques=cc_list,
            processed_files=database.get_processed_files(),
            custom_fixed=database.get_custom_fixed_expenses(),
            patrimonio_metas=database.get_patrimonio_metas(),
            user_rules=database.get_user_rules(),
            custom_forecasts=database.get_custom_forecasts(),
            configs=database.get_all_configs(),
            ref_month=ref_m,
        )
        p = self._p()
        score = res["score_pct"]
        score_color = p["income"] if score >= 80 else ("#d97706" if score >= 40 else p["expense"])
        self.kpi_chk_score.set_data(f"{score}%", f"{res['ok_count']} de {res['total_required']} itens ok", value_color=score_color)
        pend_tot = res["pending_count"] + res["warn_count"]
        self.kpi_chk_pending.set_data(
            str(pend_tot),
            f"{res['pending_count']} obrig. · {res['warn_count']} atenção",
            value_color=p["expense"] if res["pending_count"] > 0 else ("#d97706" if res["warn_count"] > 0 else p["income"]),
        )
        self.kpi_chk_files.set_data(f"{res['sources_ok']}/{res['sources_required']}", f"Referência: {res['ref_month']}")
        self.pb_chk_progress.setValue(score)
        self.pb_chk_progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {score_color}; border-radius: 4px; }}")

        while self.chk_sections_layout.count():
            it = self.chk_sections_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        badge_styles = {
            "ok": ("OK", "#0f766e", "#ccfbf1") if self.theme == "light" else ("OK", "#5eead4", "#134e4a"),
            "warn": ("Atenção", "#92400e", "#fef3c7") if self.theme == "light" else ("Atenção", "#fde68a", "#451a03"),
            "pending": ("Pendente", "#991b1b", "#fee2e2") if self.theme == "light" else ("Pendente", "#fca5a5", "#450a0a"),
            "info": ("Opcional", p["muted"], p["surface_alt"]),
        }

        for sec in res["sections"]:
            card = QFrame()
            card.setObjectName("Card")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(16, 12, 16, 12)
            c_lay.setSpacing(8)
            lbl_sec = QLabel(sec["title"])
            lbl_sec.setObjectName("SectionTitle")
            c_lay.addWidget(lbl_sec)

            for idx, item in enumerate(sec["items"]):
                if idx > 0:
                    sep = QFrame()
                    sep.setFixedHeight(1)
                    sep.setStyleSheet(f"background-color: {p['border']};")
                    c_lay.addWidget(sep)

                row_w = QWidget()
                row_l = QHBoxLayout(row_w)
                row_l.setContentsMargins(0, 4, 0, 4)
                row_l.setSpacing(12)

                b_txt, b_fg, b_bg = badge_styles.get(item["status"], badge_styles["info"])
                badge = QLabel(b_txt)
                badge.setAlignment(Qt.AlignCenter)
                badge.setFixedWidth(74)
                badge.setStyleSheet(
                    f"background-color: {b_bg}; color: {b_fg}; border-radius: 6px; "
                    "padding: 3px 6px; font-size: 11px; font-weight: 600;"
                )
                row_l.addWidget(badge, alignment=Qt.AlignTop)

                txt_col = QVBoxLayout()
                txt_col.setSpacing(2)
                lbl_t = QLabel(item["title"])
                lbl_t.setStyleSheet("font-weight: 600;")
                lbl_d = QLabel(f"{item['detail']} · {item['impact']}")
                lbl_d.setObjectName("Muted")
                lbl_d.setWordWrap(True)
                txt_col.addWidget(lbl_t)
                txt_col.addWidget(lbl_d)
                row_l.addLayout(txt_col, 1)

                btn_act = QPushButton(item["action_label"])
                btn_act.clicked.connect(lambda checked=False, aid=item["action_id"]: self._handle_checklist_action(aid))
                row_l.addWidget(btn_act, alignment=Qt.AlignVCenter)
                c_lay.addWidget(row_w)

            self.chk_sections_layout.addWidget(card)
        self.chk_sections_layout.addStretch()

    def _handle_checklist_action(self, action_id: str):
        if action_id.startswith("import:"):
            self.import_file_dialog(default_folder=action_id.split(":", 1)[1])
        elif action_id == "plan:previsao":
            self.tabs.setCurrentIndex(1)
            self._switch_plan_mode(0)
            self.open_forecast_dialog()
        elif action_id == "plan:divisao":
            self.tabs.setCurrentIndex(1)
            self._switch_plan_mode(1)
        elif action_id == "plan:patrimonio":
            self.tabs.setCurrentIndex(1)
            self._switch_plan_mode(2)
            self.open_patrimonio_dialog()
        elif action_id == "tab:cartoes":
            self.tabs.setCurrentIndex(2)
            self.open_add_fixed_dialog()
        elif action_id == "extrato:Outros Gastos":
            self.tabs.setCurrentIndex(3)
            if self.cmb_ext_cat.findText("Outros Gastos") >= 0:
                self.cmb_ext_cat.setCurrentText("Outros Gastos")
        elif action_id == "dialog:rule":
            self.open_rule_dialog()
        elif action_id == "tab:config":
            self.tabs.setCurrentIndex(5)
        elif action_id == "sync":
            self.start_sync(force_reload=False)

    # ==========================================================
    # AÇÕES E DIÁLOGOS
    # ==========================================================
    def start_sync(self, force_reload: bool = False):
        if self.sync_worker and self.sync_worker.isRunning():
            return
        self.btn_sync.setEnabled(False)
        self.btn_sync.setText("Sincronizando...")
        self.status_bar.showMessage("Processando arquivos em dados/...")
        self.sync_worker = SyncWorker(force_reload=force_reload)
        self.sync_worker.finished.connect(self._on_sync_done)
        self.sync_worker.failed.connect(self._on_sync_error)
        self.sync_worker.start()

    def _on_sync_done(self, rep: dict):
        self.btn_sync.setEnabled(True)
        self.btn_sync.setText("Sincronizar")
        self.reload_data()
        self.status_bar.showMessage(f"Sincronizado: {rep.get('transacoes_inseridas', 0)} novas transações.", 5000)

    def _on_sync_error(self, msg: str):
        self.btn_sync.setEnabled(True)
        self.btn_sync.setText("Sincronizar")
        QMessageBox.critical(self, "Erro na sincronização", msg)

    def open_manual_entry_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Novo lançamento")
        dlg.setMinimumWidth(400)
        lay = QFormLayout(dlg)

        dt_edit = QDateEdit(QDate.currentDate())
        dt_edit.setCalendarPopup(True)
        dt_edit.setDisplayFormat("yyyy-MM-dd")

        cmb_tipo = QComboBox()
        cmb_tipo.addItems(["Despesa", "Receita", "Transferência / Fatura"])

        txt_desc = QLineEdit()
        txt_desc.setPlaceholderText("Ex: Padaria, Pix recebido, Farmácia")

        spn_val = QDoubleSpinBox()
        spn_val.setRange(0.01, 1000000.0)
        spn_val.setDecimals(2)
        spn_val.setSingleStep(10.0)
        spn_val.setPrefix("R$ ")

        cmb_cat = QComboBox()
        cmb_cat.addItems(ALL_CATEGORIES)
        cmb_cat.setCurrentText("Outros Gastos")

        cmb_origem = QComboBox()
        cmb_origem.addItems([
            "Dinheiro",
            "Banco do Brasil",
            "Nubank",
            "Banco Inter",
            "Cartão Atacadão",
            "Caixa Econômica",
            "Mercado Pago",
            "Outro",
        ])

        cmb_conta = QComboBox()
        cmb_conta.addItems(["Dinheiro", "Conta Corrente", "Cartão de Crédito"])

        def _sync_defaults():
            t = cmb_tipo.currentText()
            if t == "Receita":
                cmb_cat.setCurrentText("Outras Receitas")
            elif t == "Transferência / Fatura":
                cmb_cat.setCurrentText("Transferência / Fatura")
            else:
                if cmb_cat.currentText() in ("Outras Receitas", "Transferência / Fatura"):
                    cmb_cat.setCurrentText("Outros Gastos")

        def _sync_account():
            o = cmb_origem.currentText()
            if o == "Dinheiro":
                cmb_conta.setCurrentText("Dinheiro")
            elif o in ("Nubank", "Banco Inter", "Cartão Atacadão"):
                cmb_conta.setCurrentText("Cartão de Crédito")
            else:
                cmb_conta.setCurrentText("Conta Corrente")

        cmb_tipo.currentIndexChanged.connect(_sync_defaults)
        cmb_origem.currentIndexChanged.connect(_sync_account)

        lay.addRow("Data:", dt_edit)
        lay.addRow("Tipo:", cmb_tipo)
        lay.addRow("Descrição:", txt_desc)
        lay.addRow("Valor:", spn_val)
        lay.addRow("Categoria:", cmb_cat)
        lay.addRow("Origem:", cmb_origem)
        lay.addRow("Conta:", cmb_conta)

        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted:
            desc = txt_desc.text().strip()
            if not desc:
                QMessageBox.warning(self, "Novo lançamento", "Informe uma descrição.")
                return
            database.add_manual_transaction(
                data=dt_edit.date().toString("yyyy-MM-dd"),
                banco=cmb_origem.currentText(),
                conta_tipo=cmb_conta.currentText(),
                descricao=desc,
                valor=spn_val.value(),
                tipo_movimentacao=cmb_tipo.currentText(),
                categoria=cmb_cat.currentText(),
            )
            self.reload_data()
            self.status_bar.showMessage(f"Lançamento '{desc}' salvo.", 4000)

    def delete_selected_tx(self):
        row = self.tbl_extrato.currentRow()
        if row < 0:
            QMessageBox.information(self, "Extrato", "Selecione uma transação na tabela primeiro.")
            return
        tx_id = self.tbl_extrato.item(row, 0).data(Qt.UserRole)
        desc = self.tbl_extrato.item(row, 2).text()
        val_txt = self.tbl_extrato.item(row, 5).text()
        ans = QMessageBox.question(
            self,
            "Excluir transação",
            f"Excluir '{desc}' ({val_txt})?",
        )
        if ans == QMessageBox.Yes:
            database.delete_transaction(tx_id)
            self.reload_data()
            self.status_bar.showMessage("Transação excluída.", 4000)

    def import_file_dialog(self, default_folder: Optional[str] = None):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Selecionar extrato, fatura ou contracheque", "", "PDF e CSV (*.pdf *.csv)"
        )
        if not file_path:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Importar arquivo")
        lay = QFormLayout(dlg)
        cmb = QComboBox()
        cmb.addItems(IMPORT_FOLDERS)
        if isinstance(default_folder, str) and default_folder in IMPORT_FOLDERS:
            cmb.setCurrentText(default_folder)
        lay.addRow("Arquivo:", QLabel(os.path.basename(file_path)))
        lay.addRow("Pasta de destino:", cmb)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted:
            target_dir = os.path.join("dados", cmb.currentText())
            os.makedirs(target_dir, exist_ok=True)
            shutil.copy2(file_path, os.path.join(target_dir, os.path.basename(file_path)))
            self.start_sync(force_reload=False)

    def import_folder_dialog(self):
        src_dir = QFileDialog.getExistingDirectory(self, "Selecionar pasta com extratos e faturas")
        if not src_dir:
            return
        files = collect_importable_files(src_dir)
        if not files:
            QMessageBox.information(
                self, "Importar pasta", "Nenhum arquivo .pdf ou .csv encontrado na pasta selecionada."
            )
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Importar pasta")
        lay = QFormLayout(dlg)

        txt_dest = QLineEdit(os.path.basename(os.path.normpath(src_dir)) or "importados")
        chk_overwrite = QCheckBox("Substituir arquivos com mesmo nome")
        chk_overwrite.setChecked(True)

        lbl_src = QLabel(src_dir)
        lbl_src.setWordWrap(True)
        lay.addRow("Pasta de origem:", lbl_src)
        lay.addRow("Arquivos encontrados:", QLabel(f"{len(files)} arquivo(s) (.pdf / .csv)"))
        lay.addRow("Pasta em dados/:", txt_dest)
        lay.addRow("", chk_overwrite)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted:
            res = import_folder_to_dados(
                src_dir,
                txt_dest.text(),
                base_dados="dados",
                overwrite=chk_overwrite.isChecked(),
            )
            self.status_bar.showMessage(
                f"{res['copied']} arquivo(s) copiado(s) para {res['dest_dir']}. Sincronizando...", 5000
            )
            self.start_sync(force_reload=False)

    def open_forecast_dialog(self):
        if self.df_forecast.empty:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Ajustar meta mensal")
        lay = QFormLayout(dlg)

        cmb_m = QComboBox()
        cmb_m.addItems(self.df_forecast["Mês/Ano"].tolist())
        cmb_m.setCurrentText(self.cmb_fc_month.currentText())

        spn_v = QDoubleSpinBox()
        spn_v.setRange(0.0, 500000.0)
        spn_v.setSingleStep(100.0)
        cur_row = self.df_forecast[self.df_forecast["Mês/Ano"] == cmb_m.currentText()].iloc[0]
        spn_v.setValue(float(cur_row["Previsto / Meta Total (R$)"]))

        txt_obs = QLineEdit()
        txt_obs.setPlaceholderText("Opcional")

        lay.addRow("Mês:", cmb_m)
        lay.addRow("Valor previsto (R$):", spn_v)
        lay.addRow("Observação:", txt_obs)

        btn_reset = QPushButton("Restaurar cálculo automático")
        def _reset():
            database.delete_custom_forecast(cmb_m.currentText())
            dlg.reject()
            self._refresh_forecast_tab()
        btn_reset.clicked.connect(_reset)
        lay.addRow("", btn_reset)

        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted:
            database.set_custom_forecast(cmb_m.currentText(), spn_v.value(), txt_obs.text().strip())
            self._refresh_forecast_tab()

    def open_division_dialog(self):
        regras = database.get_income_division()
        dlg = QDialog(self)
        dlg.setWindowTitle("Configurar divisão do salário")
        dlg.setMinimumWidth(460)
        lay = QVBoxLayout(dlg)
        grid = QGridLayout()
        controls = []
        for i, r in enumerate(regras):
            grid.addWidget(QLabel(r["grupo"]), i, 0)
            cmb = QComboBox()
            cmb.addItems(["Percentual (%)", "Valor Fixo (R$)"])
            cmb.setCurrentIndex(0 if "Percentual" in r["modo"] else 1)
            spn = QDoubleSpinBox()
            spn.setRange(0.0, 500000.0)
            spn.setValue(float(r["valor_config"]))
            grid.addWidget(cmb, i, 1)
            grid.addWidget(spn, i, 2)
            controls.append((r["grupo"], cmb, spn))
        lay.addLayout(grid)

        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)

        if dlg.exec() == QDialog.Accepted:
            for grp, cmb, spn in controls:
                database.update_income_division(grp, cmb.currentText(), spn.value())
            database.set_config("salario_base_planejamento", f"{self.spn_renda_base.value():.2f}")
            self._refresh_division_cards()

    def _refresh_bills_banner(self):
        alerts = analytics.get_upcoming_bills(self.df_all, database.get_custom_fixed_expenses(), days_ahead=7)
        if not alerts:
            self.alert_banner.setVisible(False)
            return
        parts = []
        for a in alerts[:5]:
            d = a["dias_restantes"]
            quando = "hoje" if d == 0 else ("amanhã" if d == 1 else (f"venceu {a['vencimento']}" if d < 0 else f"dia {a['vencimento']}"))
            parts.append(f"{a['titulo']} ({quando} · {fmt_brl(a['valor'])})")
        extra = f" +{len(alerts) - 5} outro(s)" if len(alerts) > 5 else ""
        self.lbl_alert_bills.setText("Vencimentos próximos (7 dias): " + "  ·  ".join(parts) + extra)
        self.alert_banner.setVisible(True)

    def _maybe_notify_upcoming_bills(self):
        if self._notified_startup:
            return
        self._notified_startup = True
        if database.get_config("notificar_vencimentos", "1") != "1":
            return
        alerts = analytics.get_upcoming_bills(self.df_all, database.get_custom_fixed_expenses(), days_ahead=7)
        if not alerts:
            return
        lines = [f"• {a['titulo']} ({a['vencimento']}) — {fmt_brl(a['valor'])}" for a in alerts[:4]]
        body = "\n".join(lines)
        icon_path = os.path.join(BASE_DIR, "financas.svg")
        try:
            subprocess.Popen(
                ["notify-send", "-a", "Finanças", "-i", icon_path, "Vencimentos nos próximos 7 dias", body],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            pass

    def save_notify_pref(self):
        if self._building:
            return
        database.set_config("notificar_vencimentos", "1" if self.chk_notify_bills.isChecked() else "0")

    def open_add_fixed_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Adicionar gasto fixo")
        lay = QFormLayout(dlg)
        txt_nome = QLineEdit()
        cmb_banco = QComboBox()
        cmb_banco.addItems(["Banco Inter", "Nubank", "Cartão Atacadão", "Banco do Brasil", "Caixa Econômica", "Mercado Pago"])
        spn_val = QDoubleSpinBox()
        spn_val.setRange(0.0, 50000.0)
        spn_val.setSingleStep(5.0)
        spn_dia = QSpinBox()
        spn_dia.setRange(1, 31)
        spn_dia.setValue(10)
        cmb_cat = QComboBox()
        cmb_cat.addItems(ALL_CATEGORIES)
        cmb_cat.setCurrentText("Serviços & Recargas")

        lay.addRow("Nome:", txt_nome)
        lay.addRow("Origem:", cmb_banco)
        lay.addRow("Valor mensal (R$):", spn_val)
        lay.addRow("Dia de vencimento:", spn_dia)
        lay.addRow("Categoria:", cmb_cat)

        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted and txt_nome.text().strip() and spn_val.value() > 0:
            database.add_custom_fixed_expense(
                txt_nome.text().strip(),
                cmb_banco.currentText(),
                spn_val.value(),
                cmb_cat.currentText(),
                spn_dia.value(),
            )
            self.refresh_views()

    def open_remove_fixed_dialog(self):
        custom_list = database.get_custom_fixed_expenses()
        if not custom_list:
            QMessageBox.information(self, "Gastos fixos", "Nenhum gasto fixo manual cadastrado.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Remover gasto fixo manual")
        lay = QFormLayout(dlg)
        cmb = QComboBox()
        id_map = {}
        for item in custom_list:
            label = f"{item['nome']} ({fmt_brl(item['valor'])})"
            id_map[label] = item["id"]
            cmb.addItem(label)
        lay.addRow("Selecione:", cmb)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted:
            database.delete_custom_fixed_expense(id_map[cmb.currentText()])
            self.refresh_views()

    def edit_selected_tx_category(self):
        row = self.tbl_extrato.currentRow()
        if row < 0:
            QMessageBox.information(self, "Extrato", "Selecione uma transação na tabela primeiro.")
            return
        tx_id = self.tbl_extrato.item(row, 0).data(Qt.UserRole)
        desc = self.tbl_extrato.item(row, 2).text()
        cur_cat = self.tbl_extrato.item(row, 3).text()

        dlg = QDialog(self)
        dlg.setWindowTitle("Alterar categoria")
        lay = QFormLayout(dlg)
        lay.addRow("Transação:", QLabel(desc))
        cmb = QComboBox()
        cmb.addItems(ALL_CATEGORIES)
        if cur_cat in ALL_CATEGORIES:
            cmb.setCurrentText(cur_cat)
        lay.addRow("Nova categoria:", cmb)
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted:
            database.update_transaction_category(tx_id, cmb.currentText())
            self.reload_data()

    def open_rule_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Nova regra de categorização")
        lay = QFormLayout(dlg)
        txt_termo = QLineEdit()
        txt_termo.setPlaceholderText("Ex: Uber, Mercado Livre")
        cmb_cat = QComboBox()
        cmb_cat.addItems(ALL_CATEGORIES)
        cmb_tipo = QComboBox()
        cmb_tipo.addItems(["Despesa", "Receita", "Transferência / Fatura"])
        lay.addRow("Palavra-chave:", txt_termo)
        lay.addRow("Categoria:", cmb_cat)
        lay.addRow("Tipo:", cmb_tipo)
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addRow(btns)

        if dlg.exec() == QDialog.Accepted and txt_termo.text().strip():
            database.save_user_rule(txt_termo.text().strip(), cmb_cat.currentText(), cmb_tipo.currentText())
            self.reload_data()

    def export_extrato_csv(self):
        df_v = self._get_extrato_view()
        if df_v.empty:
            return
        default_name = f"extrato_{datetime.now().strftime('%Y%m%d')}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Exportar extrato", default_name, "CSV (*.csv);;Excel (*.xlsx)")
        if not path:
            return
        cols = ["data", "banco", "descricao", "categoria", "tipo_movimentacao", "valor"]
        out = df_v[cols].rename(columns={
            "data": "Data",
            "banco": "Origem",
            "descricao": "Descrição",
            "categoria": "Categoria",
            "tipo_movimentacao": "Tipo",
            "valor": "Valor (R$)",
        })
        if path.endswith(".xlsx"):
            out.to_excel(path, index=False, sheet_name="Extrato")
        else:
            out.to_csv(path, index=False, encoding="utf-8")
        self.status_bar.showMessage(f"Exportado para {path}", 4000)

    def save_benefits(self):
        database.set_config("vale_alimentacao_valor", f"{self.spn_va.value():.2f}")
        database.set_config("vale_transporte_valor", f"{self.spn_vt.value():.2f}")
        database.set_config("beneficios_ativos", "1" if self.chk_ben_active.isChecked() else "0")
        database.reconcile_salaries_and_benefits()
        self.reload_data()
        self.status_bar.showMessage("Benefícios atualizados.", 4000)

    def save_pdf_passwords(self):
        database.set_config("pdf_passwords", self.txt_pdf_pw.text().strip())
        self._refresh_checklist_tab()
        self.status_bar.showMessage("Senhas de PDF salvas.", 4000)

    def backup_db_dialog(self):
        default_name = f"financas_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.db"
        path, _ = QFileDialog.getSaveFileName(self, "Salvar backup do banco", default_name, "Banco SQLite (*.db)")
        if not path:
            return
        try:
            database.backup_database(path)
            self.status_bar.showMessage(f"Backup salvo em {path}", 5000)
            QMessageBox.information(self, "Backup concluído", f"Backup salvo com sucesso em:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Erro no backup", str(exc))

    def restore_db_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Selecionar backup para restaurar", "", "Banco SQLite (*.db)")
        if not path:
            return
        ans = QMessageBox.question(
            self,
            "Restaurar backup",
            "Isso substituirá os dados atuais pelo arquivo de backup selecionado.\n"
            "Uma cópia de segurança (financas.db.bak) será salva automaticamente antes. Continuar?",
        )
        if ans != QMessageBox.Yes:
            return
        try:
            database.restore_database(path)
            self._apply_theme(detect_initial_theme(), redraw=False)
            self.reload_data()
            self.status_bar.showMessage("Backup restaurado com sucesso.", 5000)
            QMessageBox.information(self, "Restauração concluída", "Banco restaurado com sucesso.")
        except Exception as exc:
            QMessageBox.critical(self, "Erro na restauração", str(exc))

    def confirm_rebuild_db(self):
        ans = QMessageBox.question(
            self,
            "Reprocessar banco",
            "Isso vai limpar o banco local e reler todos os arquivos da pasta dados/. Continuar?",
        )
        if ans == QMessageBox.Yes:
            self.start_sync(force_reload=True)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Finanças")
    win = FinanzasWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
