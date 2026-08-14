-- LIONIX HRMS Database Schema

CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY,
  name VARCHAR(255) NOT NULL,
  email VARCHAR(255) UNIQUE NOT NULL,
  password VARCHAR(255) NOT NULL,
  role VARCHAR(50) NOT NULL CHECK (role IN ('employee','admin','hr_support','project_manager','client','team_leader','hr_manager','business_dev')),
  department VARCHAR(100),
  phone VARCHAR(20),
  avatar VARCHAR(10),
  client_code VARCHAR(20) UNIQUE,
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS employees (
  id SERIAL PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  employee_code VARCHAR(50) UNIQUE NOT NULL,
  designation VARCHAR(100),
  joining_date DATE,
  date_of_birth DATE,
  salary NUMERIC(12,2),
  status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active','inactive','probation','on_leave')),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS attendance (
  id SERIAL PRIMARY KEY,
  employee_id INTEGER REFERENCES employees(id) ON DELETE CASCADE,
  date DATE NOT NULL DEFAULT CURRENT_DATE,
  check_in TIME,
  check_out TIME,
  status VARCHAR(20) DEFAULT 'present' CHECK (status IN ('present','absent','half_day','leave')),
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(employee_id, date)
);

CREATE TABLE IF NOT EXISTS leave_requests (
  id SERIAL PRIMARY KEY,
  employee_id INTEGER REFERENCES employees(id) ON DELETE CASCADE,
  leave_type VARCHAR(50) NOT NULL CHECK (leave_type IN ('sick','vacation','personal','medical','other')),
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  reason TEXT,
  status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected','reviewed')),
  approved_by INTEGER REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS announcements (
  id SERIAL PRIMARY KEY,
  title VARCHAR(255) NOT NULL,
  content TEXT NOT NULL,
  priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('high','medium','low','info')),
  created_by INTEGER REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS projects (
  id SERIAL PRIMARY KEY,
  name VARCHAR(255) NOT NULL,
  description TEXT,
  client_id INTEGER REFERENCES users(id),
  lead_id INTEGER REFERENCES users(id),
  start_date DATE,
  deadline DATE,
  budget NUMERIC(12,2),
  status VARCHAR(20) DEFAULT 'planning' CHECK (status IN ('planning','in_progress','on_track','at_risk','completed')),
  progress INTEGER DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tasks (
  id SERIAL PRIMARY KEY,
  project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
  title VARCHAR(255) NOT NULL,
  description TEXT,
  assigned_to INTEGER REFERENCES users(id),
  due_date DATE,
  status VARCHAR(20) DEFAULT 'todo' CHECK (status IN ('todo','in_progress','done','pending','review','completed')),
  priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('low','medium','high','urgent')),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS support_tickets (
  id SERIAL PRIMARY KEY,
  ticket_no VARCHAR(20) UNIQUE NOT NULL,
  user_id INTEGER REFERENCES users(id),
  category VARCHAR(100),
  subject VARCHAR(255),
  description TEXT,
  priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('low','medium','high','urgent')),
  status VARCHAR(20) DEFAULT 'open' CHECK (status IN ('open','in_progress','pending','closed')),
  assigned_to INTEGER REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meetings (
  id SERIAL PRIMARY KEY,
  title VARCHAR(255) NOT NULL,
  with_person VARCHAR(255),
  date DATE NOT NULL,
  time TIME NOT NULL,
  status VARCHAR(20) DEFAULT 'scheduled' CHECK (status IN ('scheduled','confirmed','tentative','scheduling','completed')),
  meeting_link VARCHAR(500),
  user_id INTEGER REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS payroll (
  id SERIAL PRIMARY KEY,
  employee_id INTEGER REFERENCES employees(id) ON DELETE CASCADE,
  month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
  year INTEGER NOT NULL,
  basic_pay NUMERIC(12,2),
  allowances NUMERIC(12,2),
  deductions NUMERIC(12,2),
  net_pay NUMERIC(12,2),
  status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending','processed','paid')),
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(employee_id, month, year)
);

CREATE TABLE IF NOT EXISTS recruitment (
  id SERIAL PRIMARY KEY,
  position VARCHAR(255) NOT NULL,
  department VARCHAR(100),
  openings INTEGER DEFAULT 1,
  applicants INTEGER DEFAULT 0,
  shortlisted INTEGER DEFAULT 0,
  status VARCHAR(20) DEFAULT 'open' CHECK (status IN ('open','in_progress','closed','on_hold')),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS assessments (
  id SERIAL PRIMARY KEY,
  title VARCHAR(255) NOT NULL,
  employee_id INTEGER REFERENCES employees(id),
  type VARCHAR(50) CHECK (type IN ('performance','skill','quarterly','annual')),
  score NUMERIC(5,2),
  feedback TEXT,
  reviewer_id INTEGER REFERENCES users(id),
  date DATE DEFAULT CURRENT_DATE,
  status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending','completed','reviewed')),
  created_at TIMESTAMP DEFAULT NOW()
);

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

CREATE TABLE IF NOT EXISTS daily_reports (
  id SERIAL PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  report_date DATE NOT NULL DEFAULT CURRENT_DATE,
  title VARCHAR(255),
  work_done TEXT NOT NULL,
  submitted_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
  id SERIAL PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  user_name VARCHAR(255),
  action VARCHAR(50) NOT NULL,
  entity VARCHAR(50),
  entity_id VARCHAR(50),
  detail TEXT,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
  id SERIAL PRIMARY KEY,
  sender_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  recipient_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  content TEXT NOT NULL,
  read_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meeting_shares (
  id SERIAL PRIMARY KEY,
  meeting_id INTEGER REFERENCES meetings(id) ON DELETE CASCADE,
  shared_by INTEGER REFERENCES users(id) ON DELETE CASCADE,
  shared_to INTEGER REFERENCES users(id) ON DELETE CASCADE,
  share_group VARCHAR(50),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS offer_letters (
  id SERIAL PRIMARY KEY,
  employee_id INTEGER REFERENCES employees(id) ON DELETE CASCADE,
  position VARCHAR(255),
  salary NUMERIC(12,2),
  join_date DATE,
  content TEXT,
  status VARCHAR(20) DEFAULT 'sent' CHECK (status IN ('sent','accepted','rejected')),
  created_by INTEGER REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS groups (
  id SERIAL PRIMARY KEY,
  name VARCHAR(60) NOT NULL,
  created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS group_members (
  id SERIAL PRIMARY KEY,
  group_id INTEGER REFERENCES groups(id) ON DELETE CASCADE,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  added_by INTEGER REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(group_id, user_id)
);

CREATE TABLE IF NOT EXISTS blogs (
  id SERIAL PRIMARY KEY,
  title VARCHAR(255) NOT NULL,
  excerpt VARCHAR(500),
  content TEXT NOT NULL,
  author_id INTEGER REFERENCES users(id),
  published BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

ALTER TABLE blogs ADD COLUMN IF NOT EXISTS image_url VARCHAR(500);

-- ─── Feature migrations (idempotent) ───

-- Project attachments
ALTER TABLE projects ADD COLUMN IF NOT EXISTS attachment_url VARCHAR(500);

-- Reports workflow (approval/routing)
ALTER TABLE daily_reports ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'submitted';
ALTER TABLE daily_reports ADD COLUMN IF NOT EXISTS approved_by INTEGER;
ALTER TABLE daily_reports ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMP;
ALTER TABLE daily_reports ADD COLUMN IF NOT EXISTS work_plan TEXT;

-- Announcements audience (internal / clients / all)
ALTER TABLE announcements ADD COLUMN IF NOT EXISTS audience VARCHAR(20) DEFAULT 'internal';

-- Support tickets: department, project link, multi-assign
ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS department VARCHAR(100);
ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS project_id INTEGER;
CREATE TABLE IF NOT EXISTS ticket_assignees (
  id SERIAL PRIMARY KEY,
  ticket_id INTEGER REFERENCES support_tickets(id) ON DELETE CASCADE,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  assigned_by INTEGER REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(ticket_id, user_id)
);

-- In-app notifications (daily digests, alerts)
CREATE TABLE IF NOT EXISTS notifications (
  id SERIAL PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  title VARCHAR(255) NOT NULL,
  body TEXT,
  link VARCHAR(255),
  read_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT NOW()
);

-- Career portal: applications, assessments, interviews
CREATE TABLE IF NOT EXISTS applications (
  id SERIAL PRIMARY KEY,
  applicant_name VARCHAR(255) NOT NULL,
  email VARCHAR(255) NOT NULL,
  phone VARCHAR(20),
  position VARCHAR(255) NOT NULL,
  resume_path VARCHAR(500),
  status VARCHAR(30) DEFAULT 'applied',
  assessment_token VARCHAR(100) UNIQUE,
  assessment_score NUMERIC(5,2),
  assessment_status VARCHAR(20) DEFAULT 'pending',
  assessment_started_at TIMESTAMP,
  assessment_completed_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS interview_slots (
  id SERIAL PRIMARY KEY,
  panel_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  slot_date DATE NOT NULL,
  slot_time TIME NOT NULL,
  max_candidates INTEGER DEFAULT 5,
  meet_link VARCHAR(500),
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(panel_id, slot_date, slot_time)
);

CREATE TABLE IF NOT EXISTS interviews (
  id SERIAL PRIMARY KEY,
  application_id INTEGER REFERENCES applications(id) ON DELETE CASCADE,
  slot_id INTEGER REFERENCES interview_slots(id),
  panel_id INTEGER REFERENCES users(id),
  interview_token VARCHAR(100) UNIQUE,
  interview_link VARCHAR(500),
  status VARCHAR(20) DEFAULT 'scheduled',
  created_at TIMESTAMP DEFAULT NOW()
);
