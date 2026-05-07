"""RuleEngine 规则编排器测试"""

from datetime import date, datetime, timedelta

import pytest

from bloodguard.models import (
    ABOType,
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    OrderStatus,
    Patient,
    RhType,
    Severity,
    StorageType,
    TransfusionOrder,
    VerificationResult,
    VerificationRule,
    VerificationSummary,
)
from bloodguard.rules.blood_type import BloodTypeCompatibilityRule
from bloodguard.rules.engine import RuleEngine
from bloodguard.rules.expiration import ExpirationDateRule
from bloodguard.rules.order import OrderVerificationRule
from bloodguard.rules.patient import PatientIdentityRule


# ===== 测试数据 fixtures =====

@pytest.fixture
def compatible_blood_unit():
    """血袋：O型Rh阴性，在库，未过期"""
    return BloodUnit(
        unit_id="BK1234567890",
        blood_type=BloodType(ABOType.O, RhType.NEGATIVE),
        collection_date=date.today() - timedelta(days=5),
        expiration_date=date.today() + timedelta(days=30),
        volume_ml=200,
        storage_location="A-1-1",
        status=BloodUnitStatus.IN_STOCK,
        storage_type=StorageType.REFRIGERATED,
    )


@pytest.fixture
def patient_a_negative():
    """患者：A型Rh阴性"""
    return Patient(
        patient_id="P001",
        name="张三",
        blood_type=BloodType(ABOType.A, RhType.NEGATIVE),
        ward="内科一病房",
        bed="01床",
    )


@pytest.fixture
def valid_order(patient_a_negative):
    """有效医嘱：需要O型血"""
    return TransfusionOrder(
        order_id="ORD001",
        patient_id=patient_a_negative.patient_id,
        doctor_id="D001",
        blood_unit_type=BloodType(ABOType.O, RhType.NEGATIVE),
        ordered_at=datetime.now() - timedelta(hours=2),
        status=OrderStatus.PENDING,
    )


# ===== 基础功能测试 =====

class TestRuleEngineBasic:
    """RuleEngine 基础功能测试"""

    def test_empty_engine(self):
        """空引擎应正常创建"""
        engine = RuleEngine()
        assert len(engine) == 0
        assert engine.rules == []

    def test_add_rule(self):
        """添加规则后引擎应包含该规则"""
        engine = RuleEngine()
        rule = BloodTypeCompatibilityRule()
        engine.add_rule(rule)
        assert len(engine) == 1
        assert engine.rules == [rule]

    def test_add_multiple_rules(self):
        """添加多条规则"""
        engine = RuleEngine()
        engine.add_rule(BloodTypeCompatibilityRule())
        engine.add_rule(ExpirationDateRule())
        engine.add_rule(OrderVerificationRule())
        engine.add_rule(PatientIdentityRule())
        assert len(engine) == 4

    def test_clear_rules(self):
        """清空规则"""
        engine = RuleEngine()
        engine.add_rule(BloodTypeCompatibilityRule())
        engine.add_rule(ExpirationDateRule())
        engine.clear_rules()
        assert len(engine) == 0

    def test_run_all_no_rules(self, compatible_blood_unit, patient_a_negative, valid_order):
        """无规则时执行应返回空的 VerificationSummary"""
        engine = RuleEngine()
        summary = engine.run_all(compatible_blood_unit, patient_a_negative, valid_order)
        assert summary.passed_count == 0
        assert summary.failed_count == 0
        assert summary.all_passed is True  # 无失败即为通过


# ===== 规则执行测试 =====

class TestRuleEngineExecution:
    """RuleEngine 规则执行测试"""

    def test_single_rule_pass(
        self, compatible_blood_unit, patient_a_negative, valid_order
    ):
        """单条规则通过"""
        engine = RuleEngine()
        engine.add_rule(BloodTypeCompatibilityRule())
        summary = engine.run_all(compatible_blood_unit, patient_a_negative, valid_order)

        assert summary.passed_count == 1
        assert summary.failed_count == 0
        assert summary.all_passed is True

    def test_all_rules_pass(
        self, compatible_blood_unit, patient_a_negative, valid_order
    ):
        """所有规则都通过"""
        engine = RuleEngine()
        engine.add_rule(BloodTypeCompatibilityRule())
        engine.add_rule(ExpirationDateRule())
        engine.add_rule(OrderVerificationRule())
        engine.add_rule(PatientIdentityRule())

        summary = engine.run_all(compatible_blood_unit, patient_a_negative, valid_order)

        assert summary.passed_count == 4
        assert summary.failed_count == 0
        assert summary.all_passed is True
        # has_critical 表示是否有 CRITICAL 级别的规则（无论通过与否）
        assert summary.has_critical is True  # 多个规则是 CRITICAL 级别

    def test_blood_type_rule_fail(
        self, compatible_blood_unit, patient_a_negative, valid_order
    ):
        """血型不匹配导致规则失败"""
        # compatible_blood_unit 是 O 型，patient 是 A 型
        # O 型可以给 A 型输血，所以这里改成真正不兼容的情况
        # O 型 Rh+ 给 A 型 Rh- 患者
        incompatible_unit = BloodUnit(
            unit_id="BK0000000001",
            blood_type=BloodType(ABOType.O, RhType.POSITIVE),  # O+
            collection_date=date.today() - timedelta(days=5),
            expiration_date=date.today() + timedelta(days=30),
            volume_ml=200,
            storage_location="A-1-1",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )
        a_negative_patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType(ABOType.A, RhType.NEGATIVE),  # A-
            ward="内科一病房",
            bed="01床",
        )
        # 医嘱要求 O-
        order_requiring_o_negative = TransfusionOrder(
            order_id="ORD001",
            patient_id=a_negative_patient.patient_id,
            doctor_id="D001",
            blood_unit_type=BloodType(ABOType.O, RhType.NEGATIVE),
            ordered_at=datetime.now() - timedelta(hours=2),
            status=OrderStatus.PENDING,
        )

        engine = RuleEngine()
        engine.add_rule(BloodTypeCompatibilityRule())
        summary = engine.run_all(incompatible_unit, a_negative_patient, order_requiring_o_negative)

        assert summary.passed_count == 0
        assert summary.failed_count == 1
        assert summary.all_passed is False
        assert summary.has_critical is True  # BloodTypeCompatibilityRule 是 CRITICAL

    def test_expiration_rule_fail(
        self, patient_a_negative, valid_order
    ):
        """过期血袋导致规则失败"""
        expired_unit = BloodUnit(
            unit_id="BK9999999999",
            blood_type=BloodType(ABOType.O, RhType.NEGATIVE),
            collection_date=date.today() - timedelta(days=40),
            expiration_date=date.today() - timedelta(days=1),  # 已过期
            volume_ml=200,
            storage_location="A-1-1",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )

        engine = RuleEngine()
        engine.add_rule(ExpirationDateRule())
        summary = engine.run_all(expired_unit, patient_a_negative, valid_order)

        assert summary.passed_count == 0
        assert summary.failed_count == 1
        assert summary.all_passed is False

    def test_combined_failures(
        self, patient_a_negative, valid_order
    ):
        """多个规则同时失败"""
        # 过期且血型不匹配的血袋
        bad_unit = BloodUnit(
            unit_id="BKBAD000001",
            blood_type=BloodType(ABOType.B, RhType.POSITIVE),  # B+
            collection_date=date.today() - timedelta(days=40),
            expiration_date=date.today() - timedelta(days=1),
            volume_ml=200,
            storage_location="A-1-1",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )
        # 患者 A-，医嘱要求 O-
        # ABO 不兼容（B 不能给 A）+ Rh 不兼容（+ 不能给 -）+ 过期

        engine = RuleEngine()
        engine.add_rule(BloodTypeCompatibilityRule())
        engine.add_rule(ExpirationDateRule())

        summary = engine.run_all(bad_unit, patient_a_negative, valid_order)

        assert summary.passed_count == 0
        assert summary.failed_count == 2
        assert summary.all_passed is False
        assert summary.has_critical is True


# ===== get_summary 测试 =====

class TestRuleEngineSummary:
    """RuleEngine.get_summary 测试"""

    def test_summary_stats(
        self, compatible_blood_unit, patient_a_negative, valid_order
    ):
        """统计信息正确"""
        engine = RuleEngine()
        engine.add_rule(BloodTypeCompatibilityRule())
        engine.add_rule(ExpirationDateRule())
        engine.add_rule(OrderVerificationRule())
        engine.add_rule(PatientIdentityRule())

        summary = engine.run_all(compatible_blood_unit, patient_a_negative, valid_order)
        stats = engine.get_summary(summary)

        assert stats["total_rules"] == 4
        assert stats["passed_count"] == 4
        assert stats["failed_count"] == 0
        assert stats["all_passed"] is True
        # has_critical 表示是否有 CRITICAL 级别的规则
        assert stats["has_critical"] is True  # 有 CRITICAL 级别规则（即使通过）
        assert stats["has_warnings"] is False
        assert stats["has_errors"] is False

    def test_summary_with_warnings(
        self, compatible_blood_unit, patient_a_negative, valid_order
    ):
        """有警告级别规则失败"""
        # 创建一个 WARN 级别的自定义规则
        class WarnRule(VerificationRule):
            def __init__(self):
                super().__init__(
                    rule_id="warn_rule",
                    name="警告规则",
                    description="测试用警告规则",
                    severity=Severity.WARN,
                )

            def check(self, blood_unit, patient, order):
                return VerificationResult(
                    rule_id=self.rule_id,
                    passed=False,
                    message="这是一个警告",
                    severity=self.severity,
                )

        engine = RuleEngine()
        engine.add_rule(WarnRule())

        summary = engine.run_all(compatible_blood_unit, patient_a_negative, valid_order)
        stats = engine.get_summary(summary)

        assert stats["failed_count"] == 1
        assert stats["has_warnings"] is True
        assert stats["has_errors"] is False


# ===== 异常处理测试 =====

class TestRuleEngineException:
    """RuleEngine 异常处理测试"""

    def test_rule_exception_caught(
        self, compatible_blood_unit, patient_a_negative, valid_order
    ):
        """规则执行异常应被捕获并记录为失败"""

        class FailingRule(VerificationRule):
            def __init__(self):
                super().__init__(
                    rule_id="failing_rule",
                    name="失败规则",
                    description="总是抛出异常",
                    severity=Severity.ERROR,
                )

            def check(self, blood_unit, patient, order):
                raise RuntimeError("模拟规则执行失败")

        engine = RuleEngine()
        engine.add_rule(FailingRule())

        summary = engine.run_all(compatible_blood_unit, patient_a_negative, valid_order)

        assert summary.passed_count == 0
        assert summary.failed_count == 1
        assert summary.all_passed is False
        # 确认异常被捕获
        result = summary.results[0]
        assert result.passed is False
        assert "异常" in result.message
        assert "模拟规则执行失败" in result.details


# ===== VerificationSummary 测试 =====

class TestVerificationSummary:
    """VerificationSummary 辅助方法测试"""

    def test_all_passed_property(self):
        """all_passed 属性"""
        # 无结果时为 True
        empty_summary = VerificationSummary()
        assert empty_summary.all_passed is True

        # 全部通过
        all_pass = VerificationSummary(results=[
            VerificationResult(rule_id="r1", passed=True, message="ok"),
            VerificationResult(rule_id="r2", passed=True, message="ok"),
        ])
        assert all_pass.all_passed is True

        # 部分失败
        partial = VerificationSummary(results=[
            VerificationResult(rule_id="r1", passed=True, message="ok"),
            VerificationResult(rule_id="r2", passed=False, message="fail"),
        ])
        assert partial.all_passed is False

    def test_has_critical_property(self):
        """has_critical 属性"""
        # 无 critical
        no_critical = VerificationSummary(results=[
            VerificationResult(
                rule_id="r1", passed=False, message="fail", severity=Severity.WARN
            ),
        ])
        assert no_critical.has_critical is False

        # 有 critical
        with_critical = VerificationSummary(results=[
            VerificationResult(
                rule_id="r1", passed=False, message="fail", severity=Severity.CRITICAL
            ),
        ])
        assert with_critical.has_critical is True