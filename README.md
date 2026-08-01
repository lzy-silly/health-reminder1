# 健康提醒 Health Reminder

一个使用 Python + tkinter 编写的桌面健康提醒软件，适合在 Windows 上使用。
**零第三方依赖**，无需联网安装任何包，Python 标准库即可运行。

## 功能特性

- **定时提醒**：工作到设定的时间后，屏幕中央弹出置顶对话框提醒
- **自由编辑内容**：提醒内容可随意编辑，编辑后自动保存
- **可调间隔**：工作间隔（1~180 分钟）与休息时长（1~60 分钟）均可自由设置
- **灵活控制**：开始 / 继续、暂停、重置计时，随时掌控节奏
- **立即休息**：工作中随时可一键中断进入休息状态
- **数据统计**：自动记录每天的工作时长、休息时长、休息次数、完成轮数
- **可视化图表**：近 7 天工作 / 休息时长柱状图（纯 Canvas 绘制）
- **数据持久化**：设置与统计数据自动保存到 JSON 文件，重启不丢失

## 运行环境

- Windows 7 / 10 / 11
- Python 3.8+（安装时请勾选 **Add Python to PATH**）

> 注：tkinter 为 Python 官方自带组件，Windows 安装包默认包含，无需额外安装。

## 快速开始

### 方式一：双击启动（推荐）

双击项目目录下的 `start.bat`。

### 方式二：命令行启动

```bash
cd health-reminder
python main.py
```

## 使用说明

| 操作 | 说明 |
| ---- | ---- |
| 开始 / 继续 | 开始工作计时；暂停后点击可恢复 |
| 暂停 | 冻结当前计时，时间暂停走秒 |
| 重置 | 停止计时并清空本次会话累计的时间 |
| 立即休息 | 随时中断工作，进入休息倒计时 |
| 工作间隔 | 设置多久提醒一次（分钟），修改后自动生效并保存 |
| 休息时长 | 设置每次休息倒计时长（分钟） |
| 提醒内容 | 编辑弹窗中显示的文字，失焦 / 关闭窗口时自动保存 |

### 提醒流程

1. 工作倒计时结束 → 弹窗提醒（置顶 + 系统提示音）：
   - 点 **开始休息** → 进入休息倒计时
   - 点 **继续工作** → 立即开始下一轮工作
2. 休息倒计时结束 → 弹窗提示 → 点 **继续工作** 返回工作状态

## 数据存储

数据保存在 `health-reminder/data/health_reminder.json`（若程序目录不可写，则退回到用户主目录 `~/.health_reminder.json`）。

文件内容包含：

```json
{
  "settings": {
    "interval_minutes": 45,
    "rest_minutes": 5,
    "reminder_text": "工作辛苦了！..."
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
```

统计每 10 秒自动落盘一次，退出程序时完整保存，异常退出最多丢失 10 秒数据。

## 项目结构

```
health-reminder/
├── main.py                    # 程序入口
├── start.bat                  # Windows 一键启动脚本
├── health_reminder/
│   ├── app.py                 # 主界面（GUI 布局与交互）
│   ├── timer_controller.py    # 计时状态机（核心逻辑，无 GUI 依赖）
│   ├── storage.py             # 设置与统计的 JSON 持久化
│   ├── dialogs.py             # 置顶提醒弹窗
│   └── stats_view.py          # 近 7 天统计柱状图（Canvas 绘制）
└── tests/
    └── test_core.py           # 核心逻辑单元测试
```

## 运行测试

```bash
python -m unittest discover -s tests -v
```

## 打包为 exe（可选）

如需免安装 Python 的独立 exe，可使用 PyInstaller：

```bash
pip install pyinstaller
pyinstaller -F -w -n HealthReminder main.py
```

生成的可执行文件位于 `dist/HealthReminder.exe`，双击即可运行。
