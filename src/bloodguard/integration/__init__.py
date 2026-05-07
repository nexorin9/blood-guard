"""BloodGuard HIS 集成模块"""

from bloodguard.integration.his_client import (
    ClientFactory,
    HisApiClient,
    HisClientInterface,
    MockHisClient,
)

__all__ = [
    "HisClientInterface",
    "HisApiClient",
    "MockHisClient",
    "ClientFactory",
]
