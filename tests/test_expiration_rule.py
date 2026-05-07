"""有效期规则测试"""

import pytest
from datetime import date, timedelta

from bloodguard.models import BloodUnit, BloodType, ABOType, RhType, StorageType, BloodUnitStatus
from bloodguard.rules.expiration import ExpirationDateRule


@pytest.fixture
def expiration_rule():
    return ExpirationDateRule()


@pytest.fixture
def valid_blood_unit():
    """创建一个有效的血袋（还有10天过期）"""
    return BloodUnit(
        unit_id="BK1234567890",
        blood_type=BloodType(ABOType.A, RhType.POSITIVE),
        collection_date=date.today() - timedelta(days=20),
        expiration_date=date.today() + timedelta(days=10),
        volume_ml=200,
        storage_location="A-1-1",
        status=BloodUnitStatus.IN_STOCK,
        storage_type=StorageType.REFRIGERATED,
    )


class TestExpirationDateRule:
    """有效期规则测试"""

    def test_valid_blood_unit(self, expiration_rule, valid_blood_unit):
        """测试有效血袋（还有10天过期）"""
        result = expiration_rule.check(valid_blood_unit)
        assert result.passed is True
        assert result.rule_id == "expiration"

    def test_expired_blood_unit(self, expiration_rule):
        """测试已过期血袋"""
        expired_unit = BloodUnit(
            unit_id="BK1234567891",
            blood_type=BloodType(ABOType.B, RhType.NEGATIVE),
            collection_date=date.today() - timedelta(days=40),
            expiration_date=date.today() - timedelta(days=5),  # 5天前过期
            volume_ml=200,
            storage_location="A-1-2",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )
        result = expiration_rule.check(expired_unit)
        assert result.passed is False
        assert "已过期" in result.message
        assert result.severity.value == "error"

    def test_expired_today(self, expiration_rule):
        """测试刚好过期（今天过期）"""
        # 注意：is_expired() 检查 expiration_date < on_date，
        # 所以如果 expiration_date == date.today()，不算过期
        # 但如果 is_expired() 的实现是 <=，则今天也过期
        today_expired_unit = BloodUnit(
            unit_id="BK1234567892",
            blood_type=BloodType(ABOType.AB, RhType.POSITIVE),
            collection_date=date.today() - timedelta(days=35),
            expiration_date=date.today(),  # 今天过期
            volume_ml=200,
            storage_location="A-1-3",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )
        result = expiration_rule.check(today_expired_unit)
        # 今天是 expiration_date，不算过期（expiration_date < today 为 False）
        assert result.passed is True
        assert "剩余 0 天" in result.message

    def test_expired_yesterday(self, expiration_rule):
        """测试过期前一天（边界测试）"""
        yesterday_expired_unit = BloodUnit(
            unit_id="BK1234567893",
            blood_type=BloodType(ABOType.O, RhType.NEGATIVE),
            collection_date=date.today() - timedelta(days=36),
            expiration_date=date.today() - timedelta(days=1),  # 昨天过期
            volume_ml=200,
            storage_location="A-1-4",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )
        result = expiration_rule.check(yesterday_expired_unit)
        assert result.passed is False
        assert "已过期" in result.message

    def test_close_to_expiration_3_days(self, expiration_rule):
        """测试接近过期（剩余3天）"""
        close_unit = BloodUnit(
            unit_id="BK1234567894",
            blood_type=BloodType(ABOType.A, RhType.NEGATIVE),
            collection_date=date.today() - timedelta(days=32),
            expiration_date=date.today() + timedelta(days=3),  # 3天后过期
            volume_ml=200,
            storage_location="A-1-5",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )
        result = expiration_rule.check(close_unit)
        assert result.passed is True
        assert "接近过期" in result.message
        assert "剩余 3 天" in result.message

    def test_close_to_expiration_2_days(self, expiration_rule):
        """测试接近过期（剩余2天）"""
        close_unit = BloodUnit(
            unit_id="BK1234567895",
            blood_type=BloodType(ABOType.B, RhType.POSITIVE),
            collection_date=date.today() - timedelta(days=33),
            expiration_date=date.today() + timedelta(days=2),
            volume_ml=200,
            storage_location="A-1-6",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )
        result = expiration_rule.check(close_unit)
        assert result.passed is True
        assert "剩余 2 天" in result.message

    def test_frozen_blood_unit_long_expiration(self, expiration_rule):
        """测试冷冻血袋（有效期1年）"""
        frozen_unit = BloodUnit(
            unit_id="BK1234567896",
            blood_type=BloodType(ABOType.O, RhType.POSITIVE),
            collection_date=date.today() - timedelta(days=30),
            expiration_date=date.today() + timedelta(days=300),  # 300天后过期
            volume_ml=200,
            storage_location="F-1-1",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.FROZEN,
        )
        result = expiration_rule.check(frozen_unit)
        assert result.passed is True
        assert "300" in result.message

    def test_frozen_blood_unit_expired(self, expiration_rule):
        """测试过期冷冻血袋"""
        expired_frozen_unit = BloodUnit(
            unit_id="BK1234567897",
            blood_type=BloodType(ABOType.AB, RhType.NEGATIVE),
            collection_date=date.today() - timedelta(days=400),
            expiration_date=date.today() - timedelta(days=10),  # 10天前过期
            volume_ml=200,
            storage_location="F-1-2",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.FROZEN,
        )
        result = expiration_rule.check(expired_frozen_unit)
        assert result.passed is False
        assert "已过期" in result.message

    def test_rule_properties(self, expiration_rule):
        """测试规则属性"""
        assert expiration_rule.rule_id == "expiration"
        assert expiration_rule.name == "有效期检查"
        assert expiration_rule.severity.value == "error"

    def test_check_without_patient_and_order(self, expiration_rule, valid_blood_unit):
        """测试不提供 patient 和 order 时仍能正常工作"""
        result = expiration_rule.check(valid_blood_unit)
        assert result.passed is True
        assert result.rule_id == "expiration"