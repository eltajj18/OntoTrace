INSERT INTO customers (customer_id) VALUES ('C1'), ('C2');
INSERT INTO accounts (account_id, customer_id) VALUES ('A1', 'C1'), ('A2', 'C2');
INSERT INTO transactions (transaction_id, account_id, booked_at, amount) VALUES 
    ('T1', 'A1', '2026-01-05', 10),
    ('T2', 'A1', '2026-01-12', 20),
    ('T3', 'A1', '2026-01-20', 5),
    ('T4', 'A1', '2026-02-03', 100),
    ('T5', 'A2', '2026-01-15', 500),
    ('T6', 'A2', '2026-02-10', 250);

INSERT INTO loans (loan_id, account_id, guarantor_ref) VALUES 
    ('L1', 'A1', 'C2'),
    ('L2', 'A2', NULL);

INSERT INTO crm_contacts (client_ref, email_opt_in) VALUES 
    ('C1', TRUE),
    ('C2', FALSE);