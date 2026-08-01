"""健康提醒 - 设置与每日统计的 JSON 持久化。

数据文件结构 (data.json):
{
  "settings": {
    "interval_minutes": 45,
    "rest_minutes": 5,
    "reminder_text": "..."
  },
  "stats": {
    "2026-08-01": {
      "work_seconds": 2700,
      "rest_seconds": 600,
      "work_cycles": 2,
      "rest_count": 3
    }
  }
}
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from typing import Any

# 默认设置（首次运行或文件损坏时使用）
DEFAULT_SETTINGS: dict[str, Any] = {
    "interval_minutes": 45,
    "rest_minutes": 5,
    "reminder_text": "工作辛苦了！\n站起来活动一下，看看远方，喝口水，做几次深呼吸吧～",
}


def default_data_path() -> str:
    """数据文件默认存放位置：优先程序目录，不可写则退回用户主目录。"""
    base = os.path.dirname(os.path.abspath(__file__))
    program_dir = os.path.dirname(base)
    candidate = os.path.join(program_dir, "data", "health_reminder.json")
    try:
        os.makedirs(os.path.dirname(candidate), exist_ok=True)
        # 探测是否可写
        probe = candidate + ".probe"
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("")
        os.remove(probe)
        return candidate
    except OSError:
        home = os.path.expanduser("~")
        return os.path.join(home, ".health_reminder.json")


def _today() -> str:
    return date.today().isoformat()


class StatsStore:
    """管理设置与每日统计，提供自动落盘能力。"""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or default_data_path()
        self.data: dict[str, Any] = self._load()
        self.data.setdefault("settings", dict(DEFAULT_SETTINGS))
        self.data.setdefault("stats", {})

    # ------------------------------------------------------------------
    # 加载 / 保存
    # ------------------------------------------------------------------
    def _load(self) -> dict[str, Any]:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                return raw
        except (json.JSONDecodeError, OSError):
            pass
        return {}

    def flush(self) -> None:
        """把内存数据写入磁盘（JSON 原子写：先写临时文件再替换）。"""
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            pass  # 写入失败不阻塞程序运行

    # ------------------------------------------------------------------
    # 设置
    # ------------------------------------------------------------------
    def get_settings(self) -> dict[str, Any]:
        merged = dict(DEFAULT_SETTINGS)
        merged.update(self.data["settings"])
        return merged

    def save_settings(self, **kwargs: Any) -> None:
        self.data["settings"].update(kwargs)
        self.flush()

    # ------------------------------------------------------------------
    # 统计
    # ------------------------------------------------------------------
    def add_stats(
        self,
        work_seconds: int = 0,
        rest_seconds: int = 0,
        work_cycles: int = 0,
        rest_count: int = 0,
        day: str | None = None,
    ) -> None:
        """把增量累加到某天的统计（默认今天）。"""
        day = day or _today()
        day_stat = self.data["stats"].setdefault(
            day, {"work_seconds": 0, "rest_seconds": 0, "work_cycles": 0, "rest_count": 0}
        )
        day_stat["work_seconds"] += max(0, int(work_seconds))
        day_stat["rest_seconds"] += max(0, int(rest_seconds))
        day_stat["work_cycles"] += max(0, int(work_cycles))
        day_stat["rest_count"] += max(0, int(rest_count))

    def today_stats(self) -> dict[str, int]:
        """返回今天的统计（无则返回全 0）。"""
        stat = self.data["stats"].get(_today(), {})
        return {
            "work_seconds": int(stat.get("work_seconds", 0)),
            "rest_seconds": int(stat.get("rest_seconds", 0)),
            "work_cycles": int(stat.get("work_cycles", 0)),
            "rest_count": int(stat.get("rest_count", 0)),
        }

    def last_days_stats(self, days: int = 7) -> list[tuple[str, int, int]]:
        """返回最近 days 天的 (日期, 工作秒, 休息秒) 列表，按日期升序。"""
        result: list[tuple[str, int, int]] = []
        today = date.today()
        for offset in range(days - 1, -1, -1):
            day = (today - timedelta(days=offset)).isoformat()
            stat = self.data["stats"].get(day, {})
            result.append(
                (
                    day,
                    int(stat.get("work_seconds", 0)),
                    int(stat.get("rest_seconds", 0)),
                )
            )
        return result
