CREATE TYPE covey_quadrant AS ENUM (
    'Q1_URGENT_IMPORTANT',
    'Q2_IMPORTANT_NOT_URGENT',
    'Q3_URGENT_NOT_IMPORTANT',
    'Q4_NOT_URGENT_NOT_IMPORTANT'
);

CREATE TYPE task_type AS ENUM (
    'bill_payment',
    'assignment',
    'meeting',
    'general_todo'
);

CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(255) PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255) REFERENCES users(id),
    title VARCHAR(255) NOT NULL,
    description TEXT,
    type task_type DEFAULT 'general_todo',
    quadrant covey_quadrant,
    is_completed BOOLEAN DEFAULT FALSE,
    start_time TIMESTAMP NULL,
    due_date TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tasks_user_id ON tasks(user_id);
CREATE INDEX IF NOT EXISTS idx_tasks_due_date ON tasks(due_date);
CREATE INDEX IF NOT EXISTS idx_tasks_start_time ON tasks(start_time);
