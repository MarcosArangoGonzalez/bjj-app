-- ----------------------------------------------------------------------------
-- Mock data for BJJ publications (PostgreSQL)
-- Modular seed: add new videos by appending rows to publication_data and tag_links.
-- All statements are idempotent (ON CONFLICT safe).
-- ----------------------------------------------------------------------------

-- ┌──────────────────────────────────────────────────────────────────────────┐
-- │  1. DEMO USER                                                           │
-- └──────────────────────────────────────────────────────────────────────────┘
INSERT INTO users (username, password, firstname, lastname, email, belt, role)
VALUES (
    'demo_coach',
    '$2a$10$7EqJtq98hPqEX7fNZaFWoO5Yw5vZQn9Pj8xjM8f6k9Wf0bU4fS9p2',
    'Demo',
    'Coach',
    'demo.coach@bjjapp.com',
    'BLACK',
    0
)
ON CONFLICT (username) DO NOTHING;

INSERT INTO users (username, password, firstname, lastname, email, belt, role)
VALUES (
    'ADMIN',
    '$2a$10$7EqJtq98hPqEX7fNZaFWoO5Yw5vZQn9Pj8xjM8f6k9Wf0bU4fS9p2',
    'App',
    'Canon',
    'admin@bjjapp.local',
    'BLACK',
    2
)
ON CONFLICT (username) DO NOTHING;

-- ┌──────────────────────────────────────────────────────────────────────────┐
-- │  2. TAG CATALOGUE                                                       │
-- │  Add new tags here. ON CONFLICT (name) DO NOTHING keeps it safe.        │
-- └──────────────────────────────────────────────────────────────────────────┘
INSERT INTO tag (name) VALUES
-- Leg Locks
('leg_lock'), ('heel_hook'), ('inside_heel_hook'), ('saddle'),
('outside_heel_hook'), ('ashi_garami'), ('foot_lock'), ('aoki_lock'),
('straight_foot_lock'),
-- Arm Locks
('arm_lock'), ('armbar'), ('flying_armbar'),
-- Chokes
('choke'), ('strangle'), ('rnc'), ('back_control'), ('hooks'),
('lapel_choke'), ('cross_collar'), ('guillotine'), ('high_elbow'),
-- Sweeps
('sweep'), ('butterfly_guard'), ('butterfly_sweep'), ('butterfly_hook'),
('half_guard'), ('coyote_sweep'), ('underhook'),
-- Takedowns
('takedown'), ('wrestling'), ('double_leg'), ('level_change'),
('penetration_step'), ('judo'), ('uchi_mata'), ('collar_grip'),
('body_lock'), ('standing'),
-- Guard Passes
('guard_pass'), ('pressure_passing'), ('knee_cut'), ('loose_passing'),
('toreando'), ('side_to_side'), ('tripod'),
-- Vestimenta
('nogi'), ('gi'), ('guard'),
-- Atletas
('craig_jones'), ('gordon_ryan'), ('mikey_musumeci'), ('mica_galvao'),
('roger_gracie'), ('marcelo_garcia'), ('lucas_leite'),
('jordan_burroughs'), ('shohei_ono'), ('lucas_lepri'),
('leandro_lo'), ('ffion_davies'), ('danaher'),
-- Posiciones
('mount')
ON CONFLICT (name) DO NOTHING;

-- ┌──────────────────────────────────────────────────────────────────────────┐
-- │  3. RESET IDENTITY SEQUENCES                                            │
-- │  OVERRIDING SYSTEM VALUE does not advance sequences — reset them so     │
-- │  the next API-created row gets a non-conflicting auto-generated ID.     │
-- └──────────────────────────────────────────────────────────────────────────┘
SELECT setval(pg_get_serial_sequence('users',       'id'), COALESCE(MAX(id), 1)) FROM users;
SELECT setval(pg_get_serial_sequence('tag',         'id'), COALESCE(MAX(id), 1)) FROM tag;
SELECT setval(pg_get_serial_sequence('publication', 'id'), COALESCE(MAX(id), 1)) FROM publication;
