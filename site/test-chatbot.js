async function runTest() {
  const res = await fetch('http://localhost:3000/api/chatbot/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: 'Hello, my email is test@example.com and phone is +1-800-555-1234', session_id: 'test_session_123' })
  });
  const data = await res.json();
  console.log('Bot Reply:', data.reply);
  
  require('dotenv').config();
  const { Pool } = require('pg');
  const pool = new Pool({
    connectionString: process.env.DATABASE_URL,
    ssl: { rejectUnauthorized: false }
  });
  const logs = await pool.query("SELECT * FROM chat_logs WHERE session_id = 'test_session_123' ORDER BY created_at DESC LIMIT 1");
  console.log('Saved Log:', logs.rows[0].user_message);
  pool.end();
}
runTest();
