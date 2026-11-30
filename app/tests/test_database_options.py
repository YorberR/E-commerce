from sqlalchemy.pool import NullPool

from db.database import _engine_options


MYSQL_URL = "mysql+pymysql://user:pass@localhost:3306/ecommerce"
POSTGRES_URL = "postgresql+psycopg2://user:pass@localhost:5432/ecommerce"


def test_mysql_serverless_mode_closes_connections():
    options = _engine_options(MYSQL_URL, pool_mode="serverless")

    assert options["poolclass"] is NullPool


def test_mysql_pooled_mode_uses_a_tiny_pool():
    options = _engine_options(MYSQL_URL, pool_mode="pooled")

    assert options["pool_size"] == 2
    assert options["max_overflow"] == 0
    assert "poolclass" not in options


def test_mysql_tls_sets_the_ca_bundle():
    options = _engine_options(MYSQL_URL, ssl_ca="/app/certs/mariadb-ca.pem")

    assert options["connect_args"] == {"ssl": {"ca": "/app/certs/mariadb-ca.pem"}}


def test_postgres_keeps_the_existing_pool_options():
    options = _engine_options(POSTGRES_URL, pool_mode="serverless")

    assert options == {"pool_pre_ping": True, "pool_recycle": 1800}
