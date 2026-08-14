require('dotenv').config();
const { Pool } = require('pg');

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: { rejectUnauthorized: false }
});

async function run() {
  try {
    console.log('Creating database indexes for optimization...');
    
    // Tasks indexes
    await pool.query('CREATE INDEX IF NOT EXISTS idx_tasks_project_id ON tasks(project_id)');
    await pool.query('CREATE INDEX IF NOT EXISTS idx_tasks_assigned_to ON tasks(assigned_to)');
    await pool.query('CREATE INDEX IF NOT EXISTS idx_tasks_status_priority ON tasks(status, priority)');
    await pool.query('CREATE INDEX IF NOT EXISTS idx_tasks_department ON tasks(department)');

    // Users indexes
    await pool.query('CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)');
    await pool.query('CREATE INDEX IF NOT EXISTS idx_users_role_dept ON users(role, department)');

    // Attendance indexes
    await pool.query('CREATE INDEX IF NOT EXISTS idx_attendance_user_date ON attendance(user_id, date)');

    // Messages indexes
    await pool.query('CREATE INDEX IF NOT EXISTS idx_messages_sender_recipient ON messages(sender_id, recipient_id)');

    console.log('Indexes created successfully.');
  } catch (err) {
    console.error('Error creating indexes:', err);
  } finally {
    pool.end();
  }
}

run();
