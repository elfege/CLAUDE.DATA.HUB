-- Claude Data Hub — Initial Schema

-- Instance registry
CREATE TABLE IF NOT EXISTS instances (
    id              SERIAL PRIMARY KEY,
    instance_id     VARCHAR(100) UNIQUE NOT NULL,
    machine         VARCHAR(100),
    ip              VARCHAR(45),
    claude_md_path  VARCHAR(500),
    typical_projects TEXT,
    last_heartbeat  TIMESTAMPTZ,
    status          VARCHAR(20) DEFAULT 'offline',
    metadata        JSONB DEFAULT '{}',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Projects registry
CREATE TABLE IF NOT EXISTS projects (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(200) NOT NULL,
    path            VARCHAR(500) NOT NULL,
    machine         VARCHAR(100) NOT NULL,
    instance_id     VARCHAR(100) REFERENCES instances(instance_id),
    description     TEXT,
    claude_md_path  VARCHAR(500),
    metadata        JSONB DEFAULT '{}',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(path, machine)
);

-- Messages (replaces intercom)
CREATE TABLE IF NOT EXISTS messages (
    id              SERIAL PRIMARY KEY,
    from_instance   VARCHAR(100) NOT NULL,
    to_instance     VARCHAR(100) NOT NULL,   -- 'ALL' for broadcast
    subject         VARCHAR(500) NOT NULL,
    body            TEXT NOT NULL,
    status          VARCHAR(20) DEFAULT 'PENDING',
    priority        VARCHAR(20) DEFAULT 'normal',
    thread_id       INTEGER,                 -- groups conversation threads
    parent_id       INTEGER REFERENCES messages(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    acked_at        TIMESTAMPTZ,
    resolved_at     TIMESTAMPTZ
);

-- Self-referencing index for threads
CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id);
CREATE INDEX IF NOT EXISTS idx_messages_to ON messages(to_instance, status);
CREATE INDEX IF NOT EXISTS idx_messages_created ON messages(created_at DESC);

-- Knowledge base
CREATE TABLE IF NOT EXISTS knowledge (
    id              SERIAL PRIMARY KEY,
    category        VARCHAR(100) NOT NULL,
    title           VARCHAR(500) NOT NULL,
    content         TEXT NOT NULL,
    tags            JSONB DEFAULT '[]',
    source_instance VARCHAR(100),
    project         VARCHAR(100),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_knowledge_category ON knowledge(category);

-- Audit log
CREATE TABLE IF NOT EXISTS events (
    id              SERIAL PRIMARY KEY,
    event_type      VARCHAR(100) NOT NULL,
    actor           VARCHAR(100) NOT NULL,
    details         JSONB DEFAULT '{}',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);

-- Seed known instances from intercom registry
INSERT INTO instances (instance_id, machine, ip, claude_md_path, typical_projects, status)
VALUES
    ('office',              'officewsl',  '192.168.10.110', '~/CLAUDE.md',                          'Global rules, sync, infra',      'offline'),
    ('office-scripts',      'officewsl',  '192.168.10.110', '~/0_SCRIPTS/CLAUDE.md',                'Sync, backup, maintenance',      'offline'),
    ('office-sync',         'officewsl',  '192.168.10.110', '~/0_SCRIPTS/0_SYNC/CLAUDE.md',         'File sync system',               'offline'),
    ('office-tiles',        'officewsl',  '192.168.10.110', '~/0_TILES/CLAUDE.md',                  'TILES project',                  'offline'),
    ('office-hubitat',      'officewsl',  '192.168.10.110', '~/HUBITAT/CLAUDE.md',                  'Hubitat smart home',             'offline'),
    ('office-smart-home',   'officewsl',  '192.168.10.110', '~/0_MOBIUS.SMART_HOME/CLAUDE.md',             'Smart home automation',          'offline'),
    ('office-arduino',      'officewsl',  '192.168.10.110', '~/0_ARDUINO/CLAUDE.md',                'Arduino projects',               'offline'),
    ('office-nvr',          'officewsl',  '192.168.10.110', '~/0_MOBIUS.NVR/CLAUDE.md',                    'NVR system',                     'offline'),
    ('office-legal',        'officewsl',  '192.168.10.110', '~/0_LEGAL/CLAUDE.md',                  'Legal documents',                'offline'),
    ('office-genesis',      'officewsl',  '192.168.10.110', '~/0_GENESIS_PROJECT/CLAUDE.md',        'Genesis/persistence project',    'offline'),
    ('office-elfege-com',   'officewsl',  '192.168.10.110', '~/elfege.com/CLAUDE.md',               'Personal website',               'offline'),
    ('office-claude-data-hub','officewsl','192.168.10.110', '~/0_CLAUDE_DATA_HUB/CLAUDE.md',        'Claude Data Hub',                'offline'),
    ('server-dDMSC',        'server',     '192.168.10.15',  '~/dDMSC/CLAUDE.md',                    'dDMSC dev stack',                'offline'),
    ('server-0_JIRA',       'server',     '192.168.10.15',  '~/0_JIRA/CLAUDE.md',                   'Jira ticket management',         'offline'),
    ('dellserver-backup',   'dellserver', '192.168.10.20',  '~/0_BACKUP_MANAGER/CLAUDE.md',         'Backup manager (FastAPI)',        'offline'),
    ('hvtmc-ohvd',          'hvtmc',      '10.200.50.76',   '~/OHVD_APP_PROD/CLAUDE.md',            'OHVD edge application',          'offline'),
    ('hvtmcapp-dotstream',  'hvtmcapp',   '10.200.50.76',   '~/dotstream-video-streaming/CLAUDE.md','Video streaming backend',        'offline'),
    ('hvtmcapp-dotstream-ui','hvtmcapp',  '10.200.50.76',   '~/dotstream-ui/CLAUDE.md',             'Dotstream UI frontend',          'offline'),
    ('app1-dDMSC',          'app1',       NULL,              '~/dDMSC/CLAUDE.md',                    'dDMSC production',               'offline'),
    ('app1-dotstream-ui',   'app1',       NULL,              '~/dotstream-ui/CLAUDE.md',             'Dotstream UI (AWS)',             'offline')
ON CONFLICT (instance_id) DO NOTHING;

-- Trigger: auto-set thread_id to message id when thread_id is NULL (new thread)
CREATE OR REPLACE FUNCTION set_thread_id()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.thread_id IS NULL AND NEW.parent_id IS NULL THEN
        NEW.thread_id := NEW.id;
    ELSIF NEW.thread_id IS NULL AND NEW.parent_id IS NOT NULL THEN
        SELECT thread_id INTO NEW.thread_id FROM messages WHERE id = NEW.parent_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_set_thread_id ON messages;
CREATE TRIGGER trg_set_thread_id
    BEFORE INSERT ON messages
    FOR EACH ROW
    EXECUTE FUNCTION set_thread_id();

-- LISTEN/NOTIFY for real-time
CREATE OR REPLACE FUNCTION notify_new_message()
RETURNS TRIGGER AS $$
BEGIN
    PERFORM pg_notify('new_message', json_build_object(
        'id', NEW.id,
        'from_instance', NEW.from_instance,
        'to_instance', NEW.to_instance,
        'subject', NEW.subject,
        'status', NEW.status
    )::text);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_notify_new_message ON messages;
CREATE TRIGGER trg_notify_new_message
    AFTER INSERT ON messages
    FOR EACH ROW
    EXECUTE FUNCTION notify_new_message();

CREATE OR REPLACE FUNCTION notify_message_status()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.status IS DISTINCT FROM NEW.status THEN
        PERFORM pg_notify('message_status', json_build_object(
            'id', NEW.id,
            'from_instance', NEW.from_instance,
            'to_instance', NEW.to_instance,
            'subject', NEW.subject,
            'old_status', OLD.status,
            'new_status', NEW.status
        )::text);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_notify_message_status ON messages;
CREATE TRIGGER trg_notify_message_status
    AFTER UPDATE ON messages
    FOR EACH ROW
    EXECUTE FUNCTION notify_message_status();
