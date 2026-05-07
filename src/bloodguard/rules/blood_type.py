"""血型兼容性规则"""

from bloodguard.models import (
    ABOType,
    BloodUnit,
    Patient,
    RhType,
    Severity,
    TransfusionOrder,
    VerificationResult,
    VerificationRule,
)


# ABO 兼容性表：供血者 → 可接受的患者
ABO_COMPATIBILITY = {
    ABOType.A: {ABOType.A, ABOType.AB},
    ABOType.B: {ABOType.B, ABOType.AB},
    ABOType.AB: {ABOType.AB},
    ABOType.O: {ABOType.A, ABOType.B, ABOType.AB, ABOType.O},
}


class BloodTypeCompatibilityRule(VerificationRule):
    """血型兼容性检查规则

    检查供血者血型与患者血型是否兼容。

    ABO 兼容性：
    - A型血可输给 A型、AB型患者
    - B型血可输给 B型、AB型患者
    - AB型血只能输给 AB型患者
    - O型血可输给所有血型患者

    Rh 兼容性：
    - Rh阴性患者不接收Rh阳性血液
    - Rh阳性患者可接收Rh阳性或Rh阴性血液
    """

    def __init__(self):
        super().__init__(
            rule_id="blood_type_compatibility",
            name="血型兼容性检查",
            description="检查供血者血型与患者血型是否兼容",
            severity=Severity.CRITICAL,
        )

    def check(
        self,
        blood_unit: BloodUnit,
        patient: Patient,
        order: TransfusionOrder,
    ) -> VerificationResult:
        """执行血型兼容性检查"""
        donor_type = blood_unit.blood_type
        patient_type = patient.blood_type

        # 检查 ABO 兼容性
        abo_compatible = patient_type.abo in ABO_COMPATIBILITY.get(donor_type.abo, set())

        # 检查 Rh 兼容性
        # Rh阴性患者不接收Rh阳性血液
        rh_compatible = True
        if patient_type.rh == RhType.NEGATIVE and donor_type.rh == RhType.POSITIVE:
            rh_compatible = False

        passed = abo_compatible and rh_compatible

        if passed:
            return VerificationResult(
                rule_id=self.rule_id,
                passed=True,
                message=f"血型兼容：供血者 {donor_type} → 患者 {patient_type}",
                severity=self.severity,
            )
        else:
            # 分析具体不兼容原因
            reasons = []
            if not abo_compatible:
                reasons.append(f"ABO不兼容：{donor_type.abo.value}型血不能输给{patient_type.abo.value}型患者")
            if not rh_compatible:
                reasons.append("Rh不兼容：Rh阴性患者不能接受Rh阳性血液")

            return VerificationResult(
                rule_id=self.rule_id,
                passed=False,
                message=f"血型不兼容：供血者 {donor_type} → 患者 {patient_type}",
                details="；".join(reasons),
                severity=self.severity,
            )
