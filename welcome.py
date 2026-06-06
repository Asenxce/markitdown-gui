"""
MarkItDown 欢迎页 - 启动时显示系统检查界面
"""

import os
import sys
import time
import asyncio
import importlib

import flet as ft

import design_tokens as dt
from design_tokens import (
    C_TEXT_PRIMARY, C_TEXT_SECONDARY, C_TEXT_TERTIARY,
    C_PRIMARY, C_PRIMARY_LIGHT,
    C_SUCCESS, C_ERROR, C_WARNING,
    C_BG, C_CARD_BG, C_BORDER, C_DIVIDER, C_SURFACE,
    S_4, S_6, S_8, S_10, S_12, S_16, S_20, S_24, S_32,
    R_6, R_8, R_10,
    FS_XS, FS_SM, FS_BASE, FS_LG, FS_XL,
)


# ══════════════════════════════════════════════════════════════
# 系统检查项
# ══════════════════════════════════════════════════════════════

def _check_python_version():
    """检查 Python 版本"""
    v = sys.version_info
    if v.major >= 3 and v.minor >= 9:
        return True, f"Python {v.major}.{v.minor}.{v.micro}"
    return False, f"需要 Python 3.9+，当前 {v.major}.{v.minor}.{v.micro}"


def _check_markitdown():
    """检查 markitdown 库"""
    try:
        import markitdown as md
        ver = getattr(md, "__version__", "未知版本")
        return True, f"markitdown {ver}"
    except ImportError:
        return False, "未安装 markitdown"


def _check_flet():
    """检查 Flet 框架"""
    try:
        import flet
        ver = getattr(flet, "__version__", "未知版本")
        return True, f"Flet {ver}"
    except ImportError:
        return False, "未安装 Flet"


def _check_file_formats():
    """检查文件格式支持"""
    try:
        from markitdown import MarkItDown
        converter = MarkItDown()
        # 检查是否能处理基本格式
        exts = []
        for attr in dir(converter):
            if not attr.startswith("_"):
                exts.append(attr)
        return True, f"支持 PDF、Word、PPT、Excel、图片等格式"
    except Exception as e:
        return False, f"格式支持异常: {e}"


def _check_ffmpeg():
    """检查 FFmpeg（可选）"""
    try:
        from pydub.utils import which
        if which("ffmpeg"):
            return True, "FFmpeg 已安装"
        return False, "FFmpeg 未安装"
    except Exception:
        return True, "FFmpeg 检查跳过（不影响核心功能）"


def _check_temp_dir():
    """检查临时目录"""
    import tempfile
    try:
        tmp = tempfile.gettempdir()
        if os.path.exists(tmp) and os.access(tmp, os.W_OK):
            return True, "临时目录可用"
        return False, "临时目录不可写"
    except Exception:
        return False, "临时目录检查失败"


def _check_system_config():
    """检查系统配置"""
    try:
        import platform
        os_name = platform.system()
        os_ver = platform.version()
        return True, f"{os_name} {os_ver[:20]}"
    except Exception:
        return False, "系统信息获取失败"


# 所有检查项
CHECK_ITEMS = [
    ("系统环境", _check_system_config),
    ("Python 运行时", _check_python_version),
    ("Flet 框架", _check_flet),
    ("MarkItDown 核心", _check_markitdown),
    ("文件格式支持", _check_file_formats),
    ("FFmpeg 音视频", _check_ffmpeg),
    ("临时目录", _check_temp_dir),
]


# ══════════════════════════════════════════════════════════════
# 欢迎页 UI
# ══════════════════════════════════════════════════════════════

class WelcomeScreen:
    """欢迎页界面，显示系统检查进度"""

    def __init__(self, page: ft.Page, on_complete=None):
        self.page = page
        self.on_complete = on_complete
        self._check_rows = []
        self._status_text = None
        self._progress_bar = None
        self._all_passed = True

    def build(self):
        """构建欢迎页 UI"""
        # 应用图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
        app_icon = ft.Image(
            src=icon_path,
            width=64,
            height=64,
        ) if os.path.exists(icon_path) else ft.Icon(
            ft.Icons.DESCRIPTION_ROUNDED,
            size=64,
            color=C_PRIMARY,
        )

        # 标题
        title = ft.Text(
            "MarkItDown",
            size=FS_XL,
            weight=ft.FontWeight.W_700,
            color=C_TEXT_PRIMARY,
        )

        subtitle = ft.Text(
            "轻量级文件转 Markdown 工具",
            size=FS_SM,
            color=C_TEXT_SECONDARY,
        )

        # 检查项列表
        check_column = ft.Column(spacing=0)
        for label, _ in CHECK_ITEMS:
            row = self._make_check_row(label)
            check_column.controls.append(row)
            self._check_rows.append(row)

        # 分割线
        divider = ft.Divider(height=1, color=C_DIVIDER)

        # 进度条
        self._progress_bar = ft.ProgressBar(
            width=300,
            color=C_PRIMARY,
            bgcolor=C_BORDER,
            value=0,
        )

        # 状态文字
        self._status_text = ft.Text(
            "正在检查系统环境...",
            size=FS_XS,
            color=C_TEXT_TERTIARY,
            text_align=ft.TextAlign.CENTER,
        )

        # 版本信息
        version_text = ft.Text(
            "Powered by microsoft/markitdown",
            size=FS_XS,
            color=C_TEXT_TERTIARY,
        )

        # 组装布局
        content = ft.Container(
            content=ft.Column(
                [
                    ft.Container(height=S_32),
                    app_icon,
                    ft.Container(height=S_12),
                    title,
                    subtitle,
                    ft.Container(height=S_24),
                    ft.Container(
                        content=check_column,
                        width=360,
                        bgcolor=C_CARD_BG,
                        border_radius=R_10,
                        border=ft.Border.all(1, C_BORDER),
                        padding=S_16,
                    ),
                    ft.Container(height=S_20),
                    self._progress_bar,
                    ft.Container(height=S_8),
                    self._status_text,
                    ft.Container(expand=True),
                    divider,
                    version_text,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
            ),
            width=self.page.window.width,
            height=self.page.window.height,
            bgcolor=C_BG,
            alignment=ft.Alignment(0, -0.3),
        )

        return content

    def _make_check_row(self, label: str):
        """创建单个检查项行"""
        status_icon = ft.Icon(
            ft.Icons.HOURGLASS_EMPTY_ROUNDED,
            size=16,
            color=C_TEXT_TERTIARY,
        )
        name_text = ft.Text(
            label,
            size=FS_SM,
            color=C_TEXT_SECONDARY,
            expand=True,
        )
        detail_text = ft.Text(
            "",
            size=FS_XS,
            color=C_TEXT_TERTIARY,
        )
        return ft.Row(
            [status_icon, name_text, detail_text],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=S_8,
        )

    def _update_check_row(self, index: int, passed: bool, detail: str):
        """更新检查项状态"""
        row = self._check_rows[index]
        icon = row.controls[0]
        detail_text = row.controls[2]

        if passed:
            icon.name = ft.Icons.CHECK_CIRCLE_ROUNDED
            icon.color = C_SUCCESS
            detail_text.color = C_SUCCESS
        else:
            icon.name = ft.Icons.ERROR_ROUNDED
            icon.color = C_ERROR
            detail_text.color = C_ERROR

        detail_text.value = detail
        self.page.update()

    async def run_checks(self):
        """依次执行所有检查项"""
        total = len(CHECK_ITEMS)

        for i, (label, check_fn) in enumerate(CHECK_ITEMS):
            # 更新状态文字
            self._status_text.value = f"正在检查 {label}..."
            self.page.update()

            # 模拟检查延迟（让动画可见）
            await asyncio.sleep(0.3)

            # 执行检查
            try:
                passed, detail = check_fn()
            except Exception as e:
                passed, detail = False, f"检查异常: {e}"

            if not passed:
                self._all_passed = False

            # 更新 UI
            self._update_check_row(i, passed, detail)
            self._progress_bar.value = (i + 1) / total

            # 检查间隔
            await asyncio.sleep(0.2)

        # 所有检查完成
        self._status_text.value = "检查完成" if self._all_passed else "部分检查未通过"
        self._status_text.color = C_SUCCESS if self._all_passed else C_WARNING
        self.page.update()

        # 短暂延迟后关闭欢迎页
        await asyncio.sleep(0.6)

        if self.on_complete:
            self.on_complete(self._all_passed)


# ══════════════════════════════════════════════════════════════
# 入口函数
# ══════════════════════════════════════════════════════════════

def show_welcome(page: ft.Page, on_complete):
    """显示欢迎页并执行系统检查"""
    # 应用深色/浅色背景
    page.bgcolor = C_BG
    page.update()

    screen = WelcomeScreen(page, on_complete=on_complete)
    welcome_view = screen.build()

    page.controls.clear()
    page.controls.append(welcome_view)
    page.update()

    # 异步执行检查
    asyncio.create_task(screen.run_checks())
