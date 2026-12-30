-- evalgraph PostgreSQL schema (idempotent, additive, RLS-enforced)
-- Designed for execution with the anon key and SECURITY INVOKER functions only.

CREATE TABLE IF NOT EXISTS public.evalgraph_versions (
  version_id text PRIMARY KEY CHECK (version_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  workspace_id text NOT NULL CHECK (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  label text NOT NULL CHECK (char_length(label) BETWEEN 1 AND 120),
  description text NOT NULL DEFAULT '' CHECK (char_length(description) <= 500),
  is_preset boolean NOT NULL DEFAULT false,
  config_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS evalgraph_versions_workspace_created_idx
  ON public.evalgraph_versions (workspace_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.evalgraph_cases (
  case_id text PRIMARY KEY CHECK (case_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  workspace_id text NOT NULL CHECK (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 160),
  category text NOT NULL CHECK (char_length(category) BETWEEN 1 AND 64),
  input_json jsonb NOT NULL,
  required_nodes jsonb NOT NULL DEFAULT '[]'::jsonb,
  forbidden_nodes jsonb NOT NULL DEFAULT '[]'::jsonb,
  expected_outcome text NOT NULL CHECK (char_length(expected_outcome) BETWEEN 1 AND 64),
  max_steps integer NOT NULL DEFAULT 10 CHECK (max_steps BETWEEN 1 AND 30),
  is_preset boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS evalgraph_cases_workspace_created_idx
  ON public.evalgraph_cases (workspace_id, created_at ASC);

CREATE TABLE IF NOT EXISTS public.evalgraph_runs (
  run_id text PRIMARY KEY CHECK (run_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  workspace_id text NOT NULL CHECK (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  base_version_id text NOT NULL,
  cand_version_id text NOT NULL,
  base_label text NOT NULL DEFAULT '',
  cand_label text NOT NULL DEFAULT '',
  verdict text NOT NULL CHECK (verdict IN ('SHIP', 'WARN', 'BLOCK')),
  summary_metrics jsonb NOT NULL,
  gate_reasons jsonb NOT NULL DEFAULT '[]'::jsonb,
  case_diffs jsonb NOT NULL DEFAULT '[]'::jsonb,
  junit_xml text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.evalgraph_runs
  ADD COLUMN IF NOT EXISTS base_label text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS cand_label text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS evalgraph_runs_workspace_created_idx
  ON public.evalgraph_runs (workspace_id, created_at DESC);

CREATE INDEX IF NOT EXISTS evalgraph_runs_workspace_verdict_idx
  ON public.evalgraph_runs (workspace_id, verdict, created_at DESC);

CREATE TABLE IF NOT EXISTS public.evalgraph_rate_limits (
  bucket_key text PRIMARY KEY CHECK (bucket_key ~ '^evalgraph:[a-zA-Z0-9:._-]{1,118}$'),
  window_start timestamptz NOT NULL DEFAULT now(),
  hit_count integer NOT NULL DEFAULT 0 CHECK (hit_count >= 0),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- Enable Row Level Security on every evalgraph table.
ALTER TABLE public.evalgraph_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evalgraph_cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evalgraph_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evalgraph_rate_limits ENABLE ROW LEVEL SECURITY;

-- Additive, idempotent RLS policies scoped strictly to valid evalgraph identifiers.
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_versions' AND policyname = 'evalgraph_versions_select_policy'
  ) THEN
    CREATE POLICY evalgraph_versions_select_policy ON public.evalgraph_versions
      FOR SELECT TO anon, authenticated
      USING (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_versions' AND policyname = 'evalgraph_versions_insert_policy'
  ) THEN
    CREATE POLICY evalgraph_versions_insert_policy ON public.evalgraph_versions
      FOR INSERT TO anon, authenticated
      WITH CHECK (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$' AND version_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_versions' AND policyname = 'evalgraph_versions_update_policy'
  ) THEN
    CREATE POLICY evalgraph_versions_update_policy ON public.evalgraph_versions
      FOR UPDATE TO anon, authenticated
      USING (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$' AND is_preset = false)
      WITH CHECK (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$' AND is_preset = false);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_versions' AND policyname = 'evalgraph_versions_delete_policy'
  ) THEN
    CREATE POLICY evalgraph_versions_delete_policy ON public.evalgraph_versions
      FOR DELETE TO anon, authenticated
      USING (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$' AND is_preset = false);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_cases' AND policyname = 'evalgraph_cases_select_policy'
  ) THEN
    CREATE POLICY evalgraph_cases_select_policy ON public.evalgraph_cases
      FOR SELECT TO anon, authenticated
      USING (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_cases' AND policyname = 'evalgraph_cases_insert_policy'
  ) THEN
    CREATE POLICY evalgraph_cases_insert_policy ON public.evalgraph_cases
      FOR INSERT TO anon, authenticated
      WITH CHECK (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$' AND case_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_cases' AND policyname = 'evalgraph_cases_delete_policy'
  ) THEN
    CREATE POLICY evalgraph_cases_delete_policy ON public.evalgraph_cases
      FOR DELETE TO anon, authenticated
      USING (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$' AND is_preset = false);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_runs' AND policyname = 'evalgraph_runs_select_policy'
  ) THEN
    CREATE POLICY evalgraph_runs_select_policy ON public.evalgraph_runs
      FOR SELECT TO anon, authenticated
      USING (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_runs' AND policyname = 'evalgraph_runs_insert_policy'
  ) THEN
    CREATE POLICY evalgraph_runs_insert_policy ON public.evalgraph_runs
      FOR INSERT TO anon, authenticated
      WITH CHECK (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$' AND run_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_runs' AND policyname = 'evalgraph_runs_delete_policy'
  ) THEN
    CREATE POLICY evalgraph_runs_delete_policy ON public.evalgraph_runs
      FOR DELETE TO anon, authenticated
      USING (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_rate_limits' AND policyname = 'evalgraph_rate_limits_select_policy'
  ) THEN
    CREATE POLICY evalgraph_rate_limits_select_policy ON public.evalgraph_rate_limits
      FOR SELECT TO anon, authenticated
      USING (bucket_key ~ '^evalgraph:[a-zA-Z0-9:._-]{1,118}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_rate_limits' AND policyname = 'evalgraph_rate_limits_insert_policy'
  ) THEN
    CREATE POLICY evalgraph_rate_limits_insert_policy ON public.evalgraph_rate_limits
      FOR INSERT TO anon, authenticated
      WITH CHECK (bucket_key ~ '^evalgraph:[a-zA-Z0-9:._-]{1,118}$');
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'evalgraph_rate_limits' AND policyname = 'evalgraph_rate_limits_update_policy'
  ) THEN
    CREATE POLICY evalgraph_rate_limits_update_policy ON public.evalgraph_rate_limits
      FOR UPDATE TO anon, authenticated
      USING (bucket_key ~ '^evalgraph:[a-zA-Z0-9:._-]{1,118}$')
      WITH CHECK (bucket_key ~ '^evalgraph:[a-zA-Z0-9:._-]{1,118}$');
  END IF;
END $$;

-- SECURITY INVOKER rate-limit function (no elevated privileges, explicit search_path).
CREATE OR REPLACE FUNCTION public.evalgraph_consume_rate_limit(
  p_bucket text,
  p_max_hits integer,
  p_window_seconds integer
)
RETURNS TABLE (allowed boolean, remaining integer, reset_in_seconds integer)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  v_now timestamptz := now();
  v_window interval;
  v_row public.evalgraph_rate_limits%ROWTYPE;
BEGIN
  IF p_bucket IS NULL OR p_bucket !~ '^evalgraph:[a-zA-Z0-9:._-]{1,118}$' THEN
    RAISE EXCEPTION 'Invalid rate-limit bucket key';
  END IF;
  IF p_max_hits < 1 OR p_max_hits > 10000 THEN
    RAISE EXCEPTION 'p_max_hits out of bounds';
  END IF;
  IF p_window_seconds < 1 OR p_window_seconds > 86400 THEN
    RAISE EXCEPTION 'p_window_seconds out of bounds';
  END IF;

  v_window := make_interval(secs => p_window_seconds);

  INSERT INTO public.evalgraph_rate_limits (bucket_key, window_start, hit_count, updated_at)
  VALUES (p_bucket, v_now, 1, v_now)
  ON CONFLICT (bucket_key) DO UPDATE
  SET
    window_start = CASE
      WHEN public.evalgraph_rate_limits.window_start + v_window <= v_now THEN v_now
      ELSE public.evalgraph_rate_limits.window_start
    END,
    hit_count = CASE
      WHEN public.evalgraph_rate_limits.window_start + v_window <= v_now THEN 1
      ELSE public.evalgraph_rate_limits.hit_count + 1
    END,
    updated_at = v_now
  RETURNING * INTO v_row;

  allowed := v_row.hit_count <= p_max_hits;
  remaining := GREATEST(0, p_max_hits - v_row.hit_count);
  reset_in_seconds := GREATEST(
    0,
    CEIL(EXTRACT(EPOCH FROM ((v_row.window_start + v_window) - v_now)))::integer
  );
  RETURN NEXT;
END;
$$;

GRANT EXECUTE ON FUNCTION public.evalgraph_consume_rate_limit(text, integer, integer) TO anon, authenticated;
