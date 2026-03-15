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
-- │  3. PUBLICATIONS                                                        │
-- │  To add a new video: append a row to publication_data below.            │
-- │  Status: 'COMPLETED' (visible) | 'PROCESSING' | 'UPLOADED' | 'ERROR'   │
-- └──────────────────────────────────────────────────────────────────────────┘

-- Clean previous demo publications (keeps other users untouched)
DELETE FROM publication
WHERE userid = (SELECT id FROM users WHERE username = 'demo_coach');

WITH publication_data (
    id, title, description, videourl, status, createdat
) AS (
    VALUES
        -- ── Leg Locks ────────────────────────────────────────────────────
        (1,  'Craig Jones Inside Heel Hook',
             'Mecánicas del inside heel hook entrando desde la posición de saddle (4/11).',
             'https://www.youtube.com/embed/5U_wzWk8N7s',
             'COMPLETED', '2026-03-10T10:00:00Z'::timestamptz),

        (2,  'Gordon Ryan Outside Heel Hook',
             'Detalles de Gordon Ryan para finalizar el outside heel hook desde ashi garami estándar.',
             'https://www.youtube.com/embed/8b51d7c3-jY',
             'COMPLETED', '2026-03-09T11:00:00Z'::timestamptz),

        (3,  'Mikey Musumeci Aoki Lock',
             'Transición de straight ankle lock a Aoki lock demostrada por Mikey.',
             'https://www.youtube.com/embed/7VdG0pB-ZQA',
             'COMPLETED', '2026-03-08T12:00:00Z'::timestamptz),

        -- ── Arm Locks ────────────────────────────────────────────────────
        (4,  'Mica Galvao Flying Armbar',
             'Entrada explosiva a flying armbar desde los agarres de pie.',
             'https://www.youtube.com/embed/3A-3zG_kOQs',
             'COMPLETED', '2026-03-07T13:00:00Z'::timestamptz),

        (5,  'Roger Gracie Mounted Armbar',
             'Armbar clásica desde la montada con control de muñeca y cadera.',
             'https://www.youtube.com/embed/9oF_G4Q9gZc',
             'COMPLETED', '2026-03-06T14:00:00Z'::timestamptz),

        (6,  'Ffion Davies Armbar from Guard',
             'Armbar desde guardia cerrada con detalles de agarre y ángulo.',
             'https://www.youtube.com/embed/4_Q_E9yX_Hw',
             'PROCESSING', '2026-03-05T15:00:00Z'::timestamptz),

        -- ── Chokes ───────────────────────────────────────────────────────
        (7,  'Gordon Ryan Rear Naked Choke',
             'Cómo esconder la mano de estrangulación y asegurar los ganchos en la espalda.',
             'https://www.youtube.com/embed/2_X_X3B-oA8',
             'COMPLETED', '2026-03-04T16:00:00Z'::timestamptz),

        (8,  'Roger Gracie Cross Collar Choke',
             'El estrangulamiento clásico de cross collar desde la montada.',
             'https://www.youtube.com/embed/5_R_G4m3_Tc',
             'COMPLETED', '2026-03-03T17:00:00Z'::timestamptz),

        (9,  'Marcelo Garcia High Elbow Guillotine',
             'La famosa Marcelotine. Detalles del codo alto para evitar la defensa.',
             'https://www.youtube.com/embed/1_L_P9rJ8vI',
             'COMPLETED', '2026-03-02T18:00:00Z'::timestamptz),

        -- ── Sweeps ───────────────────────────────────────────────────────
        (10, 'Marcelo Garcia Butterfly Sweep',
             'Elevación usando el gancho de mariposa y control de brazo y cabeza.',
             'https://www.youtube.com/embed/6_W_Q2tZ_Ek',
             'COMPLETED', '2026-03-01T19:00:00Z'::timestamptz),

        (11, 'Lucas Leite Coyote Half Guard',
             'Uso del underhook profundo y torque de rodilla desde media guardia.',
             'https://www.youtube.com/embed/8_X_V3nB_Mc',
             'COMPLETED', '2026-02-28T20:00:00Z'::timestamptz),

        (12, 'John Danaher Ashi Garami Sweep',
             'Barrido técnico desde ashi garami con control de talón.',
             'https://www.youtube.com/embed/9_Z_C5vM_Hw',
             'COMPLETED', '2026-02-27T21:00:00Z'::timestamptz),

        -- ── Takedowns ────────────────────────────────────────────────────
        (13, 'Jordan Burroughs Double Leg',
             'Cambio de nivel (level change) explosivo para el double leg.',
             'https://www.youtube.com/embed/0_A_B4nX_Xo',
             'COMPLETED', '2026-02-26T22:00:00Z'::timestamptz),

        (14, 'Shohei Ono Uchi Mata',
             'Desequilibrio y uso del collar grip para un uchi mata demoledor.',
             'https://www.youtube.com/embed/2_C_D3mP_Zq',
             'COMPLETED', '2026-02-25T23:00:00Z'::timestamptz),

        (15, 'Gordon Ryan Body Lock Takedown',
             'Derribo con body lock desde el clinch controlando las caderas.',
             'https://www.youtube.com/embed/1_F_R6tK_Po',
             'COMPLETED', '2026-02-24T10:00:00Z'::timestamptz),

        -- ── Guard Passes ─────────────────────────────────────────────────
        (16, 'Lucas Lepri Knee Cut Pass',
             'Pase de presión usando la rodilla cruzada y ganando el underhook vital.',
             'https://www.youtube.com/embed/3_E_F7oH_Rn',
             'COMPLETED', '2026-02-23T11:00:00Z'::timestamptz),

        (17, 'Gordon Ryan Bodylock Pass',
             'Inmovilización de caderas y pase en trípode desde el body lock.',
             'https://www.youtube.com/embed/4_G_H8pI_Sq',
             'COMPLETED', '2026-02-22T12:00:00Z'::timestamptz),

        (18, 'Leandro Lo Toreando Pass',
             'Pase suelto (loose passing) de lado a lado desgastando los agarres de piernas.',
             'https://www.youtube.com/embed/5_I_J9qK_Tu',
             'COMPLETED', '2026-02-21T13:00:00Z'::timestamptz)
)
INSERT INTO publication (id, title, description, videourl, status, userid, createdat, updatedat)
OVERRIDING SYSTEM VALUE
SELECT
    d.id,
    d.title,
    d.description,
    d.videourl,
    d.status,
    u.id,
    d.createdat,
    d.createdat
FROM publication_data d
CROSS JOIN users u
WHERE u.username = 'demo_coach'
ON CONFLICT (id) DO UPDATE
SET title       = EXCLUDED.title,
    description = EXCLUDED.description,
    videourl    = EXCLUDED.videourl,
    status      = EXCLUDED.status,
    userid      = EXCLUDED.userid,
    createdat   = EXCLUDED.createdat,
    updatedat   = EXCLUDED.updatedat;

-- ┌──────────────────────────────────────────────────────────────────────────┐
-- │  4. PUBLICATION ↔ TAG LINKS                                             │
-- │  To tag a new video: append (publicationid, tagname) rows below.        │
-- └──────────────────────────────────────────────────────────────────────────┘
WITH tag_links (publicationid, tagname) AS (
    VALUES
        -- Pub 1: Craig Jones Inside Heel Hook
        (1, 'leg_lock'), (1, 'heel_hook'), (1, 'inside_heel_hook'), (1, 'saddle'), (1, 'craig_jones'), (1, 'nogi'),
        -- Pub 2: Gordon Ryan Outside Heel Hook
        (2, 'leg_lock'), (2, 'heel_hook'), (2, 'outside_heel_hook'), (2, 'ashi_garami'), (2, 'gordon_ryan'), (2, 'nogi'),
        -- Pub 3: Mikey Musumeci Aoki Lock
        (3, 'leg_lock'), (3, 'foot_lock'), (3, 'aoki_lock'), (3, 'mikey_musumeci'), (3, 'gi'),
        -- Pub 4: Mica Galvao Flying Armbar
        (4, 'arm_lock'), (4, 'armbar'), (4, 'flying_armbar'), (4, 'mica_galvao'), (4, 'nogi'), (4, 'standing'),
        -- Pub 5: Roger Gracie Mounted Armbar
        (5, 'arm_lock'), (5, 'armbar'), (5, 'mount'), (5, 'roger_gracie'), (5, 'gi'),
        -- Pub 6: Ffion Davies Armbar from Guard (PROCESSING — no visible en búsquedas)
        (6, 'arm_lock'), (6, 'armbar'), (6, 'guard'), (6, 'ffion_davies'), (6, 'gi'),
        -- Pub 7: Gordon Ryan Rear Naked Choke
        (7, 'choke'), (7, 'rnc'), (7, 'back_control'), (7, 'hooks'), (7, 'gordon_ryan'), (7, 'nogi'),
        -- Pub 8: Roger Gracie Cross Collar Choke
        (8, 'choke'), (8, 'cross_collar'), (8, 'lapel_choke'), (8, 'mount'), (8, 'roger_gracie'), (8, 'gi'),
        -- Pub 9: Marcelo Garcia High Elbow Guillotine
        (9, 'choke'), (9, 'guillotine'), (9, 'high_elbow'), (9, 'marcelo_garcia'), (9, 'nogi'),
        -- Pub 10: Marcelo Garcia Butterfly Sweep
        (10, 'sweep'), (10, 'butterfly_sweep'), (10, 'butterfly_guard'), (10, 'butterfly_hook'), (10, 'marcelo_garcia'), (10, 'nogi'),
        -- Pub 11: Lucas Leite Coyote Half Guard
        (11, 'sweep'), (11, 'half_guard'), (11, 'coyote_sweep'), (11, 'underhook'), (11, 'lucas_leite'), (11, 'gi'),
        -- Pub 12: John Danaher Ashi Garami Sweep
        (12, 'sweep'), (12, 'ashi_garami'), (12, 'leg_lock'), (12, 'danaher'), (12, 'nogi'),
        -- Pub 13: Jordan Burroughs Double Leg
        (13, 'takedown'), (13, 'wrestling'), (13, 'double_leg'), (13, 'level_change'), (13, 'penetration_step'), (13, 'jordan_burroughs'), (13, 'nogi'), (13, 'standing'),
        -- Pub 14: Shohei Ono Uchi Mata
        (14, 'takedown'), (14, 'judo'), (14, 'uchi_mata'), (14, 'collar_grip'), (14, 'shohei_ono'), (14, 'gi'), (14, 'standing'),
        -- Pub 15: Gordon Ryan Body Lock Takedown
        (15, 'takedown'), (15, 'body_lock'), (15, 'wrestling'), (15, 'gordon_ryan'), (15, 'nogi'), (15, 'standing'),
        -- Pub 16: Lucas Lepri Knee Cut Pass
        (16, 'guard_pass'), (16, 'pressure_passing'), (16, 'knee_cut'), (16, 'underhook'), (16, 'lucas_lepri'), (16, 'gi'),
        -- Pub 17: Gordon Ryan Bodylock Pass
        (17, 'guard_pass'), (17, 'pressure_passing'), (17, 'body_lock'), (17, 'tripod'), (17, 'gordon_ryan'), (17, 'nogi'),
        -- Pub 18: Leandro Lo Toreando Pass
        (18, 'guard_pass'), (18, 'loose_passing'), (18, 'toreando'), (18, 'side_to_side'), (18, 'leandro_lo'), (18, 'gi')
)
INSERT INTO publicationtag (publicationid, tagid)
SELECT
    l.publicationid,
    t.id
FROM tag_links l
JOIN tag t ON t.name = l.tagname
ON CONFLICT DO NOTHING;
