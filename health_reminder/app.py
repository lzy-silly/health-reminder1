"""健康提醒 - 主界面（tkinter）。

界面分区：
    顶部 Header：状态徽章 + 剩余时间大字 + 进度条
    控制按钮：开始/继续、暂停、重置、立即休息
    设置区：工作间隔、休息时长、提醒内容（自动保存）
    统计区：今日概览 + 近 7 天柱状图
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont, ttk

from .dialogs import ReminderDialog, RestOverDialog
from .stats_view import StatsChart
from .storage import StatsStore
from .timer_controller import TimerController, TimerEvent, TimerState

ACCENT = "#2F80ED"
BG = "#F8FAFC"
CARD = "#FFFFFF"
TEXT_DARK = "#1F2937"
TEXT_MID = "#4B5563"
WORK_BG = "#EAF3FD"
REST_BG = "#EAF7EA"
PAUSED_BG = "#F3F4F6"

STATE_META = {
    TimerState.IDLE: ("未开始", PAUSED_BG, "#6B7280"),
    TimerState.WORKING: ("工作中", WORK_BG, "#2563EB"),
    TimerState.PAUSED: ("已暂停", PAUSED_BG, "#6B7280"),
    TimerState.RESTING: ("休息中", REST_BG, "#16A34A"),
}


class HealthReminderApp:
    def __init__(self, root: tk.Tk, store: StatsStore | None = None) -> None:
        self.root = root
        self.store = store or StatsStore()
        settings = self.store.get_settings()

        self.controller = TimerController(
            interval_minutes=settings["interval_minutes"],
            rest_minutes=settings["rest_minutes"],
        )
        self._active_dialog: tk.Toplevel | None = None

        # 统计增量基线
        self._last_w = 0
        self._last_r = 0
        self._last_c = 0
        self._last_n = 0
        self._tick_count = 0
        self._save_every = 10  # 每 10 秒落盘一次统计

        self._build_window()
        self._build_ui()
        self._load_settings_into_ui(settings)
        self._refresh_display()

        self.root.after(1000, self._on_tick)

    # ------------------------------------------------------------------
    # 窗口
    # ------------------------------------------------------------------
    def _build_window(self) -> None:
        self.root.title("健康提醒 Health Reminder")
        self.root.geometry("560x740")
        self.root.minsize(520, 680)
        self.root.configure(bg=BG)
        self._center_window()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _center_window(self) -> None:
        self.root.update_idletasks()
        w, h = 560, 740
        x = (self.root.winfo_screenwidth() - w) // 2
        y = max((self.root.winfo_screenheight() - h) // 2 - 20, 0)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self._build_header()
        self._build_controls()
        self._build_settings()
        self._build_stats()

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=ACCENT)
        header.pack(fill="x")

        self.status_badge = tk.Label(
            header, text="未开始", font=("Microsoft YaHei UI", 10, "bold"),
            bg="#FFFFFF", fg="#6B7280", padx=14, pady=3,
        )
        self.status_badge.pack(side="left", padx=(22, 0), pady=(16, 0))

        self.time_label = tk.Label(
            header, text="45:00", font=("Segoe UI", 34, "bold"),
            bg=ACCENT, fg="#FFFFFF",
        )
        self.time_label.pack(side="right", padx=22, pady=(10, 0))

        # 自定义进度条（Canvas）
        self.progress_canvas = tk.Canvas(
            header, height=8, bg=ACCENT, highlightthickness=0,
        )
        self.progress_canvas.pack(fill="x", padx=22, pady=(6, 18))
        self._progress_w = 0

    def _build_controls(self) -> None:
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=22, pady=(14, 4))

        self.btn_start = self._make_button(bar, "开始", ACCENT, "#FFFFFF", self._on_start, enabled=False)
        self.btn_pause = self._make_button(bar, "暂停", CARD, TEXT_MID, self._on_pause, enabled=False)
        self.btn_reset = self._make_button(bar, "重置", CARD, TEXT_MID, self._on_reset, enabled=False)
        self.btn_rest = self._make_button(bar, "立即休息", REST_BG, "#16A34A", self._on_rest, enabled=False)

        self.btn_start.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.btn_pause.pack(side="left", expand=True, fill="x", padx=3)
        self.btn_reset.pack(side="left", expand=True, fill="x", padx=3)
        self.btn_rest.pack(side="left", expand=True, fill="x", padx=(6, 0))

    def _make_button(self, master, text, bg, fg, command, enabled=True):
        btn = tk.Button(
            master, text=text, font=("Microsoft YaHei UI", 10, "bold"),
            bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
            relief="flat", bd=0, cursor="hand2", padx=8, pady=9,
            command=command,
        )
        # 记录激活态配色，供 _set_button 恢复/禁用时使用
        btn._active_bg = bg
        btn._active_fg = fg
        if not enabled:
            btn.configure(state="disabled", disabledforeground="#B0B7C3",
                          cursor="arrow", bg="#EEF1F5", activebackground="#EEF1F5")
        return btn

    def _build_settings(self) -> None:
        card = tk.LabelFrame(
            self.root, text="  提醒设置  ", font=("Microsoft YaHei UI", 10, "bold"),
            bg=CARD, fg=TEXT_DARK, bd=0, highlightthickness=1,
            highlightbackground="#E5E7EB", highlightcolor="#E5E7EB",
            labelanchor="nw", padx=16, pady=10,
        )
        card.pack(fill="x", padx=22, pady=(10, 4))

        row1 = tk.Frame(card, bg=CARD)
        row1.pack(fill="x", pady=(4, 8))

        tk.Label(row1, text="工作间隔", font=("Microsoft YaHei UI", 10),
                 bg=CARD, fg=TEXT_MID).pack(side="left")
        self.spin_interval = tk.Spinbox(
            row1, from_=1, to=180, width=5, font=("Microsoft YaHei UI", 10),
            justify="center", command=self._on_interval_changed,
        )
        self.spin_interval.pack(side="left", padx=(8, 4))
        tk.Label(row1, text="分钟", font=("Microsoft YaHei UI", 10),
                 bg=CARD, fg=TEXT_MID).pack(side="left", padx=(0, 20))

        tk.Label(row1, text="休息时长", font=("Microsoft YaHei UI", 10),
                 bg=CARD, fg=TEXT_MID).pack(side="left")
        self.spin_rest = tk.Spinbox(
            row1, from_=1, to=60, width=5, font=("Microsoft YaHei UI", 10),
            justify="center", command=self._on_interval_changed,
        )
        self.spin_rest.pack(side="left", padx=(8, 4))
        tk.Label(row1, text="分钟", font=("Microsoft YaHei UI", 10),
                 bg=CARD, fg=TEXT_MID).pack(side="left")

        tk.Label(card, text="提醒内容", font=("Microsoft YaHei UI", 10),
                 bg=CARD, fg=TEXT_MID).pack(anchor="w", pady=(6, 4))
        self.text_reminder = tk.Text(
            card, height=3, font=("Microsoft YaHei UI", 10),
            wrap="word", relief="solid", bd=1, highlightthickness=0,
            bg="#FFFFFF", fg=TEXT_DARK, insertbackground=TEXT_DARK,
        )
        self.text_reminder.pack(fill="x")
        self.text_reminder.bind("<FocusOut>", lambda _e: self._on_reminder_changed())
        self.text_reminder.bind("<KeyRelease>", self._on_reminder_key)
        hint = tk.Label(
            card, text="提示：编辑后自动保存；可在提醒弹窗中显示此内容",
            font=("Microsoft YaHei UI", 8), bg=CARD, fg="#9CA3AF",
        )
        hint.pack(anchor="w", pady=(4, 0))

    def _build_stats(self) -> None:
        card = tk.LabelFrame(
            self.root, text="  数据统计  ", font=("Microsoft YaHei UI", 10, "bold"),
            bg=CARD, fg=TEXT_DARK, bd=0, highlightthickness=1,
            highlightbackground="#E5E7EB", highlightcolor="#E5E7EB",
            labelanchor="nw", padx=12, pady=8,
        )
        card.pack(fill="both", expand=True, padx=22, pady=(6, 16))

        self.today_label = tk.Label(
            card, text="今日：工作 0 分钟 · 休息 0 次 · 完成 0 轮",
            font=("Microsoft YaHei UI", 9), bg=CARD, fg=TEXT_MID,
        )
        self.today_label.pack(anchor="w", padx=6, pady=(0, 2))

        self.chart = StatsChart(card)
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", lambda _e: self._redraw_chart())

    # ------------------------------------------------------------------
    # 设置读写
    # ------------------------------------------------------------------
    def _load_settings_into_ui(self, settings: dict) -> None:
        self.spin_interval.delete(0, "end")
        self.spin_interval.insert(0, str(settings["interval_minutes"]))
        self.spin_rest.delete(0, "end")
        self.spin_rest.insert(0, str(settings["rest_minutes"]))
        self.text_reminder.delete("1.0", "end")
        self.text_reminder.insert("1.0", settings["reminder_text"])

    def _read_durations(self) -> tuple[int, int]:
        try:
            interval = max(1, min(180, int(self.spin_interval.get())))
        except ValueError:
            interval = 45
        try:
            rest = max(1, min(60, int(self.spin_rest.get())))
        except ValueError:
            rest = 5
        return interval, rest

    def _on_interval_changed(self) -> None:
        interval, rest = self._read_durations()
        self.controller.set_durations(interval, rest)
        self.store.save_settings(interval_minutes=interval, rest_minutes=rest)
        # 空闲状态下同步显示新的总时长
        if self.controller.state is TimerState.IDLE:
            self.controller._remaining = interval * 60
        self._refresh_display()

    def _on_reminder_key(self, event) -> None:
        if event.keysym == "Return" and event.state & 0x0004:  # Ctrl+Enter
            self._on_reminder_changed()
            self.root.focus_set()

    def _on_reminder_changed(self) -> None:
        text = self.text_reminder.get("1.0", "end-1c").strip()
        if not text:
            text = "工作辛苦了！站起来活动一下吧～"
        self.store.save_settings(reminder_text=text)

    # ------------------------------------------------------------------
    # 按钮事件
    # ------------------------------------------------------------------
    def _on_start(self) -> None:
        self.controller.start()
        self._refresh_display()

    def _on_pause(self) -> None:
        self.controller.pause()
        self._refresh_display()

    def _on_reset(self) -> None:
        self._record_stats()  # 先记录已累计的时间
        self.controller.reset()
        self._sync_baseline()
        self._refresh_display()

    def _on_rest(self) -> None:
        self._record_stats()
        self.controller.rest()
        self._refresh_display()

    # ------------------------------------------------------------------
    # 计时主循环
    # ------------------------------------------------------------------
    def _on_tick(self) -> None:
        self._tick_count += 1
        events = self.controller.tick(1)

        for event in events:
            if event is TimerEvent.WORK_COMPLETE:
                self._show_reminder()
            elif event is TimerEvent.REST_COMPLETE:
                self._show_rest_over()

        self._record_stats()
        if self._tick_count % self._save_every == 0:
            self.store.flush()

        self._refresh_display()
        self.root.after(1000, self._on_tick)

    def _record_stats(self) -> None:
        c = self.controller
        delta_w = c.total_work_seconds - self._last_w
        delta_r = c.total_rest_seconds - self._last_r
        delta_c = c.work_cycles - self._last_c
        delta_n = c.rest_count - self._last_n
        if delta_w or delta_r or delta_c or delta_n:
            self.store.add_stats(
                work_seconds=delta_w, rest_seconds=delta_r,
                work_cycles=delta_c, rest_count=delta_n,
            )
            self._sync_baseline()

    def _sync_baseline(self) -> None:
        c = self.controller
        self._last_w = c.total_work_seconds
        self._last_r = c.total_rest_seconds
        self._last_c = c.work_cycles
        self._last_n = c.rest_count

    # ------------------------------------------------------------------
    # 弹窗
    # ------------------------------------------------------------------
    def _show_reminder(self) -> None:
        if self._active_dialog is not None:
            try:
                self._active_dialog.destroy()
            except tk.TclError:
                pass
        message = self.store.get_settings()["reminder_text"]
        self._active_dialog = ReminderDialog(
            self.root,
            message,
            on_rest=self._on_dialog_rest,
            on_continue=self._on_dialog_continue,
        )

    def _show_rest_over(self) -> None:
        if self._active_dialog is not None:
            try:
                self._active_dialog.destroy()
            except tk.TclError:
                pass
        self._active_dialog = RestOverDialog(
            self.root,
            on_continue=self._on_dialog_continue,
        )

    def _on_dialog_rest(self) -> None:
        self._record_stats()
        self.controller.rest()
        self._active_dialog = None
        self._refresh_display()

    def _on_dialog_continue(self) -> None:
        self.controller.start_working()
        self._active_dialog = None
        self._refresh_display()

    # ------------------------------------------------------------------
    # 界面刷新
    # ------------------------------------------------------------------
    def _refresh_display(self) -> None:
        c = self.controller
        state = c.state

        text, bg, fg = STATE_META[state]
        self.status_badge.configure(text=text, bg=bg, fg=fg)
        self.time_label.configure(text=c.format_remaining())

        # 进度条
        self._draw_progress(
            c.phase_total - c.remaining, c.phase_total,
            "#FFFFFF" if state is not TimerState.RESTING else "#BBF7D0",
        )

        # 按钮可用性
        idle = state is TimerState.IDLE
        running = state in (TimerState.WORKING, TimerState.RESTING)
        # 开始/继续：未开始或暂停时可用
        self._set_button(
            self.btn_start,
            state in (TimerState.IDLE, TimerState.PAUSED),
            "开始" if state is TimerState.IDLE else "继续",
        )
        # 暂停：仅计时进行中可用
        self._set_button(self.btn_pause, running)
        # 重置：未开始外均可用
        self._set_button(self.btn_reset, not idle)
        # 立即休息：工作中或暂停时可用
        self._set_button(
            self.btn_rest,
            state in (TimerState.WORKING, TimerState.PAUSED),
        )

        # 今日统计（每 10 tick 更新一次）
        if self._tick_count % self._save_every == 0:
            self._update_today_label()

    def _set_button(self, btn: tk.Button, enabled: bool, text: str | None = None) -> None:
        if text is not None:
            btn.configure(text=text)
        if enabled:
            btn.configure(
                state="normal", cursor="hand2",
                bg=btn._active_bg, fg=btn._active_fg,
                activebackground=btn._active_bg, activeforeground=btn._active_fg,
                disabledforeground=btn._active_fg,
            )
        else:
            btn.configure(
                state="disabled", cursor="arrow",
                bg="#EEF1F5", fg="#B0B7C3",
                activebackground="#EEF1F5", activeforeground="#B0B7C3",
                disabledforeground="#B0B7C3",
            )

    def _draw_progress(self, value: int, total: int, fill_color: str) -> None:
        w = self.progress_canvas.winfo_width()
        if w <= 0:
            w = 516
        self.progress_canvas.delete("all")
        self.progress_canvas.create_rectangle(0, 0, w, 8, fill="#1E5DB8", outline="")
        frac = min(max(value / total, 0.0), 1.0) if total > 0 else 0.0
        self.progress_canvas.create_rectangle(0, 0, w * frac, 8, fill=fill_color, outline="")

    def _update_today_label(self) -> None:
        s = self.store.today_stats()
        work_min = round(s["work_seconds"] / 60)
        rest_min = round(s["rest_seconds"] / 60)
        self.today_label.configure(
            text=f"今日：工作 {work_min} 分钟 · 休息 {rest_min} 分钟 · "
                 f"休息 {s['rest_count']} 次 · 完成 {s['work_cycles']} 轮"
        )

    def _redraw_chart(self) -> None:
        days = self.store.last_days_stats(7)
        self.chart.redraw(days)

    # ------------------------------------------------------------------
    # 关闭
    # ------------------------------------------------------------------
    def _on_close(self) -> None:
        self._record_stats()
        self.store.save_settings(
            interval_minutes=self._read_durations()[0],
            rest_minutes=self._read_durations()[1],
            reminder_text=self.text_reminder.get("1.0", "end-1c").strip(),
        )
        self.store.flush()
        self.root.destroy()


def run() -> None:
    root = tk.Tk()
    HealthReminderApp(root)
    root.mainloop()
