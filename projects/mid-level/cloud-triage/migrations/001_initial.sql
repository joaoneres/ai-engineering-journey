-- The nine tables approved on 2026-12-15, with columns adjusted for the code:
-- requests keeps the answer fields, the error code and the processing attempts;
-- inferences.request_id is optional so document indexing costs are recorded too.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE prompts (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (name, version)
);

CREATE TABLE documents (
    id uuid PRIMARY KEY,
    doc_type text NOT NULL CHECK (doc_type IN ('pickup_rules', 'delivery_policy', 'incident_types', 'operational_instructions')),
    title text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (doc_type, version)
);

CREATE TABLE document_chunks (
    id uuid PRIMARY KEY,
    document_id uuid NOT NULL REFERENCES documents (id),
    position integer NOT NULL,
    content text NOT NULL,
    embedding vector(1536) NOT NULL,
    embedding_model text NOT NULL,
    UNIQUE (document_id, position)
);
CREATE INDEX ix_document_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops);

CREATE TABLE requests (
    id uuid PRIMARY KEY,
    sender_type text NOT NULL CHECK (sender_type IN ('customer', 'operator', 'partner')),
    message text NOT NULL,
    request_type text CHECK (request_type IN ('pickup', 'delivery', 'incident', 'other')),
    order_id text,
    city text,
    date date,
    urgency text CHECK (urgency IN ('low', 'medium', 'high')),
    answer_summary text,
    suggested_action text,
    needs_human boolean,
    error_code text,
    status text NOT NULL CHECK (status IN ('received', 'processing', 'done', 'error')),
    answered_from_cache boolean NOT NULL DEFAULT false,
    processing_attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);
CREATE INDEX ix_requests_status_updated_at ON requests (status, updated_at);

CREATE TABLE inferences (
    id uuid PRIMARY KEY,
    request_id uuid REFERENCES requests (id),
    prompt_id uuid REFERENCES prompts (id),
    step text NOT NULL CHECK (step IN ('classify', 'embed_query', 'answer', 'embed_documents')),
    attempt integer NOT NULL,
    model text NOT NULL,
    input_messages jsonb NOT NULL DEFAULT '[]',
    response jsonb,
    output_validation_retries integer NOT NULL DEFAULT 0,
    input_tokens integer NOT NULL DEFAULT 0,
    cached_input_tokens integer NOT NULL DEFAULT 0,
    output_tokens integer NOT NULL DEFAULT 0,
    latency_ms integer NOT NULL DEFAULT 0,
    estimated_cost numeric(14, 8),
    status text NOT NULL CHECK (status IN ('succeeded', 'failed')),
    error text,
    created_at timestamptz NOT NULL
);
CREATE INDEX ix_inferences_request_id ON inferences (request_id);
CREATE INDEX ix_inferences_created_at ON inferences (created_at);

CREATE TABLE inference_sources (
    inference_id uuid NOT NULL REFERENCES inferences (id),
    chunk_id uuid NOT NULL REFERENCES document_chunks (id),
    similarity real NOT NULL,
    PRIMARY KEY (inference_id, chunk_id)
);

CREATE TABLE webhook_deliveries (
    id uuid PRIMARY KEY,
    request_id uuid NOT NULL REFERENCES requests (id),
    target_url text NOT NULL,
    status text NOT NULL CHECK (status IN ('pending', 'succeeded', 'failed', 'exhausted')),
    attempt_count integer NOT NULL DEFAULT 0,
    manual_retry_count integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL,
    next_attempt_at timestamptz NOT NULL,
    last_attempt_at timestamptz,
    last_http_status integer,
    last_error text,
    delivered_at timestamptz,
    created_at timestamptz NOT NULL
);
CREATE INDEX ix_webhook_deliveries_request_id ON webhook_deliveries (request_id);
CREATE INDEX ix_webhook_deliveries_pending ON webhook_deliveries (next_attempt_at) WHERE status = 'pending';

CREATE TABLE webhook_attempts (
    id uuid PRIMARY KEY,
    delivery_id uuid NOT NULL REFERENCES webhook_deliveries (id),
    attempt_number integer NOT NULL,
    triggered_by text NOT NULL CHECK (triggered_by IN ('auto', 'manual')),
    http_status integer,
    error text,
    duration_ms integer NOT NULL,
    attempted_at timestamptz NOT NULL
);
CREATE INDEX ix_webhook_attempts_delivery_id ON webhook_attempts (delivery_id);

CREATE TABLE request_events (
    id uuid PRIMARY KEY,
    request_id uuid NOT NULL REFERENCES requests (id),
    event_type text NOT NULL CHECK (event_type IN (
        'received', 'queued', 'processing_started', 'inference_completed',
        'answer_served_from_cache', 'done', 'error', 'webhook_queued',
        'webhook_delivered', 'webhook_failed', 'webhook_exhausted', 'webhook_retry_requested'
    )),
    actor text NOT NULL CHECK (actor IN ('api', 'worker')),
    details jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL
);
CREATE INDEX ix_request_events_request_id ON request_events (request_id, created_at);

-- Audit tables are append-only: no update, no delete.
CREATE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
END;
$$;

CREATE TRIGGER inferences_append_only BEFORE UPDATE OR DELETE ON inferences
    FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER inference_sources_append_only BEFORE UPDATE OR DELETE ON inference_sources
    FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER webhook_attempts_append_only BEFORE UPDATE OR DELETE ON webhook_attempts
    FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER request_events_append_only BEFORE UPDATE OR DELETE ON request_events
    FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER prompts_append_only BEFORE UPDATE OR DELETE ON prompts
    FOR EACH ROW EXECUTE FUNCTION forbid_change();
