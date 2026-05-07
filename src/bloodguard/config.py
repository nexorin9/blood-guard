"""BloodGuard 配置管理模块"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


# 默认配置值
DEFAULT_CONFIG = {
    "his_api_url": None,
    "offline_mode": True,
    "scanner_port": None,
    "scanner_baudrate": 9600,
    "enable_blood_type_rule": True,
    "enable_expiration_rule": True,
    "enable_order_rule": True,
    "enable_patient_rule": True,
}


@dataclass
class Config:
    """BloodGuard 配置数据类"""
    his_api_url: Optional[str] = None
    offline_mode: bool = True
    scanner_port: Optional[str] = None
    scanner_baudrate: int = 9600
    enable_blood_type_rule: bool = True
    enable_expiration_rule: bool = True
    enable_order_rule: bool = True
    enable_patient_rule: bool = True


class ConfigManager:
    """配置管理器"""

    def __init__(self):
        self._config_path = Path.home() / ".bloodguard" / "config.json"
        self._config: Optional[Config] = None

    @property
    def config_path(self) -> str:
        return str(self._config_path)

    def load(self) -> Config:
        """从文件加载配置"""
        if self._config is not None:
            return self._config

        if self._config_path.exists():
            try:
                with open(self._config_path) as f:
                    data = json.load(f)
                self._config = Config(**data)
                return self._config
            except (json.JSONDecodeError, TypeError):
                pass

        # 返回默认配置
        self._config = Config()
        return self._config

    def save(self, config: Config) -> None:
        """保存配置到文件"""
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._config_path, "w") as f:
            json.dump(
                {
                    "his_api_url": config.his_api_url,
                    "offline_mode": config.offline_mode,
                    "scanner_port": config.scanner_port,
                    "scanner_baudrate": config.scanner_baudrate,
                    "enable_blood_type_rule": config.enable_blood_type_rule,
                    "enable_expiration_rule": config.enable_expiration_rule,
                    "enable_order_rule": config.enable_order_rule,
                    "enable_patient_rule": config.enable_patient_rule,
                },
                f,
                indent=2,
            )
        self._config = config

    def get_config(self) -> Config:
        """获取当前配置（不从文件重新加载）"""
        if self._config is None:
            return self.load()
        return self._config

    def update_config(self, config: Config) -> None:
        """更新配置并保存"""
        self.save(config)

    def reset_to_defaults(self) -> None:
        """重置为默认配置"""
        self._config = Config()
        self.save(self._config)