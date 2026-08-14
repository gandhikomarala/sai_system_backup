const crypto = require('crypto');

let pool = null;
let currentMailer = null;
const alertState = {
  failures: [],
  thresholdCount: 10,
  thresholdTimeMs: 10 * 60 * 1000, // 10 minutes
};

// Seeding default templates and rules configuration
const DEFAULT_TEMPLATES = [
  {
    name: 'Application Confirmation',
    event_type: 'APPLICATION_SUBMITTED',
    subject: 'Application Received: {{job_title}}',
    html_body: '<h3>Application Received</h3><p>Dear {{candidate_name}},</p><p>Thank you for applying for the <strong>{{job_title}}</strong> position at {{company_name}}. We have received your application.</p><p>Best Regards,<br>{{company_name}} HR Team</p>',
    variables: ['candidate_name', 'job_title', 'company_name']
  },
  {
    name: 'Assessment Invitation',
    event_type: 'ASSESSMENT_ASSIGNED',
    subject: 'Online Skill Assessment: {{job_title}}',
    html_body: '<h3>Online Assessment Invitation</h3><p>Dear {{candidate_name}},</p><p>Please complete your online assessment for the <strong>{{job_title}}</strong> position.</p><p><a href="{{assessment_link}}" style="padding:10px 15px;background:#0052D4;color:#fff;text-decoration:none;border-radius:5px;">Start Assessment</a></p><p>Deadline: {{assessment_deadline}}</p><p>Best Regards,<br>{{company_name}} HR Team</p>',
    variables: ['candidate_name', 'job_title', 'assessment_link', 'assessment_deadline', 'company_name']
  },
  {
    name: 'Assessment Reminder 1',
    event_type: 'ASSESSMENT_REMINDER',
    subject: 'Reminder: Online Assessment Pending',
    html_body: '<h3>Assessment Pending</h3><p>Dear {{candidate_name}},</p><p>This is a reminder to complete your assessment for the <strong>{{job_title}}</strong> position.</p><p><a href="{{assessment_link}}">Start Assessment</a></p><p>Deadline: {{assessment_deadline}}</p>',
    variables: ['candidate_name', 'job_title', 'assessment_link', 'assessment_deadline']
  },
  {
    name: 'Assessment Reminder 2',
    event_type: 'ASSESSMENT_REMINDER',
    subject: 'Second Reminder: Complete Your Assessment',
    html_body: '<h3>Second Assessment Reminder</h3><p>Dear {{candidate_name}},</p><p>You still have a pending assessment for <strong>{{job_title}}</strong>. Please complete it before the deadline: {{assessment_deadline}}.</p><p><a href="{{assessment_link}}">Click here to start</a></p>',
    variables: ['candidate_name', 'job_title', 'assessment_link', 'assessment_deadline']
  },
  {
    name: 'Assessment Completion',
    event_type: 'ASSESSMENT_COMPLETED',
    subject: 'Assessment Completed: {{job_title}}',
    html_body: '<h3>Assessment Received</h3><p>Dear {{candidate_name}},</p><p>Thank you for completing the assessment. We will review your score and update you soon.</p>',
    variables: ['candidate_name', 'job_title']
  },
  {
    name: 'Assessment Result Pass',
    event_type: 'ASSESSMENT_PASSED',
    subject: 'Congratulations! You passed the Assessment',
    html_body: '<h3>Assessment Passed</h3><p>Dear {{candidate_name}},</p><p>You have successfully passed the assessment for <strong>{{job_title}}</strong>.</p><p>Your interview is scheduled for {{interview_date}} at {{interview_time}}.</p><p><a href="{{interview_link}}">Join Interview</a></p>',
    variables: ['candidate_name', 'job_title', 'interview_date', 'interview_time', 'interview_link']
  },
  {
    name: 'Assessment Result Fail',
    event_type: 'ASSESSMENT_FAILED',
    subject: 'Update on your Assessment Result',
    html_body: '<h3>Assessment Result</h3><p>Dear {{candidate_name}},</p><p>Thank you for completing the assessment for <strong>{{job_title}}</strong>. Unfortunately, your score did not meet our threshold. We wish you the best in your future endeavors.</p>',
    variables: ['candidate_name', 'job_title']
  },
  {
    name: 'Interview Invitation',
    event_type: 'INTERVIEW_SCHEDULED',
    subject: 'Interview Confirmation: {{job_title}}',
    html_body: '<h3>Interview Scheduled</h3><p>Dear {{candidate_name}},</p><p>Your interview for the <strong>{{job_title}}</strong> position has been scheduled.</p><p>Date: {{interview_date}}<br>Time: {{interview_time}}<br>Meeting Link: <a href="{{interview_link}}">{{interview_link}}</a></p><p>Interviewer: {{interviewer_name}}</p>',
    variables: ['candidate_name', 'job_title', 'interview_date', 'interview_time', 'interview_link', 'interviewer_name']
  },
  {
    name: 'Interview Reminder',
    event_type: 'INTERVIEW_REMINDER',
    subject: 'Reminder: Interview for {{job_title}} tomorrow',
    html_body: '<h3>Interview Reminder</h3><p>Dear {{candidate_name}},</p><p>This is a reminder that your interview is scheduled tomorrow at {{interview_time}}.</p><p><a href="{{interview_link}}">Join meeting here</a></p>',
    variables: ['candidate_name', 'job_title', 'interview_time', 'interview_link']
  },
  {
    name: 'Interview Cancelled',
    event_type: 'INTERVIEW_CANCELLED',
    subject: 'Interview Cancelled: {{job_title}}',
    html_body: '<h3>Interview Cancellation</h3><p>Dear {{candidate_name}},</p><p>Your scheduled interview for the <strong>{{job_title}}</strong> position has been cancelled. We will contact you to reschedule.</p>',
    variables: ['candidate_name', 'job_title']
  },
  {
    name: 'Selection Notification',
    event_type: 'FINAL_SELECTED',
    subject: 'Congratulations! You are Selected at LIONIX',
    html_body: '<h3>Selection Offer</h3><p>Dear {{candidate_name}},</p><p>We are thrilled to select you for the <strong>{{job_title}}</strong> position. Welcome to the team!</p>',
    variables: ['candidate_name', 'job_title']
  },
  {
    name: 'Rejection Notification',
    event_type: 'FINAL_REJECTED',
    subject: 'Update regarding your application: {{job_title}}',
    html_body: '<h3>Application Status Update</h3><p>Dear {{candidate_name}},</p><p>Thank you for your interest. We will not be moving forward with your application for <strong>{{job_title}}</strong>. We wish you success in your search.</p>',
    variables: ['candidate_name', 'job_title']
  },
  {
    name: 'Application Follow-Up',
    event_type: 'APPLICATION_FOLLOWUP',
    subject: 'Following up on your Application: {{job_title}}',
    html_body: '<h3>Application Status Check</h3><p>Dear {{candidate_name}},</p><p>We wanted to follow up on your application for <strong>{{job_title}}</strong>. Please let us know if you are still interested.</p>',
    variables: ['candidate_name', 'job_title']
  }
];

const DEFAULT_RULES = [
  {
    name: 'Send Application Confirmation',
    event_type: 'APPLICATION_SUBMITTED',
    condition_expr: '{}',
    template_name: 'Application Confirmation',
    delay_seconds: 0,
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{}'
  },
  {
    name: 'Send Assessment Invite',
    event_type: 'ASSESSMENT_ASSIGNED',
    condition_expr: '{}',
    template_name: 'Assessment Invitation',
    delay_seconds: 0,
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{}'
  },
  {
    name: 'Schedule Assessment Reminder 1 (24h)',
    event_type: 'ASSESSMENT_ASSIGNED',
    condition_expr: '{}',
    template_name: 'Assessment Reminder 1',
    delay_seconds: 24 * 60 * 60, // 24 hours
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{"assessment_status": "completed"}'
  },
  {
    name: 'Schedule Assessment Reminder 2 (48h)',
    event_type: 'ASSESSMENT_ASSIGNED',
    condition_expr: '{}',
    template_name: 'Assessment Reminder 2',
    delay_seconds: 48 * 60 * 60, // 48 hours
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{"assessment_status": "completed"}'
  },
  {
    name: 'Send Assessment Completion confirmation',
    event_type: 'ASSESSMENT_COMPLETED',
    condition_expr: '{}',
    template_name: 'Assessment Completion',
    delay_seconds: 0,
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{}'
  },
  {
    name: 'Send Interview Details',
    event_type: 'INTERVIEW_SCHEDULED',
    condition_expr: '{}',
    template_name: 'Interview Invitation',
    delay_seconds: 0,
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{}'
  },
  {
    name: 'Send Selection Email',
    event_type: 'FINAL_SELECTED',
    condition_expr: '{}',
    template_name: 'Selection Notification',
    delay_seconds: 0,
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{}'
  },
  {
    name: 'Send Rejection Email',
    event_type: 'FINAL_REJECTED',
    condition_expr: '{}',
    template_name: 'Rejection Notification',
    delay_seconds: 0,
    recipient_type: 'candidate',
    max_reminders: 1,
    stop_condition: '{}'
  }
];

// Helper to run database queries
async function dbq(text, params) {
  return pool.query(text, params);
}

// Abstraction Layer for Email sending
async function sendProviderMail({ to, subject, html, replyTo, cc, bcc }) {
  if (currentMailer) {
    try {
      const from = process.env.SMTP_FROM || 'no-reply@lionix.com';
      const info = await currentMailer.sendMail({
        from,
        to,
        subject,
        html,
        replyTo,
        cc,
        bcc
      });
      return { success: true, messageId: info.messageId || 'smtp-' + Date.now() };
    } catch (e) {
      console.error('[SMTP Provider Error]:', e.message);
      return { success: false, error: e.message };
    }
  } else {
    // Mock Provider Mode
    const mockMsgId = 'mock-' + crypto.randomUUID();
    console.log(`[MOCK EMAIL PROVIDER] Send to: ${to} | Subject: ${subject}`);
    return { success: true, messageId: mockMsgId };
  }
}

// Variables verification & interpolation helper
function interpolateTemplate(subject, body, vars = {}) {
  const allVars = { ...vars, company_name: vars.company_name || 'LIONIX' };
  
  const replaceFunc = (match, p1) => {
    const val = allVars[p1.trim().toLowerCase()];
    if (val === undefined || val === null) {
      throw new Error(`Unresolved variable: {{${p1}}}`);
    }
    return String(val);
  };

  const interpolatedSubject = subject.replace(/\{\{([^}]+)\}\}/g, replaceFunc);
  const interpolatedBody = body.replace(/\{\{([^}]+)\}\}/g, replaceFunc);

  return { subject: interpolatedSubject, body: interpolatedBody };
}

// Check unsubscribe status
async function checkUnsubscribe(email, category) {
  const pref = await dbq('SELECT * FROM email_preferences WHERE email=$1', [email.trim().toLowerCase()]);
  if (!pref.rows.length) return false;
  const row = pref.rows[0];
  if (row.unsubscribed_all) return true;
  if (category && row.preferences && row.preferences[category] === false) return true;
  return false;
}

// Check rate limit (Configured limits: default max 50 emails/min, 1000/hour)
async function enforceRateLimit(maxPerMin = 50, maxPerHour = 1000) {
  const minAgo = new Date(Date.now() - 60000);
  const hourAgo = new Date(Date.now() - 3600000);

  const minCount = await dbq("SELECT COUNT(*) FROM email_logs WHERE sent_at >= $1", [minAgo]);
  const hourCount = await dbq("SELECT COUNT(*) FROM email_logs WHERE sent_at >= $1", [hourAgo]);

  if (parseInt(minCount.rows[0].count) >= maxPerMin) {
    throw new Error('Rate limit exceeded: Maximum emails per minute reached.');
  }
  if (parseInt(hourCount.rows[0].count) >= maxPerHour) {
    throw new Error('Rate limit exceeded: Maximum emails per hour reached.');
  }
}

// Track failure alerts (10 failures in 10 minutes threshold)
async function registerFailureAlert(errorMessage, affectedJob) {
  const now = Date.now();
  alertState.failures.push(now);
  // filter failures within time window
  alertState.failures = alertState.failures.filter(t => now - t < alertState.thresholdTimeMs);

  if (alertState.failures.length >= alertState.thresholdCount) {
    console.error(`[ALERT] High email failure rate detected: ${alertState.failures.length} failures in the last 10 minutes.`);
    // Insert alert into notifications/audit logs for admin attention
    await dbq(
      `INSERT INTO audit_logs (user_name, action, entity, entity_id, detail)
       VALUES ('SYSTEM', 'EMAIL_FAILURE_SPIKE', 'email_failures', $1, $2)`,
      [
        String(affectedJob ? affectedJob.id : ''),
        `ALERT: Email delivery failure spike! Count: ${alertState.failures.length}. Last Error: ${errorMessage}`
      ]
    );
  }
}

// Check Stop Conditions Dynamically
async function verifyStopCondition(application, stopCondition) {
  if (!stopCondition || Object.keys(stopCondition).length === 0) return false;
  for (const key of Object.keys(stopCondition)) {
    const expectedValue = stopCondition[key];
    const actualValue = application[key];
    // If the expected stop-condition value matches current state, we should stop
    if (actualValue !== undefined && String(actualValue).toLowerCase() === String(expectedValue).toLowerCase()) {
      return true;
    }
  }
  return false;
}

// Process single scheduled email job
async function evaluateAndQueueScheduledEmail(scheduledRow) {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    
    // Lock application state for accuracy
    const appRes = await client.query('SELECT * FROM applications WHERE id = $1 FOR UPDATE', [scheduledRow.application_id]);
    if (!appRes.rows.length) {
      await client.query('UPDATE scheduled_emails SET status=\'cancelled\' WHERE id = $1', [scheduledRow.id]);
      await client.query('COMMIT');
      return;
    }
    const app = appRes.rows[0];

    // Check stop conditions
    const shouldStop = await verifyStopCondition(app, scheduledRow.stop_condition);
    if (shouldStop) {
      await client.query('UPDATE scheduled_emails SET status=\'cancelled\' WHERE id = $1', [scheduledRow.id]);
      await client.query('COMMIT');
      return;
    }

    // Check if application is active (not rejected or withdrawn)
    if (app.status === 'rejected' || app.status === 'withdrawn') {
      await client.query('UPDATE scheduled_emails SET status=\'cancelled\' WHERE id = $1', [scheduledRow.id]);
      await client.query('COMMIT');
      return;
    }

    // Fetch active template version
    const tmplRes = await client.query(
      `SELECT t.*, v.id as version_id, v.subject as v_subject, v.html_body as v_html, v.plain_text_body as v_plain
       FROM email_templates t
       JOIN email_template_versions v ON v.id = t.active_version_id
       WHERE t.id = $1 AND t.status = 'active'`,
      [scheduledRow.template_id]
    );
    if (!tmplRes.rows.length) {
      await client.query('UPDATE scheduled_emails SET status=\'failed\' WHERE id = $1', [scheduledRow.id]);
      await client.query('COMMIT');
      return;
    }
    const tmpl = tmplRes.rows[0];

    // Build template variables
    const vars = {
      candidate_name: app.applicant_name,
      candidate_email: app.email,
      job_title: app.position,
      application_id: String(app.id),
      assessment_link: `${process.env.APP_URL || 'http://localhost:3000'}/exam.html?token=${app.assessment_token}`,
      assessment_deadline: app.assessment_deadline ? new Date(app.assessment_deadline).toLocaleString() : 'Today',
      ...scheduledRow.variables
    };

    // Interpolate & Validate Variables
    const { subject, body } = interpolateTemplate(tmpl.v_subject, tmpl.v_html, vars);

    // Queue the job
    const jobKey = scheduledRow.idempotency_key || `sched-${scheduledRow.id}`;
    await client.query(
      `INSERT INTO email_jobs (application_id, candidate_id, event_type, template_id, template_version_id, recipient_email, recipient_role, subject, html_body, idempotency_key, status)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'queued')
       ON CONFLICT (idempotency_key) DO NOTHING`,
      [
        scheduledRow.application_id,
        scheduledRow.candidate_id,
        scheduledRow.event_type,
        tmpl.id,
        tmpl.version_id,
        app.email,
        scheduledRow.recipient_role || 'candidate',
        subject,
        body,
        jobKey,
      ]
    );

    await client.query('UPDATE scheduled_emails SET status=\'executed\' WHERE id = $1', [scheduledRow.id]);
    await client.query('COMMIT');
  } catch (err) {
    await client.query('ROLLBACK');
    console.error(`[Scheduler Job Error] for scheduled ID ${scheduledRow.id}:`, err.message);
    await dbq('UPDATE scheduled_emails SET status=\'failed\' WHERE id = $1', [scheduledRow.id]);
  } finally {
    client.release();
  }
}

// Queue Worker processor using pg locks to protect against race conditions
async function processQueue() {
  const client = await pool.connect();
  try {
    // Select oldest queued job, locking it for processing and ignoring already locked ones
    const res = await client.query(
      `SELECT * FROM email_jobs 
       WHERE status = 'queued' AND next_attempt_at <= NOW()
       ORDER BY created_at ASC
       LIMIT 1
       FOR UPDATE SKIP LOCKED`
    );
    if (!res.rows.length) return;
    const job = res.rows[0];

    // Mark as processing
    await client.query('UPDATE email_jobs SET status=\'processing\', attempts = attempts + 1 WHERE id = $1', [job.id]);

    // Check unsubscribe status (Ignore unsubscribe check for transactional confirmations/offers)
    const isCritical = ['APPLICATION_SUBMITTED', 'OFFER_SENT', 'OFFER_ACCEPTED'].includes(job.event_type);
    const category = job.event_type.startsWith('ASSESSMENT') ? 'assessment_notifications' : (job.event_type.startsWith('INTERVIEW') ? 'interview_notifications' : 'recruitment_updates');
    const unsubscribed = !isCritical && await checkUnsubscribe(job.recipient_email, category);

    if (unsubscribed) {
      await client.query('UPDATE email_jobs SET status=\'cancelled\', updated_at=NOW() WHERE id = $1', [job.id]);
      console.log(`[Email Queue] Send cancelled (unsubscribed): ${job.recipient_email}`);
      return;
    }

    // Rate Limit Guard
    try {
      await enforceRateLimit();
    } catch (limitErr) {
      // Re-queue with short delay
      const nextTime = new Date(Date.now() + 30000); // 30s delay
      await client.query('UPDATE email_jobs SET status=\'queued\', next_attempt_at=$1 WHERE id = $2', [nextTime, job.id]);
      return;
    }

    // Send the email
    const sendResult = await sendProviderMail({
      to: job.recipient_email,
      subject: job.subject,
      html: job.html_body,
      cc: job.cc,
      bcc: job.bcc
    });

    if (sendResult.success) {
      // Log Success
      await client.query('UPDATE email_jobs SET status=\'sent\', updated_at=NOW() WHERE id = $1', [job.id]);
      await client.query(
        `INSERT INTO email_logs (job_id, application_id, candidate_id, event_type, template_id, template_version_id, recipient_email, subject, status, provider_message_id)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'sent', $9)`,
        [
          job.id,
          job.application_id,
          job.candidate_id,
          job.event_type,
          job.template_id,
          job.template_version_id,
          job.recipient_email,
          job.subject,
          sendResult.messageId
        ]
      );
    } else {
      // Fail handling & retry setup
      const backoffSec = Math.pow(5, job.attempts); // Exponential Backoff: 5s, 25s, 125s, etc.
      const nextAttempt = new Date(Date.now() + backoffSec * 1000);
      
      await client.query(
        `INSERT INTO email_failures (job_id, application_id, error_message, attempt)
         VALUES ($1, $2, $3, $4)`,
        [job.id, job.application_id, sendResult.error, job.attempts]
      );

      await registerFailureAlert(sendResult.error, job);

      if (job.attempts >= job.max_attempts) {
        await client.query('UPDATE email_jobs SET status=\'failed\', updated_at=NOW() WHERE id = $1', [job.id]);
        console.error(`[Queue Worker] Job ${job.id} failed permanently after ${job.attempts} attempts.`);
      } else {
        await client.query('UPDATE email_jobs SET status=\'queued\', next_attempt_at=$1 WHERE id = $2', [nextAttempt, job.id]);
      }
    }
  } catch (err) {
    console.error('[Worker Loop Error]:', err.message);
  } finally {
    client.release();
  }
}

// Scheduled Emails Poller
async function processScheduled() {
  try {
    const res = await dbq(
      `SELECT * FROM scheduled_emails
       WHERE status = 'pending' AND scheduled_at <= NOW()
       ORDER BY scheduled_at ASC
       LIMIT 10`
    );
    for (const row of res.rows) {
      await evaluateAndQueueScheduledEmail(row);
    }
  } catch (err) {
    console.error('[Scheduled poller error]:', err.message);
  }
}

// Public Interface exports
module.exports = {
  init: async (dbPool, mailerInstance) => {
    pool = dbPool;
    currentMailer = mailerInstance;

    // Seed Templates and Rules if empty
    try {
      const currentTemplates = await dbq('SELECT count(*) FROM email_templates');
      if (parseInt(currentTemplates.rows[0].count) === 0) {
        console.log('[Email Engine] Seeding default templates and automation rules...');
        for (const tmpl of DEFAULT_TEMPLATES) {
          const insertTmpl = await dbq(
            `INSERT INTO email_templates (name, event_type, subject, html_body, variables, status)
             VALUES ($1, $2, $3, $4, $5, 'active') RETURNING id`,
            [tmpl.name, tmpl.event_type, tmpl.subject, tmpl.html_body, tmpl.variables]
          );
          const tmplId = insertTmpl.rows[0].id;
          const insertVer = await dbq(
            `INSERT INTO email_template_versions (template_id, version, subject, html_body, status)
             VALUES ($1, 1, $2, $3, 'active') RETURNING id`,
            [tmplId, tmpl.subject, tmpl.html_body]
          );
          const verId = insertVer.rows[0].id;
          await dbq(`UPDATE email_templates SET active_version_id = $1 WHERE id = $2`, [verId, tmplId]);
        }

        // Seed rules
        for (const rule of DEFAULT_RULES) {
          const tmpl = await dbq('SELECT id FROM email_templates WHERE name = $1', [rule.template_name]);
          if (tmpl.rows.length) {
            await dbq(
              `INSERT INTO email_automation_rules (name, event_type, condition_expr, template_id, delay_seconds, recipient_type, max_reminders, stop_condition, active)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, true)`,
              [rule.name, rule.event_type, rule.condition_expr, tmpl.rows[0].id, rule.delay_seconds, rule.recipient_type, rule.max_reminders, rule.stop_condition]
            );
          }
        }
        console.log('[Email Engine] Seeding complete.');
      }
    } catch (e) {
      console.error('[Email Engine Seed Error]:', e.message);
    }

    // Start background poller loops
    setInterval(processQueue, 3000);     // check queue every 3s
    setInterval(processScheduled, 5000); // check scheduled every 5s
  },

  publishEvent: async (eventType, application, extraPayload = {}) => {
    if (!pool) return;
    try {
      const applicationId = application.id;
      const candidateId = applicationId; // aliased in application flow
      
      // Save event history
      await dbq(
        `INSERT INTO email_events (event_type, application_id, candidate_id, payload)
         VALUES ($1, $2, $3, $4)`,
        [eventType, applicationId, candidateId, JSON.stringify(extraPayload)]
      );

      // Find automation rules matching this event type
      const rules = await dbq(
        `SELECT r.*, t.id as tmpl_id, t.active_version_id
         FROM email_automation_rules r
         JOIN email_templates t ON t.id = r.template_id
         WHERE r.event_type = $1 AND r.active = true AND t.status = 'active'`,
        [eventType]
      );

      for (const rule of rules.rows) {
        // Evaluate condition expression
        let conditionMatches = true;
        const cond = rule.condition_expr;
        if (cond && Object.keys(cond).length > 0) {
          for (const key of Object.keys(cond)) {
            if (application[key] !== cond[key]) conditionMatches = false;
          }
        }
        if (!conditionMatches) continue;

        const idempotencyKey = crypto.createHash('sha256').update(
          `${candidateId}-${applicationId}-${rule.event_type}-${rule.id}-${extraPayload.workflow_step || 'default'}`
        ).digest('hex');

        // Check if event has already been queued or scheduled
        const dupCheckJob = await dbq('SELECT id FROM email_jobs WHERE idempotency_key = $1', [idempotencyKey]);
        const dupCheckSched = await dbq('SELECT id FROM scheduled_emails WHERE idempotency_key = $1', [idempotencyKey]);
        if (dupCheckJob.rows.length || dupCheckSched.rows.length) {
          console.log(`[Idempotency Protected] Duplicate event ${eventType} skipped for app ${applicationId}`);
          continue;
        }

        if (rule.delay_seconds === 0) {
          // Send immediately - insert directly to email_jobs
          const vars = {
            candidate_name: application.applicant_name,
            candidate_email: application.email,
            job_title: application.position,
            application_id: String(application.id),
            assessment_link: `${process.env.APP_URL || 'http://localhost:3000'}/exam.html?token=${application.assessment_token}`,
            assessment_deadline: application.assessment_deadline ? new Date(application.assessment_deadline).toLocaleString() : 'Today',
            ...extraPayload
          };

          // Fetch active version variables
          const verRes = await dbq('SELECT subject, html_body FROM email_template_versions WHERE id = $1', [rule.active_version_id]);
          if (!verRes.rows.length) continue;
          
          try {
            const { subject, body } = interpolateTemplate(verRes.rows[0].subject, verRes.rows[0].html_body, vars);
            await dbq(
              `INSERT INTO email_jobs (application_id, candidate_id, event_type, template_id, template_version_id, recipient_email, recipient_role, subject, html_body, idempotency_key, status)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'queued')`,
              [
                applicationId,
                candidateId,
                eventType,
                rule.tmpl_id,
                rule.active_version_id,
                application.email,
                rule.recipient_type || 'candidate',
                subject,
                body,
                idempotencyKey
              ]
            );
          } catch (valErr) {
            console.error(`[Validation Blocked] template variables validation failed:`, valErr.message);
            await dbq(
              `INSERT INTO email_failures (application_id, error_message, attempt)
               VALUES ($1, $2, 1)`,
              [applicationId, `Variable validation failed: ${valErr.message}`]
            );
          }
        } else {
          // Schedule for later
          const scheduledAt = new Date(Date.now() + rule.delay_seconds * 1000);
          await dbq(
            `INSERT INTO scheduled_emails (application_id, candidate_id, event_type, template_id, rule_id, recipient_role, variables, scheduled_at, stop_condition, idempotency_key)
             VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)`,
            [
              applicationId,
              candidateId,
              eventType,
              rule.tmpl_id,
              rule.id,
              rule.recipient_type || 'candidate',
              JSON.stringify(extraPayload),
              scheduledAt,
              rule.stop_condition,
              idempotencyKey
            ]
          );
        }
      }
    } catch (e) {
      console.error('[publishEvent Error]:', e.message);
    }
  },

  // Cancel any pending scheduled emails for an application when conditions are updated
  cancelScheduledEmails: async (applicationId, eventType, triggerUpdateObj) => {
    if (!pool) return;
    try {
      const scheduled = await dbq(
        `SELECT * FROM scheduled_emails 
         WHERE application_id = $1 AND status = 'pending'`, 
        [applicationId]
      );
      for (const row of scheduled.rows) {
        if (row.stop_condition && Object.keys(row.stop_condition).length > 0) {
          const match = Object.keys(row.stop_condition).every(key => 
            String(triggerUpdateObj[key]).toLowerCase() === String(row.stop_condition[key]).toLowerCase()
          );
          if (match) {
            await dbq('UPDATE scheduled_emails SET status=\'cancelled\' WHERE id = $1', [row.id]);
            console.log(`[Scheduler] Cancelled scheduled reminder ID ${row.id} due to stop condition match.`);
          }
        }
      }
    } catch (e) {
      console.error('[cancelScheduledEmails Error]:', e.message);
    }
  },

  // Manual & Test Email Feature
  sendTestEmail: async (templateId, recipient, sampleData = {}) => {
    const tmplRes = await dbq(
      `SELECT t.*, v.subject, v.html_body
       FROM email_templates t
       JOIN email_template_versions v ON v.id = t.active_version_id
       WHERE t.id = $1`,
      [templateId]
    );
    if (!tmplRes.rows.length) throw new Error('Template not found');
    const tmpl = tmplRes.rows[0];

    const vars = {
      candidate_name: 'Test Candidate',
      candidate_email: recipient,
      job_title: 'Test Position',
      application_id: 'TEST-1234',
      assessment_link: 'http://localhost:3000/exam.html?token=test_token',
      assessment_deadline: new Date(Date.now() + 86400000).toLocaleString(),
      interview_date: new Date().toLocaleDateString(),
      interview_time: '14:00',
      interview_link: 'https://meet.lionix.com/test-meet',
      interviewer_name: 'Test Interviewer',
      company_name: 'LIONIX Test Inc.',
      ...sampleData
    };

    const { subject, body } = interpolateTemplate(tmpl.subject, tmpl.html_body, vars);
    const result = await sendProviderMail({
      to: recipient,
      subject: `[TEST] ${subject}`,
      html: body
    });

    if (!result.success) throw new Error(result.error);
    return { success: true, messageId: result.messageId };
  }
};
