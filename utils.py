"""
MarkItDown 工具函数
"""

import os
import tkinter as tk
from tkinter import filedialog
from urllib.parse import urlparse

from markitdown import MarkItDown

from design_tokens import SUPPORTED_FILETYPES

md_converter = MarkItDown()


def is_url(text: str) -> bool:
    text = text.strip()
    try:
        result = urlparse(text)
        return result.scheme in ("http", "https") and bool(result.netloc)
    except Exception:
        return False


def guess_filetype(filepath: str) -> str:
    ext = os.path.splitext(filepath)[1].lower()
    mapping = {
        ".pdf": "PDF", ".pptx": "PowerPoint",
        ".docx": "Word", ".doc": "Word",
        ".xlsx": "Excel", ".xls": "Excel",
        ".html": "HTML", ".htm": "HTML",
        ".csv": "CSV", ".json": "JSON", ".xml": "XML",
        ".zip": "ZIP", ".epub": "EPUB",
        ".png": "图片", ".jpg": "图片", ".jpeg": "图片",
        ".gif": "图片", ".bmp": "图片",
        ".wav": "音频", ".mp3": "音频", ".ogg": "音频",
    }
    return mapping.get(ext, "文件")


def open_file_dialog():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    file_path = filedialog.askopenfilename(
        title="选择要转换的文件",
        filetypes=SUPPORTED_FILETYPES,
    )
    root.destroy()
    return file_path if file_path else None


def open_save_dialog(default_name="converted.md"):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    file_path = filedialog.asksaveasfilename(
        title="保存 Markdown 文件",
        defaultextension=".md",
        initialfile=default_name,
        filetypes=[("Markdown 文件", "*.md"), ("所有文件", "*.*")],
    )
    root.destroy()
    return file_path if file_path else None
