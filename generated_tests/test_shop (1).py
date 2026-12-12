import pytest
from shop import cart_total, shipping_fee


@pytest.mark.parametrize(
    "items,expected",
    [
        ([], 0.0),
        ([(10.0, 2)], 20.0),
        ([(5.5, 3), (2.0, 1)], round(5.5 * 3 + 2.0 * 1, 2)),
        ([(0.99, 100)], round(0.99 * 100, 2)),
    ],
)
def test_cart_total_without_coupon(items, expected):
    assert cart_total(items) == expected


def test_cart_total_with_save10_coupon():
    items = [(20.0, 2), (15.0, 1)]  # subtotal = 55.0
    expected = round(55.0 * 0.9, 2)  # 10% off
    assert cart_total(items, coupon="SAVE10") == expected


@pytest.mark.parametrize(
    "coupon",
    ["save10", "SAVE10 ", "DISCOUNT", "", " "],
)
def test_cart_total_unknown_coupon_raises(coupon):
    with pytest.raises(ValueError, match="unknown coupon"):
        cart_total([(10, 1)], coupon=coupon)


@pytest.mark.parametrize(
    "price,qty",
    [
        (-1.0, 1),
        (1.0, -1),
        (-5.0, -3),
    ],
)
def test_cart_total_negative_values_raise(price, qty):
    with pytest.raises(ValueError, match="price and quantity must not be negative"):
        cart_total([(price, qty)])


def test_cart_total_rounding_behavior():
    # 0.555 rounds to 0.56 (standard rounding)
    items = [(0.555, 1)]
    assert cart_total(items) == 0.56

    # Test banker’s rounding edge case: 0.125 rounds to 0.12
    items = [(0.125, 1)]
    assert cart_total(items) == 0.12


@pytest.mark.parametrize(
    "total,express,expected",
    [
        (49.99, False, 5),   # below free shipping threshold, regular
        (50.00, False, 0),   # exactly at threshold, regular
        (100.00, False, 0),  # above threshold, regular
        (49.99, True, 15),   # below threshold but express
        (50.00, True, 15),   # at threshold, express still charges
        (200.00, True, 15),  # above threshold, express still charges
    ],
)
def test_shipping_fee_variations(total, express, expected):
    assert shipping_fee(total, express=express) == expected


@pytest.mark.xfail(strict=True, reason="suspected bug: shipping_fee should perhaps be free for express orders over $50")
def test_shipping_fee_express_over_50_maybe_free():
    # If the intended business rule is free shipping for express orders when total >= 50,
    # the current implementation would fail this test.
    assert shipping_fee(75, express=True) == 0
