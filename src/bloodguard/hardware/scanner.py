"""条码扫描器接口"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class ScannerConfig:
    """扫描器配置"""
    port: str = "/dev/ttyUSB0"        # 串口
    baudrate: int = 9600             # 波特率
    timeout: float = 1.0             # 超时时间（秒）


class BarcodeScanner(ABC):
    """条码扫描器抽象基类"""

    @abstractmethod
    def scan(self) -> str:
        """扫码并返回条码字符串"""
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        """检查扫描器是否已连接"""
        pass


class SerialBarcodeScanner(BarcodeScanner):
    """串口USB扫码枪实现"""

    def __init__(self, config: Optional[ScannerConfig] = None):
        self.config = config or ScannerConfig()
        self._serial = None

    def _connect(self):
        """建立串口连接"""
        try:
            import serial
            if self._serial is None or not self._serial.is_open:
                self._serial = serial.Serial(
                    port=self.config.port,
                    baudrate=self.config.baudrate,
                    timeout=self.config.timeout,
                )
        except ImportError:
            raise RuntimeError("pyserial 未安装，请运行: pip install pyserial")
        except serial.SerialException as e:
            raise RuntimeError(f"无法打开串口 {self.config.port}: {e}")

    def scan(self) -> str:
        """从串口读取扫码枪数据"""
        self._connect()
        if self._serial is None or not self._serial.is_open:
            raise RuntimeError("串口未连接")

        # 读取扫码枪数据（直到换行符或超时）
        barcode = self._serial.readline().decode("utf-8").strip()
        if not barcode:
            raise RuntimeError("未读取到条码数据")
        return barcode

    def is_connected(self) -> bool:
        """检查串口是否已连接"""
        try:
            self._connect()
            return self._serial is not None and self._serial.is_open
        except Exception:
            return False

    def close(self):
        """关闭串口连接"""
        if self._serial and self._serial.is_open:
            self._serial.close()
            self._serial = None


class MockBarcodeScanner(BarcodeScanner):
    """模拟扫码枪（用于测试）"""

    def __init__(self, mock_barcode: str = "BT1234567890"):
        self._mock_barcode = mock_barcode
        self._scan_count = 0
        self._barcodes = [
            "BT1234567890",  # 示例血袋条码
            "BT9876543210",
            "PAT001",        # 患者腕带
            "PAT002",
        ]

    def scan(self) -> str:
        """返回预设条码"""
        self._scan_count += 1
        if self._scan_count <= len(self._barcodes):
            return self._barcodes[self._scan_count - 1]
        return self._mock_barcode

    def set_next_barcode(self, barcode: str):
        """设置下一次扫码返回的条码"""
        self._mock_barcode = barcode

    def is_connected(self) -> bool:
        return True

    def reset(self):
        """重置扫码计数器"""
        self._scan_count = 0