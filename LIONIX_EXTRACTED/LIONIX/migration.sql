ALTER TABLE employees ADD COLUMN IF NOT EXISTS date_of_birth DATE;
ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMP;
ALTER TABLE tasks ADD COLUMN IF NOT EXISTS priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('low','medium','high','urgent'));
ALTER TABLE tasks DROP CONSTRAINT IF EXISTS tasks_status_check;
ALTER TABLE tasks ADD CONSTRAINT tasks_status_check CHECK (status IN ('todo','in_progress','done','pending','review','completed'));
ALTER TABLE tasks ALTER COLUMN status SET DEFAULT 'todo';
ALTER TABLE assessments ADD COLUMN IF NOT EXISTS feedback TEXT;
ALTER TABLE projects ADD COLUMN IF NOT EXISTS progress INTEGER DEFAULT 0 CHECK (progress BETWEEN 0 AND 100);

CREATE TABLE IF NOT EXISTS calendar (
  id SERIAL PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  title VARCHAR(255) NOT NULL,
  description TEXT,
  event_date DATE NOT NULL,
  event_time TIME,
  type VARCHAR(50) DEFAULT 'event' CHECK (type IN ('event','meeting','deadline','holiday','birthday')),
  created_at TIMESTAMP DEFAULT NOW()
);
