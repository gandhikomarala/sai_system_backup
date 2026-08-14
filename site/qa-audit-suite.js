require('dotenv').config();
const jwt = require('jsonwebtoken');
const fs = require('fs');
const path = require('path');

const BASE_URL = 'http://localhost:3000';
const JWT_SECRET = process.env.JWT_SECRET || 'lionix_hrms_secret_key_2026';

// Color logging helpers
const colors = {
  reset: "\x1b[0m",
  red: "\x1b[31m",
  green: "\x1b[32m",
  yellow: "\x1b[33m",
  blue: "\x1b[34m",
  magenta: "\x1b[35m",
  cyan: "\x1b[36m"
};

const roles = [
  'admin',
  'employee',
  'hr_manager',
  'hr_support',
  'team_leader',
  'project_manager',
  'business_dev',
  'client',
  'candidate',
  'visitor' // unauthenticated
];

// Generate tokens for each role
const tokens = {};
roles.forEach(role => {
  if (role === 'visitor') {
    tokens[role] = null;
  } else {
    tokens[role] = jwt.sign({
      id: role === 'admin' ? 1 : 2,
      email: `${role}@lionix.test`,
      role: role,
      name: `Test ${role.toUpperCase()}`,
      employee_id: `EMP-${role.toUpperCase()}`
    }, JWT_SECRET, { expiresIn: '1h' });
  }
});

// Invalid & Malformed Tokens
const invalidTokens = {
  expired: jwt.sign({ id: 99, role: 'admin' }, JWT_SECRET, { expiresIn: '-1s' }),
  tampered: jwt.sign({ id: 1, role: 'admin' }, 'wrong_secret'),
  malformed: 'invalid.jwt.string'
};

const results = {
  rbac: [],
  security: [],
  businessLogic: [],
  errorHandling: [],
  summary: { total: 0, passed: 0, failed: 0, warnings: 0 }
};

async function apiReq(urlPath, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (options.token) {
    headers['Authorization'] = `Bearer ${options.token}`;
  }
  try {
    const res = await fetch(`${BASE_URL}${urlPath}`, {
      method: options.method || 'GET',
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined
    });
    let data;
    const text = await res.text();
    try {
      data = JSON.parse(text);
    } catch (_) {
      data = text;
    }
    return { status: res.status, data, headers: res.headers };
  } catch (err) {
    return { status: 0, error: err.message };
  }
}

function logTest(category, testName, passed, details, severity = 'P2') {
  results.summary.total++;
  if (passed) {
    results.summary.passed++;
    console.log(`${colors.green}[PASS]${colors.reset} [${category}] ${testName}`);
  } else {
    results.summary.failed++;
    console.log(`${colors.red}[FAIL - ${severity}]${colors.reset} [${category}] ${testName} -> ${details}`);
  }
  results[category].push({ testName, passed, details, severity, timestamp: new Date().toISOString() });
}

async function runRbacAudit() {
  console.log(`\n${colors.cyan}=== 1. MULTI-ROLE RBAC & AUTHORIZATION AUDIT ===${colors.reset}`);

  const testMatrix = [
    { path: '/api/admin/users', method: 'GET', allowed: ['admin'] },
    { path: '/api/payroll', method: 'GET', allowed: ['admin', 'hr_manager', 'employee'] },
    { path: '/api/employees', method: 'GET', allowed: ['admin', 'hr_manager', 'hr_support', 'project_manager', 'team_leader', 'business_dev'] },
    { path: '/api/attendance', method: 'GET', allowed: ['admin', 'hr_manager', 'hr_support', 'team_leader', 'employee'] },
    { path: '/api/tickets', method: 'GET', allowed: ['admin', 'hr_support', 'employee', 'team_leader', 'project_manager', 'hr_manager', 'business_dev', 'client'] },
    { path: '/api/announcements', method: 'GET', allowed: ['admin', 'employee', 'hr_manager', 'hr_support', 'team_leader', 'project_manager', 'business_dev', 'client'] },
    { path: '/api/projects', method: 'GET', allowed: ['admin', 'project_manager', 'team_leader', 'employee', 'client', 'business_dev', 'hr_manager', 'hr_support'] },
    { path: '/api/init', method: 'GET', allowed: ['admin'] },
    { path: '/api/non-it-services', method: 'GET', allowed: ['admin', 'business_dev', 'employee', 'hr_manager', 'hr_support'] }
  ];

  for (const item of testMatrix) {
    for (const role of roles) {
      const token = tokens[role];
      const res = await apiReq(item.path, { method: item.method, token });
      const shouldAllow = item.allowed.includes(role);

      if (shouldAllow) {
        const pass = res.status >= 200 && res.status < 400;
        logTest('rbac', `${item.method} ${item.path} for role '${role}'`, pass, `Status: ${res.status}, Msg: ${JSON.stringify(res.data)}`, 'P1');
      } else {
        const pass = res.status === 401 || res.status === 403;
        logTest('rbac', `${item.method} ${item.path} blocked for unauthorized role '${role}'`, pass, `Expected 401/403, got ${res.status}`, 'P0');
      }
    }
  }

  // Token Validation Security Checks
  console.log(`\n${colors.cyan}--- Token Validity & Security Probes ---${colors.reset}`);
  for (const [key, token] of Object.entries(invalidTokens)) {
    const res = await apiReq('/api/tickets', { token });
    const pass = res.status === 401;
    logTest('rbac', `Reject ${key} token on /api/tickets`, pass, `Status: ${res.status}, Response: ${JSON.stringify(res.data)}`, 'P0');
  }
}

async function runSecurityAudit() {
  console.log(`\n${colors.cyan}=== 2. INPUT SANITIZATION & SECURITY AUDIT ===${colors.reset}`);

  // SQL Injection Probes
  const sqliPayloads = [
    "' OR '1'='1",
    "1; DROP TABLE users;--",
    "' UNION SELECT NULL, NULL, password FROM users--"
  ];

  for (const payload of sqliPayloads) {
    const res = await apiReq(`/api/tickets?priority=${encodeURIComponent(payload)}`, { token: tokens.admin });
    const pass = res.status === 200 && !JSON.stringify(res.data).includes('syntax error') && !JSON.stringify(res.data).includes('postgresql');
    logTest('security', `SQLi probe in /api/tickets filter: "${payload}"`, pass, `Status: ${res.status}, Output: ${typeof res.data === 'string' ? res.data.substring(0, 100) : 'Safe JSON'}`, 'P0');
  }

  // XSS Injection Probes
  const xssPayload = "<script>alert('XSS_EXPLOIT')</script>";
  const xssRes = await apiReq('/api/tickets', {
    method: 'POST',
    token: tokens.employee,
    body: { title: xssPayload, description: xssPayload, category: 'IT Support', priority: 'Medium' }
  });
  const xssPass = xssRes.status === 200 || xssRes.status === 201 || xssRes.status === 400;
  logTest('security', `XSS probe submission on /api/tickets`, xssPass, `Status: ${xssRes.status}`, 'P1');

  // Path Traversal Probes
  const pathTraversalPaths = [
    '/uploads/../.env',
    '/uploads/../../server.js',
    '/uploads/%2e%2e%2f%2e%2e%2f.env'
  ];

  for (const p of pathTraversalPaths) {
    const res = await apiReq(p);
    const pass = res.status === 404 || res.status === 403;
    logTest('security', `Path traversal attempt on ${p}`, pass, `Status: ${res.status}`, 'P0');
  }
}

async function runBusinessLogicAudit() {
  console.log(`\n${colors.cyan}=== 3. FUNCTIONAL & BUSINESS LOGIC AUDIT ===${colors.reset}`);

  // 1. Ticket Priority Filtering & Weighted Sorting Audit
  console.log(`\n${colors.cyan}--- Support Ticket Priority Filtering & Sorting ---${colors.reset}`);
  const filterRes = await apiReq('/api/tickets?priority=High', { token: tokens.admin });
  const filterPass = filterRes.status === 200 && Array.isArray(filterRes.data.data || filterRes.data);
  logTest('businessLogic', 'GET /api/tickets?priority=High response structure', filterPass, `Status: ${filterRes.status}`, 'P2');

  const sortRes = await apiReq('/api/tickets?sort=priority_desc', { token: tokens.admin });
  const sortPass = sortRes.status === 200 && Array.isArray(sortRes.data.data || sortRes.data);
  logTest('businessLogic', 'GET /api/tickets?sort=priority_desc response structure', sortPass, `Status: ${sortRes.status}`, 'P2');

  // 2. User Creation Role Restrictions
  console.log(`\n${colors.cyan}--- Admin User Creation Escalation Guards ---${colors.reset}`);
  const createAdminByEmp = await apiReq('/api/admin/create-user', {
    method: 'POST',
    token: tokens.employee,
    body: { name: 'Escalated Admin', email: 'esc_admin@lionix.test', password: 'Password123!', role: 'admin' }
  });
  const guardPass = createAdminByEmp.status === 403;
  logTest('businessLogic', 'Prevent employee role from creating admin account', guardPass, `Status: ${createAdminByEmp.status}`, 'P0');

  // 3. Daily Report & Sign-out Logic Audit
  console.log(`\n${colors.cyan}--- Daily Report & Clock-Out Business Rule ---${colors.reset}`);
  const clockOutRes = await apiReq('/api/attendance/clock-out', {
    method: 'POST',
    token: tokens.employee,
    body: {}
  });
  logTest('businessLogic', 'Clock-out endpoint handling', clockOutRes.status === 200 || clockOutRes.status === 400, `Status: ${clockOutRes.status}, Response: ${JSON.stringify(clockOutRes.data)}`, 'P2');
}

async function runErrorHandlingAudit() {
  console.log(`\n${colors.cyan}=== 4. ERROR HANDLING & API RESILIENCE AUDIT ===${colors.reset}`);

  // Invalid JSON payload
  const badJsonRes = await fetch(`${BASE_URL}/api/tickets`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${tokens.employee}` },
    body: '{ malformed json syntax '
  });
  const badJsonPass = badJsonRes.status === 400;
  logTest('errorHandling', 'Malformed JSON payload rejection (400 Bad Request)', badJsonPass, `Status: ${badJsonRes.status}`, 'P2');

  // Non-existent route
  const notFoundRes = await apiReq('/api/non-existent-endpoint-12345', { token: tokens.admin });
  const notFoundPass = notFoundRes.status === 404;
  logTest('errorHandling', 'Non-existent API endpoint response (404 Not Found)', notFoundPass, `Status: ${notFoundRes.status}`, 'P2');

  // Stack trace leak check on invalid ID
  const invalidIdRes = await apiReq('/api/employees/invalid-string-id', { token: tokens.admin });
  const textStr = JSON.stringify(invalidIdRes.data);
  const noLeakPass = !textStr.includes('pg') && !textStr.includes('at ') && !textStr.includes('node_modules');
  logTest('errorHandling', 'Stack trace leak prevention on invalid ID parameter', noLeakPass, `Status: ${invalidIdRes.status}, Body: ${textStr.substring(0, 120)}`, 'P1');
}

async function main() {
  console.log(`${colors.magenta}======================================================${colors.reset}`);
  console.log(`${colors.magenta}  LIONIX HRMS - COMPLETE END-TO-END QUALITY AUDIT     ${colors.reset}`);
  console.log(`${colors.magenta}======================================================${colors.reset}`);

  await runRbacAudit();
  await runSecurityAudit();
  await runBusinessLogicAudit();
  await runErrorHandlingAudit();

  console.log(`\n${colors.magenta}======================================================${colors.reset}`);
  console.log(`${colors.magenta}                  AUDIT SUMMARY                       ${colors.reset}`);
  console.log(`${colors.magenta}======================================================${colors.reset}`);
  console.log(`Total Tests Run : ${results.summary.total}`);
  console.log(`${colors.green}Passed Tests    : ${results.summary.passed}${colors.reset}`);
  console.log(`${colors.red}Failed Tests    : ${results.summary.failed}${colors.reset}`);

  // Write audit results JSON artifact for reporting
  fs.writeFileSync('./qa-audit-results.json', JSON.stringify(results, null, 2));
  console.log(`\nAudit results saved to ./qa-audit-results.json`);
}

main().catch(err => console.error('Audit Script Error:', err));
