import pytest

from core.config import Settings


def make_settings(**overrides) -> Settings:
    values = {
        "SECRET_KEY": "test-secret",
        "ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": 60,
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


def test_explicit_database_url_takes_precedence():
    settings = make_settings(
        DATABASE_URL="mysql+pymysql://user:pass@db:3306/ecommerce?charset=utf8mb4",
        DB_USER="ignored",
        DB_PASSWORD="ignored",
        DB_NAME="ignored",
    )

    assert settings.database_url.startswith("mysql+pymysql://")


def test_migration_database_url_takes_precedence():
    settings = make_settings(
        DATABASE_URL="mysql+pymysql://app:pass@db:3306/ecommerce",
        MIGRATION_DATABASE_URL="mysql+pymysql://migrator:pass@db:3306/ecommerce",
    )

    assert settings.migration_database_url.startswith("mysql+pymysql://migrator:")


def test_migration_database_url_falls_back_to_database_url():
    settings = make_settings(DATABASE_URL="mysql+pymysql://app:pass@db:3306/ecommerce")

    assert settings.migration_database_url == settings.database_url


def test_database_url_is_built_from_individual_variables():
    settings = make_settings(
        DB_USER="user",
        DB_PASSWORD="pass",
        DB_HOST="localhost",
        DB_PORT=3306,
        DB_NAME="ecommerce",
    )

    assert settings.database_url == "mysql+pymysql://user:pass@localhost:3306/ecommerce"


def test_database_url_escapes_special_characters():
    settings = make_settings(
        DB_USER="user",
        DB_PASSWORD="p@ss:word/with%chars",
        DB_HOST="localhost",
        DB_PORT=3306,
        DB_NAME="ecommerce",
    )

    assert "p%40ss%3Aword%2Fwith%25chars" in settings.database_url


def test_missing_database_configuration_raises():
    settings = make_settings()

    with pytest.raises(ValueError):
        settings.database_url
