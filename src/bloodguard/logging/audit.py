"""审计日志模块

使用 structlog 实现审计日志：记录每次核查的时间、操作者（护士ID）、
患者ID、血袋条码、核查结果。日志输出到 logs/audit.log。
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

import structlog

from bloodguard.models import VerificationSummary


def _get_log_dir() -> Path:
    """获取日志目录路径"""
    log_dir = Path(__file__).parent.parent.parent.parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def _configure_structlog() -> structlog.BoundLogger:
    """配置 structlog 并返回日志实例"""
    log_dir = _get_log_dir()
    log_file = log_dir / "audit.log"

    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # 配置文件处理器
    file_handler = open(log_file, "a", encoding="utf-8")
    stdlib_logging = structlog.stdlib
    logger = stdlib_logging.get_logger()
    logger.addHandler(logging.FileHandler(file_handler))

    return logger


class AuditLogger:
    """审计日志记录器

    记录每次输血核查的完整审计轨迹。
    """

    def __init__(self):
        self._log_dir = _get_log_dir()
        self._log_file = self._log_dir / "audit.log"
        self._configured = False
        self._logger: Optional[structlog.BoundLogger] = None

    def _ensure_configured(self) -> None:
        """延迟配置日志器"""
        if not self._configured:
            import logging
            import sys

            # 确保日志目录存在
            self._log_dir.mkdir(parents=True, exist_ok=True)

            # 配置 structlog
            structlog.configure(
                processors=[
                    structlog.stdlib.add_log_level,
                    structlog.processors.TimeStamper(fmt="iso"),
                    structlog.processors.StackInfoRenderer(),
                    structlog.processors.format_exc_info,
                    structlog.processors.JSONRenderer(),
                ],
                wrapper_class=structlog.stdlib.BoundLogger,
                context_class=dict,
                logger_factory=structlog.stdlib.LoggerFactory(),
                cache_logger_on_first_use=True,
            )

            # 添加文件处理器
            root_logger = logging.getLogger()
            root_logger.setLevel(logging.INFO)
            handler = logging.FileHandler(self._log_file, encoding="utf-8")
            handler.setLevel(logging.INFO)
            root_logger.addHandler(handler)

            # 同时输出到 stderr
            stderr_handler = logging.StreamHandler(sys.stderr)
            stderr_handler.setLevel(logging.INFO)
            root_logger.addHandler(stderr_handler)

            self._logger = structlog.get_logger("bloodguard.audit")
            self._configured = True

    def log_verification(
        self,
        nurse_id: str,
        patient_id: str,
        blood_unit_barcode: str,
        verification_summary: VerificationSummary,
        order_id: Optional[str] = None,
    ) -> None:
        """记录输血核查结果

        Args:
            nurse_id: 护士ID
            patient_id: 患者ID
            blood_unit_barcode: 血袋条码
            verification_summary: 核查结果汇总
            order_id: 医嘱ID（可选）
        """
        self._ensure_configured()

        log_entry = {
            "event": "transfusion_verification",
            "timestamp": datetime.now().isoformat(),
            "nurse_id": nurse_id,
            "patient_id": patient_id,
            "blood_unit_barcode": blood_unit_barcode,
            "order_id": order_id,
            "result": "PASS" if verification_summary.all_passed else "FAIL",
            "total_rules": len(verification_summary.results),
            "passed_count": verification_summary.passed_count,
            "failed_count": verification_summary.failed_count,
            "has_critical": verification_summary.has_critical,
            "has_warnings": verification_summary.has_warnings,
            "rule_details": [
                {
                    "rule_id": r.rule_id,
                    "rule_name": r.rule_id.split("_")[0] if "_" in r.rule_id else r.rule_id,
                    "passed": r.passed,
                    "message": r.message,
                    "severity": r.severity.name,
                }
                for r in verification_summary.results
            ],
        }

        self._logger.info(**log_entry)

    def log_scan(
        self,
        scanner_id: str,
        barcode: str,
        scan_result: str,
        nurse_id: Optional[str] = None,
    ) -> None:
        """记录扫码操作

        Args:
            scanner_id: 扫描枪ID/名称
            barcode: 扫描到的条码
            scan_result: 扫描结果（success/invalid/not_found）
            nurse_id: 护士ID（可选）
        """
        self._ensure_configured()

        log_entry = {
            "event": "barcode_scan",
            "timestamp": datetime.now().isoformat(),
            "scanner_id": scanner_id,
            "barcode": barcode,
            "scan_result": scan_result,
            "nurse_id": nurse_id,
        }

        self._logger.info(**log_entry)

    def log_system_event(
        self,
        event_type: str,
        details: str,
        user: Optional[str] = None,
    ) -> None:
        """记录系统事件

        Args:
            event_type: 事件类型（startup/shutdown/config_change 等）
            details: 事件详情
            user: 操作人员（可选）
        """
        self._ensure_configured()

        log_entry = {
            "event": f"system_{event_type}",
            "timestamp": datetime.now().isoformat(),
            "details": details,
            "user": user,
        }

        self._logger.info(**log_entry)

    def get_recent_logs(self, count: int = 50) -> list[dict]:
        """获取最近的审计日志

        Args:
            count: 返回的日志条数

        Returns:
            list[dict]: 最近的日志条目列表
        """
        if not self._log_file.exists():
            return []

        logs = []
        try:
            with open(self._log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
                for line in lines[-count:]:
                    line = line.strip()
                    if line:
                        try:
                            logs.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
        except Exception:
            pass

        return logs

    @property
    def log_file_path(self) -> Path:
        """返回审计日志文件路径"""
        return self._log_file