import express from 'express';
import * as path from 'path';
import { BootCache } from './cache/BootCache';

const app = express();
const port = process.env.PORT || 3000;
const appDir = path.resolve(__dirname, '..');
const cache = new BootCache(appDir, 50);

// Pre-compile dashboard on boot
const result = cache.compileAndCache(path.join(__dirname, 'components', 'Dashboard.js'));

// Save initial telemetry report
const reportPath = path.join(appDir, 'dist', 'boot-cache-report.json');
cache.saveReport(reportPath);

app.get('/api/cache/stats', (req, res) => {
  res.json(cache.getStats());
});

app.get('/render', (req, res) => {
  const componentPath = path.join(__dirname, 'components', 'Dashboard.js');
  const compiled = cache.compileAndCache(componentPath);
  res.send({ html: compiled.result.renderDashboard ? compiled.result.renderDashboard() : 'N/A', stats: cache.getStats() });
});

app.listen(port, () => {
  console.log(`Frontend SSR Boot Server running on port ${port}`);
});

export { app, cache };
