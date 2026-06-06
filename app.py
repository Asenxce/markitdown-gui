"""
MarkItDown 桌面转换器 - 基于 Flet 框架的可视化界面
设计风格：现代简约，遵循前端设计规范
"""

import os
import sys
import json
import asyncio
import threading
import subprocess
import urllib.request

import flet as ft

import design_tokens as dt

APP_VERSION = "1.0.0"
GITHUB_REPO = "microsoft/markitdown"

# 获取已安装的 markitdown 内核版本
try:
    import markitdown as _md
    MARKITDOWN_VERSION = getattr(_md, "__version__", "未知")
except Exception:
    MARKITDOWN_VERSION = "未知"

from design_tokens import (
    C_TEXT_PRIMARY, C_TEXT_SECONDARY, C_TEXT_TERTIARY, C_TEXT_WHITE,
    C_PRIMARY, C_PRIMARY_HOVER, C_PRIMARY_LIGHT, C_PRIMARY_BORDER, C_PRIMARY_SUBTLE,
    C_SUCCESS, C_SUCCESS_BG, C_WARNING, C_WARNING_BG, C_ERROR, C_ERROR_BG,
    C_BG, C_BG_WHITE, C_BG_SECONDARY, C_BORDER, C_BORDER_FOCUS, C_DIVIDER,
    C_SURFACE,
    C_CARD_BG, C_INPUT_BG,
    C_TOPBAR_BORDER,
    S_4, S_6, S_8, S_10, S_12, S_16, S_20, S_24, S_28, S_32, S_40, S_48,
    R_6, R_8, R_10, R_12,
    FS_XS, FS_SM, FS_BASE, FS_LG, FS_XL, FS_2XL,
    SUPPORTED_EXTENSIONS,
    set_theme, _refresh,
)

from utils import (
    md_converter, is_url, guess_filetype,
    open_file_dialog, open_save_dialog,
)

from welcome import show_welcome

# ══════════════════════════════════════════════════════════════
# 主题更新注册机制
# ══════════════════════════════════════════════════════════════

_theme_update_cbs = []


def _register_theme_update(callback):
    """注册主题切换回调，组件创建时调用"""
    _theme_update_cbs.append(callback)


def _apply_theme():
    """应用当前主题到所有已注册组件"""
    for cb in _theme_update_cbs:
        cb()
    page.update()


# ══════════════════════════════════════════════════════════════
# 主界面
# ══════════════════════════════════════════════════════════════

def main(page: ft.Page):
    """应用入口：--main 标志进入主界面，否则先显示欢迎页"""
    is_main_mode = "--main" in sys.argv

    page.title = "MarkItDown"
    page.window.icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0

    page.theme = ft.Theme(
        color_scheme_seed=C_PRIMARY,
        text_theme=ft.TextTheme(
            body_medium=ft.TextStyle(size=FS_SM, color=C_TEXT_PRIMARY),
            label_medium=ft.TextStyle(size=FS_SM, color=C_TEXT_SECONDARY),
        ),
    )

    if is_main_mode:
        # 直接进入主界面
        page.window.width = 920
        page.window.height = 680
        page.window.min_width = 640
        page.window.min_height = 480
        page.window.title_bar_hidden = True
        page.window.resizable = True
        page.bgcolor = C_BG_SECONDARY
        page.update()
        asyncio.ensure_future(page.window.center())
        _build_main_ui(page)
    else:
        # 先显示欢迎页（独立窗口），检查完毕后关闭并启动主窗口
        page.window.width = 480
        page.window.height = 560
        page.window.min_width = 480
        page.window.min_height = 560
        page.window.title_bar_hidden = True
        page.window.resizable = False
        page.bgcolor = C_BG
        page.update()
        asyncio.ensure_future(page.window.center())

        def _on_welcome_complete(passed):
            """欢迎页检查完毕：启动主窗口进程，关闭欢迎窗口"""
            import subprocess
            app_path = os.path.abspath(__file__)
            subprocess.Popen([sys.executable, app_path, "--main"])
            # close() 是协程，需要通过事件循环调度
            import asyncio
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.ensure_future(page.window.close())
            else:
                loop.run_until_complete(page.window.close())

        show_welcome(page, _on_welcome_complete)


def _build_main_ui(page: ft.Page):
    """构建并显示主界面（欢迎页关闭后调用）"""

    is_web = page.web
    selected_file_path = [None]
    last_result = [""]
    cancel_event = threading.Event()  # 转换取消信号

    # 新版 Clipboard 控件（替代已弃用的 page.clipboard）
    clipboard_ctrl = ft.Clipboard()

    # 状态指示
    status_dot_outer = ft.Container(
        width=14, height=14, border_radius=7,
        bgcolor=ft.Colors.with_opacity(0.15, C_TEXT_TERTIARY),
        alignment=ft.Alignment.CENTER,
    )
    status_dot = ft.Container(width=10, height=10, border_radius=5, bgcolor=C_TEXT_TERTIARY)
    status_dot_outer.content = status_dot
    status_text = ft.Text("等待操作", size=FS_SM, color=C_TEXT_SECONDARY)

    def set_status(color, text):
        status_dot.bgcolor = color
        status_dot_outer.bgcolor = ft.Colors.with_opacity(0.15, color)
        status_text.value = text
        page.update()

    progress_bar = ft.ProgressBar(
        visible=False, width=200,
        color=C_PRIMARY, bgcolor=C_PRIMARY_LIGHT,
    )

    file_info = ft.Text(
        "未选择文件" if not is_web else "Web 模式 - 请输入 URL",
        size=FS_XS, color=C_TEXT_TERTIARY,
    )

    url_input = ft.TextField(
        hint_text="粘贴 URL，如网页链接、YouTube 等",
        expand=True, height=44, text_size=FS_SM,
        hint_style=ft.TextStyle(size=FS_SM, color=C_TEXT_TERTIARY),
        border_color=C_BORDER, focused_border_color=C_BORDER_FOCUS,
        border_radius=R_6,
        bgcolor=C_INPUT_BG,
        content_padding=ft.Padding.symmetric(horizontal=S_16, vertical=S_10),
        on_submit=lambda _: submit_url(),
    )

    convert_button = ft.Button(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED, size=18),
                ft.Text("开始转换", size=FS_SM, weight=ft.FontWeight.W_600),
            ],
            spacing=S_6,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        style=ft.ButtonStyle(
            color=C_TEXT_WHITE, bgcolor=C_PRIMARY,
            padding=ft.Padding.symmetric(horizontal=S_28, vertical=S_10),
            shape=ft.RoundedRectangleBorder(radius=R_6),
            elevation=0,
        ),
        on_click=lambda _: trigger_convert(),
    )

    analyze_url_btn = ft.Button(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.SEARCH_ROUNDED, size=16),
                ft.Text("解析", size=FS_SM),
            ],
            spacing=S_4,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        style=ft.ButtonStyle(
            color=C_PRIMARY, bgcolor=C_BG_WHITE,
            padding=ft.Padding.symmetric(horizontal=S_16, vertical=S_10),
            shape=ft.RoundedRectangleBorder(radius=R_6),
            side=ft.BorderSide(1, C_PRIMARY),
            elevation=0,
        ),
        on_click=lambda _: submit_url(),
    )

    md_view = ft.Markdown(
        "", selectable=True,
        extension_set=ft.MarkdownExtensionSet.GITHUB_WEB,
        code_theme="atom-one-light",
    )

    copy_btn = ft.IconButton(
        icon=ft.Icons.CONTENT_COPY_ROUNDED, visible=False,
        tooltip="复制到剪贴板", icon_size=16,
        icon_color=C_TEXT_SECONDARY, on_click=lambda _: do_copy(),
    )
    save_btn = ft.IconButton(
        icon=ft.Icons.DOWNLOAD_ROUNDED, visible=False,
        tooltip="保存为 .md 文件" if not is_web else "复制 Markdown",
        icon_size=16, icon_color=C_TEXT_SECONDARY, on_click=lambda _: do_save(),
    )

    # ═══ 主题切换 ═══

    current_theme = ["light"]

    theme_toggle_btn = ft.IconButton(
        icon=ft.Icons.LIGHT_MODE_ROUNDED,
        tooltip="切换深色/浅色模式",
        icon_size=16,
        icon_color=C_TEXT_SECONDARY,
        width=32, height=32,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=R_6),
            elevation=0,
            padding=ft.Padding.all(0),
        ),
        on_click=lambda _: toggle_theme(),
    )

    def toggle_theme():
        new_theme = "dark" if current_theme[0] == "light" else "light"
        current_theme[0] = new_theme
        set_theme(new_theme)
        _refresh()

        # 更新页面基础主题
        page.bgcolor = dt.C_BG_SECONDARY
        page.theme_mode = ft.ThemeMode.DARK if new_theme == "dark" else ft.ThemeMode.LIGHT
        page.theme = ft.Theme(
            color_scheme_seed=dt.C_PRIMARY,
            text_theme=ft.TextTheme(
                body_medium=ft.TextStyle(size=FS_SM, color=dt.C_TEXT_PRIMARY),
                label_medium=ft.TextStyle(size=FS_SM, color=dt.C_TEXT_SECONDARY),
            ),
        )

        # 应用所有已注册组件的主题更新
        for cb in _theme_update_cbs:
            cb()

        # 如果系统菜单正在显示，关闭它（下次打开时会用新主题色重建）
        _hide_sys_menu()

        page.update()

    # ═══ 事件处理 ═══

    # ── 更新检测 ──
    _latest_release = [None]  # [tag_name, body, html_url]

    def _check_for_updates():
        """后台检测 GitHub 最新版本"""
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            req = urllib.request.Request(url, headers={"Accept": "application/vnd.github.v3+json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                tag = data.get("tag_name", "")
                body = data.get("body", "")
                html_url = data.get("html_url", "")
                # 去掉 v 前缀比较版本号
                remote_ver = tag.lstrip("v")
                if remote_ver and remote_ver != MARKITDOWN_VERSION:
                    _latest_release[0] = (tag, body, html_url)
                    update_btn.visible = True
                    page.update()
        except Exception:
            pass  # 检测失败静默处理

    def _show_update_dialog():
        """显示更新对话框"""
        if not _latest_release[0]:
            return
        tag, body, html_url = _latest_release[0]
        # 截断更新日志
        log_text = body[:500] + ("..." if len(body) > 500 else "") if body else "暂无更新日志"

        def _close_dlg(_):
            dlg.open = False
            page.update()

        def _go_update(_):
            """执行 pip 升级 markitdown"""
            btn_row.visible = False
            progress_row.visible = True
            dlg.update()

            def _run_upgrade():
                try:
                    result = subprocess.run(
                        [sys.executable, "-m", "pip", "install", "--upgrade", "markitdown[all]"],
                        capture_output=True, text=True, timeout=120,
                    )
                    if result.returncode == 0:
                        status_text.value = "更新成功！请重启应用以使用新版本"
                        status_text.color = C_SUCCESS
                        progress_row.visible = False
                        done_row.visible = True
                    else:
                        err = result.stderr[:200] if result.stderr else "未知错误"
                        status_text.value = f"更新失败：{err}"
                        status_text.color = C_ERROR
                        progress_row.visible = False
                        btn_row.visible = True
                    dlg.update()
                except Exception as e:
                    status_text.value = f"更新失败：{str(e)[:100]}"
                    status_text.color = C_ERROR
                    progress_row.visible = False
                    btn_row.visible = True
                    dlg.update()

            threading.Thread(target=_run_upgrade, daemon=True).start()

        # 更新进度区域（初始隐藏）
        status_text = ft.Text("正在更新...", size=FS_SM, color=C_TEXT_SECONDARY)
        progress_row = ft.Row(
            [
                ft.ProgressRing(width=16, height=16, stroke_width=2, color=C_PRIMARY),
                status_text,
            ],
            spacing=S_8,
            visible=False,
        )
        done_row = ft.Row(
            [
                ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, color=C_SUCCESS, size=18),
                ft.Text("更新完成，请重启应用", size=FS_SM, color=C_SUCCESS),
            ],
            spacing=S_6,
            visible=False,
        )
        btn_row = ft.Row([
            ft.TextButton("稍后再说", on_click=_close_dlg,
                          style=ft.ButtonStyle(color=C_TEXT_SECONDARY)),
            ft.ElevatedButton("立即更新", on_click=_go_update,
                              bgcolor=C_PRIMARY, color="#ffffff",
                              style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=R_6))),
        ], alignment=ft.MainAxisAlignment.END)

        dlg = ft.AlertDialog(
            modal=True,
            bgcolor=C_CARD_BG,
            shape=ft.RoundedRectangleBorder(radius=R_12),
            title=ft.Row([
                ft.Icon(ft.Icons.SYSTEM_UPDATE_ALT_ROUNDED, color=C_PRIMARY),
                ft.Text("发现新版本", size=FS_BASE, weight=ft.FontWeight.W_600, color=C_TEXT_PRIMARY),
            ], spacing=S_8),
            content=ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Text("当前版本：", size=FS_SM, color=C_TEXT_SECONDARY),
                        ft.Text(f"v{MARKITDOWN_VERSION}", size=FS_SM, weight=ft.FontWeight.W_500, color=C_TEXT_PRIMARY),
                    ], spacing=S_4),
                    ft.Row([
                        ft.Text("最新版本：", size=FS_SM, color=C_TEXT_SECONDARY),
                        ft.Text(tag, size=FS_SM, weight=ft.FontWeight.W_600, color=C_SUCCESS),
                    ], spacing=S_4),
                    ft.Container(height=S_8),
                    ft.Text("更新日志：", size=FS_SM, color=C_TEXT_SECONDARY, weight=ft.FontWeight.W_500),
                    ft.Container(
                        content=ft.Text(log_text, size=FS_XS, color=C_TEXT_PRIMARY, selectable=True),
                        bgcolor=C_INPUT_BG, border_radius=R_6, padding=S_8,
                    ),
                ], spacing=S_4),
                width=400,
            ),
            actions=[progress_row, done_row, btn_row],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def _start_update_check():
        """启动时自动检测更新（不阻塞 UI）"""
        threading.Thread(target=_check_for_updates, daemon=True).start()

    # ── 更新检测结束 ──

    def _update_drop_area(filename=None, filetype=None):
        """更新拖放区外观：有文件时显示文件信息，无文件时恢复默认"""
        if filename:
            # 已选择文件：显示文件图标 + 文件名
            ext = os.path.splitext(filename)[1].lower() if filename else ""
            icon_map = {
                ".pdf": ft.Icons.PICTURE_AS_PDF_ROUNDED,
                ".doc": ft.Icons.DESCRIPTION_ROUNDED, ".docx": ft.Icons.DESCRIPTION_ROUNDED,
                ".xls": ft.Icons.TABLE_CHART_ROUNDED, ".xlsx": ft.Icons.TABLE_CHART_ROUNDED,
                ".ppt": ft.Icons.FILE_PRESENT_ROUNDED, ".pptx": ft.Icons.FILE_PRESENT_ROUNDED,
                ".jpg": ft.Icons.IMAGE_ROUNDED, ".jpeg": ft.Icons.IMAGE_ROUNDED,
                ".png": ft.Icons.IMAGE_ROUNDED, ".gif": ft.Icons.IMAGE_ROUNDED,
                ".mp3": ft.Icons.AUDIOTRACK_ROUNDED, ".wav": ft.Icons.AUDIOTRACK_ROUNDED,
                ".mp4": ft.Icons.VIDEOCAM_ROUNDED,
            }
            _drop_icon.icon = icon_map.get(ext, ft.Icons.DESCRIPTION_ROUNDED)
            _drop_icon.color = C_PRIMARY
            _drop_title.value = filename
            _drop_title.color = C_TEXT_PRIMARY
            _drop_title.size = FS_SM
            _drop_hint.value = f"{filetype}  ·  点击更换文件"
            _drop_hint.color = C_TEXT_SECONDARY
            file_drop_area.border = ft.Border.all(2, C_PRIMARY)
            file_drop_area.bgcolor = C_PRIMARY_LIGHT
        else:
            # 恢复默认状态
            _drop_icon.icon = ft.Icons.UPLOAD_FILE_ROUNDED
            _drop_icon.color = C_PRIMARY
            _drop_title.value = "点击选择文件"
            _drop_title.color = C_PRIMARY
            _drop_title.size = FS_SM
            _drop_hint.value = "支持 PDF、Word、PPT、图片等格式"
            _drop_hint.color = C_TEXT_TERTIARY
            file_drop_area.border = ft.Border.all(2, C_BORDER)
            file_drop_area.bgcolor = C_INPUT_BG

    def pick_file(_):
        if is_web:
            return
        fp = open_file_dialog()
        if fp:
            selected_file_path[0] = fp
            fname = os.path.basename(fp)
            ftype = guess_filetype(fp)
            file_info.value = f"{fname}  ({ftype})"
            file_info.color = C_TEXT_PRIMARY
            _update_drop_area(filename=fname, filetype=ftype)
            set_status(C_PRIMARY, "已选择文件，准备转换")
            url_input.value = ""
            page.update()

    def submit_url():
        url_text = (url_input.value or "").strip()
        if not url_text:
            set_status(C_ERROR, "请输入 URL")
            return
        if is_url(url_text):
            selected_file_path[0] = None
            file_info.value = url_text[:60] + ("..." if len(url_text) > 60 else "")
            file_info.color = C_TEXT_PRIMARY
            # 更新拖放区显示 URL 状态
            _drop_icon.icon = ft.Icons.LINK_ROUNDED
            _drop_icon.color = C_PRIMARY
            _drop_title.value = url_text[:45] + ("..." if len(url_text) > 45 else "")
            _drop_title.color = C_TEXT_PRIMARY
            _drop_title.size = FS_SM
            _drop_hint.value = "URL  ·  点击更换"
            _drop_hint.color = C_TEXT_SECONDARY
            file_drop_area.border = ft.Border.all(2, C_PRIMARY)
            file_drop_area.bgcolor = C_PRIMARY_LIGHT
            set_status(C_PRIMARY, "已解析 URL，准备转换")
        else:
            set_status(C_ERROR, "URL 格式无效")

    def doc_to_docx(doc_path):
        """使用 Word COM 将 .doc 转换为 .docx，返回临时 .docx 路径"""
        import tempfile
        fd, docx_path = tempfile.mkstemp(suffix=".docx")
        os.close(fd)
        word = None
        try:
            import win32com.client
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            word.DisplayAlerts = False
            doc = word.Documents.Open(os.path.abspath(doc_path), ReadOnly=True)
            doc.SaveAs2(os.path.abspath(docx_path), FileFormat=16)  # 16 = wdFormatXMLDocument (.docx)
            doc.Close(SaveChanges=False)
            return docx_path
        except Exception:
            if os.path.exists(docx_path):
                os.remove(docx_path)
            raise
        finally:
            if word:
                try:
                    word.Quit()
                except Exception:
                    pass

    # 后台转换线程引用，用于停止时终止
    _convert_thread = [None]
    _convert_result = [None]
    _convert_error = [None]
    _convert_lock = threading.Lock()  # 保护 _convert_result / _convert_error 的读写

    def do_convert_bg(source, source_type):
        """后台线程：执行实际转换"""
        temp_docx = None
        try:
            # .doc 文件先转为 .docx
            if source_type == "文件" and source.lower().endswith(".doc") and not source.lower().endswith(".docx"):
                temp_docx = doc_to_docx(source)
                source = temp_docx
            if cancel_event.is_set():
                return
            result = md_converter.convert(source)
            with _convert_lock:
                _convert_result[0] = result
        except Exception as ex:
            with _convert_lock:
                _convert_error[0] = ex
        finally:
            if temp_docx and os.path.exists(temp_docx):
                try:
                    os.remove(temp_docx)
                except Exception:
                    pass

    def poll_convert_done():
        """轮询转换是否完成，完成后更新 UI"""
        t = _convert_thread[0]
        if t is None or t.is_alive():
            if cancel_event.is_set() and (t is None or not t.is_alive()):
                # 已取消且线程已结束
                _finish_convert(cancelled=True)
                return
            # 继续轮询
            page.run_task(poll_convert_later)
            return
        # 线程结束
        cancelled = cancel_event.is_set()
        _finish_convert(cancelled=cancelled)

    async def poll_convert_later():
        import asyncio
        await asyncio.sleep(0.3)
        poll_convert_done()

    def _finish_convert(cancelled=False):
        progress_bar.visible = False
        convert_button.disabled = False
        clear_button.visible = True
        stop_button.visible = False
        with _convert_lock:
            error = _convert_error[0]
            result = _convert_result[0]
        if cancelled:
            last_result[0] = ""
            md_view.value = ""
            copy_btn.visible = False
            save_btn.visible = False
            set_status(C_TEXT_TERTIARY, "已取消")
        elif error and not cancelled:
            md_view.value = f"**转换失败:** {str(error)}"
            set_status(C_ERROR, str(error)[:80])
            copy_btn.visible = False
            save_btn.visible = False
        elif result:
            text = result.text_content
            last_result[0] = text
            md_view.value = text if (text and text.strip()) else "*（转换结果为空）*"
            copy_btn.visible = True
            save_btn.visible = True
            popout_btn.visible = True
            set_status(C_SUCCESS, f"转换完成 - {len(text)} 字符")
        with _convert_lock:
            _convert_result[0] = None
            _convert_error[0] = None
        _convert_thread[0] = None
        page.update()

    def trigger_convert_work(source, source_type):
        """启动后台转换线程"""
        cancel_event.clear()
        with _convert_lock:
            _convert_result[0] = None
            _convert_error[0] = None
        set_status(C_WARNING, f"正在转换 {source_type}...")
        progress_bar.visible = True
        convert_button.disabled = True
        clear_button.visible = False
        stop_button.visible = True
        copy_btn.visible = False
        save_btn.visible = False
        md_view.value = ""
        page.update()

        t = threading.Thread(target=do_convert_bg, args=(source, source_type), daemon=True)
        _convert_thread[0] = t
        t.start()
        poll_convert_done()

    def do_stop_convert(_):
        cancel_event.set()
        set_status(C_WARNING, "正在取消...")

    def trigger_convert():
        fp = selected_file_path[0]
        url_text = (url_input.value or "").strip()
        if fp:
            source, stype = fp, "文件"
        elif url_text and is_url(url_text):
            source, stype = url_text, "URL"
        elif url_text and not is_web and os.path.isfile(url_text):
            source, stype = url_text, "文件"
        else:
            set_status(C_ERROR, "请先选择文件或输入 URL" if not is_web else "请输入有效的 URL")
            return
        trigger_convert_work(source, stype)

    def do_copy():
        text = last_result[0]
        if text:
            asyncio.ensure_future(clipboard_ctrl.set(text))
            set_status(C_SUCCESS, "已复制到剪贴板")

    def do_save():
        text = last_result[0]
        if not text:
            return
        if is_web:
            asyncio.ensure_future(clipboard_ctrl.set(text))
            set_status(C_SUCCESS, "已复制 Markdown 到剪贴板")
            return
        # 生成默认文件名：原文件名不变，后缀改为 .md
        fp = selected_file_path[0]
        if fp:
            base = os.path.splitext(os.path.basename(fp))[0]
            default_name = base + ".md"
        else:
            default_name = "converted.md"
        path = open_save_dialog(default_name)
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                set_status(C_SUCCESS, "已保存")
            except Exception as ex:
                set_status(C_ERROR, f"保存失败: {str(ex)}")

    def do_clear(_):
        selected_file_path[0] = None
        last_result[0] = ""
        file_info.value = "未选择文件" if not is_web else "Web 模式 - 请输入 URL"
        file_info.color = C_TEXT_TERTIARY
        _update_drop_area()
        url_input.value = ""
        md_view.value = ""
        copy_btn.visible = False
        save_btn.visible = False
        popout_btn.visible = False
        progress_bar.visible = False
        convert_button.disabled = False
        set_status(C_TEXT_TERTIARY, "等待操作")
        page.update()

    def _open_result_window():
        """在新窗口中打开转换结果"""
        if not last_result[0]:
            return
        
        result_text = last_result[0]
        
        # 将结果保存到临时文件
        import tempfile
        import subprocess
        
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, "markitdown_result.md")
        
        with open(temp_file, "w", encoding="utf-8") as f:
            f.write(result_text)
        
        # 使用系统默认程序打开临时文件
        os.startfile(temp_file)

    # ═══ 布局 ═══

    # ── 窗口控制按钮 ──
    is_maximized = [False]

    def _update_maximize_icon():
        maximize_btn.icon = ft.Icons.FILTER_NONE_ROUNDED if is_maximized[0] else ft.Icons.CROP_SQUARE_ROUNDED

    def on_window_event(e):
        """窗口最大化/还原/关闭等状态变化时同步图标"""
        new_state = page.window.maximized
        if is_maximized[0] != new_state:
            is_maximized[0] = new_state
            _update_maximize_icon()
            page.update()

    page.on_window_event = on_window_event

    def on_keyboard_event(e: ft.KeyboardEvent):
        """Alt+Space: 弹出系统菜单（模拟原生 Windows 快捷键）"""
        if e.alt and e.key == " ":
            _show_sys_menu_at(8, 8)
        elif e.alt and e.key == "F4":
            page.run_task(page.window.close)

    page.on_keyboard_event = on_keyboard_event

    def minimize_window(_):
        page.window.minimized = True

    def toggle_maximize(_):
        is_maximized[0] = not is_maximized[0]
        page.window.maximized = is_maximized[0]
        _update_maximize_icon()
        page.update()

    def close_window(_):
        page.run_task(page.window.close)

    def make_title_btn(icon, on_click, is_close=False):
        return ft.IconButton(
            icon=icon,
            icon_size=14,
            icon_color=C_TEXT_SECONDARY,
            width=36,
            height=32,
            style=ft.ButtonStyle(
                bgcolor={"": C_SURFACE, "hovered": C_ERROR if is_close else C_BORDER},
                shape=ft.RoundedRectangleBorder(radius=R_6),
                elevation=0,
                padding=ft.Padding.all(0),
                overlay_color="transparent",
            ),
            on_click=on_click,
        )

    minimize_btn = make_title_btn(ft.Icons.REMOVE_ROUNDED, minimize_window)
    maximize_btn = make_title_btn(ft.Icons.CROP_SQUARE_ROUNDED, toggle_maximize)
    close_btn = make_title_btn(ft.Icons.CLOSE_ROUNDED, close_window, is_close=True)

    # ── 顶栏内容 ──
    app_icon_row = ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.DESCRIPTION_ROUNDED, size=20, color=C_PRIMARY),
                ft.Text("MarkItDown", size=FS_BASE, weight=ft.FontWeight.W_600, color=C_TEXT_PRIMARY),
            ],
            spacing=S_8,
        ),
        on_click=lambda _: _show_sys_menu_at(S_8, 42),
    )

    title_bar_container = ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        app_icon_row,
                        ft.Container(expand=True),
                        ft.Row([status_dot_outer, status_text, progress_bar], spacing=S_6),
                        ft.Container(width=S_4),
                        # 帮助按钮
                        ft.Container(
                            content=ft.Icon(ft.Icons.HELP_OUTLINE_ROUNDED, size=18, color=C_TEXT_SECONDARY),
                            width=32, height=32, alignment=ft.Alignment.CENTER,
                            border_radius=R_6, on_click=lambda _: open_help_window(),
                        ),
                        # 更新按钮（初始隐藏，检测到新版本后显示）
                        update_btn := ft.Container(
                            content=ft.Icon(ft.Icons.SYSTEM_UPDATE_ALT_ROUNDED, size=18, color=C_PRIMARY),
                            width=32, height=32, alignment=ft.Alignment.CENTER,
                            border_radius=R_6, visible=False,
                            on_click=lambda _: _show_update_dialog(),
                            tooltip="有新版本可用",
                        ),
                        # 主题切换按钮
                        theme_toggle_btn,
                        minimize_btn,
                        maximize_btn,
                        close_btn,
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    height=40,
                ),
            ],
            spacing=0,
        ),
        bgcolor=C_SURFACE,
        padding=ft.Padding.symmetric(horizontal=S_12, vertical=0),
        border=ft.Border.only(bottom=ft.BorderSide(1, C_TOPBAR_BORDER)),
    )

    # ── 顶栏 ──
    # WindowDragArea 原生处理拖拽 + 双击最大化
    # GestureDetector 通过 Stack 层叠仅处理右键菜单（不注册任何左键回调，不干扰拖拽）

    title_bar = ft.WindowDragArea(content=title_bar_container)

    # ── 右键系统菜单面板 ──
    def _make_menu_item(icon_type, label, on_click, icon_color, text_color, bg_color, hover_color):
        """用 Container 替代 ListTile，完全控制深色/浅色模式颜色"""
        item = ft.Container(
            content=ft.Row(
                [ft.Icon(icon_type, size=16, color=icon_color), ft.Text(label, size=FS_SM, color=text_color)],
                spacing=S_8,
            ),
            padding=ft.Padding.symmetric(horizontal=16, vertical=8),
            border_radius=R_6,
            bgcolor="transparent",
            on_click=on_click,
        )
        def _on_hover(e):
            item.bgcolor = hover_color if e.data == "true" else "transparent"
            page.update()
        item.on_hover = _on_hover
        return item

    def _hide_sys_menu():
        sys_menu_overlay.visible = False
        # 清除旧的面板，下次显示时重新创建
        while len(sys_menu_overlay.content.controls) > 1:
            sys_menu_overlay.content.controls.pop()
        page.update()

    def _sys_menu_minimize(_):
        _hide_sys_menu()
        minimize_window(None)

    def _sys_menu_maximize(_):
        _hide_sys_menu()
        toggle_maximize(None)

    def _sys_menu_close(_):
        _hide_sys_menu()
        close_window(None)

    sys_menu_overlay = ft.Container(
        visible=False,
        content=ft.Stack(
            [
                ft.Container(
                    bgcolor="transparent",
                    expand=True,
                    on_click=lambda _: _hide_sys_menu(),
                ),
            ],
            expand=True,
        ),
        expand=True,
    )

    def _update_sys_menu_label():
        """更新最大化标签（菜单结构: 0=帮助, 1=分隔线, 2=最小化, 3=最大化/还原）"""
        menu_col = sys_menu_overlay.content.controls[-1]
        menu_col.controls[3].content.controls[1].value = "最大化" if not is_maximized[0] else "还原"

    def _show_sys_menu(e: ft.TapEvent):
        """右键顶栏时显示系统菜单"""
        _show_sys_menu_at(e.local_position.x, e.local_position.y)

    def _show_sys_menu_at(x, y):
        """在指定坐标 (x, y) 显示系统菜单（供键盘 Alt+Space / 图标左键调用）"""
        # 根据当前主题选取颜色
        is_dark = current_theme[0] == "dark"
        t = dt.DARK if is_dark else dt.LIGHT
        menu_bg = t["bg_white"]
        menu_border = t["card_border"]
        item_hover = t["bg_secondary"]
        icon_clr = t["text_secondary"]
        text_clr = t["text_primary"]
        divider_clr = t["divider"]
        label = "最大化" if not is_maximized[0] else "还原"

        # 帮助菜单项
        help_item = ft.Container(
            content=ft.Row(
                [ft.Icon(ft.Icons.HELP_OUTLINE_ROUNDED, size=16, color=icon_clr),
                 ft.Text("帮助", size=FS_SM, color=text_clr)],
                spacing=S_8,
            ),
            padding=ft.Padding.symmetric(horizontal=16, vertical=8),
            border_radius=ft.BorderRadius(top_left=R_8, top_right=R_8, bottom_left=0, bottom_right=0),
            on_click=lambda _: (_hide_sys_menu(), open_help_window()),
        )
        def _help_hover(e):
            help_item.bgcolor = item_hover if e.data == "true" else "transparent"
            page.update()
        help_item.on_hover = _help_hover

        menu_panel = ft.Container(
            content=ft.Column(
                [
                    help_item,
                    ft.Divider(height=1, color=divider_clr),
                    _make_menu_item(ft.Icons.REMOVE_ROUNDED, "最小化", _sys_menu_minimize, icon_clr, text_clr, menu_bg, item_hover),
                    _make_menu_item(ft.Icons.CROP_SQUARE_ROUNDED, label, _sys_menu_maximize, icon_clr, text_clr, menu_bg, item_hover),
                    _make_menu_item(ft.Icons.CLOSE_ROUNDED, "关闭", _sys_menu_close, icon_clr, text_clr, menu_bg, item_hover),
                ],
                spacing=0,
            ),
            left=x,
            top=y + 10,
            width=200,
            bgcolor=menu_bg,
            border=ft.Border.all(1, menu_border),
            border_radius=R_8,
        )
        sys_menu_overlay.content.controls.append(menu_panel)
        sys_menu_overlay.visible = True
        page.update()

    # 右键菜单手势层：仅注册 on_secondary_tap_down，不注册 on_click 等左键回调
    # 这样不会与 WindowDragArea 的拖拽/双击手势冲突
    sys_menu_gd = ft.GestureDetector(
        content=ft.Container(bgcolor="transparent"),
        on_secondary_tap_down=lambda e: _show_sys_menu(e),
    )

    def _help_section(title, icon, items, accent_color=C_PRIMARY):
        """帮助对话框的分区块"""
        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(icon, size=18, color=accent_color),
                            ft.Text(title, size=FS_SM, weight=ft.FontWeight.W_700, color=C_TEXT_PRIMARY),
                        ],
                        spacing=S_8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Container(
                        content=ft.Column(
                            [ft.Text(item, size=FS_SM, color=C_TEXT_SECONDARY, selectable=True) for item in items],
                            spacing=5,
                        ),
                        padding=ft.Padding.only(left=S_24),
                    ),
                ],
                spacing=S_8,
            ),
            bgcolor=C_BG_SECONDARY,
            border_radius=R_12,
            padding=S_16,
        )

    def open_help_window():
        """使用说明对话框（秒开，无需新进程）"""
        is_dark = current_theme[0] == "dark"
        t = dt.DARK if is_dark else dt.LIGHT

        def _sec(title, icon, items, accent):
            return ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [ft.Icon(icon, size=18, color=accent),
                             ft.Text(title, size=FS_SM, weight=ft.FontWeight.W_700, color=t["text_primary"])],
                            spacing=S_8, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Container(
                            content=ft.Column(
                                [ft.Text(it, size=FS_SM, color=t["text_secondary"], selectable=True) for it in items],
                                spacing=5,
                            ),
                            padding=ft.Padding.only(left=S_24),
                        ),
                    ],
                    spacing=S_8,
                ),
                bgcolor=t["bg_secondary"], border_radius=R_12, padding=S_16,
            )

        content = ft.Column(
            [
                _sec("简介", ft.Icons.INFO_OUTLINE_ROUNDED, [
                    "MarkItDown 是微软开源的轻量级文件转 Markdown 工具，",
                    "将常见文档格式转换为结构化 Markdown 文本，",
                    "非常适合 LLM 文本分析、知识库构建等场景。",
                ], t["primary"]),
                _sec("使用方法", ft.Icons.PLAY_CIRCLE_OUTLINE_ROUNDED, [
                    "1. 文件标签页：点击选择本地文件",
                    "2. URL 标签页：输入网页链接、YouTube 等地址",
                    "3. 点击「开始转换」按钮，等待处理完成",
                    "4. 转换后可一键复制 Markdown 或保存为 .md 文件",
                ], t["primary"]),
                _sec("支持的文件格式", ft.Icons.FOLDER_OPEN_ROUNDED, [
                    "PDF 文档 (.pdf)",
                    "Word 文档 (.docx, .doc)",
                    "PowerPoint 演示文稿 (.pptx)",
                    "Excel 表格 (.xlsx, .xls)",
                    "图片 (.jpg, .png, .gif, .bmp, .webp 等) - OCR 识别",
                    "音频 (.mp3, .wav 等) - 语音转录",
                    "HTML 网页 (.html)",
                    "文本格式 (.csv, .json, .xml)",
                    "ZIP 压缩包 (.zip) - 自动解析内部文件",
                    "EPUB 电子书 (.epub)",
                    "Outlook 邮件 (.msg)",
                    "Jupyter Notebook (.ipynb)",
                    "YouTube 视频链接 - 字幕转录",
                    "网页 URL - 自动抓取转换",
                ], t["success"]),
                _sec("注意事项", ft.Icons.WARNING_AMBER_ROUNDED, [
                    ".doc 格式（旧版 Word）需系统安装 Microsoft Word",
                    "音频转录功能需要安装 ffmpeg",
                    "部分功能可能需要额外的 Python 依赖包",
                ], t["warning"]),
            ],
            spacing=S_12,
            scroll=ft.ScrollMode.AUTO,
        )

        dialog = ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.HELP_OUTLINE_ROUNDED, size=22, color=t["primary"]),
                    ft.Text("使用说明", size=FS_LG, weight=ft.FontWeight.W_700, color=t["text_primary"]),
                ],
                spacing=S_8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            content=ft.Container(content=content, width=480, height=480),
            bgcolor=t["bg_white"],
            shape=ft.RoundedRectangleBorder(radius=R_12),
            actions=[
                ft.Text("Powered by microsoft/markitdown  v0.1.6", size=FS_XS, color=t["text_tertiary"]),
            ],
            actions_alignment=ft.MainAxisAlignment.START,
        )
        page.show_dialog(dialog)
        page.update()

    # ── 标签页系统 ──
    active_tab = ["file"]
    TAB_HEIGHT = 140

    def make_tab_btn(label, icon, tab_key):
        is_active = lambda: active_tab[0] == tab_key
        tab_indicator = ft.Container(width=S_24, height=3, border_radius=2, bgcolor=C_PRIMARY if is_active() else "transparent")
        tab_text = ft.Text(label, size=FS_SM, weight=ft.FontWeight.W_600, color=C_PRIMARY if is_active() else C_TEXT_SECONDARY)
        btn = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [ft.Icon(icon, size=16, color=C_PRIMARY if is_active() else C_TEXT_SECONDARY), tab_text],
                        spacing=S_6, alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    tab_indicator,
                ],
                spacing=S_8, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=S_20, vertical=S_8),
            border_radius=R_8,
            on_click=lambda _: switch_tab(tab_key),
            ink=False,
        )
        btn._tab_indicator = tab_indicator
        btn._tab_text = tab_text
        btn._icon = btn.content.controls[0].controls[0]
        return btn

    def switch_tab(key):
        if active_tab[0] == key:
            return
        active_tab[0] = key
        for btn, k in [(file_tab_btn, "file"), (url_tab_btn, "url")]:
            active = k == key
            btn._tab_indicator.bgcolor = C_PRIMARY if active else "transparent"
            btn._tab_text.color = C_PRIMARY if active else C_TEXT_SECONDARY
            btn._icon.color = C_PRIMARY if active else C_TEXT_SECONDARY
        file_panel.visible = (key == "file")
        url_panel.visible = (key == "url")
        page.update()

    def _update_tab_styles():
        """在主题切换时更新标签页样式"""
        for btn, k in [(file_tab_btn, "file"), (url_tab_btn, "url")]:
            active = active_tab[0] == k
            btn._tab_indicator.bgcolor = dt.C_PRIMARY if active else "transparent"
            btn._tab_text.color = dt.C_PRIMARY if active else dt.C_TEXT_SECONDARY
            btn._icon.color = dt.C_PRIMARY if active else dt.C_TEXT_SECONDARY

    file_tab_btn = make_tab_btn("文件", ft.Icons.FOLDER_OPEN_ROUNDED, "file")
    url_tab_btn = make_tab_btn("URL", ft.Icons.LINK_ROUNDED, "url")

    # ── 文件选择面板 ──
    # ── 文件拖放区内部控件引用（用于动态更新） ──
    _drop_icon = ft.Icon(ft.Icons.UPLOAD_FILE_ROUNDED, size=28, color=C_PRIMARY)
    _drop_title = ft.Text("点击选择文件", size=FS_SM, color=C_PRIMARY, weight=ft.FontWeight.W_600)
    _drop_hint = ft.Text("支持 PDF、Word、PPT、图片等格式", size=FS_XS, color=C_TEXT_TERTIARY)
    _drop_column = ft.Column(
        [_drop_icon, _drop_title, _drop_hint],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=S_6,
    )

    file_drop_area = ft.Container(
        content=_drop_column,
        height=120,
        border=ft.Border.all(2, C_BORDER),
        border_radius=R_10,
        bgcolor=C_INPUT_BG,
        on_click=pick_file,
        alignment=ft.Alignment.CENTER,
        ink=True,
    )

    file_panel = ft.Container(
        content=ft.Column(
            [file_drop_area, file_info],
            spacing=S_12,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        height=TAB_HEIGHT,
        alignment=ft.Alignment.CENTER,
    )

    # ── URL 输入面板 ──
    url_panel = ft.Container(
        content=ft.Column(
            [
                ft.Text("输入网页、YouTube 等链接，一键转为 Markdown", size=FS_XS, color=C_TEXT_SECONDARY),
                ft.Container(height=S_4),
                ft.Row([url_input, analyze_url_btn], spacing=S_8),
            ],
            spacing=S_8,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        height=TAB_HEIGHT,
        alignment=ft.Alignment.CENTER,
        visible=False,
    )

    # ── 组合输入卡片 ──
    tab_bar = ft.Row([file_tab_btn, url_tab_btn], spacing=S_4)

    input_card = ft.Container(
        content=ft.Column(
            [tab_bar, ft.Divider(height=1, color=C_DIVIDER), file_panel, url_panel],
            spacing=0,
        ),
        bgcolor=C_CARD_BG,
        border_radius=R_10,
        padding=S_20,
        border=ft.Border.all(1, C_BORDER),
    )

    # Web 模式下隐藏文件标签
    if is_web:
        file_tab_btn.visible = False
        tab_bar.spacing = 0

    # 弹出窗口按钮
    popout_btn = ft.IconButton(
        icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
        visible=False,
        tooltip="在新窗口中查看",
        icon_size=16,
        icon_color=C_TEXT_SECONDARY,
        on_click=lambda _: _open_result_window(),
    )

    output_header = ft.Row(
        [
            ft.Text("转换结果", size=FS_SM, weight=ft.FontWeight.W_600, color=C_TEXT_PRIMARY),
            ft.Container(expand=True),
            popout_btn,
            copy_btn,
            save_btn,
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    output_card = ft.Container(
        content=ft.Column(
            [
                output_header,
                ft.Divider(height=1, color=C_DIVIDER),
                ft.Column(
                    [md_view],
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    spacing=0,
                ),
            ],
            expand=True,
            spacing=S_8,
        ),
        expand=True,
        bgcolor=C_CARD_BG,
        border_radius=R_10,
        padding=S_20,
        border=ft.Border.all(1, C_BORDER),
    )

    footer_divider = ft.Divider(height=1, color=C_DIVIDER)

    footer = ft.Container(
        content=ft.Text("Powered by microsoft/markitdown", size=FS_XS, color=C_TEXT_TERTIARY),
        alignment=ft.Alignment.CENTER,
        padding=ft.Padding.symmetric(vertical=S_12),
    )

    clear_button = ft.Button(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.DELETE_SWEEP_ROUNDED, size=18),
                ft.Text("清空", size=FS_SM, weight=ft.FontWeight.W_600),
            ],
            spacing=S_6,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        style=ft.ButtonStyle(
            color=C_TEXT_SECONDARY, bgcolor=C_BG_SECONDARY,
            padding=ft.Padding.symmetric(horizontal=S_20, vertical=S_10),
            shape=ft.RoundedRectangleBorder(radius=R_6),
            side=ft.BorderSide(1, C_BORDER),
            elevation=0,
        ),
        on_click=do_clear,
    )

    stop_button = ft.Button(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.STOP_ROUNDED, size=18),
                ft.Text("停止", size=FS_SM, weight=ft.FontWeight.W_600),
            ],
            spacing=S_6,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        style=ft.ButtonStyle(
            color=C_TEXT_WHITE, bgcolor=C_ERROR,
            padding=ft.Padding.symmetric(horizontal=S_20, vertical=S_10),
            shape=ft.RoundedRectangleBorder(radius=R_6),
            elevation=0,
        ),
        visible=False,
        on_click=do_stop_convert,
    )

    # ═══ 注册组件主题更新回调 ═══

    # 顶栏
    def _update_title_bar():
        title_bar_container.bgcolor = dt.C_SURFACE
        title_bar_container.border = ft.Border.only(bottom=ft.BorderSide(1, dt.C_TOPBAR_BORDER))
        app_icon_row.content.controls[0].color = dt.C_PRIMARY
        app_icon_row.content.controls[1].color = dt.C_TEXT_PRIMARY

    _register_theme_update(_update_title_bar)

    # 窗口控制按钮（最小化/最大化/关闭）
    def _update_window_btns():
        for btn in [minimize_btn, maximize_btn]:
            btn.icon_color = dt.C_TEXT_SECONDARY
            btn.style.bgcolor = {"": dt.C_SURFACE, "hovered": dt.C_BORDER}
        close_btn.icon_color = dt.C_TEXT_SECONDARY
        close_btn.style.bgcolor = {"": dt.C_SURFACE, "hovered": dt.C_ERROR}

    _register_theme_update(_update_window_btns)

    # 主题切换按钮
    def _update_theme_toggle():
        theme_toggle_btn.icon_color = dt.C_TEXT_SECONDARY
        theme_toggle_btn.style.bgcolor = {"": dt.C_SURFACE, "hovered": dt.C_BORDER}
        theme_toggle_btn.icon = ft.Icons.DARK_MODE_ROUNDED if current_theme[0] == "dark" else ft.Icons.LIGHT_MODE_ROUNDED

    _register_theme_update(_update_theme_toggle)

    # 状态指示器
    def _update_status():
        status_dot_outer.bgcolor = ft.Colors.with_opacity(0.15, status_dot.bgcolor)

    _register_theme_update(_update_status)

    # 输入框
    def _update_url_input():
        url_input.border_color = dt.C_BORDER
        url_input.focused_border_color = dt.C_BORDER_FOCUS
        url_input.bgcolor = dt.C_INPUT_BG
        url_input.hint_style = ft.TextStyle(size=FS_SM, color=dt.C_TEXT_TERTIARY)

    _register_theme_update(_update_url_input)

    # 输入卡片
    def _update_input_card():
        input_card.bgcolor = dt.C_CARD_BG
        input_card.border = ft.Border.all(1, dt.C_BORDER)
        # 更新标签栏分割线颜色
        input_card.content.controls[1].color = dt.C_DIVIDER

    _register_theme_update(_update_input_card)

    # 输出卡片
    def _update_output_card():
        output_card.bgcolor = dt.C_CARD_BG
        output_card.border = ft.Border.all(1, dt.C_BORDER)
        # 更新标题文字和分割线颜色
        output_header.controls[0].color = dt.C_TEXT_PRIMARY
        output_card.content.controls[1].color = dt.C_DIVIDER

    _register_theme_update(_update_output_card)

    # 文件拖放区域
    def _update_file_drop():
        file_drop_area.bgcolor = dt.C_INPUT_BG
        file_drop_area.border = ft.Border.all(2, dt.C_BORDER)

    _register_theme_update(_update_file_drop)

    # Markdown 代码主题
    def _update_md_theme():
        md_view.code_theme = "atom-one-dark" if current_theme[0] == "dark" else "atom-one-light"

    _register_theme_update(_update_md_theme)

    # 底部分割线
    def _update_footer_divider():
        footer_divider.color = dt.C_DIVIDER

    _register_theme_update(_update_footer_divider)

    # 转换按钮
    def _update_convert_btn():
        convert_button.style.bgcolor = dt.C_PRIMARY
        convert_button.style.color = dt.C_TEXT_WHITE

    _register_theme_update(_update_convert_btn)

    # 解析按钮
    def _update_analyze_btn():
        analyze_url_btn.style.bgcolor = dt.C_BG_WHITE
        analyze_url_btn.style.color = dt.C_PRIMARY
        analyze_url_btn.style.side = ft.BorderSide(1, dt.C_PRIMARY)

    _register_theme_update(_update_analyze_btn)

    # 清空按钮
    def _update_clear_btn():
        clear_button.style.bgcolor = dt.C_BG_SECONDARY
        clear_button.style.color = dt.C_TEXT_SECONDARY
        clear_button.style.side = ft.BorderSide(1, dt.C_BORDER)

    _register_theme_update(_update_clear_btn)

    # 停止按钮
    def _update_stop_btn():
        stop_button.style.bgcolor = dt.C_ERROR
        stop_button.style.color = dt.C_TEXT_WHITE

    _register_theme_update(_update_stop_btn)

    # 进度条
    def _update_progress():
        progress_bar.color = dt.C_PRIMARY
        progress_bar.bgcolor = dt.C_PRIMARY_LIGHT

    _register_theme_update(_update_progress)

    # 标签页指示器
    _register_theme_update(_update_tab_styles)

    # 操作行：转换按钮 + 清空/停止按钮 + 进度
    action_row = ft.Container(
        content=ft.Row(
            [
                convert_button,
                clear_button,
                stop_button,
                progress_bar,
            ],
            spacing=S_12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.only(top=S_8),
    )

    # ── 依赖检测横幅 ──
    _missing_deps = []

    def _check_deps():
        """检测缺失的依赖"""
        nonlocal _missing_deps
        _missing_deps = []
        # 检测 FFmpeg
        try:
            from pydub.utils import which
            if not which("ffmpeg"):
                _missing_deps.append("ffmpeg")
        except Exception:
            _missing_deps.append("ffmpeg")

    _check_deps()

    def _install_ffmpeg():
        """安装 FFmpeg（优先使用 winget，备选 Chocolatey）"""
        dep_status_text.value = "正在安装 FFmpeg..."
        dep_progress.visible = True
        dep_install_btn.visible = False
        dep_banner.update()

        def _run_install():
            import shutil
            import ctypes
            
            def is_admin():
                try:
                    return ctypes.windll.shell32.IsUserAnAdmin()
                except:
                    return False
            
            def run_as_admin(cmd):
                """以管理员身份运行命令"""
                try:
                    ctypes.windll.shell32.ShellExecuteW(
                        None, "runas", "cmd.exe", f"/c {cmd}", None, 1
                    )
                    return True
                except:
                    return False
            
            try:
                # 优先尝试 winget
                if shutil.which("winget"):
                    result = subprocess.run(
                        ["winget", "install", "Gyan.FFmpeg",
                         "--accept-source-agreements", "--accept-package-agreements"],
                        capture_output=True, text=True, timeout=180,
                    )
                    if result.returncode == 0:
                        dep_status_text.value = "FFmpeg 安装成功，重启后生效"
                        dep_status_text.color = C_SUCCESS
                        dep_progress.visible = False
                        dep_done_icon.visible = True
                        dep_banner.update()
                        return
                    else:
                        # winget 失败，尝试 Chocolatey
                        dep_status_text.value = "winget 安装失败，尝试使用 Chocolatey..."
                        dep_banner.update()
                
                # 尝试 Chocolatey
                if shutil.which("choco"):
                    if not is_admin():
                        # 需要管理员权限
                        dep_status_text.value = "正在请求管理员权限..."
                        dep_banner.update()
                        success = run_as_admin("choco install ffmpeg -y")
                        if success:
                            dep_status_text.value = "已请求管理员权限，请在弹出的 UAC 窗口中确认"
                            dep_status_text.color = C_PRIMARY
                            dep_progress.visible = False
                            dep_install_btn.visible = True
                            dep_install_btn.text = "重试"
                            dep_banner.update()
                            return
                        else:
                            dep_status_text.value = "无法获取管理员权限，请手动安装 FFmpeg"
                            dep_status_text.color = C_ERROR
                            dep_progress.visible = False
                            dep_install_btn.visible = True
                            dep_banner.update()
                            return
                    
                    # 已有管理员权限，直接安装
                    result = subprocess.run(
                        ["choco", "install", "ffmpeg", "-y"],
                        capture_output=True, text=True, timeout=300,
                    )
                    if result.returncode == 0:
                        dep_status_text.value = "FFmpeg 安装成功，重启后生效"
                        dep_status_text.color = C_SUCCESS
                        dep_progress.visible = False
                        dep_done_icon.visible = True
                    else:
                        dep_status_text.value = "Chocolatey 安装失败，请手动安装 FFmpeg"
                        dep_status_text.color = C_ERROR
                        dep_progress.visible = False
                        dep_install_btn.visible = True
                else:
                    dep_status_text.value = "未找到 winget 或 Chocolatey，请手动安装 FFmpeg"
                    dep_status_text.color = C_ERROR
                    dep_progress.visible = False
                    dep_install_btn.visible = True
                dep_banner.update()
            except Exception as e:
                dep_status_text.value = f"安装失败：{str(e)[:80]}"
                dep_status_text.color = C_ERROR
                dep_progress.visible = False
                dep_install_btn.visible = True
                dep_banner.update()

        threading.Thread(target=_run_install, daemon=True).start()

    dep_status_text = ft.Text("", size=FS_SM, color=C_TEXT_PRIMARY)
    dep_progress = ft.ProgressRing(width=14, height=14, stroke_width=2, color=C_PRIMARY, visible=False)
    dep_done_icon = ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, color=C_SUCCESS, size=16, visible=False)
    dep_install_btn = ft.TextButton(
        "立即安装", on_click=lambda _: _install_ffmpeg(),
        style=ft.ButtonStyle(color=C_PRIMARY, padding=ft.Padding.symmetric(horizontal=S_8, vertical=S_4)),
    )
    dep_close_btn = ft.IconButton(
        icon=ft.Icons.CLOSE_ROUNDED, icon_size=16,
        on_click=lambda _: _close_dep_banner(),
        style=ft.ButtonStyle(color=C_TEXT_TERTIARY, padding=S_4),
    )

    def _close_dep_banner():
        dep_banner.visible = False
        dep_banner.update()

    dep_banner = ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, size=18, color=C_WARNING),
                dep_status_text,
                dep_progress,
                dep_done_icon,
                dep_install_btn,
                ft.Container(expand=True),
                dep_close_btn,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=S_8,
        ),
        visible=bool(_missing_deps),
        bgcolor=C_WARNING_BG,
        border=ft.Border.all(1, ft.Colors.with_opacity(0.3, C_WARNING)),
        border_radius=R_8,
        padding=ft.Padding.symmetric(horizontal=S_12, vertical=S_8),
    )

    if _missing_deps:
        dep_status_text.value = f"检测到 {', '.join(_missing_deps)} 未安装，部分功能可能受限"
    # ── 依赖检测横幅结束 ──

    page.add(
        ft.Column(
            [
                # 顶栏
                ft.Stack(
                    [
                        title_bar,
                        sys_menu_gd,
                    ],
                ),
                # 依赖检测横幅
                dep_banner,
                # 主内容区（占满剩余空间）
                ft.Container(
                    content=ft.Column(
                        [input_card, action_row, output_card],
                        spacing=S_16,
                        expand=True,
                    ),
                    expand=True,
                    padding=S_24,
                ),
                # 底栏固定在最下方
                footer_divider,
                footer,
            ],
            spacing=0,
            expand=True,
        )
    )
    # 系统菜单通过 page.overlay 管理，不影响主布局
    page.overlay.append(sys_menu_overlay)
    # Clipboard 是服务控件，加入 page.services
    page.services.append(clipboard_ctrl)
    page.update()

    # 启动后自动检测更新（延迟 3 秒，不阻塞 UI）
    def _delayed_update_check():
        import time
        time.sleep(3)
        _check_for_updates()
    threading.Thread(target=_delayed_update_check, daemon=True).start()


if __name__ == "__main__":
    if "--web" in sys.argv:
        print("启动 Web 模式，请在浏览器中打开 http://localhost:8550")
        ft.run(main, view=ft.AppView.WEB_BROWSER, port=8550)
    else:
        ft.run(main)
