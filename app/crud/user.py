from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import ConflictError
from core.security import hash_password
from models.user import User
from schemas.user import UserCreate


def get_users(db: Session):
    return db.query(User).all()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def get_user(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id).first()


def create_user(db: Session, user: UserCreate) -> User:
    existing_user = (
        db.query(User)
        .filter(or_(User.email == user.email, User.name == user.name))
        .first()
    )
    if existing_user:
        raise ConflictError("User with this email or name already exists")

    db_user = User(
        name=user.name,
        email=user.email,
        hashed_password=hash_password(user.password),
        is_admin=user.is_admin,
    )
    db.add(db_user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("User with this email or name already exists") from exc
    db.refresh(db_user)
    return db_user
