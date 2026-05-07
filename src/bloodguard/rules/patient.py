"""患者身份核对规则"""

from bloodguard.models import (
    BloodUnit,
    Patient,
    Severity,
    TransfusionOrder,
    VerificationResult,
    VerificationRule,
)


class PatientIdentityRule(VerificationRule):
    """患者身份核对规则

    检查患者腕带条码与医嘱患者ID是否一致，防止张冠李戴。
    """

    def __init__(self):
        super().__init__(
            rule_id="patient_identity",
            name="患者身份核对",
            description="核对患者腕带条码与医嘱患者ID是否一致，防止输血给错误患者",
            severity=Severity.CRITICAL,
        )

    def check(
        self,
        blood_unit: BloodUnit,
        patient: Patient,
        order: TransfusionOrder,
    ) -> VerificationResult:
        """执行患者身份核对"""
        issues: list[str] = []

        # 检查患者ID与腕带是否一致
        if patient.patient_id != order.patient_id:
            issues.append(
                f"患者ID不匹配：腕带患者ID「{patient.patient_id}」与医嘱患者ID「{order.patient_id}」不一致"
            )

        passed = len(issues) == 0

        if passed:
            return VerificationResult(
                rule_id=self.rule_id,
                passed=True,
                message="患者身份核对通过：腕带与医嘱匹配",
                severity=self.severity,
            )
        else:
            return VerificationResult(
                rule_id=self.rule_id,
                passed=False,
                message="患者身份异常",
                details="；".join(issues),
                severity=self.severity,
            )