from decimal import Decimal

from models.product import Product


PRODUCTS_URL = "/api/v1/products/"
CATEGORIES_URL = "/api/v1/categories/"
CART_URL = "/api/v1/cart/"
ADD_URL = "/api/v1/cart/add/{product_id}"
CHECKOUT_URL = "/api/v1/orders/checkout"
USERS_URL = "/api/v1/auth/users"


def product_payload(category_id: int, **overrides) -> dict:
    data = {
        "name": "decimal-product",
        "description": "used by stabilization tests",
        "price": 19.99,
        "in_stock": True,
        "stock": 10,
        "category_id": category_id,
    }
    data.update(overrides)
    return data


def test_price_must_be_positive(client, category, admin_headers):
    response = client.post(
        PRODUCTS_URL,
        json=product_payload(category.id, price=0),
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_negative_stock_is_rejected(client, category, admin_headers):
    response = client.post(
        PRODUCTS_URL,
        json=product_payload(category.id, stock=-1),
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_product_with_unknown_category_returns_409(client, admin_headers):
    response = client.post(
        PRODUCTS_URL,
        json=product_payload(9999),
        headers=admin_headers,
    )

    assert response.status_code == 409


def test_short_password_is_rejected(client, admin_headers):
    response = client.post(
        USERS_URL,
        json={
            "name": "short-password",
            "email": "short@test.com",
            "password": "short1",
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_password_without_digit_is_rejected(client, admin_headers):
    response = client.post(
        USERS_URL,
        json={
            "name": "letters-only",
            "email": "letters@test.com",
            "password": "onlyletters",
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_duplicate_category_returns_409_and_session_stays_usable(client, admin_headers):
    payload = {"name": "Unique category"}

    first = client.post(CATEGORIES_URL, json=payload, headers=admin_headers)
    second = client.post(CATEGORIES_URL, json=payload, headers=admin_headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert client.get(CATEGORIES_URL).status_code == 200


def test_duplicate_user_returns_409_and_session_stays_usable(client, admin_headers):
    payload = {
        "name": "new-user",
        "email": "new-user@test.com",
        "password": "password123",
    }

    first = client.post(USERS_URL, json=payload, headers=admin_headers)
    second = client.post(USERS_URL, json=payload, headers=admin_headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert client.get(USERS_URL, headers=admin_headers).status_code == 200


def test_delete_category_with_products_returns_409(client, category, product, admin_headers):
    response = client.delete(f"{CATEGORIES_URL}{category.id}", headers=admin_headers)

    assert response.status_code == 409
    assert "products" in response.json()["detail"].lower()


def test_delete_product_in_cart_returns_409(client, product, user_headers, admin_headers):
    added = client.post(
        ADD_URL.format(product_id=product.id),
        params={"amount": 1},
        headers=user_headers,
    )
    assert added.status_code == 201

    response = client.delete(f"{PRODUCTS_URL}{product.id}", headers=admin_headers)

    assert response.status_code == 409


def test_delete_product_in_order_returns_409(client, product, user_headers, admin_headers):
    client.post(
        ADD_URL.format(product_id=product.id),
        params={"amount": 1},
        headers=user_headers,
    )
    checkout = client.post(CHECKOUT_URL, headers=user_headers)
    assert checkout.status_code == 201

    response = client.delete(f"{PRODUCTS_URL}{product.id}", headers=admin_headers)

    assert response.status_code == 409


def test_product_price_is_stored_as_decimal(client, category, admin_headers, db_session):
    created = client.post(
        PRODUCTS_URL,
        json=product_payload(category.id, price=19.99),
        headers=admin_headers,
    ).json()

    stored = db_session.get(Product, created["id"])

    assert stored.price == Decimal("19.99")


def test_cart_and_order_totals_use_decimal_arithmetic(client, category, admin_headers, user_headers):
    product = client.post(
        PRODUCTS_URL,
        json=product_payload(category.id, price=19.99, stock=10),
        headers=admin_headers,
    ).json()

    added = client.post(
        ADD_URL.format(product_id=product["id"]),
        params={"amount": 3},
        headers=user_headers,
    )
    assert added.status_code == 201

    cart = client.get(CART_URL, headers=user_headers).json()
    assert cart["total_price"] == 59.97

    order = client.post(CHECKOUT_URL, headers=user_headers)
    assert order.status_code == 201
    assert order.json()["total_price"] == 59.97
    assert order.json()["details"][0]["sub_total"] == 59.97


def test_user_has_only_one_cart(client, user_headers):
    first = client.get(CART_URL, headers=user_headers)
    second = client.get(CART_URL, headers=user_headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
