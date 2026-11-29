from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import ConflictError
from models.category import Category
from models.order import Order_detail, Shopping_cart_item
from models.product import Product
from schemas.product import ProductCreate


def _ensure_category_exists(db: Session, category_id: int) -> None:
    if not db.get(Category, category_id):
        raise ConflictError("Category does not exist")


def create_product(db: Session, product: ProductCreate):
    _ensure_category_exists(db, product.category_id)
    db_product = Product(**product.model_dump())
    db.add(db_product)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("The product conflicts with existing data") from exc
    db.refresh(db_product)
    return db_product


def get_products(db: Session):
    return db.query(Product).all()


def get_product(db: Session, product_id: int):
    return db.query(Product).filter(Product.id == product_id).first()


def update_product(db: Session, product_id: int, data: ProductCreate):
    product = get_product(db, product_id)
    if product:
        _ensure_category_exists(db, data.category_id)
        for key, value in data.model_dump().items():
            setattr(product, key, value)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError("The product conflicts with existing data") from exc
        db.refresh(product)
    return product


def delete_product(db: Session, product_id: int):
    product = get_product(db, product_id)
    if product:
        in_cart = (
            db.query(Shopping_cart_item)
            .filter(Shopping_cart_item.product_id == product_id)
            .first()
        )
        in_order = (
            db.query(Order_detail)
            .filter(Order_detail.product_id == product_id)
            .first()
        )
        if in_cart or in_order:
            raise ConflictError(
                "Product is referenced by a cart or an order and cannot be deleted"
            )
        db.delete(product)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError("Product is still referenced by other data") from exc
    return product
