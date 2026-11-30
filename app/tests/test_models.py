from sqlalchemy import String, Text

from db.database import Base
from models.category import Category  # noqa: F401
from models.order import (  # noqa: F401
    Order,
    Order_detail,
    Shopping_cart,
    Shopping_cart_item,
)
from models.product import Product  # noqa: F401
from models.user import User  # noqa: F401


def test_every_indexable_string_column_has_a_length():
    """MySQL/MariaDB cannot create VARCHAR columns without a length."""
    for table in Base.metadata.tables.values():
        for column in table.columns:
            column_type = column.type
            if isinstance(column_type, String) and not isinstance(column_type, Text):
                assert column_type.length is not None, (
                    f"{table.name}.{column.name} needs an explicit String length"
                )
