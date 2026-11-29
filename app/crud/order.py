from sqlalchemy.orm import Session

from crud.cart import calculate_cart_total
from crud.money import ZERO, as_decimal, quantize_money
from models.order import Order, Order_detail, Shopping_cart
from models.product import Product


def get_orders(db: Session, user_id: int):
    return db.query(Order).filter_by(user_id=user_id).order_by(Order.id.desc()).all()


def get_order(db: Session, order_id: int, user_id: int):
    return db.query(Order).filter_by(id=order_id, user_id=user_id).first()


def create_order(db: Session, user_id: int):
    """Turn the user's cart into an order.

    The cart row and every product row are locked for the duration of the
    transaction, so two concurrent checkouts cannot oversell the same stock.
    SQLite ignores ``FOR UPDATE`` (tests); MariaDB and PostgreSQL honor it.

    Items that can no longer be purchased are left in the cart. If no item can
    be purchased, the transaction is rolled back and ValueError is raised.
    """
    cart = (
        db.query(Shopping_cart)
        .filter_by(user_id=user_id)
        .with_for_update()
        .first()
    )
    if not cart or not cart.items:
        raise ValueError("The cart is empty")

    product_ids = [item.product_id for item in cart.items]
    products = (
        db.query(Product)
        .filter(Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update()
        .all()
    )
    products_by_id = {product.id: product for product in products}

    try:
        order = Order(user_id=user_id, total_price=ZERO)
        db.add(order)
        db.flush()  # obtains order.id without closing the transaction

        total = ZERO
        purchased = []
        for item in list(cart.items):
            product = products_by_id.get(item.product_id)
            if not product or not product.in_stock:
                continue

            price = as_decimal(product.price)
            if price <= 0:
                continue

            available = product.stock or 0
            if item.quantity <= 0 or item.quantity > available:
                continue

            subtotal = quantize_money(price * item.quantity)
            db.add(
                Order_detail(
                    order_id=order.id,
                    product_id=product.id,
                    quantity=item.quantity,
                    sub_total=subtotal,
                )
            )
            total += subtotal
            product.stock = available - item.quantity
            if product.stock == 0:
                product.in_stock = False
            purchased.append(item)

        if not purchased:
            raise ValueError("No items in the cart can be purchased")

        for item in purchased:
            db.delete(item)
        db.flush()

        order.total_price = quantize_money(total)
        cart.total_price = calculate_cart_total(db, cart.id)
        db.commit()
        db.refresh(order)
        return order
    except Exception:
        db.rollback()
        raise
