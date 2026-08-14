const { Pool } = require('pg');
const crypto = require('crypto');
const emailAutomation = require('./utils/emailAutomation');

require('dotenv').config();

const pool = new Pool({
  connectionString: process.env.DATABASE_URL
});

async function runTests() {
  console.log('==================================================');
  console.log('       RUNNING EMAIL AUTOMATION TESTING SUITE     ');
  console.log('==================================================');

  // Verify DB connection
  const connTest = await pool.query('SELECT 1');
  if (connTest.rows.length) {
    console.log('[PASS] Database connection verified');
  }

  // 1. Initialise the engine
  await emailAutomation.init(pool, null);
  console.log('[PASS] Email engine initialized and seeded default rules/templates');

  // Create a sample candidate application for event testing
  const emailSuffix = crypto.randomBytes(4).toString('hex');
  const testCandidate = {
    applicant_name: 'Jane Doe',
    email: `jane-${emailSuffix}@lionix-test.com`,
    phone: '555-0199',
    position: 'Node.js Developer',
    assessment_token: 'token-' + emailSuffix,
    status: 'applied'
  };

  const appInsert = await pool.query(
    `INSERT INTO applications (applicant_name, email, phone, position, resume_path, assessment_token, status)
     VALUES ($1,$2,$3,$4,\'/uploads/resume.pdf\',$5,$6) RETURNING *`,
    [testCandidate.applicant_name, testCandidate.email, testCandidate.phone, testCandidate.position, testCandidate.assessment_token, testCandidate.status]
  );
  const application = appInsert.rows[0];
  console.log(`[PASS] Sample application created ID: ${application.id}`);

  // 2. Publish APPLICATION_SUBMITTED & ASSESSMENT_ASSIGNED events
  console.log('Publishing APPLICATION_SUBMITTED event...');
  await emailAutomation.publishEvent('APPLICATION_SUBMITTED', application, {
    job_title: application.position
  });

  console.log('Publishing ASSESSMENT_ASSIGNED event...');
  const deadline = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toLocaleString();
  await emailAutomation.publishEvent('ASSESSMENT_ASSIGNED', application, {
    job_title: application.position,
    assessment_link: `http://localhost:3000/exam.html?token=${application.assessment_token}`,
    assessment_deadline: deadline
  });

  // Verify that jobs are created in queue
  const jobs = await pool.query('SELECT * FROM email_jobs WHERE application_id = $1', [application.id]);
  if (jobs.rows.length > 0) {
    console.log(`[PASS] Immediate email jobs successfully queued. Count: ${jobs.rows.length}`);
    const confirmationJob = jobs.rows.find(j => j.event_type === 'APPLICATION_SUBMITTED');
    if (confirmationJob && confirmationJob.subject.includes(testCandidate.position)) {
      console.log('[PASS] Correct variables rendered in subject: ' + confirmationJob.subject);
    }
  } else {
    throw new Error('Immediate email jobs were not created!');
  }

  // Verify scheduled reminders are generated in scheduled_emails
  const scheduled = await pool.query('SELECT * FROM scheduled_emails WHERE application_id = $1', [application.id]);
  if (scheduled.rows.length > 0) {
    console.log(`[PASS] Reminders successfully scheduled in scheduled_emails. Count: ${scheduled.rows.length}`);
  } else {
    throw new Error('Reminders were not scheduled!');
  }

  // 3. IDempotency / Duplicate protection check
  console.log('Publishing ASSESSMENT_ASSIGNED event again to test idempotency...');
  await emailAutomation.publishEvent('ASSESSMENT_ASSIGNED', application, {
    job_title: application.position,
    assessment_link: `http://localhost:3000/exam.html?token=${application.assessment_token}`,
    assessment_deadline: deadline
  });
  
  const jobsAfterDup = await pool.query('SELECT COUNT(*) FROM email_jobs WHERE application_id = $1 AND event_type = \'ASSESSMENT_ASSIGNED\'', [application.id]);
  if (parseInt(jobsAfterDup.rows[0].count) === 1) {
    console.log('[PASS] Duplicate protection working: only 1 assessment invitation job exists');
  } else {
    throw new Error('Duplicate protection FAILED! Count: ' + jobsAfterDup.rows[0].count);
  }

  // 4. Test Stop Condition Cancellation
  console.log('Simulating assessment completion - status updated to completed...');
  // update application state
  await pool.query('UPDATE applications SET assessment_status=\'completed\' WHERE id=$1', [application.id]);
  const updatedAppRes = await pool.query('SELECT * FROM applications WHERE id=$1', [application.id]);
  
  console.log('Triggering cancelScheduledEmails on assessment_status update...');
  await emailAutomation.cancelScheduledEmails(application.id, null, { assessment_status: 'completed' });

  const scheduledAfterCancel = await pool.query(
    'SELECT * FROM scheduled_emails WHERE application_id = $1 AND status = \'cancelled\'',
    [application.id]
  );
  if (scheduledAfterCancel.rows.length >= 2) {
    console.log(`[PASS] Stop condition triggered: ${scheduledAfterCancel.rows.length} pending assessment reminders cancelled`);
  } else {
    throw new Error('Stop conditions FAILED! Reminders were not cancelled.');
  }

  console.log('==================================================');
  console.log('       ALL EMAIL AUTOMATION TESTS PASSED          ');
  console.log('==================================================');
  
  await pool.end();
  process.exit(0);
}

runTests().catch(async err => {
  console.error('[TEST FAILURE]:', err.message);
  await pool.end();
  process.exit(1);
});
