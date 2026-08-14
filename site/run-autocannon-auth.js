const jwt = require('jsonwebtoken');
const { execSync } = require('child_process');

const token = jwt.sign({ id: 1, email: 'admin@lionix.test', role: 'admin' }, process.env.JWT_SECRET || 'lionix_hrms_secret_key_2026');

try {
  const cmd = `npx autocannon -c 50 -d 5 -H "Authorization: Bearer ${token}" http://localhost:3000/api/announcements`;
  const res = execSync(cmd).toString();
  console.log(res);
} catch (e) {
  console.error(e.stdout ? e.stdout.toString() : e.message);
}
