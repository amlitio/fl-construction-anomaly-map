-- Ops workflow: match review + job runs
-- Safe to run on a fresh DB. For existing DBs, use as a migration.

DO $$ BEGIN
  CREATE TYPE link_status AS ENUM ('auto','pending','approved','rejected');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- License-Entity link status
ALTER TABLE license_entity_links
  ADD COLUMN IF NOT EXISTS status link_status DEFAULT 'auto',
  ADD COLUMN IF NOT EXISTS reviewed_by text,
  ADD COLUMN IF NOT EXISTS reviewed_at timestamptz,
  ADD COLUMN IF NOT EXISTS review_note text;

-- Permit-License link status
ALTER TABLE contractor_permit_links
  ADD COLUMN IF NOT EXISTS status link_status DEFAULT 'auto',
  ADD COLUMN IF NOT EXISTS reviewed_by text,
  ADD COLUMN IF NOT EXISTS reviewed_at timestamptz,
  ADD COLUMN IF NOT EXISTS review_note text;

-- Job runs (track Celery task ids + outcomes)
CREATE TABLE IF NOT EXISTS job_runs (
  job_run_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  job_type text NOT NULL,
  task_id text,
  requested_by text,
  status text NOT NULL DEFAULT 'queued',
  started_at timestamptz,
  finished_at timestamptz,
  meta jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_job_runs_created_at ON job_runs(created_at DESC);

-- Helpful indexes for pending queues
CREATE INDEX IF NOT EXISTS idx_license_entity_links_status ON license_entity_links(status);
CREATE INDEX IF NOT EXISTS idx_contractor_permit_links_status ON contractor_permit_links(status);
