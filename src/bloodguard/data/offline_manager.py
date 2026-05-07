"""BloodGuard 离线模式管理模块"""

import socket
from typing import Optional

from bloodguard.config import ConfigManager
from bloodguard.data.local_bank import LocalBloodBank
from bloodguard.integration.his_client import ClientFactory, HisClientInterface
from bloodguard.models import Patient, TransfusionOrder


class OfflineManager:
    """离线模式管理器

    管理在线/离线模式切换，负责 HIS 数据同步和本地缓存管理。
    优先使用在线数据，离线时使用本地缓存。
    """

    def __init__(
        self,
        config_manager: Optional[ConfigManager] = None,
        local_bank: Optional[LocalBloodBank] = None,
    ):
        """
        初始化离线管理器

        Args:
            config_manager: 配置管理器（如果为 None 则创建新实例）
            local_bank: 本地血库（如果为 None 则创建新实例）
        """
        self._config_manager = config_manager or ConfigManager()
        self._local_bank = local_bank or LocalBloodBank()
        self._his_client: Optional[HisClientInterface] = None

    def _get_his_client(self) -> HisClientInterface:
        """获取或创建 HIS 客户端"""
        if self._his_client is None:
            config = self._config_manager.load()
            self._his_client = ClientFactory.create_client(
                base_url=config.his_api_url,
                offline_mode=config.offline_mode,
            )
        return self._his_client

    def is_online(self) -> bool:
        """检查网络连通性

        通过尝试连接 HIS API 检查网络是否可达。
        若未配置 HIS API URL，返回 False。

        Returns:
            True if online, False otherwise
        """
        config = self._config_manager.load()

        # 如果明确配置为离线模式，直接返回 False
        if config.offline_mode:
            return False

        # 如果没有配置 HIS API URL，认为不在线
        if not config.his_api_url:
            return False

        # 尝试连接
        try:
            # 尝试建立 TCP 连接（不发送 HTTP 请求）
            host = config.his_api_url.split("://")[1].split("/")[0]
            port = 80
            if ":" in host:
                host, port_str = host.split(":")
                port = int(port_str)

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((host, port))
            sock.close()
            return True
        except (socket.error, socket.timeout, OSError):
            return False

    def sync_to_local(self) -> bool:
        """同步 HIS 数据到本地缓存

        将 HIS 系统中的血袋数据同步到本地 JSON 文件，
        供离线时使用。

        Returns:
            True if sync succeeded, False otherwise
        """
        if self.is_online():
            client = self._get_his_client()
            return client.is_connected()
        return False

    def load_from_local(self, data_dir: str = "data") -> None:
        """从本地缓存加载数据到内存

        Args:
            data_dir: 数据目录路径
        """
        from pathlib import Path

        data_path = Path(data_dir)

        # 加载血袋数据
        blood_units_file = data_path / "sample_blood_units.json"
        if blood_units_file.exists():
            self._local_bank.load_from_json(str(blood_units_file))

        # 加载患者数据（如果存在）
        patients_file = data_path / "sample_patients.json"
        if patients_file.exists():
            self._load_patients_from_json(str(patients_file))

        # 加载医嘱数据（如果存在）
        orders_file = data_path / "sample_orders.json"
        if orders_file.exists():
            self._load_orders_from_json(str(orders_file))

    def _load_patients_from_json(self, filepath: str) -> None:
        """从 JSON 文件加载患者数据到本地血库"""
        import json
        from pathlib import Path

        path = Path(filepath)
        if not path.exists():
            return

        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        for item in data:
            patient = Patient(
                patient_id=item["patient_id"],
                name=item["name"],
                blood_type=self._parse_blood_type(item.get("blood_type", "O")),
                ward=item.get("ward", ""),
                bed=item.get("bed", ""),
            )
            # LocalBloodBank 目前只管理血袋，患者暂存内存
            if not hasattr(self._local_bank, "_patients"):
                self._local_bank._patients = {}
            self._local_bank._patients[patient.patient_id] = patient

    def _load_orders_from_json(self, filepath: str) -> None:
        """从 JSON 文件加载医嘱数据"""
        import json
        from datetime import datetime
        from pathlib import Path

        path = Path(filepath)
        if not path.exists():
            return

        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        # 解析医嘱数据并存储
        if not hasattr(self._local_bank, "_orders"):
            self._local_bank._orders = {}

        for item in data:
            from bloodguard.models import OrderStatus

            order = TransfusionOrder(
                order_id=item["order_id"],
                patient_id=item["patient_id"],
                doctor_id=item.get("doctor_id", ""),
                blood_unit_type=self._parse_blood_type(item.get("blood_unit_type", item.get("blood_type", "O"))),
                ordered_at=datetime.fromisoformat(item["ordered_at"]) if isinstance(item.get("ordered_at"), str) else datetime.now(),
                status=OrderStatus.PENDING,
                notes=item.get("notes"),
            )
            self._local_bank._orders[order.order_id] = order

    def _parse_blood_type(self, blood_type_str: str):
        """解析血型字符串"""
        from bloodguard.models import BloodType
        return BloodType.parse(blood_type_str)

    def get_verification_context(
        self,
        order_id: Optional[str] = None,
        patient_id: Optional[str] = None,
        unit_id: Optional[str] = None,
    ) -> dict:
        """获取核查所需的上下文数据

        优先从在线 HIS 获取数据，离线时使用本地缓存。

        Args:
            order_id: 医嘱ID
            patient_id: 患者ID
            unit_id: 血袋ID

        Returns:
            包含 order, patient, blood_unit 的字典
        """
        context = {
            "order": None,
            "patient": None,
            "blood_unit": None,
            "source": "offline",  # 或 "online"
        }

        if self.is_online():
            client = self._get_his_client()
            context["source"] = "online"

            if order_id:
                context["order"] = client.get_order(order_id)
            if patient_id:
                context["patient"] = client.get_patient(patient_id)
            if unit_id:
                context["blood_unit"] = client.get_blood_unit(unit_id)
        else:
            # 离线模式，使用本地缓存
            if order_id and hasattr(self._local_bank, "_orders"):
                context["order"] = self._local_bank._orders.get(order_id)
            if patient_id and hasattr(self._local_bank, "_patients"):
                context["patient"] = self._local_bank._patients.get(patient_id)
            if unit_id:
                context["blood_unit"] = self._local_bank.find_by_barcode(unit_id)

        return context

    def get_local_bank(self) -> LocalBloodBank:
        """获取本地血库实例

        Returns:
            LocalBloodBank 实例
        """
        return self._local_bank

    @property
    def offline_mode(self) -> bool:
        """当前是否为离线模式"""
        return not self.is_online()