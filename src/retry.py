import logging
from collections.abc import Callable
from threading import Event

from clickhouse_connect.driver.exceptions import OperationalError

from src.exceptions import RetryInterruptedError

logger = logging.getLogger(__name__)
RETRY_DELAYS_SECONDS = (1, 2, 4, 8, 8, 8, 8)


class RetryPolicy:
    def __init__(self, stop_event: Event) -> None:
        self._stop_event = stop_event

    def execute[T](self, operation: str, action: Callable[[], T]) -> T:
        max_attempts = len(RETRY_DELAYS_SECONDS) + 1
        attempt = 1
        while True:
            if self._stop_event.is_set():
                raise RetryInterruptedError(operation)
            try:
                result = action()
            except OperationalError as exc:
                if attempt == max_attempts:
                    logger.error("%s failed after %d attempts", operation, max_attempts)
                    raise
                delay = RETRY_DELAYS_SECONDS[attempt - 1]
                logger.warning(
                    "%s failed (attempt %d/%d), retry in %ds: %s",
                    operation,
                    attempt,
                    max_attempts,
                    delay,
                    exc,
                )
                self._stop_event.wait(delay)
                attempt += 1
            else:
                if attempt > 1:
                    logger.info(
                        "%s recovered (attempt %d/%d)", operation, attempt, max_attempts
                    )
                return result
