"""有效期检查规则"""

from datetime import date
from typing import Optional

from bloodguard.models import BloodUnit, Patient, TransfusionOrder, Severity, VerificationResult, VerificationRule


# 存储有效期（天）
STORAGE_EXPIRATION_DAYS = {
    "refrigerated": 35,   # 冷藏血35天
    "frozen": 365,        # 冷冻血1年
}


class ExpirationDateRule(VerificationRule):
    """有效期检查规则

    检查血袋是否过期：
    - 冷藏血：有效期35天
    - 冷冻血：有效期365天
    """

    def __init__(self):
        super().__init__(
            rule_id="expiration",
            name="有效期检查",
            description="检查血袋是否在有效期内",
            severity=Severity.ERROR,
        )

    def check(
        self,
        blood_unit: BloodUnit,
        patient: Optional[Patient] = None,
        order: Optional[TransfusionOrder] = None,
    ) -> VerificationResult:
        """检查血袋是否过期"""
        if blood_unit.is_expired():
            return VerificationResult(
                rule_id=self.rule_id,
                passed=False,
                message=f"血袋已过期：{blood_unit.unit_id}",
                details=(
                    f"有效期至 {blood_unit.expiration_date}，"
                    f"当前日期 {date.today()}，"
                    f"已过期 {(date.today() - blood_unit.expiration_date).days} 天"
                ),
                severity=Severity.ERROR,
            )

        # 计算剩余天数
        days_left = blood_unit.days_until_expiration()
        storage_name = blood_unit.storage_type.value if blood_unit.storage_type else "refrigerated"

        # 接近过期警告（剩余3天以内）
        if days_left <= 3:
            return VerificationResult(
                rule_id=self.rule_id,
                passed=True,
                message=f"血袋接近过期：剩余 {days_left} 天",
                details=(
                    f"有效期至 {blood_unit.expiration_date}，"
                    f"存储类型：{storage_name}，"
                    f"建议尽快使用"
                ),
                severity=Severity.WARN,
            )

        return VerificationResult(
            rule_id=self.rule_id,
            passed=True,
            message=f"有效期检查通过：剩余 {days_left} 天",
            details=f"有效期至 {blood_unit.expiration_date}，存储类型：{storage_name}",
            severity=Severity.WARN,  # 通过时用 WARN 级别保持一致
        )