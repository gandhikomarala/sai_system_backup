require('dotenv').config();
const { Pool } = require('pg');
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: { rejectUnauthorized: false }
});
async function run() {
  const rec = await pool.query("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'recruitment'");
  console.log("RECRUITMENT TABLE:", rec.rows);
  
  const app = await pool.query("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'applications'");
  console.log("APPLICATIONS TABLE:", app.rows);
  
  pool.end();
}
run();
