CREATE TABLE crm_parties (
    party_id TEXT PRIMARY KEY
);
CREATE TABLE account_links (
    run_id TEXT,
    account_id TEXT,
    party_ref TEXT,
    role TEXT
);

INSERT INTO crm_parties (party_id) VALUES ('101'), ('102'), ('103');

INSERT INTO account_links (run_id, account_id, party_ref, role) VALUES
    ('run_1', 'A1', '101', 'owner'),
    ('run_1', 'A2', '102', 'owner'),
    ('run_1', 'A3', '103', 'owner'),
    ('run_1', 'A4', '103', 'owner'),
    ('run_1', 'A1', '102', 'non-owner'),
    ('run_2', 'A1', '00101', 'owner'),
    ('run_2', 'A2', '00102', 'owner'),
    ('run_2', 'A3', '103', 'owner'),
    ('run_2', 'A4', '103', 'owner'),
    ('run_2', 'A1', '102', 'non-owner');

