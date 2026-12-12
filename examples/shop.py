# Function to calculate the total cost of items in a cart
def cart_total(items, coupon=None):
    """items: list of (price, quantity). Coupon SAVE10 takes 10% off."""
    total = 0.0
    for price, qty in items:
        if price < 0 or qty < 0:
            raise ValueError("price and quantity must not be negative")
        total += price * qty
    if coupon == "SAVE10":
        total *= 0.9
    elif coupon is not None:
        raise ValueError("unknown coupon")
    return round(total, 2)

# Function to calculate shipping fee based on total and express option
def shipping_fee(total, express=False):
    if total >= 50 and not express:
        return 0
    return 15 if express else 5
