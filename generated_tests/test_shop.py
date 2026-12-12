import pytest
from shop import cart_total, shipping_fee


# ---------- cart_total tests ----------

@pytest.mark.parametrize(
    "items,expected",
    [
        ([], 0.0),  # empty cart
        ([(10.0, 2)], 20.0),
        ([(5.5, 3), (2.25, 4)], round(5.5 * 3 + 2.25 * 4, 2)),
        ([(0.99, 1), (0.01, 99)], round(0.99 + 0.99, 2)),  # test rounding edge
    ],
)
def test_cart_total_no_coupon(items, expected):
    assert cart_total(items) == expected


def test_cart_total_with_save10_coupon():
    items = [(20.0, 1), (15.0, 2)]  # total = 50.0
    # 10% off -> 45.0, rounded stays 45.0
    assert cart_total(items, coupon="SAVE10") == 45.0


def test_cart_total_rounding_behavior():
    # total = 10.005, should round to 10.01
    items = [(10.005, 1)]
    assert cart_total(items) == 10.01
    # with coupon, discount applied before rounding: 10.005 * 0.9 = 9.0045 -> 9.0
    assert cart_total(items, coupon="SAVE10") == 9.0


@pytest.mark.parametrize(
    "items",
    [
        [(-1.0, 1)],          # negative price
        [(10.0, -2)],         # negative quantity
        [(-5.0, -3)],         # both negative
    ],
)
def test_cart_total_negative_values_raise(items):
    with pytest.raises(ValueError, match="price and quantity must not be negative"):
        cart_total(items)


def test_cart_total_unknown_coupon_raises():
    items = [(10.0, 1)]
    with pytest.raises(ValueError, match="unknown coupon"):
        cart_total(items, coupon="BADCODE")


# ---------- shipping_fee tests ----------

@pytest.mark.parametrize(
    "total,express,expected",
    [
        (50, False, 0),   # free standard shipping at threshold
        (49.99, False, 5),  # just below threshold
        (100, False, 0),  # well above threshold
        (100, True, 15),  # express overrides free shipping
        (30, True, 15),   # express always 15
        (0, False, 5),    # zero total, non‑express
        (-10, False, 5),  # negative total treated as < 50
    ],
)
def test_shipping_fee_various_cases(total, express, expected):
    assert shipping_fee(total, express=express) == expected
