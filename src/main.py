import logging
import signal
import threading
from random import Random

from src.config import get_settings
from src.database import create_client, enable_insert_deduplication
from src.exceptions import RetryInterruptedError
from src.logger import setup_logging
from src.orders.repository import OrderRepository
from src.orders.service import OrderGenerationService
from src.products.repository import ProductRepository
from src.retry import RetryPolicy
from src.users.generator import generate_users
from src.users.repository import UserRepository
from src.utils import utc_now

logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    setup_logging(settings.LOG_LEVEL)
    stop_event = threading.Event()

    def stop(signum, frame) -> None:
        del signum, frame
        stop_event.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    logger.info("started")

    retry = RetryPolicy(stop_event)
    client = None
    try:
        client = retry.execute("connect to ClickHouse", lambda: create_client(settings))
        retry.execute(
            "enable insert deduplication", lambda: enable_insert_deduplication(client)
        )
        user_repository = UserRepository(client)
        users = retry.execute("load users", user_repository.get_all)
        if not users:
            users = generate_users(
                count=settings.GENERATOR_USERS_COUNT,
                rng=Random(settings.GENERATOR_SEED),
                now=utc_now().replace(microsecond=0),
            )
            retry.execute("insert users", lambda: user_repository.add_many(users))
            logger.info("created %d users", len(users))
        else:
            logger.info("loaded %d existing users", len(users))

        products = retry.execute("load products", ProductRepository(client).get_all)
        logger.info("loaded %d products", len(products))

        order_repository = OrderRepository(client)
        service = OrderGenerationService(
            settings=settings,
            users=users,
            products=products,
            repository=order_repository,
            retry=retry,
            stop_event=stop_event,
        )
        service.run()
    except RetryInterruptedError:
        pass
    finally:
        if client is not None:
            client.close()
        logger.info("stopped")


if __name__ == "__main__":
    main()
