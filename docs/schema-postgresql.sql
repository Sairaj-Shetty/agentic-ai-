BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> b358b3262e1f

CREATE TABLE sessions (
    id VARCHAR(36) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE TABLE tasks (
    id VARCHAR(36) NOT NULL, 
    parent_id VARCHAR(36), 
    session_id VARCHAR(36) NOT NULL, 
    question TEXT NOT NULL, 
    mode VARCHAR(20) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    state JSON NOT NULL, 
    error TEXT, 
    PRIMARY KEY (id), 
    FOREIGN KEY(parent_id) REFERENCES tasks (id), 
    FOREIGN KEY(session_id) REFERENCES sessions (id)
);

CREATE INDEX ix_tasks_created_at ON tasks (created_at);

CREATE INDEX ix_tasks_session_id ON tasks (session_id);

CREATE INDEX ix_tasks_status ON tasks (status);

CREATE TABLE events (
    id VARCHAR(80) NOT NULL, 
    task_id VARCHAR(36) NOT NULL, 
    data JSON NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(task_id) REFERENCES tasks (id)
);

CREATE INDEX ix_events_task_id ON events (task_id);

CREATE TABLE findings (
    id VARCHAR(80) NOT NULL, 
    task_id VARCHAR(36) NOT NULL, 
    data JSON NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(task_id) REFERENCES tasks (id)
);

CREATE INDEX ix_findings_task_id ON findings (task_id);

CREATE TABLE reports (
    task_id VARCHAR(36) NOT NULL, 
    markdown TEXT NOT NULL, 
    metrics JSON NOT NULL, 
    PRIMARY KEY (task_id), 
    FOREIGN KEY(task_id) REFERENCES tasks (id)
);

CREATE TABLE sources (
    id VARCHAR(80) NOT NULL, 
    task_id VARCHAR(36) NOT NULL, 
    url TEXT NOT NULL, 
    data JSON NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(task_id) REFERENCES tasks (id)
);

CREATE INDEX ix_sources_task_id ON sources (task_id);

CREATE UNIQUE INDEX ix_sources_task_url ON sources (task_id, url);

CREATE TABLE subtasks (
    id VARCHAR(80) NOT NULL, 
    task_id VARCHAR(36) NOT NULL, 
    description TEXT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(task_id) REFERENCES tasks (id)
);

CREATE INDEX ix_subtasks_task_id ON subtasks (task_id);

INSERT INTO alembic_version (version_num) VALUES ('b358b3262e1f') RETURNING alembic_version.version_num;

COMMIT;

