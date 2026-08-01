"""健康提醒 - 置顶提醒对话框（工作到点提醒 / 休息结束提示）。

Windows 下使用 winsound 播放系统提示音；其他平台退化为终端响铃。
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable

try:
    import winsound  # 仅在 Windows 可用
except ImportError:  # 非 Windows 平台
    winsound = None  # type: ignore


def play_alert(times: int = 2) -> None:
    """播放系统提示音（Windows）；其他平台用终端响铃。"""
    if winsound is not None:
        for _ in range(max(1, times)):
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    else:
        sys.stdout.write("\a")
        sys.stdout.flush()


class _BaseDialog(tk.Toplevel):
    """通用置顶对话框：居中显示、无边框窗口、默认按钮高亮。"""

    TITLE = "健康提醒"
    WIDTH = 430
    HEIGHT = 280

    def __init__(
        self,
        master: tk.Misc,
        message: str,
        on_primary: Callable[[], None] | None = None,
        on_secondary: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master)
        self._on_primary = on_primary
        self._on_secondary = on_secondary

        self.title(self.TITLE)
        self.overrideredirect(True)  # 去掉系统标题栏，视觉更简洁
        self.attributes("-topmost", True)  # 始终置顶
        self.configure(bg="#ffffff")
        self.resizable(False, False)

        self._build_ui(message)
        self._center()
        self.bind("<Escape>", lambda _e: self.destroy())

        self.grab_set()  # 模态：其他窗口不可操作，直到关闭
        self.focus_force()

    # ------------------------------------------------------------------
    def _build_ui(self, message: str) -> None:
        accent = "#2F80ED"
        bg = "#ffffff"

        self.icon_label = tk.Label(
            self, text="☕", font=("Segoe UI Emoji", 44), bg=bg, fg="#D97706"
        )
        self.icon_label.pack(pady=(24, 4))

        title_font = tkfont.Font(family="Microsoft YaHei UI", size=15, weight="bold")
        self.title_label = tk.Label(
            self, text=self.TITLE, font=title_font, bg=bg, fg="#1F2937"
        )
        self.title_label.pack()

        msg_font = tkfont.Font(family="Microsoft YaHei UI", size=11)
        self.msg_label = tk.Label(
            self,
            text=message,
            font=msg_font,
            bg=bg,
            fg="#374151",
            wraplength=self.WIDTH - 60,
            justify="center",
        )
        self.msg_label.pack(pady=(14, 4), padx=30)

        # 按钮行
        btn_bg = "#FFFFFF"
        self.btn_secondary = tk.Button(
            self,
            text="继续工作",
            font=("Microsoft YaHei UI", 10),
            bg=btn_bg,
            fg="#6B7280",
            activebackground="#F3F4F6",
            activeforeground="#374151",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=22,
            pady=8,
            command=self._on_secondary_clicked,
        )
        self.btn_secondary.pack(side="right", padx=(4, 24), pady=(10, 20))

        self.btn_primary = tk.Button(
            self,
            text="开始休息",
            font=("Microsoft YaHei UI", 10, "bold"),
            bg=accent,
            fg="#FFFFFF",
            activebackground="#2563EB",
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=26,
            pady=8,
            command=self._on_primary_clicked,
        )
        self.btn_primary.pack(side="right", pady=(10, 20))

        self.btn_secondary.configure(command=self._on_secondary_clicked)

    # ------------------------------------------------------------------
    def _center(self) -> None:
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - self.WIDTH) // 2
        y = (sh - self.HEIGHT) // 2
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

    def _on_primary_clicked(self) -> None:
        self.destroy()
        if self._on_primary:
            self._on_primary()

    def _on_secondary_clicked(self) -> None:
        self.destroy()
        if self._on_secondary:
            self._on_secondary()


class ReminderDialog(_BaseDialog):
    """工作到点提醒：选择"开始休息"或"继续工作"。"""

    def __init__(
        self,
        master: tk.Misc,
        message: str,
        on_rest: Callable[[], None],
        on_continue: Callable[[], None],
    ) -> None:
        super().__init__(master, message, on_primary=on_rest, on_secondary=on_continue)
        play_alert(2)


class RestOverDialog(_BaseDialog):
    """休息结束提示：点击"继续工作"返回工作状态。"""

    TITLE = "休息结束"

    def __init__(self, master: tk.Misc, on_continue: Callable[[], None]) -> None:
        message = "休息结束啦，元气满满地继续工作吧！"
        super().__init__(master, message, on_primary=on_continue, on_secondary=None)
        self.btn_primary.configure(text="继续工作")
        self.btn_secondary.pack_forget()
        # 主按钮居中
        self.btn_primary.pack_forget()
        self.btn_primary.pack(pady=(10, 20))
        self.icon_label.configure(text="✅")
        play_alert(1)
