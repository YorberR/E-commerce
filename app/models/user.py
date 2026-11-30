from sqlalchemy import Boolean, Column, Integer, String
from sqlalchemy.orm import relationship

from db.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, index=True, nullable=False)
    email = Column(String(320), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    shopping_carts = relationship(
        "Shopping_cart", back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def cart(self):
        """Shortcut to the user's first cart (None if there is none)."""
        return self.shopping_carts[0] if self.shopping_carts else None
