import logging

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

from core.config import settings

logger = logging.getLogger(__name__)


def _engine_options(
    url: str,
    *,
    ssl_ca: str | None = None,
    pool_mode: str = "serverless",
) -> dict:
    """Return serverless-friendly options for managed MySQL/MariaDB."""
    backend = make_url(url).get_backend_name()

    if backend in {"mysql", "mariadb"}:
        if pool_mode == "pooled":
            logger.warning(
                "DB_POOL_MODE=pooled keeps connections open. Use serverless "
                "on MariaDB Cloud Foundation to avoid exhausting the monthly quota."
            )
            options: dict = {
                "pool_pre_ping": True,
                "pool_recycle": 1800,
                "pool_size": 2,
                "max_overflow": 0,
            }
        else:
            options = {"poolclass": NullPool}

        if ssl_ca:
            options["connect_args"] = {"ssl": {"ca": ssl_ca}}
        return options

    return {"pool_pre_ping": True, "pool_recycle": 1800}


engine = create_engine(
    settings.database_url,
    **_engine_options(
        settings.database_url,
        ssl_ca=settings.DB_SSL_CA,
        pool_mode=settings.DB_POOL_MODE,
    ),
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
