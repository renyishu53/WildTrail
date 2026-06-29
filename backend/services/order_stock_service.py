from sqlalchemy.orm import Session

from models.product import Product, ProductStatus


def reserve_product_stock(product: Product, quantity: int) -> None:
    """Reserve stock for a pending order."""
    product.stock = max(0, (product.stock or 0) - quantity)
    if product.is_secondhand and product.stock <= 0:
        product.status = ProductStatus.SOLD


def restore_order_stock(db: Session, order) -> None:
    """Return reserved stock for a pending order that was cancelled or timed out."""
    for item in order.items:
        product = (
            db.query(Product)
            .filter(Product.id == item.product_id)
            .with_for_update()
            .first()
        )
        if not product:
            continue

        product.stock = (product.stock or 0) + (item.quantity or 0)
        if product.is_secondhand and product.status == ProductStatus.SOLD and product.stock > 0:
            product.status = ProductStatus.LISTED
