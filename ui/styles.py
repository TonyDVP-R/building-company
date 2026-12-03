"""Modern Light and Dark QSS themes for KUT Construction Information System."""

from __future__ import annotations

LIGHT_PALETTE = {
    "bg_main": "#F4F6F9",
    "bg_card": "#FFFFFF",
    "bg_sidebar": "#0F172A",
    "bg_sidebar_hover": "#1E293B",
    "bg_sidebar_active": "#2563EB",
    "bg_input": "#FFFFFF",
    "bg_table_alt": "#F8FAFC",
    "bg_table_header": "#F1F5F9",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "text_sidebar": "#CBD5E1",
    "text_sidebar_active": "#FFFFFF",
    "border": "#E2E8F0",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "danger_bg": "#FEE2E2",
    "danger_text": "#991B1B",
    "selection_bg": "#DBEAFE",
    "selection_text": "#1E3A8A",
}

DARK_PALETTE = {
    "bg_main": "#0B1120",
    "bg_card": "#111827",
    "bg_sidebar": "#070B14",
    "bg_sidebar_hover": "#1E293B",
    "bg_sidebar_active": "#2563EB",
    "bg_input": "#1E293B",
    "bg_table_alt": "#162032",
    "bg_table_header": "#1E293B",
    "text_primary": "#F1F5F9",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "text_sidebar": "#94A3B8",
    "text_sidebar_active": "#FFFFFF",
    "border": "#263348",
    "accent": "#3B82F6",
    "accent_hover": "#2563EB",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "danger_bg": "#451A1E",
    "danger_text": "#FCA5A5",
    "selection_bg": "#1E3A8A",
    "selection_text": "#EFF6FF",
}


def get_palette(theme: str) -> dict[str, str]:
    return DARK_PALETTE if theme == "dark" else LIGHT_PALETTE


def build_stylesheet(theme: str = "light") -> str:
    p = get_palette(theme)
    return f"""
    QMainWindow, QDialog {{
        background-color: {p['bg_main']};
        color: {p['text_primary']};
        font-family: "Segoe UI", "Inter", Arial, sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {p['text_primary']};
        font-family: "Segoe UI", "Inter", Arial, sans-serif;
    }}

    /* Sidebar */
    #Sidebar {{
        background-color: {p['bg_sidebar']};
        border-right: 1px solid {p['border']};
    }}
    #BrandTitle {{
        color: #FFFFFF;
        font-size: 22px;
        font-weight: 800;
        letter-spacing: 1px;
    }}
    #BrandSubtitle {{
        color: {p['text_sidebar']};
        font-size: 11px;
    }}
    QPushButton[nav="true"] {{
        background-color: transparent;
        color: {p['text_sidebar']};
        border: none;
        border-radius: 8px;
        padding: 11px 14px;
        text-align: left;
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton[nav="true"]:hover {{
        background-color: {p['bg_sidebar_hover']};
        color: #FFFFFF;
    }}
    QPushButton[nav="true"][active="true"] {{
        background-color: {p['bg_sidebar_active']};
        color: {p['text_sidebar_active']};
        font-weight: 600;
    }}

    /* Header bar */
    #HeaderBar {{
        background-color: {p['bg_card']};
        border-bottom: 1px solid {p['border']};
    }}
    #PageTitle {{
        font-size: 20px;
        font-weight: 700;
        color: {p['text_primary']};
    }}
    #PageSubtitle {{
        font-size: 12px;
        color: {p['text_muted']};
    }}

    /* Cards */
    QFrame[card="true"] {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}
    #KPITitle {{
        font-size: 12px;
        font-weight: 600;
        color: {p['text_muted']};
    }}
    #KPIValue {{
        font-size: 22px;
        font-weight: 700;
        color: {p['text_primary']};
    }}
    #KPISub {{
        font-size: 11px;
        color: {p['text_secondary']};
    }}
    #SectionTitle {{
        font-size: 15px;
        font-weight: 700;
        color: {p['text_primary']};
    }}
    #AlertBanner {{
        background-color: {p['danger_bg']};
        color: {p['danger_text']};
        border: 1px solid {p['danger']};
        border-radius: 8px;
        padding: 8px 12px;
        font-weight: 600;
    }}

    /* Buttons */
    QPushButton {{
        background-color: {p['bg_card']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 7px;
        padding: 7px 14px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        border-color: {p['accent']};
    }}
    QPushButton:disabled {{
        opacity: 0.5;
    }}
    QPushButton[variant="primary"] {{
        background-color: {p['accent']};
        color: #FFFFFF;
        border: 1px solid {p['accent']};
        font-weight: 600;
    }}
    QPushButton[variant="primary"]:hover {{
        background-color: {p['accent_hover']};
    }}
    QPushButton[variant="success"] {{
        background-color: {p['success']};
        color: #FFFFFF;
        border: 1px solid {p['success']};
        font-weight: 600;
    }}
    QPushButton[variant="danger"] {{
        background-color: {p['danger']};
        color: #FFFFFF;
        border: 1px solid {p['danger']};
        font-weight: 600;
    }}
    QPushButton[lang_btn="true"] {{
        padding: 5px 11px;
        font-weight: 600;
        border-radius: 6px;
    }}
    QPushButton[lang_btn="true"][checked="true"] {{
        background-color: {p['accent']};
        color: #FFFFFF;
        border-color: {p['accent']};
    }}

    /* Inputs */
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
        background-color: {p['bg_input']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 7px;
        padding: 6px 10px;
        min-height: 22px;
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {{
        border: 1px solid {p['accent']};
    }}
    QComboBox QAbstractItemView {{
        background-color: {p['bg_card']};
        color: {p['text_primary']};
        selection-background-color: {p['selection_bg']};
        selection-color: {p['selection_text']};
        border: 1px solid {p['border']};
    }}

    /* Tables */
    QTableWidget {{
        background-color: {p['bg_card']};
        alternate-background-color: {p['bg_table_alt']};
        gridline-color: {p['border']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        selection-background-color: {p['selection_bg']};
        selection-color: {p['selection_text']};
    }}
    QTableWidget::item {{
        padding: 6px 8px;
    }}
    QHeaderView::section {{
        background-color: {p['bg_table_header']};
        color: {p['text_secondary']};
        border: none;
        border-bottom: 1px solid {p['border']};
        border-right: 1px solid {p['border']};
        padding: 8px 10px;
        font-weight: 600;
        font-size: 12px;
    }}

    /* Progress bars */
    QProgressBar {{
        background-color: {p['bg_table_header']};
        border: 1px solid {p['border']};
        border-radius: 6px;
        text-align: center;
        color: {p['text_primary']};
        font-weight: 600;
        min-height: 18px;
    }}
    QProgressBar::chunk {{
        background-color: {p['accent']};
        border-radius: 5px;
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: 1px solid {p['border']};
        border-radius: 8px;
        background-color: {p['bg_card']};
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: {p['bg_table_header']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-bottom: none;
        border-top-left-radius: 7px;
        border-top-right-radius: 7px;
        padding: 8px 16px;
        margin-right: 4px;
        font-weight: 500;
    }}
    QTabBar::tab:selected {{
        background-color: {p['bg_card']};
        color: {p['accent']};
        font-weight: 700;
    }}

    /* Status bar */
    QStatusBar {{
        background-color: {p['bg_card']};
        border-top: 1px solid {p['border']};
        color: {p['text_secondary']};
        font-size: 12px;
    }}

    QScrollArea {{
        border: none;
        background-color: transparent;
    }}
    """
