"""健康提醒 - 计时状态机（不依赖任何 GUI，可独立测试）。

状态流转:
    IDLE --start()--> WORKING --pause()--> PAUSED --start()--> WORKING
    WORKING --tick 到点--> 触发 WORK_COMPLETE（等待用户选择）
    WORKING/PAUSED --rest()--> RESTING --tick 到点--> 触发 REST_COMPLETE
    RESTING --start_working()--> WORKING
    任意状态 --reset()--> IDLE

事件(Event)由 tick() 返回，UI 收到后弹出对应对话框。
"""

from __future__ import annotations

from enum import Enum, auto


class TimerState(Enum):
    IDLE = auto()      # 未开始
    WORKING = auto()   # 工作中
    PAUSED = auto()    # 暂停
    RESTING = auto()   # 休息中


class TimerEvent(Enum):
    WORK_COMPLETE = auto()  # 一个工作周期结束，应弹提醒
    REST_COMPLETE = auto()  # 休息结束，应提示继续工作


class TimerController:
    """工作/休息计时控制器。所有时间单位均为秒。"""

    def __init__(self, interval_minutes: int = 45, rest_minutes: int = 5) -> None:
        self.set_durations(interval_minutes, rest_minutes)
        self.reset()

    # ------------------------------------------------------------------
    # 配置
    # ------------------------------------------------------------------
    def set_durations(self, interval_minutes: int, rest_minutes: int) -> None:
        """设置工作间隔与休息时长（分钟）。"""
        self.interval_seconds = max(1, int(interval_minutes)) * 60
        self.rest_seconds = max(1, int(rest_minutes)) * 60

    # ------------------------------------------------------------------
    # 状态查询
    # ------------------------------------------------------------------
    @property
    def state(self) -> TimerState:
        return self._state

    @property
    def remaining(self) -> int:
        """当前阶段剩余秒数。"""
        return self._remaining

    @property
    def phase_total(self) -> int:
        """当前阶段总时长（秒），用于显示进度。"""
        if self._state is TimerState.RESTING:
            return self.rest_seconds
        return self.interval_seconds

    @property
    def is_running(self) -> bool:
        """计时是否在走（工作或休息中）。"""
        return self._state in (TimerState.WORKING, TimerState.RESTING)

    @property
    def is_awaiting_choice(self) -> bool:
        """是否正处于"工作到点、等待用户选择休息/继续"状态。"""
        return self._state is TimerState.WORKING and self._remaining <= 0

    def format_remaining(self) -> str:
        """将剩余时间格式化为 h:mm:ss 或 mm:ss。"""
        return format_seconds(self._remaining)

    # ------------------------------------------------------------------
    # 控制操作
    # ------------------------------------------------------------------
    def start(self) -> None:
        """开始或继续计时。IDLE -> WORKING，PAUSED -> 恢复原状态。"""
        if self._state is TimerState.IDLE:
            self._state = TimerState.WORKING
            if self._remaining <= 0:
                self._remaining = self.interval_seconds
        elif self._state is TimerState.PAUSED:
            self._state = self._paused_from

    def pause(self) -> None:
        """暂停当前计时（仅在工作或休息时有效）。"""
        if self._state in (TimerState.WORKING, TimerState.RESTING):
            self._paused_from = self._state
            self._state = TimerState.PAUSED

    def reset(self) -> None:
        """重置为初始状态，清空本次会话累计的统计数据。"""
        self._state = TimerState.IDLE
        self._remaining = self.interval_seconds
        self._paused_from = TimerState.WORKING
        # 会话累计（随数据保存后被清零）
        self.total_work_seconds = 0
        self.total_rest_seconds = 0
        self.work_cycles = 0
        self.rest_count = 0

    def rest(self) -> None:
        """立即休息：从任意状态进入休息（工作到点后的休息也走这里）。"""
        self._state = TimerState.RESTING
        self._remaining = self.rest_seconds
        self.rest_count += 1

    def start_working(self) -> None:
        """开始新一轮工作：从休息结束或到点待选后继续工作。"""
        self._state = TimerState.WORKING
        self._remaining = self.interval_seconds

    # ------------------------------------------------------------------
    # 计时推进
    # ------------------------------------------------------------------
    def tick(self, seconds: int = 1) -> list[TimerEvent]:
        """推进计时。返回本次推进触发的事件列表（可能为空）。

        注意:seconds 只用于测试与暂停补偿，生产环境每秒调用 tick(1)。
        工作到点后 remaining 为 0，再次 tick 不会重复触发事件，
        需等待 rest() 或 start_working() 重新设定剩余时间。
        """
        events: list[TimerEvent] = []

        if self._state is TimerState.WORKING and self._remaining > 0:
            actual = min(seconds, self._remaining)
            self._remaining -= seconds
            self.total_work_seconds += actual
            if self._remaining <= 0:
                self._remaining = 0
                self.work_cycles += 1
                events.append(TimerEvent.WORK_COMPLETE)

        elif self._state is TimerState.RESTING and self._remaining > 0:
            actual = min(seconds, self._remaining)
            self._remaining -= seconds
            self.total_rest_seconds += actual
            if self._remaining <= 0:
                self._remaining = 0
                events.append(TimerEvent.REST_COMPLETE)

        return events


def format_seconds(total_seconds: int) -> str:
    """把秒数格式化为 h:mm:ss（≥1小时）或 mm:ss。"""
    total_seconds = max(0, int(total_seconds))
    h, rem = divmod(total_seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"
