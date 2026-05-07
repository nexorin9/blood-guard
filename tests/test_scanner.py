"""条码扫描器测试"""

import pytest
from bloodguard.hardware.scanner import (
    BarcodeScanner,
    ScannerConfig,
    SerialBarcodeScanner,
    MockBarcodeScanner,
)


class TestScannerConfig:
    """ScannerConfig 测试"""

    def test_default_config(self):
        config = ScannerConfig()
        assert config.port == "/dev/ttyUSB0"
        assert config.baudrate == 9600
        assert config.timeout == 1.0

    def test_custom_config(self):
        config = ScannerConfig(port="COM3", baudrate=115200, timeout=2.0)
        assert config.port == "COM3"
        assert config.baudrate == 115200
        assert config.timeout == 2.0


class TestMockBarcodeScanner:
    """MockBarcodeScanner 测试"""

    def test_default_barcode(self):
        scanner = MockBarcodeScanner()
        assert scanner.scan() == "BT1234567890"

    def test_custom_barcode_fallback(self):
        """自定义条码作为预定义列表耗尽后的默认值"""
        scanner = MockBarcodeScanner(mock_barcode="CUSTOM123")
        # 连续扫描耗尽预定义列表后，返回 mock_barcode
        scanner.scan()  # BT1234567890
        scanner.scan()  # BT9876543210
        scanner.scan()  # PAT001
        scanner.scan()  # PAT002
        assert scanner.scan() == "CUSTOM123"

    def test_set_next_barcode_fallback(self):
        """set_next_barcode 修改 fallback 值，用于预定义列表耗尽后的返回值"""
        scanner = MockBarcodeScanner()
        scanner.set_next_barcode("FALLBACK_SCAN")
        # 连续扫描耗尽预定义列表后，返回 set_next_barcode 设置的值
        scanner.scan()  # BT1234567890
        scanner.scan()  # BT9876543210
        scanner.scan()  # PAT001
        scanner.scan()  # PAT002
        assert scanner.scan() == "FALLBACK_SCAN"

    def test_is_connected(self):
        scanner = MockBarcodeScanner()
        assert scanner.is_connected() is True

    def test_reset(self):
        scanner = MockBarcodeScanner()
        scanner.scan()  # 第一条
        scanner.scan()  # 第二条
        scanner.reset()
        assert scanner.scan() == "BT1234567890"  # 重置后从第一条开始

    def test_multiple_scans(self):
        """测试多次扫码轮换"""
        scanner = MockBarcodeScanner()
        assert scanner.scan() == "BT1234567890"
        assert scanner.scan() == "BT9876543210"
        assert scanner.scan() == "PAT001"
        assert scanner.scan() == "PAT002"
        # 超过预定义条码数后返回默认mock_barcode
        assert scanner.scan() == "BT1234567890"


class TestSerialBarcodeScanner:
    """SerialBarcodeScanner 测试"""

    def test_init_with_default_config(self):
        scanner = SerialBarcodeScanner()
        assert scanner.config.port == "/dev/ttyUSB0"
        assert scanner.config.baudrate == 9600

    def test_init_with_custom_config(self):
        config = ScannerConfig(port="COM1", baudrate=115200)
        scanner = SerialBarcodeScanner(config)
        assert scanner.config.port == "COM1"
        assert scanner.config.baudrate == 115200

    def test_is_connected_without_connection(self):
        """未连接时返回 False（不抛异常）"""
        scanner = SerialBarcodeScanner()
        # 串口不存在时 is_connected 返回 False
        assert scanner.is_connected() is False

    def test_scan_without_connection(self):
        """未连接时 scan 应抛出异常"""
        scanner = SerialBarcodeScanner()
        with pytest.raises(RuntimeError, match="串口未连接|无法打开串口"):
            scanner.scan()