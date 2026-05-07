"""BloodGuard 数据模型"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional


class ABOType(Enum):
    """ABO血型"""
    A = "A"
    B = "B"
    AB = "AB"
    O = "O"


class RhType(Enum):
    """Rh血型"""
    POSITIVE = "+"
    NEGATIVE = "-"


class BloodType:
    """血型组合（ABO + Rh）"""

    def __init__(self, abo: ABOType, rh: RhType):
        self.abo = abo
        self.rh = rh

    def __str__(self) -> str:
        return f"{self.abo.value}{self.rh.value}"

    def __repr__(self) -> str:
        return f"BloodType({self.abo.value}, {self.rh.value})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, BloodType):
            return False
        return self.abo == other.abo and self.rh == other.rh

    def __hash__(self) -> int:
        return hash((self.abo, self.rh))

    @classmethod
    def parse(cls, blood_type_str: str) -> "BloodType":
        """解析血型字符串，如 'A+', 'AB-', 'O+'"""
        blood_type_str = blood_type_str.strip().upper()
        if not blood_type_str:
            raise ValueError("血型字符串不能为空")

        # 解析 Rh
        if blood_type_str.endswith("+"):
            rh = RhType.POSITIVE
            abo_str = blood_type_str[:-1]
        elif blood_type_str.endswith("-"):
            rh = RhType.NEGATIVE
            abo_str = blood_type_str[:-1]
        else:
            raise ValueError(f"无法解析血型字符串: {blood_type_str}，缺少 Rh 标识 (+/-)")

        # 解析 ABO
        abo_str = abo_str.upper()
        if abo_str == "A":
            abo = ABOType.A
        elif abo_str == "B":
            abo = ABOType.B
        elif abo_str == "AB":
            abo = ABOType.AB
        elif abo_str == "O":
            abo = ABOType.O
        else:
            raise ValueError(f"无法解析 ABO 血型: {abo_str}")

        return cls(abo, rh)

    def is_expired(self, on_date: Optional[date] = None) -> bool:
        """检查血袋是否过期"""
        if on_date is None:
            on_date = date.today()
        return self.expiration_date < on_date

    def days_until_expiration(self, from_date: Optional[date] = None) -> int:
        """计算距离过期的天数"""
        if from_date is None:
            from_date = date.today()
        return (self.expiration_date - from_date).days


class BloodUnitStatus(Enum):
    """血袋状态"""
    IN_STOCK = "在库"      # 在库
    ISSUED = "已发出"      # 已发出
    TRANSFUSED = "已输注"  # 已输注
    DISCARDED = "报废"     # 报废


class StorageType(Enum):
    """存储类型"""
    REFRIGERATED = "refrigerated"   # 冷藏
    FROZEN = "frozen"               # 冷冻


# 存储有效期（天）
STORAGE_EXPIRATION_DAYS = {
    StorageType.REFRIGERATED: 35,  # 冷藏血35天
    StorageType.FROZEN: 365,       # 冷冻血1年
}


@dataclass
class BloodUnit:
    """血袋数据模型"""
    unit_id: str                           # ISBT-128条码
    blood_type: BloodType                   # 血型（ABO+Rh）
    collection_date: date                   # 采血日期
    expiration_date: date                   # 有效期
    volume_ml: int                         # 血量（毫升）
    storage_location: str                   # 存储位置
    status: BloodUnitStatus = BloodUnitStatus.IN_STOCK  # 状态
    storage_type: StorageType = StorageType.REFRIGERATED  # 存储类型

    def __post_init__(self):
        """数据验证"""
        if self.volume_ml <= 0:
            raise ValueError(f"血量必须大于0: {self.volume_ml}")
        if self.expiration_date < self.collection_date:
            raise ValueError(
                f"有效期不能早于采血日期: 有效期={self.expiration_date}, 采血日期={self.collection_date}"
            )

    def is_expired(self, on_date: Optional[date] = None) -> bool:
        """检查血袋是否过期"""
        if on_date is None:
            on_date = date.today()
        return self.expiration_date < on_date

    def days_until_expiration(self, from_date: Optional[date] = None) -> int:
        """计算距离过期的天数"""
        if from_date is None:
            from_date = date.today()
        delta = self.expiration_date - from_date
        return delta.days

    def is_available(self) -> bool:
        """检查血袋是否可用（未发出、未输注、未报废、未过期）"""
        return (
            self.status == BloodUnitStatus.IN_STOCK
            and not self.is_expired()
        )

    def __str__(self) -> str:
        return (
            f"BloodUnit({self.unit_id}, {self.blood_type}, "
            f"{self.volume_ml}ml, {self.status.value})"
        )


@dataclass
class Patient:
    """患者数据模型"""
    patient_id: str           # 患者ID
    name: str                  # 姓名
    blood_type: BloodType      # 患者血型
    ward: str                  # 病房
    bed: str                   # 床位

    def __post_init__(self):
        """数据验证"""
        if not self.patient_id:
            raise ValueError("患者ID不能为空")
        if not self.name:
            raise ValueError("患者姓名不能为空")


@dataclass
class TransfusionOrder:
    """输血医嘱数据模型"""
    order_id: str              # 医嘱ID
    patient_id: str            # 患者ID
    doctor_id: str             # 医生ID
    blood_unit_type: BloodType # 需要的血型
    ordered_at: datetime        # 开医嘱时间
    status: "OrderStatus" = field(default=None)  # 状态
    notes: Optional[str] = None  # 备注

    def __post_init__(self):
        if self.status is None:
            self.status = OrderStatus.PENDING


class OrderStatus(Enum):
    """医嘱状态"""
    PENDING = "待执行"      # 待执行
    IN_PROGRESS = "执行中"  # 执行中
    COMPLETED = "已完成"    # 已完成
    CANCELLED = "取消"      # 取消


class Severity(Enum):
    """规则严重程度"""
    WARN = "warn"       # 警告
    ERROR = "error"     # 错误
    CRITICAL = "critical"  # 严重


@dataclass
class VerificationResult:
    """单条规则验证结果"""
    rule_id: str           # 规则ID
    passed: bool            # 是否通过
    message: str             # 结果消息
    details: Optional[str] = None  # 详细信息
    severity: Severity = Severity.ERROR  # 严重程度


@dataclass
class VerificationSummary:
    """多条规则验证结果汇总"""
    results: list[VerificationResult] = field(default_factory=list)

    @property
    def passed_count(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed_count(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def has_critical(self) -> bool:
        return any(r.severity == Severity.CRITICAL for r in self.results)

    @property
    def has_warnings(self) -> bool:
        return any(r.severity == Severity.WARN for r in self.results if not r.passed)


class VerificationRule(ABC):
    """验证规则抽象基类"""

    def __init__(self, rule_id: str, name: str, description: str, severity: Severity):
        self.rule_id = rule_id
        self.name = name
        self.description = description
        self.severity = severity

    @abstractmethod
    def check(self, blood_unit: BloodUnit, patient: Patient, order: TransfusionOrder) -> VerificationResult:
        """执行规则检查"""
        pass
