require('dotenv').config();
const express = require('express');
const { Pool } = require('pg');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const cors = require('cors');
const path = require('path');
const crypto = require('crypto');
const cluster = require('cluster');
const os = require('os');
const fs = require('fs');

process.on('uncaughtException', e => console.error('UNCAUGHT:', e.message));
process.on('unhandledRejection', e => console.error('UNHANDLED:', e.message));

const app = express();
const PORT = process.env.PORT || 3000;

// ─── Mailer (nodemailer if SMTP configured; otherwise logs + in-app notifications) ───
let mailer = null;
try {
  const nodemailer = require('nodemailer');
  if (process.env.SMTP_HOST && process.env.SMTP_USER && process.env.SMTP_PASS) {
    mailer = nodemailer.createTransport({
      host: process.env.SMTP_HOST,
      port: parseInt(process.env.SMTP_PORT || '587', 10),
      secure: process.env.SMTP_SECURE === '1',
      auth: { user: process.env.SMTP_USER, pass: process.env.SMTP_PASS }
    });
    console.log('Mailer enabled (SMTP)');
  }
} catch (_) { /* nodemailer not installed */ }
const APP_URL = process.env.APP_URL || `http://localhost:${PORT}`;
const sendEmail = async (to, subject, html) => {
  const rec = { to, subject, html, time: new Date().toISOString() };
  try {
    if (mailer) {
      await mailer.sendMail({ from: process.env.SMTP_FROM || 'no-reply@lionix.com', to, subject, html });
      console.log('EMAIL SENT:', to, subject);
      return { queued: true };
    }
  } catch (e) { console.error('MAIL ERROR:', e.message); }
  console.log('EMAIL (no SMTP configured, logged):', JSON.stringify(rec));
  return { queued: false };
};

app.set('trust proxy', 1);
const compression = require('compression');
app.use(compression());
app.use(cors({
  origin: (origin, cb) => {
    if (!origin || /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin)) return cb(null, true);
    return cb(null, false);
  }
}));
app.use(express.json({ limit: '100kb' }));
app.disable('x-powered-by');

// ⚡ Ultra-Fast Memory Cache for Read Queries (3s TTL)
const routeCache = new Map();
const cacheMiddleware = (ttlMs = 3000) => (req, res, next) => {
  if (req.method !== 'GET') return next();
  const key = req.originalUrl + ':' + (req.user ? req.user.id : '');
  const now = Date.now();
  if (routeCache.has(key)) {
    const item = routeCache.get(key);
    if (now - item.ts < ttlMs) {
      return res.json(item.body);
    }
  }
  const originalJson = res.json.bind(res);
  res.json = (body) => {
    routeCache.set(key, { ts: Date.now(), body });
    return originalJson(body);
  };
  next();
};

// ─── Resume uploads (multer) ───
const UPLOAD_DIR = path.join(__dirname, 'uploads');
if (!fs.existsSync(UPLOAD_DIR)) fs.mkdirSync(UPLOAD_DIR, { recursive: true });
let multer = null;
try { multer = require('multer'); } catch (_) {}
const upload = multer ? multer({
  storage: multer.diskStorage({
    destination: UPLOAD_DIR,
    filename: (req, file, cb) => {
      const ext = (path.extname(file.originalname) || '.pdf').toLowerCase().substring(0, 10);
      cb(null, 'resume_' + crypto.randomBytes(16).toString('hex') + ext);
    }
  }),
  limits: { fileSize: 5 * 1024 * 1024 },
  fileFilter: (req, file, cb) => cb(null, /\.(pdf|docx?|txt|png|jpe?g)$/i.test(file.originalname))
}) : null;
const genUpload = multer ? multer({
  storage: multer.diskStorage({
    destination: UPLOAD_DIR,
    filename: (req, file, cb) => {
      const ext = (path.extname(file.originalname) || '').toLowerCase().substring(0, 10);
      cb(null, 'file_' + crypto.randomBytes(16).toString('hex') + ext);
    }
  }),
  limits: { fileSize: 10 * 1024 * 1024 },
  fileFilter: (req, file, cb) => cb(null, /\.(pdf|docx?|txt|xlsx?|csv|png|jpe?g|gif|webp|svg|zip)$/i.test(file.originalname))
}) : null;

// ─── Security Headers ───
app.use((req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader('X-XSS-Protection', '1; mode=block');
  res.setHeader('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
  res.setHeader('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'");
  if (req.path.startsWith('/api/')) {
    res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, private');
  }
  next();
});

// ─── Audit Logging ───
const logAudit = (user, action, entity, entityId, detail) => {
  if (!user) return;
  dbq(
    `INSERT INTO audit_logs (user_id, user_name, action, entity, entity_id, detail)
     VALUES ($1,$2,$3,$4,$5,$6)`,
    [user.id, user.name, action, entity, entityId, (detail || '').substring(0, 500)]
  ).catch(() => {});
};

// ─── Password Policy ───
const validatePassword = (pwd) => {
  if (!pwd || typeof pwd !== 'string') return 'Password is required';
  if (pwd.length < 8) return 'Password must be at least 8 characters';
  if (!/[A-Z]/.test(pwd)) return 'Password must contain an uppercase letter';
  if (!/[0-9]/.test(pwd)) return 'Password must contain a number';
  return null;
};
app.use((req, res, next) => {
  const p = req.path;
  if (p.match(/\.(env|json|sql|log)$/) || p === '/server.js' || p === '/package.json' || p === '/package-lock.json' || p.startsWith('/node_modules')) {
    return res.status(404).end();
  }
  if (p.split('/').some(seg => seg.length > 1 && seg.startsWith('.'))) {
    return res.status(404).end();
  }
  next();
});
app.use((req, res, next) => {
  if (!req.path.startsWith('/api')) {
    res.setHeader('Cache-Control', 'no-cache, must-revalidate');
  }
  next();
});
app.use(express.static(path.join(__dirname), { maxAge: '1d', etag: true }));
app.use('/uploads', express.static(UPLOAD_DIR, { fallthrough: true, dotfiles: 'deny', maxAge: '7d', etag: true }));

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: parseInt(process.env.DATABASE_POOL_MAX || '15', 10),
  connectionTimeoutMillis: 10000,
  idleTimeoutMillis: 10000,
  prepare: false,
});
pool.on('error', e => console.error('POOL WARNING:', e.message));

const dbq = async (text, params) => {
  const q = params ? { text, values: params } : { text };
  try {
    return await pool.query(q);
  } catch (e) {
    if (e.message.includes('ECONNRESET') || e.message.includes('Connection terminated') || e.message.includes('timeout') || e.message.includes('prepared statement') || e.message.includes('no connection') || e.message.includes('closed') || e.message.includes('permit')) {
      await new Promise(r => setTimeout(r, 150));
      return await pool.query(q);
    }
    throw e;
  }
};

// Retry an INSERT/UPDATE once on unique-violation (23505) — used for generated
// sequential codes (ticket_no, employee_code) so concurrent requests don't collide.
const dbqRetry = async (text, params, attempts = 4) => {
  let lastErr;
  for (let i = 0; i < attempts; i++) {
    try {
      return await dbq(text, params);
    } catch (e) {
      if (e.code === '23505' && i < attempts - 1) { lastErr = e; continue; }
      throw e;
    }
  }
  throw lastErr;
};

// ─── Auth ───

const auth = (roles = []) => (req, res, next) => {
  const token = req.headers.authorization?.split(' ')[1];
  if (!token) return res.status(401).json({ error: 'Unauthorized' });
  try {
    const decoded = jwt.verify(token, process.env.JWT_SECRET);
    if (roles.length && !roles.includes(decoded.role))
      return res.status(403).json({ error: 'Forbidden' });
    req.user = decoded;
    next();
  } catch { res.status(401).json({ error: 'Invalid token' }); }
};

// ─── Rate Limiter (simple in-memory) ───
const rateLimit = {};
const rateLimiter = (maxReqs = 20, windowMs = 60000) => (req, res, next) => {
  const ip = req.ip || req.connection.remoteAddress;
  const now = Date.now();
  if (!rateLimit[ip]) rateLimit[ip] = [];
  rateLimit[ip] = rateLimit[ip].filter(t => now - t < windowMs);
  if (rateLimit[ip].length >= maxReqs) {
    return res.status(429).json({ error: 'Too many requests. Please slow down.' });
  }
  rateLimit[ip].push(now);
  next();
};

// ─── Init DB ───

// Generic file upload (images / attachments for blogs, projects, etc.)
app.post('/api/upload', auth(), genUpload ? genUpload.single('file') : (req, res, next) => next(), async (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file provided' });
  res.json({ url: '/uploads/' + req.file.filename, filename: req.file.filename });
});

app.get('/api/init', auth(['admin']), async (req, res) => {
  try {
    const fs = require('fs');
    const sql = fs.readFileSync('./schema.sql', 'utf8');
    await dbq(sql);
    res.json({ message: 'Database initialized' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Auth Routes ───

// ─── Registration Disabled ───
app.post('/api/register', (req, res) => {
  res.status(403).json({ error: 'Registration is disabled. Please contact your administrator.' });
});

// Admin-only: create user with ANY role (for admin/hr_manager to add employees)
app.post('/api/admin/create-user', auth(['admin', 'hr_manager', 'hr_support', 'project_manager']), async (req, res) => {  try {
    const { name, email, password, role, department, phone } = req.body;
    if (!name || !email || !password) {
      return res.status(400).json({ error: 'Name, email, and password are required' });
    }
    if (typeof name !== 'string' || name.trim().length < 2) {
      return res.status(400).json({ error: 'Name must be at least 2 characters' });
    }
    if (typeof email !== 'string' || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      return res.status(400).json({ error: 'A valid email is required' });
    }
    const pwdError = validatePassword(password);
    if (pwdError) return res.status(400).json({ error: pwdError });
    const validRoles = ['employee', 'admin', 'hr_support', 'project_manager', 'client', 'team_leader', 'hr_manager', 'business_dev'];
    let finalRole = validRoles.includes(role) ? role : 'employee';
    if (finalRole === 'client') {
      return res.status(400).json({ error: 'Use "Add Client" in Client Management to create client accounts with a temporary Client ID' });
    }
    // Privilege escalation guard: only admin may create admins; only admin/hr_manager may create hr_manager
    if (finalRole === 'admin' && req.user.role !== 'admin') {
      return res.status(403).json({ error: 'Only an admin can create another admin account' });
    }
    if (finalRole === 'hr_manager' && !['admin', 'hr_manager'].includes(req.user.role)) {
      return res.status(403).json({ error: 'Only admin or HR manager can create an HR manager account' });
    }
    if (['hr_support', 'project_manager'].includes(req.user.role) && !['employee'].includes(finalRole)) {
      return res.status(403).json({ error: 'Your role can only create employee accounts' });
    }
    const hash = await bcrypt.hash(password, 10);
    const avatar = name.trim().substring(0, 2).toUpperCase();
    const user = await dbq(
      `INSERT INTO users (name, email, password, role, department, avatar, phone)
       VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id,name,email,role,department,avatar,phone`,
      [name.trim(), email.trim().toLowerCase(), hash, finalRole, department, avatar, String(phone || '').substring(0, 20) || null]
    );
    const u = user.rows[0]; delete u.password;
    logAudit(req.user, 'CREATE', 'users', u.id, `Created user ${u.email} with role ${finalRole}`);
    res.json({ user: u, message: 'User created successfully' });
  } catch (e) { res.status(400).json({ error: 'Failed to create user. Email may already exist.' }); }
});

// ─── Client Management (temporary client IDs) ───

// Generate a unique temporary client ID + temp password
function genClientCode() {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let s = '';
  for (let i = 0; i < 6; i++) s += chars[Math.floor(Math.random() * chars.length)];
  return 'CLI-' + s;
}
function genTempPassword() {
  const chars = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let s = '';
  for (let i = 0; i < 8; i++) s += chars[Math.floor(Math.random() * chars.length)];
  return 'Lnx@' + s; // always contains uppercase + digit + special → passes policy
}

app.get('/api/clients', auth(['admin', 'hr_manager', 'project_manager', 'business_dev']), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT id, name, email, phone, department, client_code, created_at
       FROM users WHERE role='client' ORDER BY created_at DESC`
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/admin/create-client', auth(['admin']), async (req, res) => {
  try {
    const { name, email, phone, department } = req.body;
    if (!name || !email) return res.status(400).json({ error: 'Name and email are required' });
    if (typeof name !== 'string' || name.trim().length < 2)
      return res.status(400).json({ error: 'Name must be at least 2 characters' });
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(email).trim()))
      return res.status(400).json({ error: 'A valid email is required' });

    // Unique temp client code (retry a few times on collision)
    let client_code = null;
    for (let i = 0; i < 10; i++) {
      const code = genClientCode();
      const exists = await dbq('SELECT 1 FROM users WHERE client_code=$1', [code]);
      if (!exists.rows.length) { client_code = code; break; }
    }
    if (!client_code) return res.status(500).json({ error: 'Could not generate a unique client ID. Try again.' });

    const temp_password = genTempPassword();
    const hash = await bcrypt.hash(temp_password, 10);
    const avatar = String(name).trim().substring(0, 2).toUpperCase();
    const user = await dbq(
      `INSERT INTO users (name, email, password, role, department, phone, avatar, client_code)
       VALUES ($1,$2,$3,'client',$4,$5,$6,$7)
       RETURNING id, name, email, role, department, phone, client_code`,
      [name.trim(), email.trim().toLowerCase(), hash, department || 'Client', String(phone || '').substring(0, 20) || null, avatar, client_code]
    );
    const u = user.rows[0];
    logAudit(req.user, 'CREATE', 'users', u.id, `Created client ${u.email} with temporary ID ${client_code}`);
    res.json({
      user: u,
      client_code,
      temp_password,
      message: 'Client created. Share the temporary Client ID and password with them.'
    });
  } catch (e) {
    res.status(400).json({ error: 'Failed to create client. Email may already exist.' });
  }
});

app.delete('/api/clients/:id', auth(['admin']), async (req, res) => {
  const client = await pool.connect();
  try {
    const uid = parseInt(req.params.id, 10);
    const chk = await dbq('SELECT id, role FROM users WHERE id=$1', [uid]);
    if (!chk.rows.length) return res.status(404).json({ error: 'Client not found' });
    if (chk.rows[0].role !== 'client') return res.status(400).json({ error: 'Not a client account' });
    await client.query('BEGIN');
    await client.query('UPDATE support_tickets SET user_id=NULL, assigned_to=NULL WHERE user_id=$1 OR assigned_to=$1', [uid]);
    await client.query('DELETE FROM ticket_assignees WHERE user_id=$1', [uid]);
    await client.query('UPDATE meetings SET user_id=NULL WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM meeting_shares WHERE shared_by=$1 OR shared_to=$1', [uid]);
    await client.query('DELETE FROM messages WHERE sender_id=$1 OR recipient_id=$1', [uid]);
    await client.query('UPDATE announcements SET created_by=NULL WHERE created_by=$1', [uid]);
    await client.query('UPDATE projects SET client_id=NULL WHERE client_id=$1', [uid]);
    await client.query('DELETE FROM daily_reports WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM calendar WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM audit_logs WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM group_members WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM users WHERE id=$1', [uid]);
    await client.query('COMMIT');
    logAudit(req.user, 'DELETE', 'users', uid, 'Deleted client account');
    res.json({ message: 'Client deleted' });
  } catch (e) {
    await client.query('ROLLBACK').catch(() => {});
    res.status(500).json({ error: e.message });
  } finally {
    client.release();
  }
});

app.post('/api/login', rateLimiter(10, 60000), async (req, res) => {
  try {
    const { email, password } = req.body;
    const identifier = String(email || '').trim();
    const result = await dbq('SELECT * FROM users WHERE email=LOWER($1) OR client_code=$1', [identifier]);
    if (!result.rows.length) return res.status(401).json({ error: 'Invalid email or password' });
    const user = result.rows[0];
    if (!(await bcrypt.compare(password, user.password)))
      return res.status(401).json({ error: 'Invalid email or password' });
    delete user.password;
    const token = jwt.sign(
      { id: user.id, name: user.name, email: user.email, role: user.role, department: user.department, avatar: user.avatar, client_code: user.client_code },
      process.env.JWT_SECRET, { expiresIn: '7d' }
    );
    res.json({ token, user });
  } catch (e) { res.status(500).json({ error: 'An error occurred' }); }
});

// ─── Dashboard Data ───

app.get('/api/dashboard', auth(), cacheMiddleware(3000), async (req, res) => {
  try {
    const role = req.user.role;
    const userId = req.user.id;
    let data = {};

    // Employee common data
    const emp = await dbq(
      `SELECT e.*, u.name, u.email, u.department, u.avatar FROM employees e
       JOIN users u ON u.id = e.user_id WHERE e.user_id=$1`, [userId]
    );
    if (emp.rows.length) data.employee = emp.rows[0];

    // Attendance
    const month = new Date().getMonth() + 1;
    const year = new Date().getFullYear();
    data.attendance = (await dbq(
      `SELECT COUNT(*) as present FROM attendance
       WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1) AND status='present'
       AND EXTRACT(MONTH FROM date)=$2 AND EXTRACT(YEAR FROM date)=$3`,
      [userId, month, year]
    )).rows[0];

    // Leave balance
    data.leaveBalance = (await dbq(
      `SELECT COUNT(*) FROM leave_requests WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1)
       AND status='approved' AND EXTRACT(YEAR FROM start_date)=$2`, [userId, year]
    )).rows[0];

    // Announcements
    data.announcements = (await dbq(
      `SELECT * FROM announcements WHERE audience IN ('all', $1) ORDER BY created_at DESC LIMIT 5`,
      [role === 'client' ? 'clients' : 'internal']
    )).rows;
    data.announcementCount = (await dbq(
      `SELECT COUNT(*) FROM announcements WHERE audience IN ('all', $1)`,
      [role === 'client' ? 'clients' : 'internal']
    )).rows[0];

    // Tickets
    data.tickets = (await dbq(
      'SELECT * FROM support_tickets WHERE user_id=$1 OR assigned_to=$1 ORDER BY created_at DESC LIMIT 5',
      [userId]
    )).rows;

    // Role-specific data
    if (['admin', 'hr_manager'].includes(role)) {
      data.employees = (await dbq('SELECT COUNT(*) FROM employees')).rows[0];
      data.pendingLeaves = (await dbq(
        "SELECT COUNT(*) FROM leave_requests WHERE status='pending'"
      )).rows[0];
      data.openPositions = (await dbq(
        "SELECT COUNT(*) FROM recruitment WHERE status='open'"
      )).rows[0];
      data.activeProjects = (await dbq(
        "SELECT COUNT(*) FROM projects WHERE status != 'completed'"
      )).rows[0];
      data.attendanceRate = (await dbq(
        `SELECT ROUND(AVG(CASE WHEN status='present' THEN 100 ELSE 0 END),0) FROM attendance WHERE EXTRACT(MONTH FROM date)=$1 AND EXTRACT(YEAR FROM date)=$2`,
        [month, year]
      )).rows[0];
      data.recentEmployees = (await dbq(
        `SELECT u.name, u.department, e.status, e.joining_date FROM employees e
         JOIN users u ON u.id = e.user_id ORDER BY e.created_at DESC LIMIT 5`
      )).rows;
      data.pendingLeaveRequests = (await dbq(
        `SELECT lr.*, u.name FROM leave_requests lr
         JOIN employees e ON e.id=lr.employee_id
         JOIN users u ON u.id=e.user_id
         WHERE lr.status='pending' ORDER BY lr.created_at DESC LIMIT 5`
      )).rows;
    }

    if (role === 'team_leader') {
      data.teamMembers = (await dbq(
        `SELECT COUNT(*) FROM employees e JOIN users u ON u.id=e.user_id
         WHERE u.department=(SELECT department FROM users WHERE id=$1)`, [userId]
      )).rows[0];
      data.taskCount = (await dbq(
        `SELECT COUNT(*) FROM tasks t JOIN projects p ON p.id=t.project_id
         JOIN users pu ON pu.id=p.lead_id
         WHERE pu.department=(SELECT department FROM users WHERE id=$1)
         AND t.status NOT IN ('completed','done')`, [userId]
      )).rows[0];
      data.tasksByAssignee = (await dbq(
        `SELECT u.id, u.name, COUNT(t.id) as open_tasks,
                COUNT(t.id) FILTER (WHERE t.status IN ('done','completed')) as done_tasks
         FROM users u
         LEFT JOIN tasks t ON t.assigned_to=u.id
         WHERE u.department=(SELECT department FROM users WHERE id=$1)
         GROUP BY u.id, u.name ORDER BY open_tasks DESC`, [userId]
      )).rows;
      data.teamInactivity = (await dbq(
        `SELECT u.id, u.name, u.department,
                (SELECT MAX(dr.report_date) FROM daily_reports dr WHERE dr.user_id=u.id) as last_report,
                (SELECT MAX(a.date) FROM attendance a JOIN employees e2 ON e2.id=a.employee_id WHERE e2.user_id=u.id) as last_checkin,
                (SELECT status FROM daily_reports dr2 WHERE dr2.user_id=u.id ORDER BY dr2.report_date DESC LIMIT 1) as last_report_status
         FROM users u
         WHERE u.department=(SELECT department FROM users WHERE id=$1)
         ORDER BY last_report ASC NULLS FIRST`, [userId]
      )).rows;
      data.pendingApprovals = (await dbq(
        `SELECT lr.*, u.name FROM leave_requests lr
         JOIN employees e ON e.id=lr.employee_id
         JOIN users u ON u.id=e.user_id
         WHERE lr.status='pending' AND u.department=(SELECT department FROM users WHERE id=$1)
         LIMIT 5`, [userId]
      )).rows;
      data.teamAttendance = (await dbq(
        `SELECT ROUND(AVG(CASE WHEN a.status='present' THEN 100 ELSE 0 END),0)
         FROM attendance a
         JOIN employees e ON e.id=a.employee_id
         JOIN users u ON u.id=e.user_id
         WHERE u.department=(SELECT department FROM users WHERE id=$1)
         AND EXTRACT(MONTH FROM a.date)=$2`, [userId, month]
      )).rows[0];
      data.teamProjects = (await dbq(
        `SELECT COUNT(*) FROM projects p JOIN users u ON u.id=p.lead_id
         WHERE u.department=(SELECT department FROM users WHERE id=$1) AND p.status != 'completed'`, [userId]
      )).rows[0];
    }

    if (role === 'client') {
      data.projects = (await dbq(
        'SELECT COUNT(*) FROM projects WHERE client_id=$1', [userId]
      )).rows[0];
      data.meetings = (await dbq(
        'SELECT * FROM meetings WHERE user_id=$1 ORDER BY date DESC LIMIT 5', [userId]
      )).rows;
      data.openTickets = (await dbq(
        "SELECT COUNT(*) FROM support_tickets WHERE user_id=$1 AND status='open'", [userId]
      )).rows[0];
    }

    if (role === 'project_manager') {
      data.activeProjects = (await dbq(
        "SELECT COUNT(*) FROM projects WHERE status NOT IN ('completed') AND lead_id=$1", [userId]
      )).rows[0];
      data.teamSize = (await dbq(
        `SELECT COUNT(DISTINCT assigned_to) FROM tasks t
         JOIN projects p ON p.id=t.project_id WHERE p.lead_id=$1`, [userId]
      )).rows[0];
      data.activeTasks = (await dbq(
        `SELECT COUNT(*) FROM tasks t JOIN projects p ON p.id=t.project_id
         WHERE p.lead_id=$1 AND t.status IN ('todo','pending','in_progress','review')`, [userId]
      )).rows[0];
      data.upcomingMilestones = (await dbq(
        `SELECT COUNT(*) FROM tasks t JOIN projects p ON p.id=t.project_id
         WHERE p.lead_id=$1 AND t.status NOT IN ('completed','done')
         AND t.due_date IS NOT NULL AND t.due_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '14 days'`, [userId]
      )).rows[0];
      data.projectProgress = (await dbq(
        `SELECT p.name, p.deadline, p.status FROM projects p WHERE p.lead_id=$1 ORDER BY p.deadline ASC LIMIT 5`, [userId]
      )).rows;
    }

    // Shared keys for all dashboard types
    data.activeGroups = (await dbq(
      'SELECT COUNT(*) FROM users WHERE department IS NOT NULL'
    )).rows[0];
    data.avgProgress = (await dbq(
      'SELECT ROUND(AVG(progress),0) as "avgProgress" FROM projects WHERE progress IS NOT NULL'
    )).rows[0] || { avgProgress: 0 };

    if (role === 'hr_support') {
      data.openTickets = (await dbq(
        "SELECT COUNT(*) FROM support_tickets WHERE status='open'"
      )).rows[0];
      data.recentTickets = (await dbq(
        `SELECT st.*, u.name FROM support_tickets st
         JOIN users u ON u.id=st.user_id ORDER BY st.created_at DESC LIMIT 5`
      )).rows;
    }

    if (role === 'business_dev') {
      data.clients = (await dbq(
        "SELECT COUNT(*) FROM users WHERE role='client'"
      )).rows[0];
      data.activeProjects = (await dbq(
        "SELECT COUNT(*) FROM projects WHERE status != 'completed'"
      )).rows[0];
      data.openTickets = (await dbq(
        "SELECT COUNT(*) FROM support_tickets WHERE user_id=$1 AND status='open'", [userId]
      )).rows[0];
      data.meetings = (await dbq(
        'SELECT * FROM meetings WHERE user_id=$1 ORDER BY date ASC, time ASC LIMIT 5', [userId]
      )).rows;
      data.currentProjects = (await dbq(
        `SELECT p.id, p.name, p.status, p.progress, p.deadline, u.name as client_name
         FROM projects p LEFT JOIN users u ON u.id=p.client_id
         ORDER BY p.deadline ASC LIMIT 5`
      )).rows;
      data.recentClients = (await dbq(
        `SELECT id, name, email, department, client_code FROM users WHERE role='client' ORDER BY created_at DESC LIMIT 5`
      )).rows;
    }

    // Today's presence status for every role (present / on leave / absent)
    try {
      const empId = (await dbq('SELECT id FROM employees WHERE user_id=$1', [userId])).rows[0]?.id;
      if (empId) {
        const today = (await dbq(
          "SELECT check_in, check_out FROM attendance WHERE employee_id=$1 AND date=CURRENT_DATE", [empId]
        )).rows[0];
        const onLeave = (await dbq(
          `SELECT id FROM leave_requests WHERE employee_id=$1 AND status='approved' AND CURRENT_DATE BETWEEN start_date AND end_date`, [empId]
        )).rows.length > 0;
        data.todayStatus = onLeave ? 'on_leave' : (today ? (today.check_out ? 'checked_out' : 'present') : 'absent');
        data.todayAttendance = today || null;
      } else {
        data.todayStatus = 'n/a';
        data.todayAttendance = null;
      }
    } catch (_) {
      data.todayStatus = 'n/a';
    }

    res.json(data);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── User Routes ───

app.get('/api/profile', auth(), async (req, res) => {
  try {
    const result = await dbq(
      'SELECT id, name, email, role, department, phone, avatar, created_at FROM users WHERE id=$1',
      [req.user.id]
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/profile', auth(), async (req, res) => {
  try {
    const { name, phone } = req.body;
    const finalName = String(name || req.user.name).trim().substring(0, 255);
    const result = await dbq(
      'UPDATE users SET name=$1, phone=$2, updated_at=NOW() WHERE id=$3 RETURNING id,name,email,role,department,phone,avatar',
      [finalName, phone || null, req.user.id]
    );
    const user = result.rows[0];
    if (!user) return res.status(404).json({ error: 'User not found' });
    // Issue a fresh token so the updated name/avatar appear everywhere immediately
    const token = jwt.sign(
      { id: user.id, name: user.name, email: user.email, role: user.role, department: user.department, avatar: user.avatar },
      process.env.JWT_SECRET, { expiresIn: '7d' }
    );
    res.json({ ...user, token });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Password Change ───
app.put('/api/profile/password', auth(), async (req, res) => {
  try {
    const { current_password, new_password } = req.body;
    if (!current_password || !new_password) {
      return res.status(400).json({ error: 'Current and new password are required' });
    }
    const pwdError = validatePassword(new_password);
    if (pwdError) return res.status(400).json({ error: pwdError });
    const user = await dbq('SELECT password FROM users WHERE id=$1', [req.user.id]);
    if (!user.rows.length) return res.status(404).json({ error: 'User not found' });
    if (!(await bcrypt.compare(current_password, user.rows[0].password))) {
      return res.status(400).json({ error: 'Current password is incorrect' });
    }
    const hash = await bcrypt.hash(new_password, 10);
    await dbq('UPDATE users SET password=$1, updated_at=NOW() WHERE id=$2', [hash, req.user.id]);
    res.json({ message: 'Password updated successfully' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Leave Routes ───

app.get('/api/leaves', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq(
      `SELECT lr.*, u.name as approved_by_name FROM leave_requests lr
       LEFT JOIN users u ON u.id=lr.approved_by
       WHERE lr.employee_id=(SELECT id FROM employees WHERE user_id=$1)
       ORDER BY lr.created_at DESC LIMIT $2 OFFSET $3`, [req.user.id, limit, offset]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM leave_requests WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1)', [req.user.id]);
    res.json({
      data: result.rows,
      total: parseInt(countResult.rows[0].count),
      limit,
      offset
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/leaves', auth(), async (req, res) => {
  try {
    const { leave_type, start_date, end_date, reason } = req.body;
    const validTypes = ['sick', 'vacation', 'personal', 'medical', 'other'];
    const type = String(leave_type || '').trim().toLowerCase();
    if (!validTypes.includes(type)) {
      return res.status(400).json({ error: 'Invalid leave type' });
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(start_date || '') || !/^\d{4}-\d{2}-\d{2}$/.test(end_date || '')) {
      return res.status(400).json({ error: 'Valid start and end dates are required' });
    }
    if (end_date < start_date) {
      return res.status(400).json({ error: 'End date cannot be before start date' });
    }
    let emp = await dbq('SELECT id FROM employees WHERE user_id=$1', [req.user.id]);
    if (!emp.rows.length) {
      const empCode = 'EMP' + String(req.user.id).padStart(4, '0');
      emp = await dbq(
        `INSERT INTO employees (user_id, employee_code, joining_date, status) VALUES ($1, $2, CURRENT_DATE, 'active') RETURNING id`,
        [req.user.id, empCode]
      );
    }
    const empId = emp.rows[0].id;
    const result = await dbq(
      `INSERT INTO leave_requests (employee_id, leave_type, start_date, end_date, reason)
       VALUES ($1,$2,$3,$4,$5) RETURNING *`,
      [empId, type, start_date, end_date, String(reason || '').substring(0, 2000)]
    );
    const leaveReq = result.rows[0];

    // 📋 Send in-app notification to all HR Managers & Admins
    const approvers = await dbq("SELECT id FROM users WHERE role IN ('hr_manager', 'admin') AND id != $1", [req.user.id]);
    for (const appr of approvers.rows) {
      await dbq(
        `INSERT INTO notifications (user_id, title, body, link) VALUES ($1,$2,$3,$4)`,
        [
          appr.id,
          `📋 New Leave Request from ${req.user.name || 'Team Member'}`,
          `${req.user.name || 'User'} requested ${type} leave (${start_date} to ${end_date}).`,
          'leave-requests.html'
        ]
      ).catch(() => {});
    }

    res.json(leaveReq);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/leaves/:id/approve', auth(['admin','hr_manager','team_leader']), async (req, res) => {
  try {
    if (req.user.role === 'team_leader') {
      const lr = await dbq(
        `SELECT u.department FROM leave_requests lr
         JOIN employees e ON e.id=lr.employee_id
         JOIN users u ON u.id=e.user_id WHERE lr.id=$1`, [req.params.id]
      );
      if (!lr.rows.length) return res.status(404).json({ error: 'Leave not found' });
      if (lr.rows[0].department !== req.user.department) {
        return res.status(403).json({ error: 'You can only approve leaves within your department' });
      }
    }
    const result = await dbq(
      `UPDATE leave_requests SET status='approved', approved_by=$1, reviewed_at=NOW() WHERE id=$2 RETURNING *`,
      [req.user.id, req.params.id]
    );
    if (result.rows.length) logAudit(req.user, 'APPROVE', 'leaves', req.params.id, 'Approved leave request');
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Attendance Routes ───

app.post('/api/attendance/checkin', auth(), async (req, res) => {
  try {
    const emp = await dbq('SELECT id FROM employees WHERE user_id=$1', [req.user.id]);
    if (!emp.rows.length) return res.status(400).json({ error: 'Employee record not found' });
    const result = await dbq(
      `INSERT INTO attendance (employee_id, check_in, status)
       VALUES ($1, CURRENT_TIME, 'present')
       ON CONFLICT (employee_id, date) DO UPDATE SET check_in=CURRENT_TIME RETURNING *`,
      [emp.rows[0].id]
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/attendance/checkout', auth(), async (req, res) => {
  try {
    const report = await dbq(
      'SELECT id FROM daily_reports WHERE user_id=$1 AND report_date=CURRENT_DATE',
      [req.user.id]
    );
    if (!report.rows.length) {
      return res.status(400).json({ code: 'REPORT_REQUIRED', error: 'You must submit your daily report before signing out' });
    }
    const emp = await dbq('SELECT id FROM employees WHERE user_id=$1', [req.user.id]);
    if (!emp.rows.length) return res.status(400).json({ error: 'Employee record not found' });
    const result = await dbq(
      `UPDATE attendance SET check_out=CURRENT_TIME
       WHERE employee_id=$1 AND date=CURRENT_DATE RETURNING *`,
      [emp.rows[0].id]
    );
    if (!result.rows.length) return res.status(400).json({ error: 'No check-in record found for today' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Ticket Routes ───

app.post('/api/tickets', auth(), async (req, res) => {
  try {
    const { category, subject, description, priority, department, project_id, assignee_ids, send_to_role } = req.body;
    // Non-staff must route the ticket to a department/role
    if (!['admin', 'hr_manager', 'hr_support'].includes(req.user.role)) {
      const hasRoute = send_to_role || (Array.isArray(assignee_ids) && assignee_ids.length > 0);
      if (!hasRoute) {
        return res.status(400).json({ error: 'Please select a department/role to send this ticket to (Send To)' });
      }
    }
    const count = await dbq(
      `SELECT COALESCE(MAX(CAST(SUBSTRING(ticket_no FROM 4) AS INTEGER)), 0) + 1 as next_no FROM support_tickets`
    );
    const ticketNo = `TKT${String(parseInt(count.rows[0].next_no)).padStart(4, '0')}`;
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      const result = await client.query(
        `INSERT INTO support_tickets (ticket_no, user_id, category, subject, description, priority, department, project_id)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING *`,
        [ticketNo, req.user.id, category, subject, description, priority || 'medium', String(department || '').substring(0, 100) || null, parseInt(project_id) || null]
      );
      const ticket = result.rows[0];
      let assigneeList = Array.isArray(assignee_ids) ? [...new Set(assignee_ids.map(Number).filter(n => n > 0 && n !== req.user.id))] : [];
      // Non-staff "Send To" routing: auto-assign to everyone with the chosen role
      if (!assigneeList.length && send_to_role) {
        const roleUsers = await client.query('SELECT id FROM users WHERE role=$1', [send_to_role]);
        assigneeList = roleUsers.rows.map(r => r.id).filter(id => id !== req.user.id);
      }
      // Default fallback: if no assignee specified, target HR Support, HR Manager, and Admin staff
      if (!assigneeList.length) {
        const staffUsers = await client.query("SELECT id FROM users WHERE role IN ('hr_support', 'hr_manager', 'admin')");
        assigneeList = staffUsers.rows.map(r => r.id).filter(id => id !== req.user.id);
      }
      if (assigneeList.length) {
        const valid = await client.query('SELECT id FROM users WHERE id = ANY($1)', [assigneeList]);
        for (const u of valid.rows) {
          await client.query(
            'INSERT INTO ticket_assignees (ticket_id, user_id, assigned_by) VALUES ($1,$2,$3) ON CONFLICT DO NOTHING',
            [ticket.id, u.id, req.user.id]
          );
          // 🔔 Notify each targeted/assigned individual in real-time
          await client.query(
            `INSERT INTO notifications (user_id, title, body, link) VALUES ($1,$2,$3,$4)`,
            [
              u.id,
              `🎫 New Support Ticket #${ticketNo}: ${subject}`,
              `${req.user.name || 'User'} raised support ticket "${subject}" [Priority: ${(priority || 'medium').toUpperCase()}].`,
              'support-tickets.html'
            ]
          ).catch(() => {});
        }
      }
      await client.query('COMMIT');
      logAudit(req.user, 'CREATE', 'support_tickets', ticket.id, `Raised ticket ${ticketNo}${assigneeList.length ? ' (assigned to ' + assigneeList.length + ')' : ''}`);
      res.json(ticket);
    } catch (e) {
      await client.query('ROLLBACK').catch(() => {});
      throw e;
    } finally {
      client.release();
    }
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/tickets', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const department = String(req.query.department || '').trim().substring(0, 100);
    const role = req.user.role;
    const isStaff = ['hr_support', 'admin', 'hr_manager', 'team_leader', 'project_manager', 'business_dev'].includes(role);
    
    let where = [];
    let params = [];

    if (department) {
      params.push(department);
      where.push(`st.department=$${params.length}`);
    }

    const assignedUser = parseInt(req.query.assigned_user) || 0;
    if (assignedUser > 0 && isStaff) {
      params.push(assignedUser);
      where.push(`EXISTS (SELECT 1 FROM ticket_assignees ta3 WHERE ta3.ticket_id=st.id AND ta3.user_id=$${params.length})`);
    }

    if (req.query.assigned === '1' && isStaff) {
      params.push(req.user.id);
      where.push(`EXISTS (SELECT 1 FROM ticket_assignees ta WHERE ta.ticket_id=st.id AND ta.user_id=$${params.length})`);
    } else if (isStaff) {
      params.push(req.user.id);
      const uid1 = params.length;
      params.push(req.user.id);
      const uid2 = params.length;
      where.push(`(st.user_id=$${uid1} OR EXISTS (SELECT 1 FROM ticket_assignees ta WHERE ta.ticket_id=st.id AND ta.user_id=$${uid2}))`);
    } else {
      params.push(req.user.id);
      where.push(`st.user_id=$${params.length}`);
    }

    const whereSql = where.length ? 'WHERE ' + where.join(' AND ') : '';

    const countResult = await dbq(
      `SELECT COUNT(*) FROM support_tickets st ${whereSql}`,
      params
    );

    const queryParams = [...params, limit, offset];
    const limitIdx = queryParams.length - 1;
    const offsetIdx = queryParams.length;

    const result = await dbq(
      `SELECT st.*, u.name as creator_name,
              COALESCE((SELECT array_agg(ta2.user_id) FROM ticket_assignees ta2 WHERE ta2.ticket_id=st.id), '{}') as assignee_ids
       FROM support_tickets st JOIN users u ON u.id=st.user_id
       ${whereSql} ORDER BY st.created_at DESC LIMIT $${limitIdx} OFFSET $${offsetIdx}`,
      queryParams
    );

    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Employee Management (admin/hr_manager) ───

app.get('/api/employees', auth(['admin','hr_manager','business_dev','project_manager','team_leader','hr_support']), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq(
      `SELECT u.id, u.name, u.email, u.department, u.role, u.phone, u.avatar,
              e.id as employee_id, e.employee_code, e.designation, e.joining_date, e.salary, COALESCE(e.status, 'active') as status
       FROM users u LEFT JOIN employees e ON e.user_id = u.id
       ORDER BY u.id DESC LIMIT $1 OFFSET $2`, [limit, offset]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM users');
    res.json({
      data: result.rows,
      total: parseInt(countResult.rows[0].count),
      limit,
      offset
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Projects ───

app.get('/api/projects', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    let result, countResult;
    if (req.user.role === 'client') {
      result = await dbq('SELECT * FROM projects WHERE client_id=$1 ORDER BY created_at DESC LIMIT $2 OFFSET $3', [req.user.id, limit, offset]);
      countResult = await dbq('SELECT COUNT(*) FROM projects WHERE client_id=$1', [req.user.id]);
    } else if (req.user.role === 'project_manager') {
      result = await dbq('SELECT * FROM projects WHERE lead_id=$1 ORDER BY created_at DESC LIMIT $2 OFFSET $3', [req.user.id, limit, offset]);
      countResult = await dbq('SELECT COUNT(*) FROM projects WHERE lead_id=$1', [req.user.id]);
    } else {
      result = await dbq('SELECT * FROM projects ORDER BY created_at DESC LIMIT $1 OFFSET $2', [limit, offset]);
      countResult = await dbq('SELECT COUNT(*) FROM projects');
    }
    res.json({
      data: result.rows,
      total: parseInt(countResult.rows[0].count),
      limit,
      offset
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Recruitment (admin/hr_manager) ───

app.get('/api/recruitment', auth(['admin','hr_manager','hr_support']), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq('SELECT * FROM recruitment ORDER BY created_at DESC LIMIT $1 OFFSET $2', [limit, offset]);
    const countResult = await dbq('SELECT COUNT(*) FROM recruitment');
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/recruitment', auth(['admin','hr_manager','hr_support']), async (req, res) => {
  try {
    const { position, department, openings } = req.body;
    const result = await dbq(
      'INSERT INTO recruitment (position, department, openings) VALUES ($1,$2,$3) RETURNING *',
      [position, department, openings || 1]
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Public Careers (open positions for careers.html) ───

app.get('/api/careers', async (req, res) => {
  try {
    const result = await dbq(
      `SELECT id, position, department, openings, status, created_at
       FROM recruitment WHERE status IN ('open','in_progress')
       ORDER BY created_at DESC`
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Public Blogs (published posts for blogs.html) ───

app.get('/api/blogs', async (req, res) => {
  try {
    const result = await dbq(
      `SELECT b.id, b.title, b.excerpt, b.content, b.created_at, b.updated_at, u.name as author
       FROM blogs b LEFT JOIN users u ON u.id=b.author_id
       WHERE b.published=TRUE ORDER BY b.created_at DESC`
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Public Contact form (index.html #contact) ───

app.post('/api/contact', async (req, res) => {
  try {
    const name = String(req.body.name || '').trim().substring(0, 255);
    const email = String(req.body.email || '').trim().toLowerCase().substring(0, 255);
    const message = String(req.body.message || '').trim().substring(0, 5000);
    if (!name || !email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || !message) {
      return res.status(400).json({ error: 'Please provide your name, a valid email, and a message' });
    }
    console.log(`[CONTACT] ${name} <${email}>: ${message.substring(0, 120)}`);
    await sendEmail(process.env.SMTP_TO || 'contact@lionix.com',
      `[LIONIX] New enquiry from ${name}`,
      `<h2>Website enquiry</h2><p><strong>Name:</strong> ${name.replace(/</g, '&lt;')}</p>
       <p><strong>Email:</strong> ${email}</p><p><strong>Message:</strong></p>
       <p style="white-space:pre-wrap;">${message.replace(/</g, '&lt;')}</p>`);
    res.json({ message: 'Thank you! We will get back to you shortly.' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Blog Management (admin / hr_manager / hr_support) ───

const BLOG_ROLES = ['admin', 'hr_manager', 'hr_support'];

app.get('/api/blogs/manage', auth(BLOG_ROLES), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT b.*, u.name as author FROM blogs b LEFT JOIN users u ON u.id=b.author_id ORDER BY b.created_at DESC`
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/blogs', auth(BLOG_ROLES), async (req, res) => {
  try {
    const { title, excerpt, content, published, image_url } = req.body;
    if (!title || !String(title).trim() || !content || !String(content).trim()) {
      return res.status(400).json({ error: 'Title and content are required' });
    }
    const result = await dbq(
      `INSERT INTO blogs (title, excerpt, content, author_id, published, image_url) VALUES ($1,$2,$3,$4,$5,$6) RETURNING *`,
      [String(title).trim().substring(0, 255), String(excerpt || '').trim().substring(0, 500), String(content), req.user.id, published !== false, String(image_url || '').trim().substring(0, 500) || null]
    );
    logAudit(req.user, 'CREATE', 'blogs', result.rows[0].id, 'Created blog: ' + String(title).trim().substring(0, 80));
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/blogs/:id', auth(BLOG_ROLES), async (req, res) => {
  try {
    const allowed = ['title', 'excerpt', 'content', 'published', 'image_url'];
    const fields = [];
    const values = [];
    let idx = 1;
    for (const key of allowed) {
      if (req.body[key] !== undefined) {
        if (key === 'title') { fields.push(`title=$${idx++}`); values.push(String(req.body[key]).trim().substring(0, 255)); }
        else if (key === 'excerpt') { fields.push(`excerpt=$${idx++}`); values.push(String(req.body[key]).trim().substring(0, 500)); }
        else { fields.push(`${key}=$${idx++}`); values.push(req.body[key]); }
      }
    }
    if (!fields.length) return res.status(400).json({ error: 'No fields to update' });
    values.push(req.params.id);
    const result = await dbq(
      `UPDATE blogs SET ${fields.join(', ')}, updated_at=NOW() WHERE id=$${idx} RETURNING *`, values
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Blog not found' });
    logAudit(req.user, 'UPDATE', 'blogs', parseInt(req.params.id), 'Updated blog');
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/blogs/:id', auth(BLOG_ROLES), async (req, res) => {
  try {
    await dbq('DELETE FROM blogs WHERE id=$1', [req.params.id]);
    logAudit(req.user, 'DELETE', 'blogs', parseInt(req.params.id), 'Deleted blog');
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Payroll ───

app.get('/api/payroll', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq(
      `SELECT p.*, u.name, u.department FROM payroll p
       JOIN employees e ON e.id=p.employee_id
       JOIN users u ON u.id=e.user_id
       ORDER BY p.year DESC, p.month DESC LIMIT $1 OFFSET $2`, [limit, offset]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM payroll');
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Meetings ───

app.get('/api/meetings', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq(
      `SELECT m.*, (SELECT COUNT(*) FROM meeting_shares s WHERE s.meeting_id=m.id) as shared_count
       FROM meetings m WHERE m.user_id=$1 ORDER BY m.date DESC, m.time DESC LIMIT $2 OFFSET $3`, [req.user.id, limit, offset]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM meetings WHERE user_id=$1', [req.user.id]);
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Single Employee Detail ───
app.get('/api/employees/:id(\\d+)', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT u.id, u.name, u.email, u.department, u.role, u.phone, u.avatar,
              e.employee_code, e.designation, e.joining_date, e.salary, e.status
       FROM users u JOIN employees e ON e.user_id = u.id
       WHERE e.id=$1`,
      [req.params.id]
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Employee not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/employees/:id', auth(['admin','hr_manager']), async (req, res) => {
  try {
    // Employee-only updatable fields (employees table)
    const empFields = ['designation', 'joining_date', 'salary', 'status'];
    // User-only updatable fields (users table)
    const userFields = ['name', 'email', 'phone', 'department'];
    // role is NOT in either list to prevent privilege escalation

    const empSets = [];
    const empVals = [];
    const userSets = [];
    const userVals = [];
    let eIdx = 1, uIdx = 1;

    for (const key of empFields) {
      if (req.body[key] !== undefined) {
        empSets.push(`${key}=$${eIdx++}`);
        empVals.push(req.body[key]);
      }
    }
    for (const key of userFields) {
      if (req.body[key] !== undefined) {
        userSets.push(`${key}=$${uIdx++}`);
        userVals.push(req.body[key]);
      }
    }

    // Update employees table
    if (empSets.length) {
      empVals.push(req.params.id);
      await dbq(`UPDATE employees SET ${empSets.join(', ')} WHERE id=$${eIdx}`, empVals);
    }

    // Update users table — find user_id from employee first
    if (userSets.length) {
      const empRow = await dbq('SELECT user_id FROM employees WHERE id=$1', [req.params.id]);
      if (empRow.rows.length) {
        userVals.push(empRow.rows[0].user_id);
        await dbq(`UPDATE users SET ${userSets.join(', ')}, updated_at=NOW() WHERE id=$${uIdx}`, userVals);
      }
    }

    // Return the updated employee with user info
    const result = await dbq(
      `SELECT u.id, u.name, u.email, u.department, u.role, u.phone, u.avatar,
              e.employee_code, e.designation, e.joining_date, e.salary, e.status
       FROM users u JOIN employees e ON e.user_id = u.id
       WHERE e.id=$1`,
      [req.params.id]
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Employee not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/employees', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const { user_id, employee_code, designation, joining_date, salary } = req.body;
    let code = employee_code;
    if (!code) {
      const count = await dbq('SELECT COUNT(*) FROM employees');
      code = `EMP${String(parseInt(count.rows[0].count) + 1).padStart(4, '0')}`;
    }
    const result = await dbqRetry(
      `INSERT INTO employees (user_id, employee_code, designation, joining_date, salary, status) VALUES ($1,$2,$3,$4,$5,'active') RETURNING *`,
      [user_id, code, designation, joining_date, salary]
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Auto-Generate Employee IDs (Admin & HR Manager Access Only) ───
const generateUniqueEmployeeCode = async (prefix = 'EMP-2026-') => {
  const pfx = (prefix || 'EMP-2026-').trim().toUpperCase();
  const res = await dbq('SELECT employee_code FROM employees WHERE employee_code IS NOT NULL');
  const existing = new Set(res.rows.map(r => String(r.employee_code || '').trim().toUpperCase()));

  let maxNum = 0;
  res.rows.forEach(r => {
    const digits = String(r.employee_code || '').replace(/\D/g, '');
    const num = parseInt(digits, 10);
    if (!isNaN(num) && num > maxNum) maxNum = num;
  });

  let nextNum = maxNum + 1;
  let code = `${pfx}${String(nextNum).padStart(4, '0')}`;
  while (existing.has(code)) {
    nextNum++;
    code = `${pfx}${String(nextNum).padStart(4, '0')}`;
  }
  return code;
};

app.get('/api/employees/next-code', auth(['admin', 'hr_manager']), async (req, res) => {
  try {
    const prefix = (req.query.prefix || 'EMP-2026-').trim().toUpperCase();
    const nextCode = await generateUniqueEmployeeCode(prefix);
    
    const users = await dbq(
      `SELECT u.id, u.name, u.email, u.role, u.department, e.employee_code, e.id as employee_id
       FROM users u LEFT JOIN employees e ON e.user_id = u.id
       ORDER BY u.name`
    );
    res.json({ nextCode, users: users.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/employees/auto-generate-id', auth(['admin', 'hr_manager']), async (req, res) => {
  try {
    const { user_id, prefix } = req.body;
    const pfx = (prefix || 'EMP-2026-').trim().toUpperCase();

    // Single user ID generation
    if (user_id) {
      const user = await dbq('SELECT id, name, role FROM users WHERE id=$1', [user_id]);
      if (!user.rows.length) return res.status(404).json({ error: 'User not found' });
      
      const generatedCode = await generateUniqueEmployeeCode(pfx);
      
      let emp = await dbq('SELECT id FROM employees WHERE user_id=$1', [user_id]);
      if (emp.rows.length) {
        await dbq('UPDATE employees SET employee_code=$1 WHERE user_id=$2', [generatedCode, user_id]);
      } else {
        await dbq(
          `INSERT INTO employees (user_id, employee_code, joining_date, status) VALUES ($1, $2, CURRENT_DATE, 'active')`,
          [user_id, generatedCode]
        );
      }

      logAudit(req.user, 'GENERATE_EMP_ID', 'employees', user_id, `Generated Employee ID ${generatedCode} for ${user.rows[0].name}`);
      return res.json({ success: true, employee_code: generatedCode, user_name: user.rows[0].name });
    }

    // Batch auto-generate for all unassigned users
    const unassigned = await dbq(
      `SELECT u.id, u.name, u.role FROM users u 
       LEFT JOIN employees e ON e.user_id = u.id 
       WHERE e.employee_code IS NULL OR e.id IS NULL`
    );

    const generatedList = [];
    for (const u of unassigned.rows) {
      const code = await generateUniqueEmployeeCode(pfx);
      let emp = await dbq('SELECT id FROM employees WHERE user_id=$1', [u.id]);
      if (emp.rows.length) {
        await dbq('UPDATE employees SET employee_code=$1 WHERE user_id=$2', [code, u.id]);
      } else {
        await dbq(
          `INSERT INTO employees (user_id, employee_code, joining_date, status) VALUES ($1, $2, CURRENT_DATE, 'active')`,
          [u.id, code]
        );
      }
      generatedList.push({ user_id: u.id, name: u.name, employee_code: code });
    }

    logAudit(req.user, 'BATCH_GENERATE_EMP_IDS', 'employees', null, `Auto-generated ${generatedList.length} Employee IDs`);
    res.json({ success: true, count: generatedList.length, generated: generatedList });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/attendance', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    if (req.query.mine === '1') {
      const result = await dbq(
        `SELECT * FROM attendance WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1) ORDER BY date DESC LIMIT $2 OFFSET $3`,
        [req.user.id, limit, offset]
      );
      const countResult = await dbq('SELECT COUNT(*) FROM attendance WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1)', [req.user.id]);
      res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
    } else if (['admin','hr_manager'].includes(req.user.role)) {
      const result = await dbq(
        `SELECT a.*, u.name, e.employee_code FROM attendance a JOIN employees e ON e.id=a.employee_id JOIN users u ON u.id=e.user_id ORDER BY a.date DESC, a.employee_id LIMIT $1 OFFSET $2`, [limit, offset]
      );
      const countResult = await dbq('SELECT COUNT(*) FROM attendance');
      res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
    } else {
      const result = await dbq(
        `SELECT * FROM attendance WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1) ORDER BY date DESC LIMIT $2 OFFSET $3`,
        [req.user.id, limit, offset]
      );
      const countResult = await dbq('SELECT COUNT(*) FROM attendance WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1)', [req.user.id]);
      res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
    }
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/leaves/all', auth(['admin','hr_manager','team_leader','project_manager','hr_support','business_dev']), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const deptScoped = req.user.role === 'team_leader' && req.user.department;
    const where = deptScoped ? ' WHERE u.department=$1' : '';
    const params = deptScoped ? [req.user.department, limit, offset] : [limit, offset];
    const offsetIdx = params.length;
    const limitIdx = offsetIdx - 1;
    const result = await dbq(
      `SELECT lr.*, u.name as user_name, e.employee_code, u.department, approver.name as approved_by_name, e.user_id as employee_user_id FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN users u ON u.id=e.user_id LEFT JOIN users approver ON approver.id=lr.approved_by${where} ORDER BY lr.created_at DESC LIMIT $${limitIdx} OFFSET $${offsetIdx}`, params
    );
    const countWhere = deptScoped ? ' WHERE u.department=$1' : '';
    const countParams = deptScoped ? [req.user.department] : [];
    const countResult = await dbq(
      `SELECT COUNT(*) FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN users u ON u.id=e.user_id${countWhere}`, countParams
    );
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/leaves/:id/reject', auth(['admin','hr_manager','team_leader']), async (req, res) => {
  try {
    if (req.user.role === 'team_leader') {
      const lr = await dbq(
        `SELECT u.department FROM leave_requests lr
         JOIN employees e ON e.id=lr.employee_id
         JOIN users u ON u.id=e.user_id WHERE lr.id=$1`, [req.params.id]
      );
      if (!lr.rows.length) return res.status(404).json({ error: 'Leave not found' });
      if (lr.rows[0].department !== req.user.department) {
        return res.status(403).json({ error: 'You can only reject leaves within your department' });
      }
    }
    const result = await dbq(
      `UPDATE leave_requests SET status='rejected', approved_by=$1, reviewed_at=NOW() WHERE id=$2 RETURNING *`,
      [req.user.id, req.params.id]
    );
    if (result.rows.length) logAudit(req.user, 'REJECT', 'leaves', req.params.id, 'Rejected leave request');
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/projects', auth(['admin','hr_manager','project_manager','business_dev','team_leader']), async (req, res) => {
  try {
    const { name, description, lead_id, client_id, deadline, status, attachment_url } = req.body;
    const result = await dbq(
      `INSERT INTO projects (name, description, lead_id, client_id, deadline, status, attachment_url) VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *`,
      [name, description, lead_id, client_id, deadline, status || 'planning', String(attachment_url || '').trim().substring(0, 500) || null]
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/projects/:id', auth(['admin','hr_manager','project_manager','business_dev','team_leader']), async (req, res) => {
  try {
    const allowed = ['name','description','client_id','lead_id','deadline','budget','status','progress','attachment_url'];
    const fields = [];
    const values = [];
    let idx = 1;
    for (const key of allowed) {
      if (req.body[key] !== undefined) {
        fields.push(`${key}=$${idx++}`);
        values.push(req.body[key]);
      }
    }
    values.push(req.params.id);
    const result = await dbq(`UPDATE projects SET ${fields.join(', ')} WHERE id=$${idx} RETURNING *`, values);
    if (!result.rows.length) return res.status(404).json({ error: 'Project not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/projects/:id', auth(), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT p.*, u1.name as lead_name, u2.name as client_name FROM projects p LEFT JOIN users u1 ON u1.id=p.lead_id LEFT JOIN users u2 ON u2.id=p.client_id WHERE p.id=$1`,
      [req.params.id]
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Project not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// Single task lookup endpoint
app.get('/api/tasks/:id(\\d+)', auth(), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT t.*, u.name as assigned_to_name FROM tasks t
       LEFT JOIN users u ON u.id=t.assigned_to
       LEFT JOIN projects p ON p.id=t.project_id
       WHERE t.id=$1`,
      [req.params.id]
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Task not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Task Number Auto-Generator & Management ───
const generateUniqueTaskNumber = async (prefix = 'TSK-2026-') => {
  const pfx = (prefix || 'TSK-2026-').trim().toUpperCase();
  const res = await dbq('SELECT task_number FROM tasks WHERE task_number IS NOT NULL');
  const existing = new Set(res.rows.map(r => String(r.task_number || '').trim().toUpperCase()));

  let maxNum = 0;
  res.rows.forEach(r => {
    const str = String(r.task_number || '').trim();
    const match = str.match(/(\d+)$/);
    if (match) {
      const num = parseInt(match[1], 10);
      if (!isNaN(num) && num < 100000 && num > maxNum) maxNum = num;
    }
  });

  let nextNum = maxNum + 1;
  let code = `${pfx}${String(nextNum).padStart(4, '0')}`;
  while (existing.has(code)) {
    nextNum++;
    code = `${pfx}${String(nextNum).padStart(4, '0')}`;
  }
  return code;
};

app.get('/api/tasks/next-number', auth(['admin', 'hr_manager', 'team_leader', 'project_manager', 'business_dev', 'hr_support']), async (req, res) => {
  try {
    const prefix = (req.query.prefix || 'TSK-2026-').trim().toUpperCase();
    const nextTaskNumber = await generateUniqueTaskNumber(prefix);

    const users = await dbq(
      `SELECT u.id, u.name, u.email, u.role, u.department, e.employee_code 
       FROM users u LEFT JOIN employees e ON e.user_id = u.id 
       ORDER BY u.name`
    );

    const depts = await dbq(`SELECT DISTINCT department FROM users WHERE department IS NOT NULL AND department != '' ORDER BY department`);
    const projects = await dbq(`SELECT id, name FROM projects ORDER BY name`);

    res.json({ nextTaskNumber, users: users.rows, departments: depts.rows.map(r => r.department), projects: projects.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/tasks/:id(\\d+)/history', auth(), async (req, res) => {
  try {
    const taskId = req.params.id;
    const history = await dbq(
      `SELECT * FROM task_audit_history WHERE task_id=$1 ORDER BY created_at DESC`,
      [taskId]
    );
    res.json({ data: history.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/tasks', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 100;
    const offset = parseInt(req.query.offset) || 0;
    const { project_id, assigned_to, employee_id, department, status, priority, search } = req.query;

    const conditions = [];
    const values = [];

    const targetAssigned = assigned_to || employee_id;
    if (targetAssigned) {
      if (String(targetAssigned).startsWith('GROUP:')) {
        const groupDept = String(targetAssigned).replace('GROUP:', '').trim();
        values.push(groupDept);
        conditions.push(`LOWER(t.department) = LOWER($${values.length})`);
      } else {
        values.push(parseInt(targetAssigned));
        conditions.push(`t.assigned_to = $${values.length}`);
      }
    }

    if (department && department.trim()) {
      values.push(department.trim());
      conditions.push(`LOWER(t.department) = LOWER($${values.length})`);
    }

    if (status && status.trim() && status.trim().toLowerCase() !== 'all') {
      values.push(status.trim().toLowerCase());
      conditions.push(`LOWER(t.status) = $${values.length}`);
    }

    if (priority && priority.trim() && priority.trim().toLowerCase() !== 'all') {
      values.push(priority.trim().toLowerCase());
      conditions.push(`LOWER(t.priority) = $${values.length}`);
    }

    if (project_id) {
      values.push(parseInt(project_id));
      conditions.push(`t.project_id = $${values.length}`);
    }

    if (search && search.trim()) {
      values.push(`%${search.trim().toLowerCase()}%`);
      conditions.push(`(LOWER(t.task_number) LIKE $${values.length} OR LOWER(t.title) LIKE $${values.length} OR LOWER(COALESCE(t.description, '')) LIKE $${values.length})`);
    }

    // Employees only see their assigned tasks OR group tasks for their department
    const canManage = ['admin', 'hr_manager', 'team_leader', 'project_manager', 'business_dev', 'hr_support'].includes(req.user.role);
    if (!canManage) {
      values.push(req.user.id);
      const uIdIdx = values.length;
      values.push(req.user.department || '');
      const uDeptIdx = values.length;
      conditions.push(`(t.assigned_to = $${uIdIdx} OR (t.department IS NOT NULL AND LOWER(t.department) = LOWER($${uDeptIdx})) OR LOWER(t.department) = 'all staff' OR t.created_by = $${uIdIdx})`);
    }

    const where = conditions.length ? 'WHERE ' + conditions.join(' AND ') : '';

    const countResult = await dbq(
      `SELECT COUNT(*) FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to ${where}`,
      values
    );

    const queryParams = [...values, limit, offset];
    const limitIdx = queryParams.length - 1;
    const offsetIdx = queryParams.length;

    const result = await dbq(
      `SELECT t.*, 
              COALESCE(t.task_number, CONCAT('TSK-2026-', LPAD(t.id::text, 4, '0'))) as task_number,
              COALESCE(t.deadline, t.due_date) as deadline,
              COALESCE(u.name, CASE WHEN t.department IS NOT NULL THEN CONCAT('Group: ', t.department) ELSE 'Unassigned Group' END) as assigned_to_name, 
              u.email as assigned_to_email,
              u.role as assigned_to_role,
              cb.name as created_by_name,
              p.name as project_name
       FROM tasks t 
       LEFT JOIN users u ON u.id = t.assigned_to 
       LEFT JOIN users cb ON cb.id = t.created_by
       LEFT JOIN projects p ON p.id = t.project_id 
       ${where} 
       ORDER BY t.created_at DESC LIMIT $${limitIdx} OFFSET $${offsetIdx}`,
      queryParams
    );

    res.json({
      data: result.rows,
      total: parseInt(countResult.rows[0].count),
      limit,
      offset
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

const normalizeTaskStatus = (s) => {
  if (!s) return 'pending';
  const lower = String(s).trim().toLowerCase().replace(/\s+/g, '_');
  if (lower === 'todo' || lower === 'pending') return 'pending';
  if (lower === 'in_progress' || lower === 'in progress') return 'in_progress';
  if (lower === 'done' || lower === 'completed') return 'completed';
  if (lower === 'cancelled' || lower === 'canceled') return 'cancelled';
  return lower;
};

app.post('/api/tasks', auth(), async (req, res) => {
  try {
    const canManage = ['admin', 'hr_manager', 'team_leader', 'project_manager', 'business_dev', 'hr_support'].includes(req.user.role);
    if (!canManage) {
      return res.status(403).json({ error: 'Only Team Leads and Managers can create tasks' });
    }

    const { project_id, title, description, assigned_to, deadline, due_date, status, priority, department, task_number, assign_type } = req.body;
    if (!title || !title.trim()) return res.status(400).json({ error: 'Task title is required' });

    const generatedNumber = task_number ? task_number.trim().toUpperCase() : await generateUniqueTaskNumber('TSK-2026-');
    const taskDeadline = deadline || due_date || null;
    const taskStatus = normalizeTaskStatus(status);
    const taskPriority = (priority || 'medium').trim().toLowerCase();

    let taskDept = department ? department.trim() : null;
    let assignedUserId = null;

    if (assign_type === 'group' || (typeof assigned_to === 'string' && assigned_to.startsWith('GROUP:'))) {
      taskDept = String(assigned_to || department).replace('GROUP:', '').trim();
      assignedUserId = null;
    } else if (assigned_to && !isNaN(parseInt(assigned_to))) {
      assignedUserId = parseInt(assigned_to);
      if (!taskDept) {
        const u = await dbq('SELECT department FROM users WHERE id=$1', [assignedUserId]);
        if (u.rows.length) taskDept = u.rows[0].department;
      }
    }

    const result = await dbq(
      `INSERT INTO tasks (task_number, project_id, title, description, assigned_to, department, deadline, due_date, status, priority, created_by) 
       VALUES ($1,$2,$3,$4,$5,$6,$7,$7,$8,$9,$10) RETURNING *`,
      [generatedNumber, project_id ? parseInt(project_id) : null, title.trim(), description ? description.trim() : '', assignedUserId, taskDept, taskDeadline, taskStatus, taskPriority, req.user.id]
    );

    const newTask = result.rows[0];

    // Log in task_audit_history
    await dbq(
      `INSERT INTO task_audit_history (task_id, task_number, action, changed_by_id, changed_by_name, old_value, new_value, details)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8)`,
      [
        newTask.id,
        generatedNumber,
        'CREATED',
        req.user.id,
        req.user.name || 'Team Lead',
        'None',
        `Status: ${taskStatus}, Priority: ${taskPriority}`,
        `Task "${title.trim()}" created for ${assignedUserId ? 'User ID ' + assignedUserId : 'Group: ' + (taskDept || 'All Staff')}`
      ]
    ).catch(() => {});

    // Notify assigned employee or group members
    if (assignedUserId) {
      await dbq(
        `INSERT INTO notifications (user_id, title, body, link) VALUES ($1,$2,$3,$4)`,
        [
          assignedUserId,
          `📌 New Task Assigned: ${generatedNumber}`,
          `You have been assigned task "${title.trim()}" (Priority: ${taskPriority.toUpperCase()}, Deadline: ${taskDeadline || 'N/A'})`,
          'tasks.html'
        ]
      ).catch(() => {});
    } else if (taskDept) {
      await dbq(
        `INSERT INTO notifications (user_id, title, body, link)
         SELECT id, $1, $2, $3 FROM users WHERE LOWER(department) = LOWER($4) OR $4 = 'All Staff'`,
        [
          `📌 Group Task Assigned: ${generatedNumber}`,
          `New task "${title.trim()}" was assigned to your group/department (${taskDept}).`,
          'tasks.html',
          taskDept
        ]
      ).catch(() => {});
    }

    logAudit(req.user, 'CREATE_TASK', 'tasks', newTask.id, `Created task ${generatedNumber} - ${title.trim()}`);
    res.json(newTask);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/tasks/:id(\\d+)', auth(), async (req, res) => {
  try {
    const taskId = parseInt(req.params.id);
    const existing = await dbq(
      `SELECT t.*, u.name as assigned_to_name FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to WHERE t.id=$1`,
      [taskId]
    );
    if (!existing.rows.length) return res.status(404).json({ error: 'Task not found' });
    const oldTask = existing.rows[0];

    const canManage = ['admin', 'project_manager', 'team_leader', 'hr_manager', 'business_dev', 'hr_support'].includes(req.user.role);
    if (!canManage && oldTask.assigned_to !== req.user.id) {
      return res.status(403).json({ error: 'You can only update tasks assigned to you' });
    }

    const { title, description, assigned_to, deadline, due_date, status, priority, department, project_id } = req.body;
    const fields = [];
    const values = [];
    const changes = [];

    if (title !== undefined && title.trim() !== oldTask.title) {
      fields.push(`title=$${fields.length + 1}`);
      values.push(title.trim());
      changes.push(`Title: "${oldTask.title}" → "${title.trim()}"`);
    }
    if (description !== undefined && description !== oldTask.description) {
      fields.push(`description=$${fields.length + 1}`);
      values.push(description ? description.trim() : '');
      changes.push('Description updated');
    }
    if (status !== undefined) {
      const normalizedS = normalizeTaskStatus(status);
      if (normalizedS !== normalizeTaskStatus(oldTask.status)) {
        fields.push(`status=$${fields.length + 1}`);
        values.push(normalizedS);
        changes.push(`Status: "${oldTask.status}" → "${normalizedS}"`);
      }
    }
    if (priority !== undefined && priority.trim().toLowerCase() !== oldTask.priority) {
      fields.push(`priority=$${fields.length + 1}`);
      values.push(priority.trim().toLowerCase());
      changes.push(`Priority: "${oldTask.priority}" → "${priority.trim().toLowerCase()}"`);
    }
    if (department !== undefined && department !== oldTask.department) {
      fields.push(`department=$${fields.length + 1}`);
      values.push(department ? department.trim() : null);
      changes.push(`Department: "${oldTask.department || 'N/A'}" → "${department ? department.trim() : 'N/A'}"`);
    }
    const newDeadline = deadline || due_date;
    if (newDeadline !== undefined) {
      const dVal = newDeadline ? String(newDeadline).substring(0, 10) : null;
      fields.push(`deadline=$${fields.length + 1}`);
      values.push(dVal);
      fields.push(`due_date=$${fields.length + 1}`);
      values.push(dVal);
      changes.push(`Deadline updated`);
    }
    if (assigned_to !== undefined && parseInt(assigned_to) !== oldTask.assigned_to) {
      const newAssigneeId = assigned_to ? parseInt(assigned_to) : null;
      fields.push(`assigned_to=$${fields.length + 1}`);
      values.push(newAssigneeId);
      changes.push(`Assigned Employee ID: ${oldTask.assigned_to || 'None'} → ${newAssigneeId || 'None'}`);
    }
    if (project_id !== undefined && parseInt(project_id) !== oldTask.project_id) {
      fields.push(`project_id=$${fields.length + 1}`);
      values.push(project_id ? parseInt(project_id) : null);
    }

    if (!fields.length) return res.json(oldTask);

    values.push(taskId);
    const result = await dbq(`UPDATE tasks SET ${fields.join(', ')} WHERE id=$${values.length} RETURNING *`, values);
    const updatedTask = result.rows[0];

    // Write Audit Record
    const taskNum = oldTask.task_number || `TSK-2026-${String(taskId).padStart(4, '0')}`;
    await dbq(
      `INSERT INTO task_audit_history (task_id, task_number, action, changed_by_id, changed_by_name, old_value, new_value, details)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8)`,
      [
        taskId,
        taskNum,
        status !== undefined && normalizeTaskStatus(status) !== normalizeTaskStatus(oldTask.status) ? 'STATUS_CHANGE' : 'UPDATE',
        req.user.id,
        req.user.name || 'User',
        oldTask.status,
        updatedTask.status,
        changes.join('; ')
      ]
    ).catch(() => {});

    // Notify assigned employee if re-assigned or status changed by manager
    if (updatedTask.assigned_to && updatedTask.assigned_to !== req.user.id) {
      await dbq(
        `INSERT INTO notifications (user_id, title, body, link) VALUES ($1,$2,$3,$4)`,
        [
          updatedTask.assigned_to,
          `📌 Task Updated: ${taskNum}`,
          `Task "${updatedTask.title}" was updated by ${req.user.name || 'Manager'}. Status: ${updatedTask.status}`,
          'tasks.html'
        ]
      ).catch(() => {});
    }

    res.json(updatedTask);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/recruitment/:id', auth(['admin','hr_manager','hr_support']), async (req, res) => {
  try {
    const allowed = ['position','department','openings','status'];
    const fields = [];
    const values = [];
    let idx = 1;
    for (const key of allowed) {
      if (req.body[key] !== undefined) {
        fields.push(`${key}=$${idx++}`);
        values.push(req.body[key]);
      }
    }
    values.push(req.params.id);
    const result = await dbq(`UPDATE recruitment SET ${fields.join(', ')} WHERE id=$${idx} RETURNING *`, values);
    if (!result.rows.length) return res.status(404).json({ error: 'Recruitment entry not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/payroll/me', auth(), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT p.* FROM payroll p JOIN employees e ON e.id=p.employee_id WHERE e.user_id=$1 ORDER BY p.year DESC, p.month DESC`,
      [req.user.id]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM payroll p JOIN employees e ON e.id=p.employee_id WHERE e.user_id=$1', [req.user.id]);
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit: 50, offset: 0 });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/meetings', auth(), async (req, res) => {
  try {
    const { title, date, time, status, meeting_link, with_person } = req.body;
    const result = await dbq(
      `INSERT INTO meetings (title, date, time, user_id, status, meeting_link, with_person) VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *`,
      [title, date, time, req.user.id, status || 'scheduled', meeting_link || null, String(with_person || '').substring(0, 255) || null]
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/meetings/:id', auth(), async (req, res) => {
  try {
    const meeting = await dbq('SELECT user_id FROM meetings WHERE id=$1', [req.params.id]);
    if (!meeting.rows.length) return res.status(404).json({ error: 'Meeting not found' });
    const canManage = ['admin', 'hr_manager'].includes(req.user.role);
    if (!canManage && meeting.rows[0].user_id !== req.user.id) {
      return res.status(403).json({ error: 'You can only update your own meetings' });
    }
    const allowed = ['title','date','time','status','with_person','meeting_link'];
    const fields = [];
    const values = [];
    let idx = 1;
    for (const key of allowed) {
      if (req.body[key] !== undefined) {
        fields.push(`${key}=$${idx++}`);
        values.push(req.body[key]);
      }
    }
    if (!fields.length) return res.status(400).json({ error: 'No fields to update' });
    values.push(req.params.id);
    const result = await dbq(`UPDATE meetings SET ${fields.join(', ')} WHERE id=$${idx} RETURNING *`, values);
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/assessments', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    if (['admin','hr_manager'].includes(req.user.role)) {
      const result = await dbq(
        `SELECT a.*, u.name as employee_name FROM assessments a JOIN employees e ON e.id=a.employee_id JOIN users u ON u.id=e.user_id ORDER BY a.date DESC LIMIT $1 OFFSET $2`, [limit, offset]
      );
      const countResult = await dbq('SELECT COUNT(*) FROM assessments');
      res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
    } else {
      const result = await dbq(
        `SELECT a.* FROM assessments a WHERE a.employee_id=(SELECT id FROM employees WHERE user_id=$1) ORDER BY a.date DESC LIMIT $2 OFFSET $3`,
        [req.user.id, limit, offset]
      );
      const countResult = await dbq('SELECT COUNT(*) FROM assessments WHERE employee_id=(SELECT id FROM employees WHERE user_id=$1)', [req.user.id]);
      res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
    }
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/assessments', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const { employee_id, type, score, feedback, date } = req.body;
    const title = req.body.title || `${type || 'Performance'} Assessment`;
    const result = await dbq(
      `INSERT INTO assessments (employee_id, type, score, feedback, reviewer_id, date, title) VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *`,
      [employee_id, type, score, feedback, req.user.id, date || new Date(), title]
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/notifications', auth(), cacheMiddleware(3000), async (req, res) => {
  try {
    let birthdays = [];
    try {
      const bd = await dbq(
        `SELECT u.id, u.name, u.department FROM users u JOIN employees e ON e.user_id=u.id WHERE EXTRACT(MONTH FROM e.date_of_birth)=EXTRACT(MONTH FROM CURRENT_DATE) ORDER BY EXTRACT(DAY FROM e.date_of_birth) LIMIT 5`
      );
      birthdays = bd.rows;
    } catch (_) {}
    const pendingLeaves = await dbq(
      `SELECT lr.*, u.name FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN users u ON u.id=e.user_id WHERE lr.status='pending' ORDER BY lr.created_at DESC LIMIT 5`
    );
    const announcements = await dbq(
      'SELECT * FROM announcements ORDER BY created_at DESC LIMIT 5'
    );
    const unreadChat = await dbq(
      `SELECT m.id, m.content, m.created_at, u.name as sender_name
       FROM messages m JOIN users u ON u.id=m.sender_id
       WHERE m.recipient_id=$1 AND m.read_at IS NULL
       ORDER BY m.created_at DESC LIMIT 10`,
      [req.user.id]
    );
    res.json({ birthdays, pendingLeaves: pendingLeaves.rows, announcements: announcements.rows, unreadChat: unreadChat.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Announcements ───

app.get('/api/announcements', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const isClient = req.user.role === 'client';
    const result = await dbq(
      `SELECT * FROM announcements WHERE audience IN ('all', $1)
       ORDER BY created_at DESC LIMIT $2 OFFSET $3`,
      [isClient ? 'clients' : 'internal', limit, offset]
    );
    const countResult = await dbq(
      `SELECT COUNT(*) FROM announcements WHERE audience IN ('all', $1)`,
      [isClient ? 'clients' : 'internal']
    );
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/announcements', auth(['admin','hr_manager','hr_support','project_manager']), async (req, res) => {
  try {
    const { title, content, priority, audience } = req.body;
    const aud = ['internal', 'clients', 'all'].includes(audience) ? audience : 'internal';
    const result = await dbq(
      'INSERT INTO announcements (title, content, priority, audience, created_by) VALUES ($1,$2,$3,$4,$5) RETURNING *',
      [String(title || '').substring(0, 255), String(content || '').substring(0, 5000), priority || 'medium', aud, req.user.id]
    );
    logAudit(req.user, 'CREATE', 'announcements', result.rows[0].id, 'Posted announcement: ' + String(title || '').substring(0, 80));
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/announcements/:id', auth(['admin','hr_manager','hr_support','project_manager']), async (req, res) => {
  try {
    const { title, content, priority, audience } = req.body;
    const aud = ['internal', 'clients', 'all'].includes(audience) ? audience : undefined;
    const result = await dbq(
      'UPDATE announcements SET title=COALESCE($1,title), content=COALESCE($2,content), priority=COALESCE($3,priority), audience=COALESCE($4,audience) WHERE id=$5 RETURNING *',
      [title, content, priority, aud, req.params.id]
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Announcement not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/announcements/:id', auth(['admin','hr_manager','hr_support','project_manager']), async (req, res) => {
  try {
    await dbq('DELETE FROM announcements WHERE id=$1', [req.params.id]);
    logAudit(req.user, 'DELETE', 'announcements', parseInt(req.params.id), 'Deleted announcement');
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Calendar ───

app.get('/api/calendar', auth(), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 50;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq(
      'SELECT * FROM calendar WHERE user_id=$1 ORDER BY event_date ASC, event_time ASC LIMIT $2 OFFSET $3', [req.user.id, limit, offset]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM calendar WHERE user_id=$1', [req.user.id]);
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/calendar', auth(), async (req, res) => {
  try {
    const { title, description, event_date, event_time, type } = req.body;
    const result = await dbq(
      'INSERT INTO calendar (user_id, title, description, event_date, event_time, type) VALUES ($1,$2,$3,$4,$5,$6) RETURNING *',
      [req.user.id, title, description, event_date, event_time, type || 'event']
    );
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/calendar/:id', auth(), async (req, res) => {
  try {
    await dbq('DELETE FROM calendar WHERE id=$1 AND user_id=$2', [req.params.id, req.user.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── DELETE Endpoints ───

app.delete('/api/employees/:id', auth(['admin']), async (req, res) => {
  const client = await pool.connect();
  try {
    // Accept either users.id or employees.id (GET/PUT use employees.id)
    let uid = parseInt(req.params.id);
    const asUser = await dbq('SELECT id, role FROM users WHERE id=$1', [uid]);
    if (asUser.rows.length) {
      if (uid === req.user.id)
        return res.status(400).json({ error: 'You cannot delete your own account' });
      if (asUser.rows[0].role === 'admin')
        return res.status(400).json({ error: 'Cannot delete another admin account' });
    } else {
      const emp = await dbq('SELECT user_id FROM employees WHERE id=$1', [uid]);
      if (!emp.rows.length) return res.status(404).json({ error: 'Employee not found' });
      uid = emp.rows[0].user_id;
      if (uid === req.user.id)
        return res.status(400).json({ error: 'You cannot delete your own account' });
      const u2 = await dbq('SELECT role FROM users WHERE id=$1', [uid]);
      if (u2.rows.length && u2.rows[0].role === 'admin')
        return res.status(400).json({ error: 'Cannot delete another admin account' });
    }
    await client.query('BEGIN');
    await client.query('UPDATE support_tickets SET user_id=NULL, assigned_to=NULL WHERE user_id=$1 OR assigned_to=$1', [uid]);
    await client.query('DELETE FROM ticket_assignees WHERE user_id=$1', [uid]);
    await client.query('UPDATE meetings SET user_id=NULL WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM meeting_shares WHERE shared_by=$1 OR shared_to=$1', [uid]);
    await client.query('DELETE FROM messages WHERE sender_id=$1 OR recipient_id=$1', [uid]);
    await client.query('UPDATE leave_requests SET approved_by=NULL WHERE approved_by=$1', [uid]);
    await client.query('UPDATE announcements SET created_by=NULL WHERE created_by=$1', [uid]);
    await client.query('UPDATE projects SET lead_id=NULL, client_id=NULL WHERE lead_id=$1 OR client_id=$1', [uid]);
    await client.query('UPDATE tasks SET assigned_to=NULL WHERE assigned_to=$1', [uid]);
    await client.query('UPDATE assessments SET reviewer_id=NULL WHERE reviewer_id=$1', [uid]);
    await client.query('UPDATE offer_letters SET created_by=NULL WHERE created_by=$1', [uid]);
    await client.query('DELETE FROM daily_reports WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM calendar WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM audit_logs WHERE user_id=$1', [uid]);
    await client.query('UPDATE groups SET created_by=NULL WHERE created_by=$1', [uid]);
    await client.query('DELETE FROM group_members WHERE user_id=$1', [uid]);
    await client.query('DELETE FROM users WHERE id=$1', [uid]);
    await client.query('COMMIT');
    logAudit(req.user, 'DELETE', 'employees', req.params.id, 'Deleted employee');
    res.json({ message: 'Deleted' });
  } catch (e) {
    await client.query('ROLLBACK').catch(() => {});
    res.status(500).json({ error: e.message });
  } finally {
    client.release();
  }
});

app.delete('/api/leaves/:id', auth(['admin','hr_manager']), async (req, res) => {
  try {
    await dbq('DELETE FROM leave_requests WHERE id=$1', [req.params.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/projects/:id', auth(['admin','project_manager']), async (req, res) => {
  try {
    await dbq('DELETE FROM projects WHERE id=$1', [req.params.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/tasks/:id', auth(['admin','project_manager','team_leader','hr_manager']), async (req, res) => {
  try {
    await dbq('DELETE FROM tasks WHERE id=$1', [req.params.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/tickets/:id', auth(), async (req, res) => {
  try {
    const ticket = await dbq('SELECT user_id FROM support_tickets WHERE id=$1', [req.params.id]);
    if (!ticket.rows.length) return res.status(404).json({ error: 'Ticket not found' });
    const isAssignee = (await dbq('SELECT 1 FROM ticket_assignees WHERE ticket_id=$1 AND user_id=$2', [req.params.id, req.user.id])).rows.length > 0;
    const canManage = ['admin', 'hr_manager', 'hr_support'].includes(req.user.role) || isAssignee;
    if (!canManage && ticket.rows[0].user_id !== req.user.id) {
      return res.status(403).json({ error: 'You can only update your own tickets' });
    }
    const allowed = ['status', 'priority', 'category', 'subject', 'description', 'department'];
    const fields = [];
    const values = [];
    let idx = 1;
    for (const key of allowed) {
      if (req.body[key] !== undefined) {
        if (key === 'department') { fields.push(`department=$${idx++}`); values.push(String(req.body[key]).trim().substring(0, 100) || null); }
        else { fields.push(`${key}=$${idx++}`); values.push(req.body[key]); }
      }
    }
    if (Array.isArray(req.body.assignee_ids)) {
      const ids = [...new Set(req.body.assignee_ids.map(Number).filter(n => n > 0 && n !== req.user.id))];
      await dbq('DELETE FROM ticket_assignees WHERE ticket_id=$1', [req.params.id]);
      if (ids.length) {
        const valid = await dbq('SELECT id FROM users WHERE id = ANY($1)', [ids]);
        for (const u of valid.rows) {
          await dbq(
            'INSERT INTO ticket_assignees (ticket_id, user_id, assigned_by) VALUES ($1,$2,$3) ON CONFLICT DO NOTHING',
            [req.params.id, u.id, req.user.id]
          );
        }
      }
    }
    if (!fields.length && req.body.assignee_ids === undefined)
      return res.status(400).json({ error: 'No valid fields to update' });
    if (fields.length) {
      values.push(req.params.id);
      await dbq(`UPDATE support_tickets SET ${fields.join(', ')} WHERE id=$${idx}`, values);
    }
    const updated = await dbq(
      `SELECT st.*, COALESCE((SELECT array_agg(ta.user_id) FROM ticket_assignees ta WHERE ta.ticket_id=st.id), '{}') as assignee_ids
       FROM support_tickets st WHERE st.id=$1`,
      [req.params.id]
    );
    res.json(updated.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/tickets/:id', auth(), async (req, res) => {
  try {
    const ticket = await dbq('SELECT user_id FROM support_tickets WHERE id=$1', [req.params.id]);
    if (!ticket.rows.length) return res.status(404).json({ error: 'Ticket not found' });
    const isAssignee = (await dbq('SELECT 1 FROM ticket_assignees WHERE ticket_id=$1 AND user_id=$2', [req.params.id, req.user.id])).rows.length > 0;
    const canManage = ['admin', 'hr_manager', 'hr_support'].includes(req.user.role) || isAssignee;
    if (!canManage && ticket.rows[0].user_id !== req.user.id) {
      return res.status(403).json({ error: 'You can only delete your own tickets' });
    }
    await dbq('DELETE FROM support_tickets WHERE id=$1', [req.params.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/meetings/:id', auth(), async (req, res) => {
  try {
    await dbq('DELETE FROM meetings WHERE id=$1 AND user_id=$2', [req.params.id, req.user.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/recruitment/:id', auth(['admin','hr_manager','hr_support']), async (req, res) => {
  try {
    await dbq('DELETE FROM recruitment WHERE id=$1', [req.params.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/assessments/:id', auth(['admin','hr_manager']), async (req, res) => {
  try {
    await dbq('DELETE FROM assessments WHERE id=$1', [req.params.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Offer Letters (hr_manager / admin) ───

app.get('/api/offers', auth(['admin','hr_manager','hr_support']), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT o.*, u.name as employee_name, u.email, e.designation, creator.name as created_by_name
       FROM offer_letters o
       JOIN employees e ON e.id=o.employee_id
       JOIN users u ON u.id=e.user_id
       LEFT JOIN users creator ON creator.id=o.created_by
       ORDER BY o.created_at DESC LIMIT 100`
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/offers', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const { employee_id, position, salary, join_date, content } = req.body;
    if (!employee_id) return res.status(400).json({ error: 'employee_id is required' });
    const result = await dbq(
      `INSERT INTO offer_letters (employee_id, position, salary, join_date, content, created_by)
       VALUES ($1,$2,$3,$4,$5,$6) RETURNING *`,
      [employee_id, position || 'Employee', salary, join_date, content || '', req.user.id]
    );
    logAudit(req.user, 'CREATE', 'offers', result.rows[0].id, `Offer letter for employee ${employee_id} (${position || 'Employee'})`);
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/offers/:id', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const allowed = ['position','salary','join_date','status','content'];
    const fields = [];
    const values = [];
    let idx = 1;
    for (const key of allowed) {
      if (req.body[key] !== undefined) {
        fields.push(`${key}=$${idx++}`);
        values.push(req.body[key]);
      }
    }
    if (!fields.length) return res.status(400).json({ error: 'No fields to update' });
    values.push(req.params.id);
    const result = await dbq(`UPDATE offer_letters SET ${fields.join(', ')} WHERE id=$${idx} RETURNING *`, values);
    if (!result.rows.length) return res.status(404).json({ error: 'Offer letter not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/offers/:id', auth(['admin','hr_manager']), async (req, res) => {
  try {
    await dbq('DELETE FROM offer_letters WHERE id=$1', [req.params.id]);
    res.json({ message: 'Deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Salaries (view + edit everyone's salary — hr_manager / admin) ───

app.get('/api/salaries', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 100;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq(
      `SELECT u.id as user_id, u.name, u.email, u.department, u.role,
              e.id as employee_id, e.employee_code, e.designation, e.salary, e.status, e.joining_date
       FROM users u JOIN employees e ON e.user_id=u.id
       ORDER BY e.salary DESC LIMIT $1 OFFSET $2`, [limit, offset]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM employees');
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/salaries/:employeeId', auth(['admin','hr_manager']), async (req, res) => {
  try {
    const { salary } = req.body;
    if (salary === undefined || isNaN(parseFloat(salary)))
      return res.status(400).json({ error: 'Valid salary is required' });
    const result = await dbq(
      'UPDATE employees SET salary=$1 WHERE id=$2 RETURNING *',
      [parseFloat(salary), req.params.employeeId]
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Employee not found' });
    logAudit(req.user, 'UPDATE', 'salaries', parseInt(req.params.employeeId), `Salary changed to ${salary}`);
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Chat (personal messaging; admin can see all conversations) ───

app.get('/api/chat/users', auth(), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT id, name, email, role, department, avatar FROM users WHERE id<>$1 ORDER BY name`,
      [req.user.id]
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/chat/conversations', auth(), async (req, res) => {
  try {
    const isAdmin = req.user.role === 'admin';
    let sql, params;
    if (isAdmin) {
      sql = `
        SELECT c.other_id, u.name, u.role, u.department, u.avatar, c.last_message, c.last_time,
               COALESCE(uq.unread,0) as unread
        FROM (
          SELECT DISTINCT ON (other_id) other_id, content as last_message, created_at as last_time
          FROM (
            SELECT sender_id as other_id, content, created_at FROM messages
            UNION ALL
            SELECT recipient_id as other_id, content, created_at FROM messages
          ) m
          ORDER BY other_id, created_at DESC
        ) c
        LEFT JOIN (
          SELECT sender_id as other_id, COUNT(*) as unread FROM messages WHERE recipient_id=$1 AND read_at IS NULL GROUP BY sender_id
        ) uq ON uq.other_id = c.other_id
        JOIN users u ON u.id=c.other_id
        WHERE c.other_id <> $2
        ORDER BY c.last_time DESC LIMIT 100`;
      params = [req.user.id, req.user.id];
    } else {
      sql = `
        SELECT c.other_id, u.name, u.role, u.department, u.avatar, c.last_message, c.last_time,
               COALESCE(uq.unread,0) as unread
        FROM (
          SELECT DISTINCT ON (other_id) other_id, content as last_message, created_at as last_time
          FROM (
            SELECT sender_id as other_id, content, created_at FROM messages WHERE recipient_id=$1
            UNION ALL
            SELECT recipient_id as other_id, content, created_at FROM messages WHERE sender_id=$2
          ) m
          ORDER BY other_id, created_at DESC
        ) c
        LEFT JOIN (
          SELECT sender_id as other_id, COUNT(*) as unread FROM messages WHERE recipient_id=$3 AND read_at IS NULL GROUP BY sender_id
        ) uq ON uq.other_id = c.other_id
        JOIN users u ON u.id=c.other_id
        WHERE c.other_id <> $4
        ORDER BY c.last_time DESC LIMIT 100`;
      params = [req.user.id, req.user.id, req.user.id, req.user.id];
    }
    const result = await dbq(sql, params);
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/chat/messages', auth(), async (req, res) => {
  try {
    const otherId = parseInt(req.query.user);
    if (!otherId) return res.status(400).json({ error: 'user param required' });
    const other = otherId;
    const result = await dbq(
      `SELECT m.*, u.name as sender_name FROM messages m
       LEFT JOIN users u ON u.id=m.sender_id
       WHERE (m.sender_id=$1 AND m.recipient_id=$2) OR (m.sender_id=$2 AND m.recipient_id=$1)
       ORDER BY m.created_at ASC LIMIT 200`,
      [req.user.id, other]
    );
    await dbq('UPDATE messages SET read_at=NOW() WHERE sender_id=$1 AND recipient_id=$2 AND read_at IS NULL', [other, req.user.id]);
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/chat/messages', auth(), async (req, res) => {
  try {
    const { recipient_id, content } = req.body;
    if (!recipient_id || !content || !content.trim())
      return res.status(400).json({ error: 'recipient_id and content are required' });
    const result = await dbq(
      `INSERT INTO messages (sender_id, recipient_id, content) VALUES ($1,$2,$3) RETURNING *`,
      [req.user.id, recipient_id, content.trim()]
    );
    // 💬 Also insert into in-app notifications table for recipient
    await dbq(
      `INSERT INTO notifications (user_id, title, body, link) VALUES ($1,$2,$3,$4)`,
      [
        recipient_id,
        `💬 New Message from ${req.user.name || 'Team Member'}`,
        `"${content.trim().substring(0, 100)}"`,
        'workspace.html'
      ]
    ).catch(() => {});
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 💬 Chat Media & File Upload Route
app.post('/api/chat/upload', auth(), genUpload.single('file'), async (req, res) => {
  try {
    if (!req.file) return res.status(400).json({ error: 'No file uploaded' });
    const originalName = req.file.originalname || 'file';
    const isImage = /\.(png|jpe?g|gif|webp|svg)$/i.test(originalName);
    const mediaUrl = `/uploads/${req.file.filename}`;
    res.json({
      url: mediaUrl,
      originalName,
      isImage,
      size: req.file.size
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Groups ───

app.get('/api/groups', auth(), async (req, res) => {
  try {
    const groups = await dbq(
      `SELECT g.id, g.name, g.created_by, COALESCE(u.name,'Former Employee') AS creator_name, g.created_at
       FROM groups g LEFT JOIN users u ON u.id=g.created_by
       ORDER BY g.created_at DESC`
    );
    const members = await dbq(
      `SELECT gm.group_id, u.id, u.name, u.role, u.department
       FROM group_members gm JOIN users u ON u.id=gm.user_id
       ORDER BY u.name`
    );
    const map = {};
    members.rows.forEach(m => { (map[m.group_id] = map[m.group_id] || []).push(m); });
    const data = groups.rows.map(g => ({ ...g, members: map[g.id] || [] }));
    res.json({ data });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/groups', auth(), async (req, res) => {
  try {
    const { name, member_ids } = req.body;
    const groupName = typeof name === 'string' ? name.trim() : '';
    if (groupName.length < 2 || groupName.length > 60)
      return res.status(400).json({ error: 'Group name must be 2-60 characters' });
    if (!Array.isArray(member_ids))
      return res.status(400).json({ error: 'member_ids must be an array' });
    const ids = [...new Set(member_ids.map(Number).filter(n => Number.isInteger(n) && n > 0))];
    if (!ids.length)
      return res.status(400).json({ error: 'Select at least one member' });
    const existing = await dbq('SELECT id FROM users WHERE id = ANY($1)', [ids]);
    const validIds = existing.rows.map(r => r.id);
    if (!validIds.includes(req.user.id)) validIds.push(req.user.id);
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      const g = await client.query('INSERT INTO groups (name, created_by) VALUES ($1,$2) RETURNING id', [groupName, req.user.id]);
      for (const uid of validIds)
        await client.query('INSERT INTO group_members (group_id, user_id, added_by) VALUES ($1,$2,$3)', [g.rows[0].id, uid, req.user.id]);
      await client.query('COMMIT');
      res.json({ message: 'Group created', id: g.rows[0].id });
    } catch (e) {
      await client.query('ROLLBACK').catch(() => {});
      throw e;
    } finally {
      client.release();
    }
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/groups/:id', auth(), async (req, res) => {
  try {
    const gid = parseInt(req.params.id);
    const g = await dbq('SELECT id, created_by FROM groups WHERE id=$1', [gid]);
    if (!g.rows.length) return res.status(404).json({ error: 'Group not found' });
    if (req.user.role !== 'admin' && req.user.role !== 'hr_manager' && g.rows[0].created_by !== req.user.id)
      return res.status(403).json({ error: 'Only the creator or an admin can delete this group' });
    await dbq('DELETE FROM groups WHERE id=$1', [gid]);
    res.json({ message: 'Group deleted' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.delete('/api/groups/:id/members/:userId', auth(), async (req, res) => {
  try {
    const gid = parseInt(req.params.id);
    const uid = parseInt(req.params.userId);
    const g = await dbq('SELECT id, created_by FROM groups WHERE id=$1', [gid]);
    if (!g.rows.length) return res.status(404).json({ error: 'Group not found' });
    if (req.user.role !== 'admin' && req.user.role !== 'hr_manager' && g.rows[0].created_by !== req.user.id)
      return res.status(403).json({ error: 'Only the creator or an admin can remove members' });
    await dbq('DELETE FROM group_members WHERE group_id=$1 AND user_id=$2', [gid, uid]);
    res.json({ message: 'Member removed' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Meeting Link Sharing (admin, hr_manager, hr_support, team_leader, business_dev, client) ───

const SHARE_ROLES = ['admin','hr_manager','hr_support','team_leader','business_dev','client'];

app.post('/api/meetings/:id/share', auth(SHARE_ROLES), async (req, res) => {
  try {
    const meeting = await dbq('SELECT * FROM meetings WHERE id=$1', [req.params.id]);
    if (!meeting.rows.length) return res.status(404).json({ error: 'Meeting not found' });
    const { user_ids, roles, departments, link } = req.body;
    if (link) {
      await dbq('UPDATE meetings SET meeting_link=$1 WHERE id=$2', [String(link).substring(0, 500), req.params.id]);
    }
    if (!user_ids && !roles && !departments) {
      return res.status(400).json({ error: 'Provide user_ids, roles or departments to share with' });
    }
    let targets = [];
    if (Array.isArray(user_ids)) {
      for (const id of user_ids) {
        const n = parseInt(id);
        if (n) targets.push({ shared_to: n, share_group: null });
      }
    }
    if (Array.isArray(roles)) {
      for (const rl of roles) {
        const users = await dbq('SELECT id FROM users WHERE role=$1', [String(rl).substring(0, 50)]);
        users.rows.forEach(u => targets.push({ shared_to: u.id, share_group: 'role:' + rl }));
      }
    }
    if (Array.isArray(departments)) {
      for (const dp of departments) {
        const users = await dbq('SELECT id FROM users WHERE department=$1', [String(dp).substring(0, 100)]);
        users.rows.forEach(u => targets.push({ shared_to: u.id, share_group: 'dept:' + dp }));
      }
    }
    const seen = new Set();
    let shared = 0;
    for (const t of targets) {
      if (t.shared_to === req.user.id) continue;
      const key = t.shared_to + '|' + (t.share_group || '');
      if (seen.has(key)) continue;
      seen.add(key);
      await dbq(
        `INSERT INTO meeting_shares (meeting_id, shared_by, shared_to, share_group)
         VALUES ($1,$2,$3,$4)`,
        [req.params.id, req.user.id, t.shared_to, t.share_group]
      );
      shared++;
    }
    logAudit(req.user, 'SHARE', 'meetings', req.params.id, `Shared meeting '${meeting.rows[0].title}' with ${shared} recipients`);
    res.json({ message: `Meeting link shared with ${shared} recipient(s)`, shared });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/meetings/shared', auth(), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT DISTINCT m.*, s.share_group, u.name as shared_by_name
       FROM meeting_shares s
       JOIN meetings m ON m.id=s.meeting_id
       LEFT JOIN users u ON u.id=s.shared_by
       WHERE s.shared_to=$1 OR s.share_group=$2 OR ($3::text IS NOT NULL AND s.share_group=$3)
       ORDER BY m.date DESC, m.time DESC LIMIT 50`,
      [req.user.id, 'role:' + req.user.role, req.user.department ? 'dept:' + req.user.department : null]
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Audit Log (admin only) ───

app.get('/api/audit', auth(['admin']), async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 100;
    const offset = parseInt(req.query.offset) || 0;
    const result = await dbq(
      'SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT $1 OFFSET $2', [limit, offset]
    );
    const countResult = await dbq('SELECT COUNT(*) FROM audit_logs');
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Leave Report CSV ───
// CSV-injection guard: cells starting with =,+,-,@ get a leading apostrophe
const csvCell = (v) => {
  const s = String(v == null ? '' : v);
  const escaped = s.replace(/"/g, '""');
  return '"' + (/^[=+\-@]/.test(escaped) ? "'" + escaped : escaped) + '"';
};

const csvCellRaw = (v) => {
  return String(v == null ? '' : v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
};

// ─── Standardized Universal Report Generator (CSV & PDF View with Metadata & Security) ───
function buildReportExport({ req, res, title, filename, headers, rows, format, filtersSummary }) {
  const formatType = format === 'pdf' ? 'pdf' : 'csv';
  const genDate = new Date().toLocaleString('en-US', { timeZone: 'Asia/Kolkata', year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  const genBy = `${req.user.name || 'User'} (${String(req.user.role || 'staff').toUpperCase()})`;
  const filterInfo = filtersSummary || 'None (All Records)';

  if (formatType === 'pdf') {
    const tableHeadersHtml = headers.map(h => `<th style="padding:10px 12px;border:1px solid #cbd5e1;background:#0f172a;color:#fff;text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:0.5px;">${csvCellRaw(h)}</th>`).join('');
    const tableBodyHtml = rows.map(r => `<tr>${r.map(c => `<td style="padding:8px 12px;border:1px solid #e2e8f0;font-size:12px;color:#1e293b;">${csvCellRaw(c)}</td>`).join('')}</tr>`).join('');

    const html = `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>LIONIX — ${csvCellRaw(title)}</title>
  <style>
    body { font-family: 'Inter', system-ui, -apple-system, sans-serif; padding: 30px; color: #0f172a; background: #fff; }
    .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #0052D4; padding-bottom: 16px; margin-bottom: 24px; }
    .title { font-size: 22px; font-weight: 800; color: #0052D4; margin: 0; }
    .subtitle { font-size: 13px; color: #64748b; margin-top: 4px; }
    .meta-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 16px; margin-bottom: 20px; font-size: 12px; }
    .meta-item strong { display: block; color: #475569; font-size: 10px; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 2px; }
    .meta-item span { color: #0f172a; font-weight: 600; }
    table { width: 100%; border-collapse: collapse; margin-top: 8px; }
    tr:nth-child(even) { background: #f8fafc; }
    .footer { margin-top: 30px; padding-top: 12px; border-top: 1px solid #e2e8f0; font-size: 11px; color: #94a3b8; display: flex; justify-content: space-between; }
    @media print { body { padding: 0; } }
  </style>
</head>
<body>
  <div class="header">
    <div>
      <h1 class="title">LIONIX HRMS — ${csvCellRaw(title)}</h1>
      <div class="subtitle">Official System Report &amp; Data Export</div>
    </div>
    <div style="text-align:right;">
      <div style="font-weight:800;color:#0052D4;font-size:16px;">LIONIX</div>
      <div style="font-size:10px;color:#94a3b8;">CONFIDENTIAL</div>
    </div>
  </div>

  <div class="meta-grid">
    <div class="meta-item"><strong>Generated At</strong><span>${genDate}</span></div>
    <div class="meta-item"><strong>Generated By</strong><span>${csvCellRaw(genBy)}</span></div>
    <div class="meta-item"><strong>Report Filters</strong><span>${csvCellRaw(filterInfo)}</span></div>
    <div class="meta-item"><strong>Total Records</strong><span>${rows.length} Record(s)</span></div>
  </div>

  <table>
    <thead><tr>${tableHeadersHtml}</tr></thead>
    <tbody>${tableBodyHtml}</tbody>
  </table>

  <div class="footer">
    <span>Generated by LIONIX HRMS Portal</span>
    <span>Confidential — Internal Use Only</span>
  </div>
  <script>window.onload=function(){setTimeout(function(){window.print();},400)}</script>
</body>
</html>`;

    res.setHeader('Content-Type', 'text/html');
    res.send(html);
    return;
  }

  // CSV Export with Metadata Comments Header
  const csvMeta = [
    `# Report Title: LIONIX HRMS — ${title}`,
    `# Generated At: ${genDate}`,
    `# Generated By: ${genBy}`,
    `# Active Filters: ${filterInfo}`,
    `# Total Records: ${rows.length}`,
    '#'
  ].join('\n');

  const csvHeaderLine = headers.map(h => csvCell(h)).join(',');
  const csvDataLines = rows.map(r => r.map(c => csvCell(c)).join(',')).join('\n');

  const csvContent = csvMeta + '\n' + csvHeaderLine + '\n' + csvDataLines;

  res.setHeader('Content-Type', 'text/csv');
  res.setHeader('Content-Disposition', `attachment; filename="${filename || 'report'}.csv"`);
  res.send(csvContent);
}

// 1. Employees Directory Export
app.get(['/api/reports/employees/export', '/api/reports/employees/csv'], auth(['admin','hr_manager','project_manager','team_leader']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const dept = req.query.department ? String(req.query.department).trim() : null;

    const conds = [];
    const params = [];

    if (req.user.role === 'team_leader') {
      params.push(req.user.department || '');
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    } else if (dept) {
      params.push(dept);
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    }

    const where = conds.length ? ' WHERE ' + conds.join(' AND ') : '';
    const result = await dbq(
      `SELECT u.name, u.email, COALESCE(u.department,'General') as department, u.role, e.employee_code, e.designation, to_char(e.joining_date, 'YYYY-MM-DD') as joining_date, e.salary, e.status
       FROM users u JOIN employees e ON e.user_id=u.id ${where} ORDER BY u.name`,
      params
    );

    const headers = ['Name', 'Email', 'Department', 'Role', 'Employee Code', 'Designation', 'Joining Date', 'Status'];
    const rows = result.rows.map(r => [r.name, r.email, r.department, r.role, r.employee_code, r.designation, r.joining_date, r.status]);

    buildReportExport({
      req, res, format,
      title: 'Employee Directory & Staff Master Report',
      filename: 'employee-directory-report',
      headers, rows,
      filtersSummary: dept ? `Department: ${dept}` : 'All Viewable Employees'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 2. Attendance Records Export
app.get(['/api/reports/attendance/export', '/api/reports/attendance/csv'], auth(['admin','hr_manager','project_manager','team_leader','employee']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const month = req.query.month ? parseInt(req.query.month) : null;
    const year = req.query.year ? parseInt(req.query.year) : null;
    const dept = req.query.department ? String(req.query.department).trim() : null;
    const from = /^\d{4}-\d{2}-\d{2}$/.test(req.query.from || '') ? req.query.from : null;
    const to = /^\d{4}-\d{2}-\d{2}$/.test(req.query.to || '') ? req.query.to : null;

    const conds = [];
    const params = [];

    if (req.user.role === 'employee') {
      params.push(req.user.id);
      conds.push(`e.user_id = $${params.length}`);
    } else if (req.user.role === 'team_leader') {
      params.push(req.user.department || '');
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    } else if (dept) {
      params.push(dept);
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    }

    if (from && to) {
      params.push(from, to);
      conds.push(`a.date >= $${params.length - 1}::date AND a.date <= $${params.length}::date`);
    } else if (month && year) {
      params.push(month, year);
      conds.push(`EXTRACT(MONTH FROM a.date)=$${params.length - 1} AND EXTRACT(YEAR FROM a.date)=$${params.length}`);
    }

    const where = conds.length ? ' WHERE ' + conds.join(' AND ') : '';
    const result = await dbq(
      `SELECT u.name, COALESCE(u.department,'General') as department, to_char(a.date, 'YYYY-MM-DD') as date, a.check_in, a.check_out, a.status 
       FROM attendance a JOIN employees e ON e.id=a.employee_id JOIN users u ON u.id=e.user_id ${where} ORDER BY a.date DESC, u.name ASC`,
      params
    );

    const headers = ['Employee Name', 'Department', 'Date', 'Check In', 'Check Out', 'Status'];
    const rows = result.rows.map(r => [r.name, r.department, r.date, r.check_in || '—', r.check_out || '—', r.status]);

    buildReportExport({
      req, res, format,
      title: 'Attendance Records & Monthly Summary Report',
      filename: 'attendance-report',
      headers, rows,
      filtersSummary: `${from && to ? `From ${from} to ${to}` : (month ? `Month ${month}/${year}` : 'All Dates')}${dept ? `, Dept: ${dept}` : ''}`
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 3. Leave Requests Export
app.get(['/api/reports/leaves/export', '/api/reports/leaves/csv'], auth(['admin','hr_manager','project_manager','team_leader','employee']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const status = req.query.status ? String(req.query.status).trim() : null;
    const dept = req.query.department ? String(req.query.department).trim() : null;

    const conds = [];
    const params = [];

    if (req.user.role === 'employee') {
      params.push(req.user.id);
      conds.push(`e.user_id = $${params.length}`);
    } else if (req.user.role === 'team_leader') {
      params.push(req.user.department || '');
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    } else if (dept) {
      params.push(dept);
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    }

    if (status) {
      params.push(status);
      conds.push(`LOWER(lr.status) = LOWER($${params.length})`);
    }

    const where = conds.length ? ' WHERE ' + conds.join(' AND ') : '';
    const result = await dbq(
      `SELECT u.name as employee_name, COALESCE(u.department,'General') as department, lr.leave_type, to_char(lr.start_date, 'YYYY-MM-DD') as start_date, to_char(lr.end_date, 'YYYY-MM-DD') as end_date, lr.status, lr.reason
       FROM leave_requests lr
       JOIN employees e ON e.id = lr.employee_id
       JOIN users u ON u.id = e.user_id ${where}
       ORDER BY lr.created_at DESC`,
      params
    );

    const headers = ['Employee Name', 'Department', 'Leave Type', 'Start Date', 'End Date', 'Status', 'Reason'];
    const rows = result.rows.map(r => [r.employee_name, r.department, r.leave_type, r.start_date, r.end_date, r.status, r.reason || '—']);

    buildReportExport({
      req, res, format,
      title: 'Leave Applications & History Report',
      filename: 'leave-requests-report',
      headers, rows,
      filtersSummary: status ? `Status: ${status}` : 'All Leaves'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 4. Payroll Export
app.get(['/api/reports/payroll/export', '/api/reports/payroll/csv'], auth(['admin','hr_manager','project_manager','team_leader','employee']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const month = req.query.month ? parseInt(req.query.month) : null;
    const year = req.query.year ? parseInt(req.query.year) : null;

    const conds = [];
    const params = [];

    if (req.user.role === 'employee') {
      params.push(req.user.id);
      conds.push(`p.employee_id = (SELECT id FROM employees WHERE user_id=$${params.length} LIMIT 1)`);
    } else if (req.user.role === 'team_leader') {
      params.push(req.user.department || '');
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    }

    if (month && year) {
      params.push(month, year);
      conds.push(`p.month = $${params.length - 1} AND p.year = $${params.length}`);
    }

    const where = conds.length ? ' WHERE ' + conds.join(' AND ') : '';
    const result = await dbq(
      `SELECT u.name, COALESCE(u.department,'General') as department, p.month, p.year, p.basic_pay, p.allowances, p.deductions, p.net_pay, p.status, to_char(p.created_at, 'YYYY-MM-DD') as date
       FROM payroll p
       JOIN employees e ON e.id = p.employee_id
       JOIN users u ON u.id = e.user_id ${where}
       ORDER BY p.year DESC, p.month DESC, u.name ASC`,
      params
    );

    const headers = ['Employee Name', 'Department', 'Month/Year', 'Basic Salary', 'Allowances', 'Deductions', 'Net Salary', 'Status'];
    const rows = result.rows.map(r => [r.name, r.department, `${r.month}/${r.year}`, `$${r.basic_pay || 0}`, `$${r.allowances || 0}`, `$${r.deductions || 0}`, `$${r.net_pay || 0}`, r.status || 'Paid']);

    buildReportExport({
      req, res, format,
      title: 'Payroll & Salary Compensation Report',
      filename: 'payroll-report',
      headers, rows,
      filtersSummary: month ? `Period: ${month}/${year}` : 'All Periods'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 5. Salaries Master Export
app.get(['/api/reports/salaries/export', '/api/reports/salaries/csv'], auth(['admin','hr_manager']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const result = await dbq(
      `SELECT u.name, u.email, COALESCE(u.department,'General') as department, e.employee_code, e.designation, e.salary, e.status
       FROM users u JOIN employees e ON e.user_id=u.id ORDER BY u.name`
    );

    const headers = ['Name', 'Email', 'Department', 'Employee Code', 'Designation', 'Base Salary', 'Status'];
    const rows = result.rows.map(r => [r.name, r.email, r.department, r.employee_code, r.designation, `$${r.salary || 0}`, r.status]);

    buildReportExport({
      req, res, format,
      title: 'Salary Breakdown & Master Structure Report',
      filename: 'salaries-master-report',
      headers, rows,
      filtersSummary: 'Master Records'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 6. Projects Export
app.get(['/api/reports/projects/export', '/api/reports/projects/csv', '/api/reports/project-progress/csv'], auth(['admin','hr_manager','project_manager','team_leader','client']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const status = req.query.status ? String(req.query.status).trim() : null;

    const conds = [];
    const params = [];

    if (req.user.role === 'client') {
      params.push(req.user.id);
      conds.push(`p.client_id = $${params.length}`);
    } else if (status) {
      params.push(status);
      conds.push(`LOWER(p.status) = LOWER($${params.length})`);
    }

    const where = conds.length ? ' WHERE ' + conds.join(' AND ') : '';
    const result = await dbq(`
      SELECT
        p.name,
        p.status,
        p.progress,
        to_char(p.deadline, 'YYYY-MM-DD') as deadline,
        p.budget,
        COALESCE(u1.name, 'Unassigned') as lead_name,
        COALESCE(u2.name, 'N/A') as client_name,
        COUNT(t.id) FILTER (WHERE t.status = 'done' OR t.status = 'completed')::int as tasks_done,
        COUNT(t.id) FILTER (WHERE t.status = 'in_progress')::int as tasks_in_progress,
        COUNT(t.id) FILTER (WHERE t.status = 'todo' OR t.status = 'pending')::int as tasks_pending,
        COUNT(t.id)::int as total_tasks
      FROM projects p
      LEFT JOIN users u1 ON u1.id = p.lead_id
      LEFT JOIN users u2 ON u2.id = p.client_id
      LEFT JOIN tasks t ON t.project_id = p.id
      ${where}
      GROUP BY p.id, p.name, p.status, p.progress, p.deadline, p.budget, u1.name, u2.name
      ORDER BY p.name
    `, params);

    const headers = ['Project Name', 'Status', 'Progress %', 'Deadline', 'Budget', 'Project Lead', 'Client Name', 'Completed Tasks', 'In Progress', 'Pending', 'Total Tasks'];
    const rows = result.rows.map(r => [r.name, r.status, `${r.progress || 0}%`, r.deadline || '—', `$${r.budget || 0}`, r.lead_name, r.client_name, r.tasks_done, r.tasks_in_progress, r.tasks_pending, r.total_tasks]);

    buildReportExport({
      req, res, format,
      title: 'Projects Progress & Milestone Performance Report',
      filename: 'projects-progress-report',
      headers, rows,
      filtersSummary: status ? `Status: ${status}` : 'All Projects'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 7. Tasks Export
app.get('/api/reports/tasks/export', auth(['admin','hr_manager','project_manager','team_leader','employee']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const status = req.query.status ? String(req.query.status).trim() : null;
    const priority = req.query.priority ? String(req.query.priority).trim() : null;
    const dept = req.query.department ? String(req.query.department).trim() : null;

    const conds = [];
    const params = [];

    if (req.user.role === 'employee') {
      params.push(req.user.id);
      conds.push(`t.assigned_to = $${params.length}`);
    } else if (req.user.role === 'team_leader') {
      params.push(req.user.department || '');
      conds.push(`LOWER(t.department) = LOWER($${params.length})`);
    } else if (dept) {
      params.push(dept);
      conds.push(`LOWER(t.department) = LOWER($${params.length})`);
    }

    if (status) {
      params.push(status);
      conds.push(`LOWER(t.status) = LOWER($${params.length})`);
    }
    if (priority) {
      params.push(priority);
      conds.push(`LOWER(t.priority) = LOWER($${params.length})`);
    }

    const where = conds.length ? ' WHERE ' + conds.join(' AND ') : '';
    const result = await dbq(`
      SELECT 
        COALESCE(t.task_number, 'TSK-' || t.id) as task_number,
        t.title,
        COALESCE(p.name, 'Standalone') as project_name,
        COALESCE(u.name, 'Unassigned / Group') as assigned_to_name,
        COALESCE(t.department, 'General') as department,
        t.priority,
        t.status,
        to_char(t.deadline, 'YYYY-MM-DD') as deadline
      FROM tasks t
      LEFT JOIN projects p ON p.id = t.project_id
      LEFT JOIN users u ON u.id = t.assigned_to
      ${where}
      ORDER BY t.created_at DESC
    `, params);

    const headers = ['Task Number', 'Title', 'Project', 'Assigned To', 'Department', 'Priority', 'Status', 'Deadline'];
    const rows = result.rows.map(r => [r.task_number, r.title, r.project_name, r.assigned_to_name, r.department, r.priority, r.status, r.deadline || '—']);

    buildReportExport({
      req, res, format,
      title: 'Tasks Kanban Overview & Execution Report',
      filename: 'tasks-report',
      headers, rows,
      filtersSummary: `${status ? `Status: ${status}` : 'All Tasks'}${priority ? `, Priority: ${priority}` : ''}`
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 8. Meetings Export
app.get('/api/reports/meetings/export', auth(), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const result = await dbq(`
      SELECT m.title, m.with_person, to_char(m.date, 'YYYY-MM-DD') as date, m.time, m.meeting_link, u.name as host_name
      FROM meetings m
      LEFT JOIN users u ON u.id = m.user_id
      ORDER BY m.date DESC
    `);

    const headers = ['Meeting Title', 'Host', 'Date', 'Time', 'Meeting Link', 'Participants / Notes'];
    const rows = result.rows.map(r => [r.title, r.host_name || 'Staff', r.date, r.time || '—', r.meeting_link || '—', r.with_person || '—']);

    buildReportExport({
      req, res, format,
      title: 'Meetings Schedule & Sessions Report',
      filename: 'meetings-report',
      headers, rows,
      filtersSummary: 'All Scheduled Meetings'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 9. Announcements Export
app.get('/api/reports/announcements/export', auth(), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const result = await dbq(`
      SELECT a.title, a.content, to_char(a.created_at, 'YYYY-MM-DD') as date, u.name as author_name
      FROM announcements a
      LEFT JOIN users u ON u.id = a.created_by
      ORDER BY a.created_at DESC
    `);

    const headers = ['Title', 'Author', 'Date Published', 'Content'];
    const rows = result.rows.map(r => [r.title, r.author_name || 'Management', r.date, r.content || '—']);

    buildReportExport({
      req, res, format,
      title: 'Company Announcements & Notices Report',
      filename: 'announcements-report',
      headers, rows,
      filtersSummary: 'All Published Notices'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// 10. HR Support Tickets Export
app.get('/api/reports/support-tickets/export', auth(['admin','hr_manager','hr_support','employee']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const conds = [];
    const params = [];

    if (req.user.role === 'employee') {
      params.push(req.user.id);
      conds.push(`st.user_id = $${params.length}`);
    }

    const where = conds.length ? ' WHERE ' + conds.join(' AND ') : '';
    const result = await dbq(`
      SELECT st.ticket_no, st.subject, st.category, st.priority, st.status, to_char(st.created_at, 'YYYY-MM-DD') as date, u.name as submitted_by
      FROM support_tickets st
      LEFT JOIN users u ON u.id = st.user_id
      ${where}
      ORDER BY st.created_at DESC
    `, params);

    const headers = ['Ticket #', 'Subject', 'Submitted By', 'Category', 'Priority', 'Status', 'Date'];
    const rows = result.rows.map(r => [r.ticket_no || `TCK-${r.id}`, r.subject, r.submitted_by || 'Employee', r.category, r.priority, r.status, r.date]);

    buildReportExport({
      req, res, format,
      title: 'HR Support Tickets & Resolution Report',
      filename: 'support-tickets-report',
      headers, rows,
      filtersSummary: 'All Tickets'
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Daily Workflow Gate (everyone except admin) ───

app.get('/api/workflow/today', auth(), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT id, title, work_done, to_char(report_date, 'YYYY-MM-DD') as report_date
       FROM daily_reports WHERE user_id=$1 AND report_date=CURRENT_DATE`,
      [req.user.id]
    );
    res.json({ submitted: result.rows.length > 0, report: result.rows[0] || null });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Daily Reports (everyone writes; role-based viewing) ───

const REPORT_VIEW_ROLES = {
  admin: ['admin','hr_manager','project_manager','hr_support','team_leader','employee','business_dev','client'],
  hr_manager: ['hr_manager','hr_support','team_leader','employee'],
  project_manager: ['project_manager','hr_support','team_leader','employee'],
  team_leader: ['team_leader','employee'],
  hr_support: ['hr_support'],
  employee: ['employee'],
  business_dev: ['business_dev'],
  client: ['client']
};

// Submit / update today's report (one per user per day)
app.post('/api/reports/daily', auth(), async (req, res) => {
  try {
    const { title, work_done, report_date, work_plan } = req.body;
    const t = String(title || '').trim().substring(0, 255);
    const w = String(work_done || '').trim().substring(0, 10000);
    const wp = String(work_plan || '').trim().substring(0, 10000);
    if (!w) return res.status(400).json({ error: 'Please describe what you did today' });
    const date = /^\d{4}-\d{2}-\d{2}$/.test(report_date || '') ? report_date : new Date().toISOString().split('T')[0];
    const existing = await dbq('SELECT id FROM daily_reports WHERE user_id=$1 AND report_date=$2', [req.user.id, date]);
    let row;
    if (existing.rows.length) {
      const r = await dbq(
        `UPDATE daily_reports SET title=$1, work_done=$2, work_plan=$3, updated_at=NOW() WHERE id=$4 RETURNING *`,
        [t, w, wp, existing.rows[0].id]
      );
      row = r.rows[0];
    } else {
      const r = await dbq(
        `INSERT INTO daily_reports (user_id, report_date, title, work_done, work_plan) VALUES ($1,$2,$3,$4,$5) RETURNING *`,
        [req.user.id, date, t, w, wp]
      );
      row = r.rows[0];
    }
    res.json({ message: 'Daily report submitted', report: row });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// Approve / reject a report (team_leader dept-scoped, hr_manager, admin)
const canReviewReport = async (user, reportId) => {
  const r = await dbq(
    `SELECT dr.*, u.department FROM daily_reports dr JOIN users u ON u.id=dr.user_id WHERE dr.id=$1`,
    [reportId]
  );
  if (!r.rows.length) return { error: 'Report not found' };
  if (['admin', 'hr_manager'].includes(user.role)) return { row: r.rows[0] };
  if (user.role === 'team_leader') {
    if (r.rows[0].department !== user.department)
      return { error: 'You can only review reports within your department' };
    return { row: r.rows[0] };
  }
  return { error: 'Not authorized to review reports' };
};

app.put('/api/reports/daily/:id/approve', auth(['admin', 'hr_manager', 'team_leader']), async (req, res) => {
  try {
    const chk = await canReviewReport(req.user, req.params.id);
    if (chk.error) return res.status(chk.error === 'Report not found' ? 404 : 403).json({ error: chk.error });
    const result = await dbq(
      `UPDATE daily_reports SET status='approved', approved_by=$1, reviewed_at=NOW() WHERE id=$2 RETURNING *`,
      [req.user.id, req.params.id]
    );
    logAudit(req.user, 'APPROVE', 'daily_reports', req.params.id, `Approved report for ${chk.row.name || chk.row.user_id}`);
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/reports/daily/:id/reject', auth(['admin', 'hr_manager', 'team_leader']), async (req, res) => {
  try {
    const chk = await canReviewReport(req.user, req.params.id);
    if (chk.error) return res.status(chk.error === 'Report not found' ? 404 : 403).json({ error: chk.error });
    const result = await dbq(
      `UPDATE daily_reports SET status='rejected', approved_by=$1, reviewed_at=NOW() WHERE id=$2 RETURNING *`,
      [req.user.id, req.params.id]
    );
    logAudit(req.user, 'REJECT', 'daily_reports', req.params.id, `Rejected report for ${chk.row.name || chk.row.user_id}`);
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// My own reports
app.get('/api/reports/daily', auth(), async (req, res) => {
  try {
    const limit = Math.min(parseInt(req.query.limit) || 50, 100);
    const offset = parseInt(req.query.offset) || 0;
    const from = /^\d{4}-\d{2}-\d{2}$/.test(req.query.from || '') ? req.query.from : null;
    const to = /^\d{4}-\d{2}-\d{2}$/.test(req.query.to || '') ? req.query.to : null;
    const result = await dbq(
      `SELECT id, user_id, to_char(report_date, 'YYYY-MM-DD') as report_date, title, work_done, submitted_at, updated_at FROM daily_reports WHERE user_id=$1
       AND ($2::date IS NULL OR report_date >= $2::date)
       AND ($3::date IS NULL OR report_date <= $3::date)
       ORDER BY report_date DESC, submitted_at DESC LIMIT $4 OFFSET $5`,
      [req.user.id, from, to, limit, offset]
    );
    const countResult = await dbq(
      `SELECT COUNT(*) FROM daily_reports WHERE user_id=$1
       AND ($2::date IS NULL OR report_date >= $2::date)
       AND ($3::date IS NULL OR report_date <= $3::date)`,
      [req.user.id, from, to]
    );
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// View other people's reports (role-matrix based) + admin search
app.get('/api/reports/daily/all', auth(), async (req, res) => {
  try {
    const viewable = REPORT_VIEW_ROLES[req.user.role] || [req.user.role];
    const limit = Math.min(parseInt(req.query.limit) || 50, 200);
    const offset = parseInt(req.query.offset) || 0;
    const search = String(req.query.search || '').trim().substring(0, 100);
    const from = /^\d{4}-\d{2}-\d{2}$/.test(req.query.from || '') ? req.query.from : null;
    const to = /^\d{4}-\d{2}-\d{2}$/.test(req.query.to || '') ? req.query.to : null;
    const targetUserId = req.query.user_id && req.query.user_id !== String(req.user.id)
      ? parseInt(req.query.user_id) || null : null;
    const result = await dbq(
      `SELECT dr.*, to_char(dr.report_date, 'YYYY-MM-DD') as report_date, u.name, u.role, u.department,
              approver.name as approved_by_name
       FROM daily_reports dr JOIN users u ON u.id=dr.user_id
       LEFT JOIN users approver ON approver.id=dr.approved_by
       WHERE u.role = ANY($1::text[])
       AND ($2::integer IS NULL OR dr.user_id = $2)
       AND ($3::text IS NULL OR u.name ILIKE '%' || $3 || '%')
       AND ($4::date IS NULL OR dr.report_date >= $4::date)
       AND ($5::date IS NULL OR dr.report_date <= $5::date)
       AND ($6::text IS NULL OR dr.status = $6)
       ORDER BY dr.report_date DESC, dr.submitted_at DESC LIMIT $7 OFFSET $8`,
      [viewable, targetUserId, search ? search : null, from, to, req.query.status ? String(req.query.status).substring(0, 20) : null, limit, offset]
    );
    const countResult = await dbq(
      `SELECT COUNT(*) FROM daily_reports dr JOIN users u ON u.id=dr.user_id
       WHERE u.role = ANY($1::text[])
       AND ($2::integer IS NULL OR dr.user_id = $2)
       AND ($3::text IS NULL OR u.name ILIKE '%' || $3 || '%')
       AND ($4::date IS NULL OR dr.report_date >= $4::date)
       AND ($5::date IS NULL OR dr.report_date <= $5::date)`,
      [viewable, targetUserId, search ? search : null, from, to]
    );
    res.json({ data: result.rows, total: parseInt(countResult.rows[0].count), limit, offset });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Comprehensive Report Analytics & Export (Role Scoped) ───
app.get('/api/reports/analytics', auth(['admin', 'hr_manager', 'team_leader', 'project_manager', 'hr_support']), async (req, res) => {
  try {
    const from = /^\d{4}-\d{2}-\d{2}$/.test(req.query.from || '') ? req.query.from : null;
    const to = /^\d{4}-\d{2}-\d{2}$/.test(req.query.to || '') ? req.query.to : null;
    const days = Math.min(parseInt(req.query.days) || 30, 365);
    const targetDept = req.query.department ? String(req.query.department).trim() : null;
    const targetUserId = req.query.user_id ? parseInt(req.query.user_id) : null;

    const viewableRoles = viewableFor(req.user.role);

    // Build conditions array
    const conds = ['u.role = ANY($1::text[])'];
    const params = [viewableRoles];

    // Role scoping: team_leader can only view their own department
    if (req.user.role === 'team_leader') {
      params.push(req.user.department || '');
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    } else if (targetDept) {
      params.push(targetDept);
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    }

    if (targetUserId) {
      params.push(targetUserId);
      conds.push(`dr.user_id = $${params.length}`);
    }

    if (from && to) {
      params.push(from, to);
      conds.push(`dr.report_date >= $${params.length - 1}::date AND dr.report_date <= $${params.length}::date`);
    } else if (from) {
      params.push(from);
      conds.push(`dr.report_date >= $${params.length}::date`);
    } else if (to) {
      params.push(to);
      conds.push(`dr.report_date <= $${params.length}::date`);
    } else {
      params.push(days);
      conds.push(`dr.report_date >= CURRENT_DATE - ($${params.length}::int)`);
    }

    const whereClause = conds.join(' AND ');

    // 1. Overall Summary KPIs
    const summaryRes = await dbq(`
      SELECT 
        COUNT(*)::int as total,
        COUNT(*) FILTER (WHERE dr.status = 'approved')::int as approved,
        COUNT(*) FILTER (WHERE dr.status = 'submitted' OR dr.status = 'pending')::int as pending,
        COUNT(*) FILTER (WHERE dr.status = 'rejected')::int as rejected,
        COALESCE(ROUND(AVG(EXTRACT(EPOCH FROM (dr.reviewed_at - dr.submitted_at))/3600)::numeric, 1), 0)::float as avg_review_hours,
        COALESCE(ROUND((COUNT(*) FILTER (WHERE dr.submitted_at::date <= dr.report_date)::numeric / NULLIF(COUNT(*),0)::numeric * 100), 1), 100)::float as punctuality_rate,
        COALESCE(ROUND(AVG(LENGTH(COALESCE(dr.work_done, '')))), 0)::int as avg_length
      FROM daily_reports dr
      JOIN users u ON u.id = dr.user_id
      WHERE ${whereClause}
    `, params);

    // 2. Daily Timeline Series
    const seriesRes = await dbq(`
      SELECT 
        to_char(dr.report_date, 'YYYY-MM-DD') as day,
        COUNT(*)::int as total,
        COUNT(*) FILTER (WHERE dr.status = 'approved')::int as approved,
        COUNT(*) FILTER (WHERE dr.status = 'submitted' OR dr.status = 'pending')::int as pending,
        COUNT(*) FILTER (WHERE dr.status = 'rejected')::int as rejected
      FROM daily_reports dr
      JOIN users u ON u.id = dr.user_id
      WHERE ${whereClause}
      GROUP BY day ORDER BY day ASC LIMIT 90
    `, params);

    // 3. Employee-Wise Analytics
    const empConds = ['u.role = ANY($1::text[])'];
    const empParams = [viewableRoles];
    if (req.user.role === 'team_leader') {
      empParams.push(req.user.department || '');
      empConds.push(`LOWER(u.department) = LOWER($${empParams.length})`);
    } else if (targetDept) {
      empParams.push(targetDept);
      empConds.push(`LOWER(u.department) = LOWER($${empParams.length})`);
    }

    const employeesRes = await dbq(`
      SELECT 
        u.id, 
        u.name, 
        u.email, 
        u.role, 
        COALESCE(u.department, 'General') as department,
        (SELECT to_char(MAX(dr.report_date), 'YYYY-MM-DD') FROM daily_reports dr WHERE dr.user_id = u.id) as last_report_date,
        (SELECT status FROM daily_reports dr2 WHERE dr2.user_id = u.id ORDER BY dr2.report_date DESC LIMIT 1) as last_report_status,
        COALESCE(COUNT(dr.id), 0)::int as total_reports,
        COALESCE(COUNT(dr.id) FILTER (WHERE dr.status = 'approved'), 0)::int as approved_reports,
        COALESCE(COUNT(dr.id) FILTER (WHERE dr.status = 'submitted' OR dr.status = 'pending'), 0)::int as pending_reports,
        COALESCE(COUNT(dr.id) FILTER (WHERE dr.status = 'rejected'), 0)::int as rejected_reports,
        COALESCE(ROUND((COUNT(dr.id) FILTER (WHERE dr.submitted_at::date <= dr.report_date)::numeric / NULLIF(COUNT(dr.id),0)::numeric * 100), 1), 100)::float as punctuality_rate,
        COALESCE(ROUND(AVG(EXTRACT(EPOCH FROM (dr.reviewed_at - dr.submitted_at))/3600)::numeric, 1), 0)::float as avg_review_hours
      FROM users u
      LEFT JOIN daily_reports dr ON dr.user_id = u.id 
        ${from && to ? `AND dr.report_date >= '${from}'::date AND dr.report_date <= '${to}'::date` : (from ? `AND dr.report_date >= '${from}'::date` : (to ? `AND dr.report_date <= '${to}'::date` : `AND dr.report_date >= CURRENT_DATE - ${days}`))}
      WHERE ${empConds.join(' AND ')}
      GROUP BY u.id, u.name, u.email, u.role, u.department
      ORDER BY total_reports DESC, u.name ASC
    `, empParams);

    // 4. Department-Wise Analytics
    const deptsRes = await dbq(`
      SELECT 
        COALESCE(u.department, 'General') as department,
        COUNT(DISTINCT u.id)::int as employee_count,
        COALESCE(COUNT(dr.id), 0)::int as total_reports,
        COALESCE(COUNT(dr.id) FILTER (WHERE dr.status = 'approved'), 0)::int as approved_reports,
        COALESCE(COUNT(dr.id) FILTER (WHERE dr.status = 'submitted' OR dr.status = 'pending'), 0)::int as pending_reports,
        COALESCE(COUNT(dr.id) FILTER (WHERE dr.status = 'rejected'), 0)::int as rejected_reports,
        COALESCE(ROUND((COUNT(dr.id) FILTER (WHERE dr.status = 'approved')::numeric / NULLIF(COUNT(dr.id), 0)::numeric * 100), 1), 0)::float as approval_rate,
        COALESCE(ROUND((COUNT(dr.id) FILTER (WHERE dr.submitted_at::date <= dr.report_date)::numeric / NULLIF(COUNT(dr.id), 0)::numeric * 100), 1), 100)::float as punctuality_rate
      FROM users u
      LEFT JOIN daily_reports dr ON dr.user_id = u.id
        ${from && to ? `AND dr.report_date >= '${from}'::date AND dr.report_date <= '${to}'::date` : (from ? `AND dr.report_date >= '${from}'::date` : (to ? `AND dr.report_date <= '${to}'::date` : `AND dr.report_date >= CURRENT_DATE - ${days}`))}
      WHERE ${empConds.join(' AND ')}
      GROUP BY COALESCE(u.department, 'General')
      ORDER BY total_reports DESC, department ASC
    `, empParams);

    res.json({
      summary: summaryRes.rows[0] || { total: 0, approved: 0, pending: 0, rejected: 0, avg_review_hours: 0, punctuality_rate: 100 },
      series: seriesRes.rows,
      employees: employeesRes.rows,
      departments: deptsRes.rows
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

function viewableFor(role) {
  const map = {
    admin: ['admin','hr_manager','project_manager','hr_support','team_leader','employee','business_dev','client'],
    hr_manager: ['hr_manager','hr_support','team_leader','employee'],
    hr_support: ['hr_support'],
    team_leader: ['team_leader','employee'],
    project_manager: ['project_manager','hr_support','team_leader','employee'],
  };
  return map[role] || [role];
}

// ─── Report Export (Excel=CSV, PDF=printable HTML) — retained ≥1 year in DB ───
app.get('/api/reports/daily/export', auth(['admin', 'hr_manager', 'team_leader', 'project_manager', 'hr_support']), async (req, res) => {
  try {
    const format = req.query.format === 'pdf' ? 'pdf' : 'csv';
    const target = req.query.user_id ? parseInt(req.query.user_id) : null;
    const from = /^\d{4}-\d{2}-\d{2}$/.test(req.query.from || '') ? req.query.from : null;
    const to = /^\d{4}-\d{2}-\d{2}$/.test(req.query.to || '') ? req.query.to : null;
    const viewable = viewableFor(req.user.role);
    const conds = ['u.role = ANY($1::text[])'];
    const params = [viewable];
    if (req.user.role === 'team_leader') {
      params.push(req.user.department || '');
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    } else if (req.query.department) {
      params.push(String(req.query.department).trim());
      conds.push(`LOWER(u.department) = LOWER($${params.length})`);
    }
    if (target) { params.push(target); conds.push(`dr.user_id=$${params.length}`); }
    if (from) { params.push(from); conds.push(`dr.report_date >= $${params.length}::date`); }
    if (to) { params.push(to); conds.push(`dr.report_date <= $${params.length}::date`); }
    const result = await dbq(
      `SELECT dr.*, to_char(dr.report_date, 'YYYY-MM-DD') as report_date, u.name, u.department, u.role,
              approver.name as approved_by_name
       FROM daily_reports dr JOIN users u ON u.id=dr.user_id
       LEFT JOIN users approver ON approver.id=dr.approved_by
       WHERE ${conds.join(' AND ')}
       ORDER BY dr.report_date DESC, u.name`,
      params
    );
    const rows = result.rows;
    if (format === 'pdf') {
      const body = rows.map(r => `<tr><td>${csvCell(r.name)}</td><td>${csvCell(r.report_date)}</td><td>${csvCell(r.title)}</td><td>${csvCell(r.status)}</td><td>${csvCell(r.approved_by_name)}</td><td>${csvCell(r.work_done)}</td></tr>`).join('');
      res.setHeader('Content-Type', 'text/html');
      res.send(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>LIONIX — Daily Reports Export</title>
        <style>body{font-family:Arial,sans-serif;padding:24px}h1{color:#0052D4}table{border-collapse:collapse;width:100%;font-size:12px}
        th,td{border:1px solid #cbd5e1;padding:6px 8px;text-align:left}th{background:#0f172a;color:#fff}tr:nth-child(even){background:#f8fafc}</style></head>
        <body><h1>LIONIX — Daily Reports Export</h1>
        <p>Exported: ${new Date().toLocaleString()} · ${rows.length} report(s)</p>
        <table><thead><tr><th>Employee</th><th>Date</th><th>Title</th><th>Status</th><th>Reviewed By</th><th>Work Done</th></tr></thead>
        <tbody>${body}</tbody></table>
        <script>window.onload=function(){setTimeout(function(){window.print();},400)}</script></body></html>`);
      return;
    }
    const headers = 'Employee,Date,Title,Status,Reviewed By,Work Done';
    const lines = rows.map(r => [csvCell(r.name), csvCell(r.report_date), csvCell(r.title), csvCell(r.status), csvCell(r.approved_by_name), csvCell(r.work_done)].join(',')).join('\n');
    res.setHeader('Content-Type', 'text/csv');
    res.setHeader('Content-Disposition', 'attachment; filename=daily-reports.csv');
    res.send(headers + '\n' + lines);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ─── Daily Digest: HR Manager + Admin get reports each day via email + in-app notification ───
const digestLock = {};
const runDailyDigest = async () => {
  const today = new Date().toISOString().split('T')[0];
  if (digestLock[today]) return;
  digestLock[today] = true;
  try {
    const reports = await dbq(
      `SELECT dr.*, u.name FROM daily_reports dr JOIN users u ON u.id=dr.user_id
       WHERE dr.report_date=CURRENT_DATE ORDER BY u.name`
    );
    if (!reports.rows.length) { delete digestLock[today]; return; }
    const recipients = await dbq(`SELECT id, name, email FROM users WHERE role IN ('admin','hr_manager')`);
    for (const rec of recipients.rows) {
      await dbq(
        `INSERT INTO notifications (user_id, title, body, link) VALUES ($1,$2,$3,$4)`,
        [rec.id, `Daily Reports Digest — ${reports.rows.length} report(s) today`, `Summary of today's reports from your team.`, '/reports.html']
      );
      const html = `<h2>Daily Reports Digest — ${today}</h2><p>${reports.rows.length} report(s) submitted today.</p>
        <ul>${reports.rows.map(r => `<li><strong>${csvCell(r.name)}</strong> (${csvCell(r.status)}): ${csvCell(String(r.title || '').substring(0, 120))}</li>`).join('')}</ul>
        <p>View all: ${APP_URL}/reports.html</p>`;
      await sendEmail(rec.email, `[LIONIX] Daily Reports Digest — ${today}`, html);
    }
    console.log('Daily digest sent for', today);
  } catch (e) { console.error('DIGEST ERROR:', e.message); } finally {
    delete digestLock[today];
  }
};

// Run digest daily at ~18:00 server time
setInterval(() => {
  const h = new Date().getHours();
  if (h >= 18) runDailyDigest();
}, 60 * 60 * 1000);

// In-app notifications API
app.get('/api/notifications/mine', auth(), cacheMiddleware(3000), async (req, res) => {
  try {
    const result = await dbq(
      'SELECT * FROM notifications WHERE user_id=$1 ORDER BY created_at DESC LIMIT 20', [req.user.id]
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/notifications/read', auth(), async (req, res) => {
  try {
    await dbq('UPDATE notifications SET read_at=NOW() WHERE user_id=$1 AND read_at IS NULL', [req.user.id]);
    res.json({ message: 'Marked read' });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// ═══ Career Portal — applications, assessment, auto-scheduled interviews ═══
const ASSESSMENT_PASS_MARK = 40; // cutoff out of 100 (from recruitment notes)
const ASSESSMENT_MINUTES = 20;
const ASSESSMENT_QUESTIONS = [
  { q: "Which data structure uses FIFO ordering?", opts: ["Stack", "Queue", "Tree", "Graph"], a: 1 },
  { q: "What does SQL stand for?", opts: ["Structured Question Language", "Structured Query Language", "Simple Query Language", "Sequential Query Language"], a: 1 },
  { q: "Which HTTP status code means 'Not Found'?", opts: ["200", "301", "404", "500"], a: 2 },
  { q: "Which language is primarily used for Android app development?", opts: ["Swift", "Kotlin", "C#", "Ruby"], a: 1 },
  { q: "What is the time complexity of binary search?", opts: ["O(n)", "O(log n)", "O(n log n)", "O(1)"], a: 1 },
  { q: "Which protocol is used to send email?", opts: ["HTTP", "FTP", "SMTP", "SSH"], a: 2 },
  { q: "What does CPU stand for?", opts: ["Central Processing Unit", "Computer Personal Unit", "Central Program Utility", "Core Processing Unit"], a: 0 },
  { q: "Which of these is a relational database?", opts: ["MongoDB", "PostgreSQL", "Redis", "Elasticsearch"], a: 1 },
  { q: "In JavaScript, which keyword declares a constant?", opts: ["var", "let", "const", "static"], a: 2 },
  { q: "Which command initializes a Git repository?", opts: ["git start", "git init", "git new", "git create"], a: 1 },
  { q: "What is the primary purpose of an API?", opts: ["Storing data", "Allowing software to communicate", "Designing interfaces", "Encrypting traffic"], a: 1 },
  { q: "Which of the following is a cloud service provider?", opts: ["Oracle", "AWS", "MySQL", "Linux"], a: 1 },
  { q: "What is 15% of 200?", opts: ["20", "25", "30", "35"], a: 2 },
  { q: "If 3 workers build a wall in 6 days, how many days for 2 workers (same rate)?", opts: ["4", "6", "8", "9"], a: 3 },
  { q: "Which device operates at the network layer of the OSI model?", opts: ["Hub", "Switch", "Router", "Repeater"], a: 2 },
  { q: "Which markup language defines web page structure?", opts: ["CSS", "HTML", "JSON", "XML Schema"], a: 1 },
  { q: "What is the output of `2 ** 3` in Python?", opts: ["6", "8", "9", "23"], a: 1 },
  { q: "Which sorting algorithm has O(n log n) average complexity?", opts: ["Bubble sort", "Insertion sort", "Merge sort", "Selection sort"], a: 2 },
  { q: "What does RAM stand for?", opts: ["Random Access Memory", "Read Access Memory", "Rapid Access Module", "Random Allocation Memory"], a: 0 },
  { q: "Which key combination typically copies text?", opts: ["Ctrl+P", "Ctrl+C", "Ctrl+V", "Ctrl+X"], a: 1 },
];

app.post('/api/applications', upload ? upload.single('resume') : (req, res, next) => next(), async (req, res) => {
  try {
    const { applicant_name, email, phone, position } = req.body;
    if (!applicant_name || !String(applicant_name).trim() || !email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(email).trim()) || !position) {
      return res.status(400).json({ error: 'Name, a valid email, and position are required' });
    }
    const resumePath = req.file ? '/uploads/' + req.file.filename : null;
    const token = crypto.randomBytes(20).toString('hex');
    const result = await dbq(
      `INSERT INTO applications (applicant_name, email, phone, position, resume_path, assessment_token)
       VALUES ($1,$2,$3,$4,$5,$6) RETURNING *`,
      [String(applicant_name).trim().substring(0, 255), String(email).trim().toLowerCase().substring(0, 255), String(phone || '').substring(0, 20) || null, String(position).trim().substring(0, 255), resumePath, token]
    );
    const assessmentLink = `${APP_URL}/exam.html?token=${token}`;
    await sendEmail(result.rows[0].email,
      `[LIONIX] Application received — ${result.rows[0].position}`,
      `<h2>Thank you for applying, ${result.rows[0].applicant_name}!</h2>
       <p>We received your application for <strong>${result.rows[0].position}</strong>.</p>
       <p>Please complete your online assessment today. It takes 20 minutes and is scored out of 100.</p>
       <p><a href="${assessmentLink}">Start your assessment</a></p>
       <p>${APP_URL}</p>`);
    res.json({ application: result.rows[0], message: 'Application received. Assessment link sent to your email.', assessmentLink });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/applications', auth(['admin', 'hr_manager', 'hr_support']), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT a.*, s.slot_date, s.slot_time, i.interview_link, i.status as interview_status,
              panel.name as panel_name
       FROM applications a
       LEFT JOIN interviews i ON i.application_id=a.id
       LEFT JOIN interview_slots s ON s.id=i.slot_id
       LEFT JOIN users panel ON panel.id=i.panel_id
       ORDER BY a.created_at DESC LIMIT 200`
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.put('/api/applications/:id', auth(['admin', 'hr_manager', 'hr_support']), async (req, res) => {
  try {
    const { status } = req.body;
    if (!status) return res.status(400).json({ error: 'status is required' });
    const result = await dbq('UPDATE applications SET status=$1 WHERE id=$2 RETURNING *', [String(status).substring(0, 30), req.params.id]);
    if (!result.rows.length) return res.status(404).json({ error: 'Application not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// Public: fetch assessment for a token
app.get('/api/applications/assessment', async (req, res) => {
  try {
    const app = await dbq(
      `SELECT id, applicant_name, assessment_status,
              EXTRACT(EPOCH FROM (NOW() - assessment_started_at))::int as elapsed_sec
       FROM applications WHERE assessment_token=$1`,
      [req.query.token]
    );
    if (!app.rows.length) return res.status(404).json({ error: 'Invalid assessment link' });
    const row = app.rows[0];
    if (row.assessment_status === 'completed')
      return res.json({ done: true, message: 'Assessment already completed' });
    if (row.assessment_status === 'in_progress' && row.elapsed_sec > (ASSESSMENT_MINUTES * 60) + 120)
      return res.json({ done: true, message: 'Assessment time expired' });
    await dbq(
      `UPDATE applications SET assessment_status='in_progress', assessment_started_at=COALESCE(assessment_started_at, NOW()) WHERE id=$1`,
      [row.id]
    );
    const remaining = Math.max(0, (ASSESSMENT_MINUTES * 60) - (row.elapsed_sec || 0));
    res.json({
      name: row.applicant_name,
      minutes: ASSESSMENT_MINUTES,
      remaining_sec: remaining,
      questions: ASSESSMENT_QUESTIONS.map((item, i) => ({ id: i, q: item.q, opts: item.opts }))
    });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// Public: submit assessment answers
app.post('/api/applications/assessment', async (req, res) => {
  try {
    const { token, answers } = req.body;
    const app = await dbq('SELECT * FROM applications WHERE assessment_token=$1', [token]);
    if (!app.rows.length) return res.status(404).json({ error: 'Invalid assessment link' });
    const row = app.rows[0];
    if (row.assessment_status === 'completed') return res.status(400).json({ error: 'Assessment already completed' });
    const elapsed = await dbq(
      `SELECT EXTRACT(EPOCH FROM (NOW() - COALESCE(assessment_started_at, NOW())))::int as sec FROM applications WHERE id=$1`,
      [row.id]
    );
    const elapsedSec = elapsed.rows[0] ? elapsed.rows[0].sec : 0;
    if (elapsedSec > (ASSESSMENT_MINUTES * 60) + 120)
      return res.status(400).json({ error: 'Assessment time expired' });
    let score = 0;
    if (Array.isArray(answers)) {
      for (const ans of answers) {
        const qid = parseInt(ans && ans.id);
        if (Number.isInteger(qid) && qid >= 0 && qid < ASSESSMENT_QUESTIONS.length) {
          const question = ASSESSMENT_QUESTIONS[qid];
          if (parseInt(ans.answer) === question.a) score += 5;
        }
      }
    }
    await dbq(
      `UPDATE applications SET assessment_status='completed', assessment_score=$1, assessment_completed_at=NOW() WHERE id=$2`,
      [score, row.id]
    );
    const passed = score >= ASSESSMENT_PASS_MARK;
    let interview = null;
    if (passed) interview = await autoScheduleInterview(row);
    await sendEmail(row.email,
      passed ? `[LIONIX] Assessment passed (${score}/100) — Interview scheduled` : `[LIONIX] Assessment result (${score}/100)`,
      passed
        ? `<h2>Congratulations, ${row.applicant_name}!</h2><p>You scored <strong>${score}/100</strong> (pass mark ${ASSESSMENT_PASS_MARK}).</p>
           <p>Your interview is scheduled:</p><ul><li><strong>${interview ? interview.slot_date + ' at ' + interview.slot_time : 'We will email you shortly'}</strong></li>
           ${interview ? `<li>Panel: ${interview.panel_name}</li><li><a href="${interview.interview_link}">Click Here to join the interview</a></li>` : ''}</ul>`
        : `<h2>Thank you for attempting the assessment, ${row.applicant_name}.</h2><p>You scored <strong>${score}/100</strong> (pass mark ${ASSESSMENT_PASS_MARK}).</p><p>We appreciate your interest in LIONIX and wish you the best.</p>`);
    res.json({ score, passed, passMark: ASSESSMENT_PASS_MARK, interview });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

// Auto-schedule: pick preferred panel (hr_manager > project_manager > team_leader),
// least-filled open slot within next 14 days, max 5 candidates per slot
const autoScheduleInterview = async (application) => {
  const panel = await dbq(
    `SELECT u.id, u.name FROM users u
     WHERE u.role IN ('hr_manager','project_manager','team_leader')
     ORDER BY CASE u.role WHEN 'hr_manager' THEN 0 WHEN 'project_manager' THEN 1 ELSE 2 END
     LIMIT 1`
  );
  if (!panel.rows.length) return null;
  const slot = await dbq(
    `SELECT s.id, s.slot_date, s.slot_time, s.max_candidates, COUNT(i.id) as booked
     FROM interview_slots s LEFT JOIN interviews i ON i.slot_id=s.id AND i.status='scheduled'
     WHERE s.panel_id=$1 AND s.slot_date >= CURRENT_DATE AND s.slot_date <= CURRENT_DATE + INTERVAL '14 days'
     GROUP BY s.id
     HAVING COUNT(i.id) < s.max_candidates
     ORDER BY s.slot_date ASC, s.slot_time ASC
     LIMIT 1`,
    [panel.rows[0].id]
  );
  let slotId, slotDate, slotTime, meetLink;
  if (slot.rows.length) {
    slotId = slot.rows[0].id;
    slotDate = slot.rows[0].slot_date;
    slotTime = slot.rows[0].slot_time;
    meetLink = slot.rows[0].meet_link;
  } else {
    const created = await dbq(
      `INSERT INTO interview_slots (panel_id, slot_date, slot_time, max_candidates, meet_link)
       VALUES ($1, CURRENT_DATE + INTERVAL '1 day', '11:00', 5, $2) RETURNING *`,
      [panel.rows[0].id, `https://meet.lionix.com/panel-${panel.rows[0].id}`]
    );
    slotId = created.rows[0].id;
    slotDate = created.rows[0].slot_date;
    slotTime = created.rows[0].slot_time;
    meetLink = created.rows[0].meet_link;
  }
  const token = crypto.randomBytes(12).toString('hex');
  const link = `${APP_URL}/interview.html?token=${token}`;
  await dbq(
    `INSERT INTO interviews (application_id, slot_id, panel_id, interview_token, interview_link, status)
     VALUES ($1,$2,$3,$4,$5,'scheduled')`,
    [application.id, slotId, panel.rows[0].id, token, link]
  );
  await dbq(
    `INSERT INTO calendar (user_id, title, description, event_date, event_time, type)
     VALUES ($1,$2,$3,$4,$5,'meeting')`,
    [panel.rows[0].id, `Interview — ${application.applicant_name} (${application.position})`, link, slotDate, slotTime]
  );
  return { slot_date: slotDate, slot_time: slotTime, panel_name: panel.rows[0].name, interview_link: link };
};

// Panel availability: interview slots management
app.get('/api/interview-slots', auth(['admin', 'hr_manager', 'hr_support']), async (req, res) => {
  try {
    const result = await dbq(
      `SELECT s.*, u.name as panel_name, COUNT(i.id) as booked
       FROM interview_slots s JOIN users u ON u.id=s.panel_id
       LEFT JOIN interviews i ON i.slot_id=s.id AND i.status='scheduled'
       WHERE s.slot_date >= CURRENT_DATE - INTERVAL '1 day'
       GROUP BY s.id, u.name ORDER BY s.slot_date ASC, s.slot_time ASC`
    );
    res.json({ data: result.rows });
  } catch (e) { res.status(500).json({ error: e.message }); }
});

app.post('/api/interview-slots', auth(['admin', 'hr_manager', 'hr_support']), async (req, res) => {
  try {
    const { panel_id, slot_date, slot_time, max_candidates, meet_link } = req.body;
    if (!panel_id || !/^\d{4}-\d{2}-\d{2}$/.test(slot_date || '') || !slot_time) {
      return res.status(400).json({ error: 'panel_id, slot_date, and slot_time are required' });
    }
    const result = await dbq(
      `INSERT INTO interview_slots (panel_id, slot_date, slot_time, max_candidates, meet_link)
       VALUES ($1,$2,$3,$4,$5) RETURNING *`,
      [panel_id, slot_date, slot_time, parseInt(max_candidates) || 5, String(meet_link || '').substring(0, 500) || null]
    );
    res.json(result.rows[0]);
  } catch (e) {
    if (e.code === '23505') return res.status(400).json({ error: 'This slot already exists for the selected panel' });
    res.status(500).json({ error: e.message });
  }
});

// Public: interview details via token
app.get('/api/applications/interview', async (req, res) => {
  try {
    const result = await dbq(
      `SELECT i.interview_link, i.status, s.slot_date, s.slot_time, u.name as panel_name,
              a.applicant_name, a.position
       FROM interviews i
       JOIN applications a ON a.id=i.application_id
       LEFT JOIN interview_slots s ON s.id=i.slot_id
       LEFT JOIN users u ON u.id=i.panel_id
       WHERE i.interview_token=$1`,
      [req.query.token]
    );
    if (!result.rows.length) return res.status(404).json({ error: 'Interview not found' });
    res.json(result.rows[0]);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

const applySchema = async () => {
  const sql = require('fs').readFileSync('./schema.sql', 'utf8');
  await dbq(sql);
  await dbq(`
    CREATE INDEX IF NOT EXISTS idx_messages_sender_recipient ON messages(sender_id, recipient_id, created_at);
    CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id, created_at);
    CREATE INDEX IF NOT EXISTS idx_attendance_employee_date ON attendance(employee_id, date);
    CREATE INDEX IF NOT EXISTS idx_leave_requests_employee_status ON leave_requests(employee_id, status);

    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS task_number VARCHAR(50);
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS department VARCHAR(100);
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS deadline DATE;
    ALTER TABLE tasks ADD COLUMN IF NOT EXISTS created_by INTEGER REFERENCES users(id);

    ALTER TABLE tasks DROP CONSTRAINT IF EXISTS tasks_status_check;
    ALTER TABLE tasks DROP CONSTRAINT IF EXISTS tasks_priority_check;

    CREATE TABLE IF NOT EXISTS task_audit_history (
      id SERIAL PRIMARY KEY,
      task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
      task_number VARCHAR(50),
      action VARCHAR(50),
      changed_by_id INTEGER REFERENCES users(id),
      changed_by_name VARCHAR(150),
      old_value TEXT,
      new_value TEXT,
      details TEXT,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_task_audit_task_id ON task_audit_history(task_id);
    CREATE INDEX IF NOT EXISTS idx_tasks_number ON tasks(task_number);
    CREATE INDEX IF NOT EXISTS idx_tasks_dept ON tasks(department);
  `).catch(() => {});
  console.log('Database schema & task management indexes initialized');
};

const startWorker = async () => {
  try {
    await dbq('SELECT 1');
    await applySchema();
    app.listen(PORT, () => {
      console.log(`LIONIX HRMS running on http://localhost:${PORT} (pid ${process.pid})`);
    });
  } catch (e) {
    console.error('DB connection failed:', e.message);
    process.exit(1);
  }
};

// Cluster mode: CLUSTER_WORKERS workers (default 4) for ~1000 concurrent users.
// Each worker shares the Node HTTP server on PORT; Neon pool scales per worker.
const CLUSTER_WORKERS = Math.max(1, Math.min(
  parseInt(process.env.CLUSTER_WORKERS || '4', 10),
  os.cpus().length || 1
));

if (process.env.CLUSTER_MODE === '1' && cluster.isPrimary) {
  console.log(`Primary ${process.pid} forking ${CLUSTER_WORKERS} workers…`);
  for (let i = 0; i < CLUSTER_WORKERS; i++) cluster.fork();
  cluster.on('exit', (worker, code, signal) => {
    console.log(`Worker ${worker.process.pid} died (${signal || code}). Restarting…`);
    cluster.fork();
  });
} else {
  startWorker();
}
