CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY
);
CREATE TABLE accounts (
    account_id  TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id)
);
CREATE TABLE transactions (
    transaction_id TEXT PRIMARY KEY,
    account_id     TEXT NOT NULL REFERENCES accounts(account_id),
    booked_at      TEXT NOT NULL,
    amount         NUMERIC NOT NULL
);

CREATE TABLE loans (
    loan_id TEXT PRIMARY KEY,
    account_id     TEXT NOT NULL REFERENCES accounts(account_id),
    guarantor_ref      TEXT
);