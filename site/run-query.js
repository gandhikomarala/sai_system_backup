const { Pool } = require('pg');
require('dotenv').config();

const pool = new Pool({
  connectionString: process.env.DATABASE_URL
});

async function main() {
  try {
    const res = await pool.query(
      `INSERT INTO tasks (task_number, project_id, title, description, assigned_to, department, deadline, due_date, status, priority, created_by) 
       VALUES ($1,$2,$3,$4,$5,$6,$7,$7,$8,$9,$10) RETURNING *`,
      ['TSK-TEST-999', null, 'Test Title', 'Test Desc', null, 'IT', null, 'pending', 'medium', 1]
    );
    console.log('SUCCESS:', res.rows[0]);
  } catch (err) {
    console.error('ERROR MESSAGE:', err.message);
    console.error('ERROR DETAIL:', err);
  } finally {
    await pool.end();
  }
}

main();
