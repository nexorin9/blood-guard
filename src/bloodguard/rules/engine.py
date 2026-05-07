"""规则引擎 — 编排和执行所有核查规则"""

from bloodguard.models import (
    BloodUnit,
    Patient,
    TransfusionOrder,
    VerificationResult,
    VerificationRule,
    VerificationSummary,
)


class RuleEngine:
    """规则编排引擎

    负责注册和顺序执行所有核查规则，汇总结果。
    """

    def __init__(self):
        self._rules: list[VerificationRule] = []

    def add_rule(self, rule: VerificationRule) -> None:
        """注册一条规则

        Args:
            rule: 实现了 VerificationRule 接口的规则实例
        """
        self._rules.append(rule)

    def run_all(
        self,
        blood_unit: BloodUnit,
        patient: Patient,
        order: TransfusionOrder,
    ) -> VerificationSummary:
        """顺序执行所有已注册的规则

        Args:
            blood_unit: 血袋数据
            patient: 患者数据
            order: 输血医嘱

        Returns:
            VerificationSummary: 包含所有规则的执行结果汇总
        """
        results: list[VerificationResult] = []

        for rule in self._rules:
            try:
                result = rule.check(blood_unit, patient, order)
                results.append(result)
            except Exception as e:
                # 规则执行异常，记录为失败结果
                results.append(
                    VerificationResult(
                        rule_id=rule.rule_id,
                        passed=False,
                        message=f"规则执行异常: {rule.name}",
                        details=str(e),
                        severity=rule.severity,
                    )
                )

        return VerificationSummary(results=results)

    def get_summary(self, summary: VerificationSummary) -> dict:
        """生成可读的汇总统计

        Args:
            summary: 规则执行结果汇总

        Returns:
            dict: 包含 passed_count, failed_count, all_passed, has_critical 等统计
        """
        return {
            "total_rules": len(self._rules),
            "passed_count": summary.passed_count,
            "failed_count": summary.failed_count,
            "all_passed": summary.all_passed,
            "has_critical": summary.has_critical,
            "has_warnings": any(
                r.severity.name == "WARN" for r in summary.results if not r.passed
            ),
            "has_errors": any(
                r.severity.name == "ERROR" for r in summary.results if not r.passed
            ),
        }

    @property
    def rules(self) -> list[VerificationRule]:
        """返回已注册的所有规则"""
        return list(self._rules)

    def clear_rules(self) -> None:
        """清空所有已注册的规则"""
        self._rules.clear()

    def __len__(self) -> int:
        return len(self._rules)