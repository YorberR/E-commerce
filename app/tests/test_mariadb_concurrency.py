import os
import threading
from decimal import Decimal

import pytest
from sqlalchemy.orm import sessionmaker

from crud import user as crud_user
from crud.cart import add_item_to_cart, get_cart
from crud.order import create_order
from models.category import Category
from models.order import Order
from models.product import Product
from schemas.user import UserCreate

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL.startswith(("mysql", "mariadb")),
    reason="row-lock behavior requires MariaDB/MySQL (TEST_DATABASE_URL)",
)


def test_concurrent_checkout_does_not_oversell(db_engine):
    Session = sessionmaker(bind=db_engine, expire_on_commit=False)

    setup = Session()
    try:
        first = crud_user.create_user(
            setup,
            UserCreate(name="race-a", email="race-a@test.com", password="racepass1"),
        )
        second = crud_user.create_user(
            setup,
            UserCreate(name="race-b", email="race-b@test.com", password="racepass2"),
        )
        category = Category(name="race-category")
        setup.add(category)
        setup.flush()
        product = Product(
            name="last-unit",
            price=Decimal("19.99"),
            in_stock=True,
            stock=1,
            category_id=category.id,
        )
        setup.add(product)
        setup.commit()

        for user in (first, second):
            cart = get_cart(setup, user.id)
            add_item_to_cart(setup, cart.id, product.id, 1)

        user_ids = (first.id, second.id)
        product_id = product.id
    finally:
        setup.close()

    barrier = threading.Barrier(2)
    results: list[tuple] = []

    def checkout(user_id: int) -> None:
        session = Session()
        try:
            barrier.wait(timeout=10)
            order = create_order(session, user_id)
            results.append(("ok", order.id))
        except Exception as exc:  # noqa: BLE001 - the loser is expected to fail
            results.append(("error", type(exc).__name__, str(exc)))
        finally:
            session.close()

    threads = [threading.Thread(target=checkout, args=(user_id,)) for user_id in user_ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
        assert not thread.is_alive(), "checkout thread did not finish"

    assert sum(result[0] == "ok" for result in results) == 1, results
    assert any(result[0] == "error" for result in results), results

    verify = Session()
    try:
        assert verify.query(Order).count() == 1
        updated = verify.get(Product, product_id)
        assert updated.stock == 0
        assert updated.in_stock is False
    finally:
        verify.close()
