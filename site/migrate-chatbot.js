require('dotenv').config();
const { Pool } = require('pg');

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: { rejectUnauthorized: false }
});

async function run() {
  try {
    console.log('Creating chatbot tables...');
    
    await pool.query(`
      CREATE TABLE IF NOT EXISTS chatbot_knowledge (
        id SERIAL PRIMARY KEY,
        intent VARCHAR(100) NOT NULL,
        keywords TEXT NOT NULL,
        response TEXT NOT NULL,
        action_link VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      )
    `);

    await pool.query(`
      CREATE TABLE IF NOT EXISTS chat_logs (
        id SERIAL PRIMARY KEY,
        session_id VARCHAR(100) NOT NULL,
        user_message TEXT NOT NULL,
        bot_response TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      )
    `);

    // Check if knowledge base is empty
    const check = await pool.query('SELECT COUNT(*) FROM chatbot_knowledge');
    if (parseInt(check.rows[0].count) === 0) {
      console.log('Seeding initial knowledge base...');
      await pool.query(`
        INSERT INTO chatbot_knowledge (intent, keywords, response, action_link) VALUES
        ('services', 'service,offer,solution,what do you do,services', 'LIONIX provides IT services (software engineering, web development, cloud & DevOps) and non-IT services (24/7 customer support, medical coding, HR support, finance outsourcing).', '/index.html#services'),
        ('contact', 'contact,email,reach,phone,call,support', 'You can reach us at contact@lionix.com. We are based in Bengaluru, India.', '/index.html#contact'),
        ('careers', 'career,job,hiring,apply,vacancy,work', 'We are always hiring! Visit our Careers page to view open positions and apply online.', '/careers.html'),
        ('cloud', 'cloud,aws,azure,devops,docker,kubernetes', 'We offer multi-cloud architecture, migration planning, Docker/Kubernetes orchestration, CI/CD automation, and security & governance.', null),
        ('pricing', 'price,cost,quote,budget,money', 'Pricing depends on the scope of the project. Share your requirements through the contact form and we will get back to you with a tailored proposal.', '/index.html#contact'),
        ('greeting', 'hello,hi,hey,greetings', 'Hello! 👋 I am the LIONIX Assistant. You can ask me about our services, careers, contact details, or pricing.', null)
      `);
    }

    console.log('Chatbot tables created successfully.');
  } catch (err) {
    console.error('Error creating chatbot tables:', err);
  } finally {
    pool.end();
  }
}

run();
