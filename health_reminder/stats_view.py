"""健康提醒 - 统计可视化（纯 tkinter Canvas 绘制柱状图，零第三方依赖）。

展示最近 N 天的工作时长（蓝柱）与休息时长（绿柱），并附图例与刻度。
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

WORK_COLOR = "#4A90D9"   # 工作：蓝色
REST_COLOR = "#5CB85C"   # 休息：绿色
GRID_COLOR = "#E5E7EB"
TEXT_COLOR = "#6B7280"


def minutes_label(seconds: int) -> str:
    """把秒数转成简洁的分钟文案。"""
    minutes = round(seconds / 60)
    if minutes >= 60:
        return f"{minutes // 60}h{minutes % 60:02d}m"
    return f"{minutes}m"


class StatsChart(tk.Canvas):
    """近 7 天工作/休息柱状图。"""

    def __init__(self, master: tk.Misc, height: int = 210, **kwargs) -> None:
        super().__init__(master, height=height, bg="#FFFFFF",
                         highlightthickness=0, **kwargs)
        self._font = tkfont.Font(family="Microsoft YaHei UI", size=9)
        self._small_font = tkfont.Font(family="Microsoft YaHei UI", size=8)
        self.redraw([])

    # ------------------------------------------------------------------
    def redraw(self, days: list[tuple[str, int, int]]) -> None:
        """days: [(ISO日期, 工作秒, 休息秒), ...] 升序。"""
        self.delete("all")
        w = max(self.winfo_width(), 300)
        h = self.winfo_height() or 210

        pad_l, pad_r, pad_t, pad_b = 38, 10, 24, 30
        plot_w = w - pad_l - pad_r
        plot_h = h - pad_t - pad_b
        if plot_w <= 0 or plot_h <= 0:
            return

        # 图例
        self._legend(w, pad_t)
        if not days:
            self.create_text(
                w // 2, h // 2 + 8, text="暂无统计数据，开始工作后自动记录",
                font=self._font, fill=TEXT_COLOR,
            )
            return

        values = [max(work, rest) for _, work, rest in days]
        y_max = max(max(values), 1)  # 至少 1 秒，避免除零
        # 取整到友好的刻度上限（按分钟取整，至少 5 分钟）
        y_max_minutes = max(5, -(-y_max // 300) * 5)
        y_max = y_max_minutes * 60

        # Y 轴刻度线
        ticks = 4
        for i in range(ticks + 1):
            frac = i / ticks
            y = pad_t + plot_h - plot_h * frac
            self.create_line(pad_l, y, w - pad_r, y, fill=GRID_COLOR, width=1)
            self.create_text(
                pad_l - 6, y, text=str(y_max_minutes * i),
                font=self._small_font, fill=TEXT_COLOR, anchor="e",
            )
        self.create_text(
            pad_l - 4, pad_t - 8, text="分钟", font=self._small_font,
            fill=TEXT_COLOR, anchor="sw",
        )

        # 柱子：每组两根（工作/休息）
        n = len(days)
        group_w = plot_w / n
        bar_w = max(group_w * 0.24, 6)

        for idx, (day, work_s, rest_s) in enumerate(days):
            cx = pad_l + group_w * idx + group_w / 2
            # 工作柱
            self._bar(cx - bar_w / 2 - 1, work_s, y_max, pad_t, plot_h, bar_w, WORK_COLOR)
            # 休息柱
            self._bar(cx + 1, rest_s, y_max, pad_t, plot_h, bar_w, REST_COLOR)
            # 日期标签
            label = day[5:]  # MM-DD
            self.create_text(
                cx, h - pad_b + 12, text=label, font=self._small_font,
                fill=TEXT_COLOR,
            )
            # 值标签（非零才显示，避免拥挤）
            if work_s > 0:
                self.create_text(
                    cx - bar_w / 2 - 1, self._bar_top(work_s, y_max, pad_t, plot_h) - 6,
                    text=minutes_label(work_s), font=self._small_font,
                    fill=WORK_COLOR,
                )
            if rest_s > 0:
                self.create_text(
                    cx + 1, self._bar_top(rest_s, y_max, pad_t, plot_h) - 6,
                    text=minutes_label(rest_s), font=self._small_font,
                    fill=REST_COLOR,
                )

    # ------------------------------------------------------------------
    def _bar(self, x, seconds, y_max, pad_t, plot_h, bar_w, color) -> None:
        top = self._bar_top(seconds, y_max, pad_t, plot_h)
        bottom = pad_t + plot_h
        if seconds > 0:
            self.create_rectangle(x, top, x + bar_w, bottom, fill=color, outline=color)

    def _bar_top(self, seconds, y_max, pad_t, plot_h) -> int:
        frac = min(seconds / y_max, 1.0)
        return int(pad_t + plot_h - plot_h * frac)

    def _legend(self, w, pad_t) -> None:
        items = [("工作", WORK_COLOR), ("休息", REST_COLOR)]
        x = w - 10
        for text, color in reversed(items):
            self.create_rectangle(x - 10, pad_t - 16, x - 4, pad_t - 10,
                                  fill=color, outline=color)
            label_id = self.create_text(
                x - 16, pad_t - 13, text=text, font=self._small_font,
                fill=TEXT_COLOR, anchor="e",
            )
            bbox = self.bbox(label_id)
            x = bbox[0] - 18 if bbox else x - 40
