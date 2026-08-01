"""核心逻辑单元测试：计时状态机 + 数据持久化。

运行方式:
    python -m unittest discover -s tests -v
或:
    python -m pytest tests/ -v
"""

import json
import os
import tempfile
import unittest
from datetime import date

from health_reminder.storage import StatsStore
from health_reminder.timer_controller import (
    TimerController,
    TimerEvent,
    TimerState,
    format_seconds,
)


class TimerControllerTest(unittest.TestCase):
    def test_initial_state(self):
        c = TimerController(interval_minutes=45, rest_minutes=5)
        self.assertEqual(c.state, TimerState.IDLE)
        self.assertEqual(c.remaining, 2700)
        self.assertEqual(c.format_remaining(), "45:00")
        self.assertFalse(c.is_running)

    def test_start_working_tick_to_complete(self):
        c = TimerController(interval_minutes=1, rest_minutes=5)
        c.start()
        self.assertEqual(c.state, TimerState.WORKING)
        # 走到最后 1 秒触发完成事件
        events = c.tick(59)
        self.assertEqual(events, [])
        self.assertEqual(c.remaining, 1)
        events = c.tick(1)
        self.assertEqual(events, [TimerEvent.WORK_COMPLETE])
        self.assertEqual(c.remaining, 0)
        self.assertEqual(c.work_cycles, 1)
        self.assertEqual(c.total_work_seconds, 60)
        # 不重复触发
        self.assertEqual(c.tick(10), [])
        self.assertEqual(c.total_work_seconds, 60)
        # 处于等待选择状态
        self.assertTrue(c.is_awaiting_choice)

    def test_continue_after_complete(self):
        c = TimerController(interval_minutes=1, rest_minutes=5)
        c.start()
        c.tick(60)
        c.start_working()  # 继续工作 -> 新一轮
        self.assertEqual(c.state, TimerState.WORKING)
        self.assertEqual(c.remaining, 60)
        self.assertEqual(c.work_cycles, 1)

    def test_rest_after_complete(self):
        c = TimerController(interval_minutes=1, rest_minutes=5)
        c.start()
        c.tick(60)
        c.rest()  # 提醒弹窗选择"开始休息"
        self.assertEqual(c.state, TimerState.RESTING)
        self.assertEqual(c.remaining, 300)
        self.assertEqual(c.rest_count, 1)
        events = c.tick(300)
        self.assertEqual(events, [TimerEvent.REST_COMPLETE])
        self.assertEqual(c.total_rest_seconds, 300)

    def test_rest_complete_then_work(self):
        c = TimerController(interval_minutes=1, rest_minutes=5)
        c.start()
        c.tick(60)
        c.rest()
        c.tick(300)
        c.start_working()  # 休息结束弹窗 -> 继续工作
        self.assertEqual(c.state, TimerState.WORKING)
        self.assertEqual(c.remaining, 60)

    def test_pause_resume(self):
        c = TimerController(interval_minutes=45, rest_minutes=5)
        c.start()
        c.tick(100)
        c.pause()
        self.assertEqual(c.state, TimerState.PAUSED)
        remaining = c.remaining
        c.tick(50)  # 暂停期间不走时间
        self.assertEqual(c.remaining, remaining)
        c.start()  # 继续
        self.assertEqual(c.state, TimerState.WORKING)
        c.tick(10)
        self.assertEqual(c.remaining, remaining - 10)

    def test_pause_during_rest(self):
        c = TimerController(interval_minutes=1, rest_minutes=10)
        c.rest()
        c.pause()
        self.assertEqual(c.state, TimerState.PAUSED)
        c.start()
        self.assertEqual(c.state, TimerState.RESTING)
        c.tick(600)
        self.assertEqual(c.remaining, 0)

    def test_rest_anytime(self):
        c = TimerController(interval_minutes=45, rest_minutes=5)
        c.start()
        c.tick(1200)
        c.rest()  # 工作中随时休息
        self.assertEqual(c.state, TimerState.RESTING)
        self.assertEqual(c.rest_count, 1)
        self.assertEqual(c.total_work_seconds, 1200)
        # 暂停中也可以休息
        c.pause()
        c.rest()
        self.assertEqual(c.state, TimerState.RESTING)
        self.assertEqual(c.rest_count, 2)

    def test_reset(self):
        c = TimerController(interval_minutes=45, rest_minutes=5)
        c.start()
        c.tick(600)
        c.rest()
        c.tick(60)
        c.reset()
        self.assertEqual(c.state, TimerState.IDLE)
        self.assertEqual(c.remaining, 2700)
        self.assertEqual(c.total_work_seconds, 0)
        self.assertEqual(c.total_rest_seconds, 0)
        self.assertEqual(c.work_cycles, 0)
        self.assertEqual(c.rest_count, 0)
        c.tick(100)  # 空闲状态不走时间
        self.assertEqual(c.remaining, 2700)

    def test_set_durations(self):
        c = TimerController(interval_minutes=45, rest_minutes=5)
        c.set_durations(30, 10)
        self.assertEqual(c.interval_seconds, 1800)
        self.assertEqual(c.rest_seconds, 600)
        c.set_durations(0, 0)  # 非法值被钳制
        self.assertEqual(c.interval_seconds, 60)
        self.assertEqual(c.rest_seconds, 60)

    def test_rest_seconds_capped_at_phase_total(self):
        c = TimerController(interval_minutes=1, rest_minutes=5)
        c.rest()
        c.tick(600)  # 超过休息时长，只触发一次事件
        self.assertEqual(c.total_rest_seconds, 300)
        self.assertEqual(c.remaining, 0)

    def test_format_seconds(self):
        self.assertEqual(format_seconds(0), "00:00")
        self.assertEqual(format_seconds(65), "01:05")
        self.assertEqual(format_seconds(3661), "1:01:01")
        self.assertEqual(format_seconds(-5), "00:00")


class StatsStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "sub", "data.json")

    def tearDown(self):
        for root, _dirs, files in os.walk(self.tmp):
            for f in files:
                os.remove(os.path.join(root, f))

    def test_default_settings_and_roundtrip(self):
        store = StatsStore(self.path)
        s = store.get_settings()
        self.assertEqual(s["interval_minutes"], 45)
        self.assertEqual(s["rest_minutes"], 5)
        self.assertTrue(s["reminder_text"])

        store.save_settings(interval_minutes=25, reminder_text="喝水")
        store2 = StatsStore(self.path)  # 重新加载
        s2 = store2.get_settings()
        self.assertEqual(s2["interval_minutes"], 25)
        self.assertEqual(s2["reminder_text"], "喝水")
        self.assertEqual(s2["rest_minutes"], 5)  # 未修改的字段保留

    def test_add_and_today_stats(self):
        store = StatsStore(self.path)
        store.add_stats(work_seconds=2700, rest_seconds=600, work_cycles=1, rest_count=2)
        store.add_stats(work_seconds=300)  # 增量累加
        today = store.today_stats()
        self.assertEqual(today["work_seconds"], 3000)
        self.assertEqual(today["rest_seconds"], 600)
        self.assertEqual(today["work_cycles"], 1)
        self.assertEqual(today["rest_count"], 2)

    def test_last_days_stats(self):
        store = StatsStore(self.path)
        today = date.today().isoformat()
        store.add_stats(work_seconds=3600, day=today)
        days = store.last_days_stats(7)
        self.assertEqual(len(days), 7)
        self.assertEqual(days[-1][0], today)
        self.assertEqual(days[-1][1], 3600)
        # 其余天为 0
        self.assertEqual(days[0][1], 0)
        self.assertEqual(days[0][2], 0)

    def test_corrupt_file_recovers(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("{broken json")
        store = StatsStore(self.path)
        self.assertEqual(store.get_settings()["interval_minutes"], 45)
        store.save_settings(interval_minutes=30)
        with open(self.path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["settings"]["interval_minutes"], 30)

    def test_negative_increments_ignored(self):
        store = StatsStore(self.path)
        store.add_stats(work_seconds=-100, rest_count=-1)
        today = store.today_stats()
        self.assertEqual(today["work_seconds"], 0)
        self.assertEqual(today["rest_count"], 0)


if __name__ == "__main__":
    unittest.main()
