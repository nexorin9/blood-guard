"""医嘱核对规则"""

from bloodguard.models import (
    BloodUnit,
    BloodUnitStatus,
    OrderStatus as TransfusionOrderStatus,
    Patient,
    Severity,
    TransfusionOrder,
    VerificationResult,
    VerificationRule,
)


class OrderVerificationRule(VerificationRule):
    """医嘱核对规则

    检查血袋血型是否与医嘱要求的血型一致。
    检查血袋是否已被其他患者使用（status 已发出给其他患者）。
    """

    def __init__(self):
        super().__init__(
            rule_id="order_verification",
            name="医嘱核对",
            description="核对血袋与医嘱信息一致性，检查血袋是否已被他人使用",
            severity=Severity.CRITICAL,
        )

    def check(
        self,
        blood_unit: BloodUnit,
        patient: Patient,
        order: TransfusionOrder,
    ) -> VerificationResult:
        """执行医嘱核对"""
        issues: list[str] = []

        # 检查1：血袋血型是否与医嘱要求的血型一致
        blood_type_match = blood_unit.blood_type == order.blood_unit_type
        if not blood_type_match:
            issues.append(
                f"血型不符：医嘱要求 {order.blood_unit_type}，实际血袋为 {blood_unit.blood_type}"
            )

        # 检查2：血袋是否已被其他患者使用
        # 如果状态不是 IN_STOCK，说明已发出、已输注或已报废
        if blood_unit.status != BloodUnitStatus.IN_STOCK:
            issues.append(
                f"血袋状态异常：当前状态为「{blood_unit.status.value}」，无法使用"
            )

        # 检查3：医嘱本身是否有效（未被取消）
        if order.status == TransfusionOrderStatus.CANCELLED:
            issues.append(
                "医嘱已取消：医嘱状态为「取消」，无法执行"
            )

        # 检查4：医嘱是否已完成
        if order.status == TransfusionOrderStatus.COMPLETED:
            issues.append(
                "医嘱已完成：医嘱状态为「已完成」，无需执行"
            )

        passed = len(issues) == 0

        if passed:
            return VerificationResult(
                rule_id=self.rule_id,
                passed=True,
                message="医嘱核对通过：血袋与医嘱匹配，状态正常",
                severity=self.severity,
            )
        else:
            return VerificationResult(
                rule_id=self.rule_id,
                passed=False,
                message="医嘱核对异常",
                details="；".join(issues),
                severity=self.severity,
            )
