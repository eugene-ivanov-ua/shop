class Refusal(Exception):
    code: str
    http_status: int
    message: str

    def __init__(self) -> None:
        super().__init__(self.message)


class CartNotFound(Refusal):
    code = "cart_not_found"
    http_status = 404
    message = "Cart not found."


class CartNotActive(Refusal):
    code = "cart_not_active"
    http_status = 409
    message = "Only an active cart can be paid."


class MixedCurrencies(Refusal):
    code = "mixed_currencies"
    http_status = 422
    message = "Cart holds products in more than one currency. One payment charges one currency."


class NothingToPay(Refusal):
    code = "nothing_to_pay"
    http_status = 422
    message = "Cart total must be above zero."


class CardNotFound(Refusal):
    code = "card_not_found"
    http_status = 422
    message = "User has no such card, or no default card."
