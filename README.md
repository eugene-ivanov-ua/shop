# Shop payments

`POST /carts/<cart_id>/payments` charges user's saved card for cart.
Payment schema: `migrations/0002_payments.sql`.

## Run

Needs Docker with Compose.

```sh
docker compose up --build
```

Pay for sample cart:

```sh
curl -i -X POST http://localhost:8000/carts/c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1/payments \
  -H 'X-User-Id: 11111111-1111-1111-1111-111111111111'
```

`docker compose down -v` stops everything and deletes database.

## Test

```sh
docker compose run --rm --build test
```

Lint: `docker compose run --rm --no-deps test ruff check .`

## Endpoint

Optional JSON body `{"card_id": "<uuid>"}` names saved card; without it default card is charged.

| Outcome | HTTP status | Body |
|---|---|---|
| Provider charged card | 201 | Payment, `succeeded`. Cart is `checked_out` |
| Provider gave no answer | 202 | Payment, `pending`. Repeat request |
| Provider declined card | 402 | Payment, `failed`. Cart stays `active` |
| Shop refused payment | 404, 409 or 422 | Error whose `code` names refusal in `src/shop/refusals.py` |
| Request is malformed | 400, 401, 404 or 415 | Error whose `code` names HTTP status |

Repeated request returns cart's `pending` or `succeeded` payment.
Card is never charged twice.
Request after decline opens new payment.

## Mock provider

`MockPaymentProvider` gets outcome from card token:

| `provider_token` | Outcome |
|---|---|
| `tok_test_declined` | Decline, `card_declined` |
| `tok_test_insufficient_funds` | Decline, `insufficient_funds` |
| `tok_test_no_answer` | No answer |
| any other | Charge succeeds |

Sample data has one cart, and paid cart stays paid.
To see another outcome, delete database with `docker compose down -v` and start again.
Then change sample card's token before you pay:

```sh
docker compose exec db psql -U shop -d shop \
  -c "UPDATE user_payment_methods SET provider_token = 'tok_test_declined'"
```

## Assumptions and limits

- Header `X-User-Id` stands in for shop's authentication.
- `SqlTotalService` stands in for total calculation service.
- One payment charges one currency: cart with mixed currencies is refused.
- Base schema lets user have several default cards: newest is charged.
- Stock is not reserved: that belongs to order fulfilment.
- Cart service must refuse changes to cart whose payment is `pending`; base schema has no cart status for that.
- No background job finishes `pending` payments.
