CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE OR REPLACE FUNCTION norm_text(inp text)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $$
  SELECT trim(regexp_replace(lower(unaccent(coalesce(inp,''))), '\s+', ' ', 'g'));
$$;

CREATE OR REPLACE FUNCTION norm_name(inp text)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $$
  SELECT trim(regexp_replace(
    regexp_replace(
      regexp_replace(lower(unaccent(coalesce(inp,''))),
        '\m(llc|inc|corp|co|company|l\.l\.c\.|ltd|limited)\M', '', 'g'),
      '[^a-z0-9 ]', ' ', 'g'),
    '\s+', ' ', 'g'));
$$;

CREATE TABLE addresses (
  address_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  raw_address text,
  std_address text,
  city text,
  state text,
  zip text,
  geom geography(Point, 4326),
  source_best_latlon text,
  geocode_confidence numeric,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_addresses_geom ON addresses USING gist (geom);
CREATE INDEX idx_addresses_std_trgm ON addresses USING gin (std_address gin_trgm_ops);

CREATE TABLE dbpr_licenses (
  license_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  license_number text NOT NULL,
  license_type text,
  board_category text,
  licensee_name_raw text,
  licensee_name_norm text GENERATED ALWAYS AS (norm_name(licensee_name_raw)) STORED,
  status text,
  expires_on date,
  main_address_id uuid REFERENCES addresses(address_id),
  mailing_address_id uuid REFERENCES addresses(address_id),
  location_address_id uuid REFERENCES addresses(address_id),
  discipline_flag boolean DEFAULT false,
  discipline_summary text,
  source_url text,
  last_seen_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (license_number, board_category)
);

CREATE INDEX idx_dbpr_name_trgm ON dbpr_licenses USING gin (licensee_name_norm gin_trgm_ops);
CREATE INDEX idx_dbpr_status ON dbpr_licenses (status);
CREATE INDEX idx_dbpr_expires ON dbpr_licenses (expires_on);

CREATE TABLE sunbiz_entities (
  entity_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  sunbiz_doc_number text NOT NULL UNIQUE,
  entity_name_raw text,
  entity_name_norm text GENERATED ALWAYS AS (norm_name(entity_name_raw)) STORED,
  status text,
  incorporation_date date,
  principal_address_id uuid REFERENCES addresses(address_id),
  mailing_address_id uuid REFERENCES addresses(address_id),
  registered_agent_name_raw text,
  registered_agent_name_norm text GENERATED ALWAYS AS (norm_name(registered_agent_name_raw)) STORED,
  registered_agent_address_id uuid REFERENCES addresses(address_id),
  last_seen_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_sunbiz_name_trgm ON sunbiz_entities USING gin (entity_name_norm gin_trgm_ops);
CREATE INDEX idx_sunbiz_ra_name_trgm ON sunbiz_entities USING gin (registered_agent_name_norm gin_trgm_ops);
CREATE INDEX idx_sunbiz_status ON sunbiz_entities (status);

CREATE TABLE sunbiz_officers (
  officer_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  entity_id uuid NOT NULL REFERENCES sunbiz_entities(entity_id) ON DELETE CASCADE,
  officer_name_raw text,
  officer_name_norm text GENERATED ALWAYS AS (norm_name(officer_name_raw)) STORED,
  title text,
  officer_address_id uuid REFERENCES addresses(address_id),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_officers_entity ON sunbiz_officers(entity_id);
CREATE INDEX idx_officers_name_trgm ON sunbiz_officers USING gin (officer_name_norm gin_trgm_ops);

CREATE TABLE permits_mdc (
  permit_id text PRIMARY KEY,
  issued_date date,
  status text,
  permit_type text,
  job_value numeric,
  address_id uuid REFERENCES addresses(address_id),
  contractor_name_raw text,
  contractor_name_norm text GENERATED ALWAYS AS (norm_name(contractor_name_raw)) STORED,
  dataset_version text,
  source_url text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_mdc_addr ON permits_mdc(address_id);
CREATE INDEX idx_mdc_date ON permits_mdc(issued_date);
CREATE INDEX idx_mdc_type ON permits_mdc(permit_type);
CREATE INDEX idx_mdc_contractor_trgm ON permits_mdc USING gin (contractor_name_norm gin_trgm_ops);

CREATE TABLE permits_miami (
  permit_id text PRIMARY KEY,
  application_date date,
  issued_date date,
  status text,
  permit_type text,
  permit_cost numeric,
  job_value numeric,
  review_days integer,
  address_id uuid REFERENCES addresses(address_id),
  contractor_name_raw text,
  contractor_name_norm text GENERATED ALWAYS AS (norm_name(contractor_name_raw)) STORED,
  dataset_version text,
  source_url text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_miami_addr ON permits_miami(address_id);
CREATE INDEX idx_miami_issued ON permits_miami(issued_date);
CREATE INDEX idx_miami_app ON permits_miami(application_date);
CREATE INDEX idx_miami_type ON permits_miami(permit_type);
CREATE INDEX idx_miami_contractor_trgm ON permits_miami USING gin (contractor_name_norm gin_trgm_ops);

CREATE TABLE license_entity_links (
  link_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  license_id uuid NOT NULL REFERENCES dbpr_licenses(license_id) ON DELETE CASCADE,
  entity_id uuid NOT NULL REFERENCES sunbiz_entities(entity_id) ON DELETE CASCADE,
  match_method text NOT NULL,
  match_score numeric NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (license_id, entity_id)
);

CREATE INDEX idx_lel_license ON license_entity_links(license_id);
CREATE INDEX idx_lel_entity ON license_entity_links(entity_id);

CREATE TABLE contractor_permit_links (
  link_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  license_id uuid REFERENCES dbpr_licenses(license_id) ON DELETE SET NULL,
  source text NOT NULL CHECK (source IN ('mdc','miami')),
  permit_id text NOT NULL,
  match_method text NOT NULL,
  match_score numeric NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source, permit_id, license_id)
);

CREATE INDEX idx_cpl_license ON contractor_permit_links(license_id);
CREATE INDEX idx_cpl_source_permit ON contractor_permit_links(source, permit_id);

CREATE TABLE score_snapshots (
  snapshot_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  subject_type text NOT NULL CHECK (subject_type IN ('license','entity','address')),
  subject_id uuid NOT NULL,
  score_total integer NOT NULL,
  score_components jsonb NOT NULL,
  reasons jsonb NOT NULL,
  inputs_hash text NOT NULL,
  algo_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_scores_subject ON score_snapshots(subject_type, subject_id, created_at DESC);
