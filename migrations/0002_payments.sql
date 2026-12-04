-- One row per attempt to charge a card for a cart.
-- Status values:
--   pending    - the charge is on its way to the provider and its outcome is unknown.
--   succeeded  - the provider charged the card.
--   failed     - the provider declined the card and no money moved.
CREATE TABLE payments (
    id                 UUID           PRIMARY KEY DEFAULT gen_random_uuid(),
    cart_id            UUID           NOT NULL REFERENCES carts(id),
    payment_method_id  UUID           NOT NULL REFERENCES user_payment_methods(id),
    -- Copied from the total calculation service when the payment starts,
    -- so the row keeps what the provider was asked to charge.
    amount             NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    currency           CHAR(3)        NOT NULL,
    status             TEXT           NOT NULL DEFAULT 'pending'
                                      CHECK (status IN ('pending', 'succeeded', 'failed')),
    provider_charge_id TEXT           UNIQUE,
    failure_code       TEXT,
    created_at         TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ    NOT NULL DEFAULT NOW(),

    CONSTRAINT ck_payments_charge_id_when_succeeded
        CHECK ((status = 'succeeded') = (provider_charge_id IS NOT NULL)),
    CONSTRAINT ck_payments_failure_code_when_failed
        CHECK ((status = 'failed') = (failure_code IS NOT NULL))
);

-- Each cart has at most one payment that is pending or succeeded,
-- so no two requests can charge the same cart twice.
CREATE UNIQUE INDEX uq_payments_live_per_cart
    ON payments(cart_id)
    WHERE status IN ('pending', 'succeeded');
