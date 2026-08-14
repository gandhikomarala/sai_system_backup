(function () {
  var token = sessionStorage.getItem('token');
  if (!token) { window.location.href = 'login.html'; return; }

  var payload;
  try { payload = JSON.parse(atob(token.split('.')[1])); } catch (e) { window.location.href = 'login.html'; return; }

  var role = payload.role || 'employee';

  var roleMap = {
    'employee-dashboard.html': 'employee',
    'admin-dashboard.html': 'admin',
    'hr-support-dashboard.html': 'hr_support',
    'project-manager-dashboard.html': 'project_manager',
    'client-dashboard.html': 'client',
    'team-leader-dashboard.html': 'team_leader',
    'hr-manager-dashboard.html': 'hr_manager',
    'business-dev-dashboard.html': 'business_dev'
  };
  var page = window.location.pathname.split('/').pop();
  var expected = roleMap[page];
  if (expected && expected !== role) {
    var reverse = {};
    for (var k in roleMap) reverse[roleMap[k]] = k;
    window.location.href = reverse[role] || 'index.html';
    return;
  }

  var name = payload.name || role || 'User';
  var avatar = payload.avatar || name.substring(0, 2).toUpperCase();

  // ── Daily Workflow Gate (everyone except admin; enforced at logout) ──
  var workflowRequired = role !== 'admin' && role !== 'client';

  function showWorkflowModal(onDone) {
    var overlay = document.createElement('div');
    overlay.id = 'workflowOverlay';
    overlay.style.cssText = 'position:fixed;inset:0;background:rgba(2,8,23,0.93);z-index:99999;display:flex;align-items:center;justify-content:center;padding:20px;backdrop-filter:blur(4px);';
    var card = document.createElement('div');
    card.style.cssText = 'background:#0D1224;border:1px solid rgba(0,210,255,0.25);border-radius:16px;padding:28px;max-width:560px;width:100%;box-shadow:0 20px 60px rgba(0,0,0,0.5);box-sizing:border-box;';
    card.innerHTML = [
      '<div style="font-size:0.75rem;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:#00D2FF;">Daily Workflow Required</div>',
      '<h2 style="margin:10px 0 6px;font-size:1.35rem;color:#F1F5F9;">Write your workflow before logging out</h2>',
      '<p style="margin:0 0 18px;color:#94A3B8;font-size:0.9rem;line-height:1.6;">You cannot log out until you submit today\'s workflow. This is required at the end of every working day.</p>',
      '<div style="margin-bottom:14px;"><label style="display:block;font-size:0.8rem;font-weight:700;color:#CBD5E1;margin-bottom:6px;">Workflow Title</label><input id="wfTitle" maxlength="255" placeholder="e.g. HRMS module development" style="width:100%;padding:11px 14px;border-radius:10px;border:1px solid rgba(148,163,184,0.3);background:#0B1120;color:#F1F5F9;font-size:0.92rem;box-sizing:border-box;"></div>',
      '<div style="margin-bottom:18px;"><label style="display:block;font-size:0.8rem;font-weight:700;color:#CBD5E1;margin-bottom:6px;">What did you do today? <span style="color:#EF4444;">*</span></label><textarea id="wfWork" maxlength="10000" placeholder="Describe today\'s work..." style="width:100%;padding:11px 14px;border-radius:10px;border:1px solid rgba(148,163,184,0.3);background:#0B1120;color:#F1F5F9;font-size:0.92rem;min-height:120px;box-sizing:border-box;resize:vertical;" required></textarea></div>',
      '<div id="wfError" style="color:#EF4444;font-size:0.85rem;margin-bottom:10px;display:none;"></div>',
      '<button id="wfSubmit" style="width:100%;padding:13px;border:none;border-radius:10px;background:linear-gradient(90deg,#0052D4,#00D2FF);color:#fff;font-size:0.95rem;font-weight:800;cursor:pointer;">Submit & Log Out</button>'
    ].join('');
    overlay.appendChild(card);
    document.body.appendChild(overlay);

    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') e.stopPropagation(); }, true);

    document.getElementById('wfSubmit').addEventListener('click', function () {
      var title = document.getElementById('wfTitle').value.trim();
      var work = document.getElementById('wfWork').value.trim();
      var errEl = document.getElementById('wfError');
      var btn = document.getElementById('wfSubmit');
      if (!work) { errEl.textContent = 'Please describe what you did today.'; errEl.style.display = 'block'; return; }
      errEl.style.display = 'none';
      btn.disabled = true; btn.style.opacity = '0.6'; btn.textContent = 'Submitting…';
      fetch('/api/reports/daily', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token }, body: JSON.stringify({ title: title, work_done: work }) })
        .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || 'Failed'); return d; }); })
        .then(function () {
          overlay.remove();
          if (typeof toast === 'function') toast('Daily workflow submitted! Logging out…', 'success');
          setTimeout(onDone, 600);
        })
        .catch(function (err) {
          errEl.textContent = err.message || 'Submission failed';
          errEl.style.display = 'block';
          btn.disabled = false; btn.style.opacity = '1'; btn.textContent = 'Submit & Log Out';
        });
    });
  }

  function doLogout() {
    sessionStorage.removeItem('token');
    sessionStorage.removeItem('user');
    window.location.href = 'index.html';
  }

  function attemptLogout() {
    if (!workflowRequired) { doLogout(); return; }
    fetch('/api/workflow/today', { headers: { Authorization: 'Bearer ' + token } })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d && d.submitted) { doLogout(); return; }
        showWorkflowModal(doLogout);
      })
      .catch(function () { doLogout(); });
  }

  document.querySelectorAll('.topbar-user span').forEach(function (el) { el.textContent = name; });
  document.querySelectorAll('.topbar-avatar').forEach(function (el) { el.textContent = avatar; });

  fetch('/api/dashboard', { headers: { Authorization: 'Bearer ' + token } })
    .then(function (r) { return r.json(); })
    .then(function (data) {
      document.querySelectorAll('[data-dash]').forEach(function (el) {
        var path = el.getAttribute('data-dash').split('.');
        var val = data;
        for (var i = 0; i < path.length; i++) {
          if (val && typeof val === 'object') { val = val[path[i]]; } else { val = undefined; break; }
        }
        if (val !== null && val !== undefined) {
          if (Array.isArray(val)) {
            val = val.length;
          } else if (typeof val === 'object') {
            if (val.count !== undefined) val = val.count;
            else if (val.round !== undefined) val = val.round;
            else if (val.total !== undefined) val = val.total;
            else if (val.open !== undefined) val = val.open;
            else if (val.present !== undefined) val = val.present;
            else val = Object.keys(val).length;
          }
          el.textContent = val !== null && val !== undefined ? val : '0';
        }
      });

      document.querySelectorAll('[data-dash-table]').forEach(function (table) {
        var key = table.getAttribute('data-dash-table');
        var items = data[key];
        if (!items || !items.length) return;
        var cols = table.getAttribute('data-dash-cols');
        if (!cols) return;
        var fields = cols.split(',');
        var tbody = table.querySelector('tbody');
        if (!tbody) return;
        tbody.innerHTML = '';
        items.forEach(function (item) {
          var tr = document.createElement('tr');
          fields.forEach(function (f) {
            var td = document.createElement('td');
            var val = item;
            f.trim().split('.').forEach(function (p) { if (val && typeof val === 'object') val = val[p]; });
            td.textContent = val !== null && val !== undefined ? val : '\u2014';
            tr.appendChild(td);
          });
          tbody.appendChild(tr);
        });
      });

      if (topbarRight) renderAttendanceWidget(data);
    })
    .catch(function () {});

  document.querySelectorAll('.sidebar-footer a[href="index.html"], .sidebar-footer a[href="login.html"]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      e.preventDefault();
      attemptLogout();
    });
  });

  var topbarRight = document.querySelector('.topbar-right');

  var SHIFT_HOURS = 9;
  var SHIFT_MS = SHIFT_HOURS * 3600 * 1000;

  function pad2(n) { return n < 10 ? '0' + n : '' + n; }

  function formatRemaining(ms) {
    var s = Math.max(0, Math.floor(ms / 1000));
    return pad2(Math.floor(s / 3600)) + ':' + pad2(Math.floor((s % 3600) / 60)) + ':' + pad2(s % 60);
  }

  // Shift end = check_in (server UTC time, parsed as UTC) + 9 hours
  function shiftEndFromCheckIn(checkIn) {
    if (!checkIn) return null;
    var parts = String(checkIn).split(':');
    var d = new Date();
    return Date.UTC(
      d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(),
      parseInt(parts[0], 10) || 0, parseInt(parts[1], 10) || 0, parseInt(parts[2], 10) || 0
    ) + SHIFT_MS;
  }

  function shiftEndFallback() {
    var stored = parseInt(sessionStorage.getItem('lionixCheckinTs') || '0', 10);
    if (stored > 0 && Date.now() - stored < SHIFT_MS) return stored + SHIFT_MS;
    return null;
  }

  function startShiftCountdown(btn, endTs) {
    btn.style.color = '#00D2FF';
    btn.textContent = '\u2B07 Sign Out ' + formatRemaining(endTs - Date.now());
    btn.addEventListener('click', function () {
      btn.disabled = true;
      fetch('/api/attendance/checkout', { method: 'POST', headers: { Authorization: 'Bearer ' + token } })
        .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || 'Failed'); return d; }); })
        .then(function () {
          if (typeof toast === 'function') toast('Signed out! See you tomorrow.', 'success');
          setTimeout(function () { window.location.reload(); }, 800);
        })
        .catch(function (err) {
          if (err && err.message && err.message.indexOf('daily report') > -1 && typeof toast === 'function') {
            toast('Submit your daily report in Reports → Workflow before signing out', 'warning');
            setTimeout(function () { window.location.href = 'reports.html'; }, 1500);
          } else if (typeof toast === 'function') {
            toast(err.message || 'Failed', 'error');
          }
          btn.disabled = false;
        });
    });
    var iv = setInterval(function () {
      var remain = endTs - Date.now();
      if (remain <= 0) {
        btn.textContent = '\u2713 Logout Time';
        btn.style.color = '#F59E0B';
        clearInterval(iv);
        return;
      }
      btn.textContent = '\u2B07 Sign Out ' + formatRemaining(remain);
    }, 1000);
  }

  function renderAttendanceWidget(dashData) {
    if (!topbarRight || !dashData || dashData.error) return;
    var existing = document.getElementById('attendanceWidget');
    if (existing) existing.remove();
    var status = dashData.todayStatus || 'absent';
    if (status === 'n/a' || status === 'on_leave') return; // no attendance record / on leave → no widget

    var btn = document.createElement('button');
    btn.id = 'attendanceWidget';
    btn.className = 'theme-btn';
    btn.style.cssText = 'font-size:0.8rem;font-weight:700;padding:0 1rem;width:auto;min-width:150px;justify-content:center;font-variant-numeric:tabular-nums;';

    if (status === 'absent') {
      btn.textContent = '\u2B06 Sign Check-in';
      btn.style.color = '#22C55E';
      btn.addEventListener('click', function () {
        btn.disabled = true;
        fetch('/api/attendance/checkin', { method: 'POST', headers: { Authorization: 'Bearer ' + token } })
          .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || 'Failed'); return d; }); })
          .then(function () {
            sessionStorage.setItem('lionixCheckinTs', String(Date.now()));
            if (typeof toast === 'function') toast('Signed in! 9-hour shift timer started.', 'success');
            setTimeout(function () { window.location.reload(); }, 800);
          })
          .catch(function (err) {
            if (typeof toast === 'function') toast(err.message || 'Failed', 'error');
            btn.disabled = false;
          });
      });
    } else if (status === 'present') {
      var endTs = shiftEndFromCheckIn(dashData.todayAttendance && dashData.todayAttendance.check_in) || shiftEndFallback() || (Date.now() + SHIFT_MS);
      startShiftCountdown(btn, endTs);
    } else { // checked_out
      btn.textContent = '\u2B07 Signed Out';
      btn.style.color = '#94A3B8';
      btn.disabled = true;
    }
    topbarRight.appendChild(btn);
  }

  if (topbarRight) {
    // Notification bell
    var notifBtn = document.createElement('button');
    notifBtn.className = 'theme-btn';
    notifBtn.innerHTML = '🔔';
    notifBtn.setAttribute('aria-label', 'Notifications');
    notifBtn.style.fontSize = '1rem';
    loadNotifications(notifBtn);
    topbarRight.prepend(notifBtn);

    var menuBtn = document.createElement('button');
    menuBtn.className = 'menu-btn';
    menuBtn.innerHTML = '\u2630';
    menuBtn.setAttribute('aria-label', 'Toggle menu');
    menuBtn.addEventListener('click', function () {
      document.querySelector('.sidebar').classList.toggle('open');
      var overlay = document.querySelector('.sidebar-overlay');
      if (!overlay) {
        overlay = document.createElement('div');
        overlay.className = 'sidebar-overlay';
        overlay.addEventListener('click', function () {
          document.querySelector('.sidebar').classList.remove('open');
          overlay.classList.remove('open');
        });
        document.body.appendChild(overlay);
      }
      overlay.classList.toggle('open');
    });
    topbarRight.prepend(menuBtn);
  }

  document.querySelectorAll('.sidebar-nav a, .sidebar-footer a').forEach(function (el) {
    if (el.getAttribute('href').split('?')[0] === window.location.pathname.split('/').pop()) {
      el.classList.add('active');
    }
  });

  document.querySelectorAll('[data-form]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var action = form.getAttribute('data-form');
      var data = {};
      form.querySelectorAll('[name]').forEach(function (el) {
        data[el.name] = el.value;
      });
      fetch(action, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token }, body: JSON.stringify(data) })
        .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || 'Request failed'); return d; }); })
        .then(function () { if (typeof toast === 'function') toast('Done!', 'success'); setTimeout(function () { window.location.reload(); }, 500); })
        .catch(function (err) { if (typeof toast === 'function') toast(err.message, 'error'); });
    });
  });

  // Branding footer — "Powered by Lionix LLP" on every app page (incl. payroll)
  if (!document.querySelector('.powered-footer')) {
    var powered = document.createElement('div');
    powered.className = 'powered-footer';
    powered.style.cssText = 'text-align:center;padding:1.2rem 1.5rem;font-size:0.78rem;color:#64748B;letter-spacing:0.3px;margin-top:auto;';
    powered.innerHTML = 'Powered by <strong style="color:#00D2FF;">Lionix LLP</strong>';
    var main = document.querySelector('.main-content');
    if (main) main.appendChild(powered);
    else document.body.appendChild(powered);
  }
})();
