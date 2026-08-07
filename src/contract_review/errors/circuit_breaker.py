"""断路器（Section 13.4）。连续 N 次失败 → 熔断 → 半开探测 → 恢复或继续熔断。"""

from __future__ import annotations

import logging
import time
from enum import Enum

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"        # 正常
    OPEN = "open"            # 熔断
    HALF_OPEN = "half_open"  # 半开探测


class CircuitBreaker:
    """LLM 调用断路器。

    连续 10 次超时/5xx → 熔断 30 秒 → 半开探测 1 次 → 恢复或继续熔断。
    """

    def __init__(
        self,
        failure_threshold: int = 10,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: float = 0.0
        self.open_time: float = 0.0

    def call(self, func, *args, **kwargs):
        """受断路器保护的调用。"""
        if self.state == CircuitState.OPEN:
            if time.time() - self.open_time < self.timeout_seconds:
                raise RuntimeError("断路器已熔断，请稍后重试")
            self.state = CircuitState.HALF_OPEN
            logger.info("断路器半开——探测中")

        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as exc:
            self._on_failure()
            raise exc

    def _on_success(self) -> None:
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.CLOSED
            logger.info("断路器恢复——探测成功")
        self.failure_count = 0

    def _on_failure(self) -> None:
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.open_time = time.time()
            logger.warning("断路器熔断——连续 %d 次失败", self.failure_count)
