"""BloodGuard 告警模块"""

import sys
from enum import Enum


class AlertLevel(Enum):
    """告警级别"""
    INFO = "info"
    WARN = "warn"
    ERROR = "error"
    CRITICAL = "critical"


class AlertModule:
    """告警模块

    当核查结果为 critical 或 error 时，触发本地告警。
    支持终端颜色输出 + 蜂鸣提示。
    """

    def alert(self, level: AlertLevel, message: str) -> None:
        """根据告警级别输出告警信息

        Args:
            level: 告警级别
            message: 告警消息
        """
        colors = {
            AlertLevel.INFO: "green",
            AlertLevel.WARN: "yellow",
            AlertLevel.ERROR: "red",
            AlertLevel.CRITICAL: "red",
        }
        icons = {
            AlertLevel.INFO: "ℹ️",
            AlertLevel.WARN: "⚠️",
            AlertLevel.ERROR: "❌",
            AlertLevel.CRITICAL: "🚨",
        }

        color = colors.get(level, "white")
        icon = icons.get(level, "")
        bold = level in (AlertLevel.ERROR, AlertLevel.CRITICAL)

        # 使用 ANSI 转义序列着色
        try:
            import click
            click.secho(f"  {icon} {message}", fg=color, bold=bold, err=level in (AlertLevel.ERROR, AlertLevel.CRITICAL))
        except Exception:
            # fallback to plain print
            print(f"{icon} {message}", file=sys.stderr)

    def trigger(self, level: AlertLevel, message: str) -> None:
        """触发告警（含蜂鸣）

        Args:
            level: 告警级别
            message: 告警消息
        """
        self.alert(level, message)
        if level in (AlertLevel.ERROR, AlertLevel.CRITICAL):
            self.beep()

    def beep(self) -> None:
        """发出蜂鸣提示（ASCII Bell）"""
        try:
            print("\a", end="", flush=True)
        except Exception:
            pass