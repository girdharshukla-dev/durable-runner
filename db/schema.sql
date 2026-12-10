CREATE TABLE workflows (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT        NOT NULL,
    input       JSONB       NOT NULL,
    status      TEXT        NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    result      JSONB,
    error       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),

    CHECK (status <> 'failed' OR error IS NOT NULL)
);

CREATE TABLE steps (
    workflow_id UUID        NOT NULL REFERENCES workflows (id) ON DELETE CASCADE,
    seq         INTEGER     NOT NULL CHECK (seq >= 0),
    name        TEXT        NOT NULL,
    output      JSONB       NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (workflow_id, seq)
);