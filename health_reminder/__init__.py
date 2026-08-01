"""健康提醒 - 包入口。

注意：为避免非 GUI 环境（如无 tkinter 的服务器）导入失败，
GUI 相关模块(app/dialogs/stats_view)不在包级导入，需按需显式导入：
    from health_reminder.app import HealthReminderApp
"""

from .storage import StatsStore
from .timer_controller import TimerController, TimerEvent, TimerState

__all__ = [
    "StatsStore",
    "TimerController",
    "TimerEvent",
    "TimerState",
]
