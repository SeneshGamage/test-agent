import pytest
from shop import cart_total, shipping_fee


@pytest.mark.parametrize(
    "items,expected",
    [
        ([], 0.0),
        ([(10.0, 0)], 0.0),
        ([(10.0, 2)], 20.0),
        ([(5.5, 3), (2.0, 1)], 18.5),
        ([(0.99, 100)], 99.0),
    ],
)
def test_cart_total_without_coupon(items, expected):
    assert cart_total(items) == expected


def test_cart_total_with_save10_coupon():
    # subtotal is 55.0, with 10% off
    assert cart_total([(20.0, 2), (15.0, 1)], coupon="SAVE10") == 49.5


@pytest.mark.parametrize("coupon", ["save10", "SAVE10 ", "DISCOUNT", "", " "])
def test_cart_total_unknown_coupon_raises(coupon):
    with pytest.raises(ValueError, match="unknown coupon"):
        cart_total([(10, 1)], coupon=coupon)


@pytest.mark.parametrize("price,qty", [(-1.0, 1), (1.0, -1), (-5.0, -3)])
def test_cart_total_negative_values_raise(price, qty):
    with pytest.raises(ValueError, match="must not be negative"):
        cart_total([(price, qty)])


def test_cart_total_rounds_to_two_decimals():
    # 0.555 is stored as slightly above 0.555, so it rounds up
    assert cart_total([(0.555, 1)]) == 0.56
    # 0.125 is exact, so round() picks the even digit
    assert cart_total([(0.125, 1)]) == 0.12


@pytest.mark.parametrize(
    "total,express,expected",
    [
        (49.99, False, 5),
        (50.00, False, 0),
        (100.00, False, 0),
        (49.99, True, 15),
        (50.00, True, 15),
        (200.00, True, 15),
    ],
)
def test_shipping_fee(total, express, expected):
    assert shipping_fee(total, express=express) == expected