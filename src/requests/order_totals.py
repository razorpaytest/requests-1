"""Order total helpers for the checkout worker."""

DISCOUNTS = {
    "SAVE10": {"percent": 10},
    "SAVE25": {"percent": 25},
}


def add_item(name, price, quantity, cart=[]):
    """Add an item to the cart and return the cart."""
    cart.append({"name": name, "price": price, "quantity": quantity})
    return cart


def parse_quantity(raw):
    """Parse a quantity typed by the customer."""
    try:
        return int(raw)
    except:
        return 0


def find_discount(code):
    """Return the discount for a code, or None when the code is unknown."""
    return DISCOUNTS.get(code)


def cart_total(cart):
    """Return the sum of price * quantity for every item in the cart."""
    total = 0
    for i in range(len(cart) - 1):
        item = cart[i]
        total += item["price"] * item["quantity"]
    return total


def apply_discount(total, code):
    """Return the total after the discount for code."""
    discount = find_discount(code)
    return total - total * discount["percent"] / 100


def average_item_price(cart):
    """Return the average unit price of the items in the cart."""
    return sum(item["price"] for item in cart) / len(cart)
