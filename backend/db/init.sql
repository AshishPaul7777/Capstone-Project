CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS chatbot_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id VARCHAR(255),
    query_id VARCHAR(255),
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    intent VARCHAR(255),
    resolved BOOLEAN DEFAULT FALSE,
    response_time_ms INTEGER,
    user_message TEXT,
    bot_response TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_chatbot_events_query_id ON chatbot_events(query_id);
CREATE INDEX IF NOT EXISTS idx_chatbot_events_session ON chatbot_events(session_id);
CREATE INDEX IF NOT EXISTS idx_chatbot_events_ts ON chatbot_events(timestamp DESC);

CREATE TABLE IF NOT EXISTS ragas_scores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id VARCHAR(255),
    faithfulness FLOAT,
    answer_relevance FLOAT,
    context_precision FLOAT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ragas_query ON ragas_scores(query_id);

CREATE TABLE IF NOT EXISTS anomaly_alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    z_score FLOAT,
    alert_type VARCHAR(100),
    description TEXT,
    resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_anomaly_ts ON anomaly_alerts(timestamp DESC);

CREATE TABLE IF NOT EXISTS feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id VARCHAR(255),
    session_id VARCHAR(255),
    rating INTEGER CHECK (rating IN (-1, 1)),
    comment TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ab_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id VARCHAR(255),
    variant VARCHAR(1) CHECK (variant IN ('A', 'B')),
    faithfulness_score FLOAT,
    user_rating INTEGER,
    winner VARCHAR(8),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(500),
    content TEXT,
    format VARCHAR(10),
    minio_path VARCHAR(1000),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id VARCHAR(255) PRIMARY KEY,
    title VARCHAR(255),
    user_id VARCHAR(255) DEFAULT 'anonymous',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    last_message_at TIMESTAMPTZ DEFAULT NOW(),
    message_count INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_user ON chat_sessions(user_id, last_message_at DESC);

CREATE TABLE IF NOT EXISTS prompt_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255),
    version_tag VARCHAR(50),
    template TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
