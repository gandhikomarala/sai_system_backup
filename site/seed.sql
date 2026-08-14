-- Seed Data for LIONIX HRMS

-- Sample Announcements
INSERT INTO announcements (title, content, priority, created_at) VALUES
('Welcome to LIONIX HRMS', 'We are excited to launch our new HR management system. All employees are requested to update their profiles.', 'high', NOW() - INTERVAL '1 day'),
('Q3 Townhall Meeting', 'Quarterly townhall meeting scheduled for August 15th at 10 AM in the main auditorium.', 'high', NOW() - INTERVAL '3 days'),
('New Leave Policy', 'Please review the updated leave policy document in the announcements section.', 'medium', NOW() - INTERVAL '7 days'),
('Team Outing Registration', 'Annual team outing registration is now open. Please confirm your participation by August 20th.', 'medium', NOW() - INTERVAL '14 days'),
('IT Maintenance Notice', 'Server maintenance will be performed on Saturday, August 5th from 2 AM to 6 AM.', 'low', NOW() - INTERVAL '2 days');

-- Sample Projects (for user IDs 1-4 that already exist)
INSERT INTO projects (name, description, lead_id, client_id, deadline, status, progress) VALUES
('Project Alpha', 'Next-generation customer portal with real-time analytics dashboard', 1, 4, '2026-09-15', 'in_progress', 45),
('Client Portal', 'Secure client communication and document sharing platform', 1, 4, '2026-08-30', 'at_risk', 30),
('Internal Tools Suite', 'HRMS integration with payroll and attendance modules', 1, NULL, '2026-10-01', 'planning', 10),
('Mobile App v2', 'Cross-platform mobile application for field employees', 1, NULL, '2026-11-01', 'planning', 5);

-- Sample Tasks
INSERT INTO tasks (project_id, title, description, assigned_to, due_date, priority, status) VALUES
(1, 'Design database schema', 'Design and review the database architecture for the customer portal', 1, '2026-08-10', 'high', 'completed'),
(1, 'Implement REST API', 'Build RESTful API endpoints for user management module', 1, '2026-08-20', 'high', 'in_progress'),
(1, 'Frontend integration', 'Connect React frontend with the backend API', 1, '2026-09-01', 'medium', 'pending'),
(1, 'QA Testing', 'Comprehensive testing of all modules', 1, '2026-09-10', 'medium', 'pending'),
(2, 'Client onboarding flow', 'Design seamless client onboarding experience', 1, '2026-08-15', 'high', 'in_progress'),
(2, 'Document upload system', 'Implement secure document upload with encryption', 1, '2026-08-25', 'medium', 'pending'),
(3, 'Payroll integration', 'Connect HRMS with payroll processing system', 1, '2026-09-15', 'high', 'pending');

-- Sample Payroll Records
INSERT INTO payroll (employee_id, month, year, basic_pay, allowances, deductions, net_pay, status) VALUES
(1, 7, 2026, 50000, 10000, 5000, 55000, 'paid'),
(2, 7, 2026, 45000, 8000, 4000, 49000, 'paid');

-- Sample Meetings
INSERT INTO meetings (title, with_person, date, time, status, user_id) VALUES
('Sprint Planning', 'Development Team', '2026-08-05', '10:00', 'confirmed', 1),
('Client Review', 'Client Team', '2026-08-12', '14:00', 'scheduled', 1),
('One-on-One', 'Manager', '2026-08-15', '11:00', 'confirmed', 1),
('Quarterly Review', 'CEO, PM', '2026-08-20', '10:00', 'tentative', 1);

-- Sample Support Tickets
INSERT INTO support_tickets (ticket_no, user_id, category, subject, description, priority, status)
SELECT * FROM (VALUES
  ('TKT0001', 1, 'IT', 'Email not syncing', 'My work email is not syncing since yesterday afternoon.', 'high', 'open'),
  ('TKT0002', 1, 'HR', 'Benefits question', 'I have a question about the new health insurance policy.', 'medium', 'in_progress'),
  ('TKT0003', 2, 'Payroll', 'Salary discrepancy', 'There seems to be a discrepancy in this month''s salary.', 'high', 'open')
) AS v(ticket_no, user_id, category, subject, description, priority, status)
WHERE NOT EXISTS (SELECT 1 FROM support_tickets WHERE ticket_no = v.ticket_no);

-- Sample Calendar Events
INSERT INTO calendar (user_id, title, description, event_date, event_time, type) VALUES
(1, 'Project Alpha Kickoff', 'Initial meeting to kick off Project Alpha development', '2026-08-05', '10:00', 'meeting'),
(1, 'Sprint Review', 'Review sprint deliverables with the team', '2026-08-12', '14:00', 'meeting'),
(1, 'Q3 Townhall', 'Company-wide quarterly townhall meeting', '2026-08-15', '10:00', 'event'),
(1, 'Team Outing', 'Annual team building outing', '2026-08-25', '08:00', 'event'),
(1, 'Project Deadline', 'Project Alpha Phase 1 deadline', '2026-09-15', '17:00', 'deadline');

-- Sample Recruitment
INSERT INTO recruitment (position, department, openings, applicants, shortlisted, status) VALUES
('Senior Software Engineer', 'Engineering', 3, 12, 5, 'open'),
('HR Business Partner', 'Human Resources', 1, 8, 3, 'in_progress'),
('Product Designer', 'Design', 2, 15, 6, 'open'),
('Marketing Manager', 'Marketing', 1, 10, 4, 'closed');

-- Sample Assessments
INSERT INTO assessments (title, employee_id, type, score, feedback, reviewer_id, date, status) VALUES
('Q2 Performance Review', 1, 'quarterly', 85, 'Excellent performance this quarter. Exceeded all targets.', 3, '2026-07-15', 'completed'),
('Skill Assessment - React', 1, 'skill', 78, 'Good React fundamentals. Needs improvement in state management.', 3, '2026-06-20', 'completed'),
('Annual Performance', 2, 'annual', 72, 'Satisfactory performance. Areas for improvement identified.', 3, '2026-07-01', 'reviewed');
