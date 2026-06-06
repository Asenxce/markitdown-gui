"""
MarkItDown 设计令牌 (Design Tokens)
设计风格：极简纯白 + 深色模式

使用 Theme dataclass 管理所有令牌，通过属性和字典下标两种方式访问。
"""

from dataclasses import dataclass, field


# ══════════════════════════════════════════════════════════════
# 主题数据类
# ══════════════════════════════════════════════════════════════

@dataclass
class Theme:
    """存储所有设计令牌的主题容器，支持属性访问和字典下标访问。"""

    # ── 文字颜色 ──
    text_primary: str = ""
    text_secondary: str = ""
    text_tertiary: str = ""
    text_white: str = ""

    # ── 品牌色 ──
    primary: str = ""
    primary_hover: str = ""
    primary_light: str = ""
    primary_border: str = ""
    primary_subtle: str = ""

    # ── 语义色 ──
    success: str = ""
    success_bg: str = ""
    warning: str = ""
    warning_bg: str = ""
    error: str = ""
    error_bg: str = ""

    # ── 背景与中性色 ──
    bg: str = ""
    bg_secondary: str = ""
    bg_tertiary: str = ""
    bg_white: str = ""
    border: str = ""
    border_focus: str = ""
    divider: str = ""

    # ── 表面层级（替代阴影，提供色彩层次感） ──
    surface: str = ""
    surface_hover: str = ""
    surface_active: str = ""

    # ── 卡片背景 ──
    card_bg: str = ""
    card_border: str = ""
    input_bg: str = ""

    # ── 顶部栏 ──
    topbar_bg: str = ""
    topbar_border: str = ""

    # ── 帮助对话框 ──
    help_overlay: str = ""

    def __getitem__(self, key: str) -> str:
        """支持字典下标访问，保持向后兼容。"""
        return getattr(self, key)

    def to_dict(self) -> dict:
        """导出为字典（兼容旧代码中 `t["key"]` 的用法）。"""
        return {f.name: getattr(self, f.name) for f in self.__dataclass_fields__.values()}


# ══════════════════════════════════════════════════════════════
# 浅色模式 (Light Theme)
# ══════════════════════════════════════════════════════════════

LIGHT = Theme(
    # 文字颜色
    text_primary="#111827",
    text_secondary="#6b7280",
    text_tertiary="#9ca3af",
    text_white="#ffffff",

    # 品牌色 — indigo-600，比通用蓝更有辨识度
    primary="#4f46e5",
    primary_hover="#4338ca",
    primary_light="#eef2ff",
    primary_border="#c7d2fe",
    primary_subtle="#f0f0ff",

    # 语义色
    success="#059669",
    success_bg="#ecfdf5",
    warning="#d97706",
    warning_bg="#fffbeb",
    error="#dc2626",
    error_bg="#fef2f2",

    # 背景与中性色
    bg="#ffffff",
    bg_secondary="#f8f9fa",
    bg_tertiary="#f3f4f6",
    bg_white="#ffffff",
    border="#e5e7eb",
    border_focus="#4f46e5",
    divider="#f3f4f6",

    # 表面层级（替代阴影，提供色彩层次感）
    surface="#f8f9fa",
    surface_hover="#f1f3f5",
    surface_active="#e9ecef",

    # 卡片背景
    card_bg="#ffffff",
    card_border="#e2e8f0",
    input_bg="#fafafa",

    # 顶部栏
    topbar_bg="#ffffff",
    topbar_border="#e5e7eb",

    # 帮助对话框
    help_overlay="rgba(0,0,0,0.3)",
)

# ══════════════════════════════════════════════════════════════
# 深色模式 (Dark Theme)
# ══════════════════════════════════════════════════════════════

DARK = Theme(
    # 文字颜色 — 提升对比度，确保可读性
    text_primary="#f0f0f3",
    text_secondary="#a1a1aa",
    text_tertiary="#71717a",
    text_white="#ffffff",

    # 品牌色 — 深色模式下使用更柔和的 indigo
    primary="#a5b4fc",
    primary_hover="#c7d2fe",
    primary_light="#1e1b4b",
    primary_border="#312e81",
    primary_subtle="#1e1b4b",

    # 语义色
    success="#6ee7b7",
    success_bg="#064e3b",
    warning="#fcd34d",
    warning_bg="#422006",
    error="#fca5a5",
    error_bg="#450a0a",

    # 背景与中性色 — 偏暖的深色，减少冷蓝感
    bg="#18181b",
    bg_secondary="#27272a",
    bg_tertiary="#3f3f46",
    bg_white="#27272a",
    border="#2e2e33",
    border_focus="#a5b4fc",
    divider="#3a3a40",

    # 表面层级 — 比 bg 稍亮，形成微妙层次
    surface="#1f1f23",
    surface_hover="#2a2a2e",
    surface_active="#3a3a3f",

    # 卡片背景 — 比 surface 更亮，形成层级
    card_bg="#222226",
    card_border="#2e2e33",
    input_bg="#1c1c20",

    # 顶部栏
    topbar_bg="#1f1f23",
    topbar_border="#2e2e33",

    # 帮助对话框
    help_overlay="rgba(0,0,0,0.65)",
)


# ══════════════════════════════════════════════════════════════
# 当前主题 (可动态切换)
# ══════════════════════════════════════════════════════════════

_theme = "light"  # "light" or "dark"


def get_theme() -> Theme:
    """返回当前活跃的主题对象。"""
    return LIGHT if _theme == "light" else DARK


def set_theme(name: str):
    """切换主题并刷新所有导出变量。"""
    global _theme
    _theme = name
    _refresh()


# ══════════════════════════════════════════════════════════════
# 便捷变量 (兼容旧代码，使用当前主题)
# ══════════════════════════════════════════════════════════════

# 所有 C_* 变量名的列表，用于 _refresh() 批量更新
_COLOR_KEYS = [
    # 文字
    ("C_TEXT_PRIMARY",     "text_primary"),
    ("C_TEXT_SECONDARY",   "text_secondary"),
    ("C_TEXT_TERTIARY",    "text_tertiary"),
    ("C_TEXT_WHITE",       "text_white"),
    # 品牌
    ("C_PRIMARY",         "primary"),
    ("C_PRIMARY_HOVER",   "primary_hover"),
    ("C_PRIMARY_LIGHT",   "primary_light"),
    ("C_PRIMARY_BORDER",  "primary_border"),
    ("C_PRIMARY_SUBTLE",  "primary_subtle"),
    # 语义
    ("C_SUCCESS",         "success"),
    ("C_SUCCESS_BG",      "success_bg"),
    ("C_WARNING",         "warning"),
    ("C_WARNING_BG",      "warning_bg"),
    ("C_ERROR",           "error"),
    ("C_ERROR_BG",        "error_bg"),
    # 中性色
    ("C_BG",              "bg"),
    ("C_BG_SECONDARY",    "bg_secondary"),
    ("C_BG_TERTIARY",     "bg_tertiary"),
    ("C_BG_WHITE",        "bg_white"),
    ("C_BORDER",          "border"),
    ("C_BORDER_FOCUS",    "border_focus"),
    ("C_DIVIDER",         "divider"),
    # 表面层级
    ("C_SURFACE",         "surface"),
    ("C_SURFACE_HOVER",   "surface_hover"),
    ("C_SURFACE_ACTIVE",  "surface_active"),
    # 卡片
    ("C_CARD_BG",         "card_bg"),
    ("C_CARD_BORDER",     "card_border"),
    ("C_INPUT_BG",        "input_bg"),
    # 顶部栏
    ("C_TOPBAR_BG",       "topbar_bg"),
    ("C_TOPBAR_BORDER",   "topbar_border"),
    # 帮助对话框
    ("C_HELP_OVERLAY",    "help_overlay"),
]


def _refresh():
    """根据当前主题刷新所有模块级导出变量。"""
    t = get_theme()
    for var_name, token_key in _COLOR_KEYS:
        globals()[var_name] = getattr(t, token_key)


_refresh()


# ══════════════════════════════════════════════════════════════
# 间距 (4px 基数网格)
# ══════════════════════════════════════════════════════════════

S_2 = 2
S_4 = 4
S_6 = 6
S_8 = 8
S_10 = 10
S_12 = 12
S_16 = 16
S_20 = 20
S_24 = 24
S_28 = 28
S_32 = 32
S_40 = 40
S_48 = 48
S_56 = 56
S_64 = 64

# ══════════════════════════════════════════════════════════════
# 圆角
# ══════════════════════════════════════════════════════════════

R_4 = 4
R_6 = 6
R_8 = 8
R_10 = 10
R_12 = 12
R_16 = 16

# ══════════════════════════════════════════════════════════════
# 字号
# ══════════════════════════════════════════════════════════════

FS_XS = 12
FS_SM = 14
FS_BASE = 16
FS_LG = 20
FS_XL = 24
FS_2XL = 32
FS_3XL = 36
FS_4XL = 48

# ══════════════════════════════════════════════════════════════
# 支持的文件格式
# ══════════════════════════════════════════════════════════════

SUPPORTED_EXTENSIONS = [
    "pdf", "pptx", "docx", "doc", "xlsx", "xls",
    "html", "htm", "csv", "json", "xml", "zip",
    "epub", "png", "jpg", "jpeg", "gif", "bmp",
    "wav", "mp3", "ogg", "txt", "md",
]

SUPPORTED_FILETYPES = [
    ("所有支持的文件", " ".join(f"*.{ext}" for ext in SUPPORTED_EXTENSIONS)),
    ("PDF 文件", "*.pdf"),
    ("Word 文档", "*.docx *.doc"),
    ("Excel 表格", "*.xlsx *.xls"),
    ("PowerPoint", "*.pptx"),
    ("HTML 文件", "*.html *.htm"),
    ("图片文件", "*.png *.jpg *.jpeg *.gif *.bmp"),
    ("音频文件", "*.wav *.mp3 *.ogg"),
    ("文本文件", "*.txt *.md"),
    ("所有文件", "*.*"),
]
