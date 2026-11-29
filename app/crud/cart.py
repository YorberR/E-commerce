from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import ConflictError
from crud.money import ZERO, as_decimal, quantize_money
from models.order import Shopping_cart, Shopping_cart_item
from models.product import Product


def calculate_cart_total(db: Session, cart_id: int):
    """Recompute a cart total from the current database rows."""
    rows = (
        db.query(Shopping_cart_item, Product)
        .join(Product, Shopping_cart_item.product_id == Product.id)
        .filter(Shopping_cart_item.shopping_cart_id == cart_id)
        .all()
    )
    total = ZERO
    for item, product in rows:
        total += as_decimal(product.price) * item.quantity
    return quantize_money(total)


def _update_cart_total(db: Session, cart_id: int) -> None:
    cart = db.get(Shopping_cart, cart_id)
    if cart:
        cart.total_price = calculate_cart_total(db, cart_id)


def get_cart(db: Session, user_id: int):
    cart = db.query(Shopping_cart).filter(Shopping_cart.user_id == user_id).first()
    if cart:
        return cart

    cart = Shopping_cart(user_id=user_id, total_price=ZERO)
    db.add(cart)
    try:
        db.commit()
    except IntegrityError:
        # Another request created the cart first; use that one.
        db.rollback()
        return db.query(Shopping_cart).filter(Shopping_cart.user_id == user_id).one()
    else:
        db.refresh(cart)
        return cart


def add_item_to_cart(db: Session, cart_id: int, product_id: int, quantity: int):
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    cart = db.get(Shopping_cart, cart_id)
    if not cart:
        raise ValueError("Cart not found")

    product = db.get(Product, product_id)
    if not product:
        raise ValueError("Product not found")
    if not product.in_stock or (product.stock or 0) <= 0:
        raise ValueError("Product is out of stock")

    item = db.query(Shopping_cart_item).filter_by(
        shopping_cart_id=cart_id, product_id=product_id
    ).first()
    new_quantity = quantity + (item.quantity if item else 0)
    if new_quantity > (product.stock or 0):
        raise ValueError("Not enough stock for the requested quantity")

    if item:
        item.quantity = new_quantity
    else:
        item = Shopping_cart_item(
            shopping_cart_id=cart_id, product_id=product_id, quantity=quantity
        )
        db.add(item)

    try:
        db.flush()
        _update_cart_total(db, cart_id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "This product was added to the cart concurrently; please retry."
        ) from exc

    db.refresh(item)
    return item


def remove_item_from_cart(db: Session, item_id: int, user_id: int):
    item = db.query(Shopping_cart_item).join(
        Shopping_cart, Shopping_cart_item.shopping_cart_id == Shopping_cart.id
    ).filter(
        Shopping_cart_item.id == item_id,
        Shopping_cart.user_id == user_id,
    ).first()
    if not item:
        return None

    cart_id = item.shopping_cart_id
    db.delete(item)
    db.flush()
    _update_cart_total(db, cart_id)
    db.commit()
    return item
