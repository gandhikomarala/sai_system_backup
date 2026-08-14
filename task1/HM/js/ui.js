/**
 * Hospital Management System - UI Rendering & View Controllers
 */

class UIManager {
  constructor() {
    this.currentView = 'dashboard';
    this.staffFilterRole = 'all';
    this.staffSearchQuery = '';
    this.reportFilterCategory = 'all';
    this.reportSearchQuery = '';
    this.logFilterType = 'all';
  }

  init() {
    this.renderView(this.currentView);
  }

  // --- VIEW ROUTING ---
  switchView(viewName) {
    this.currentView = viewName;
    document.querySelectorAll('.nav-item').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.view === viewName);
    });
    document.querySelectorAll('.view-panel').forEach(panel => {
      panel.classList.toggle('active', panel.id === `view-${viewName}`);
    });
    this.renderView(viewName);
  }

  renderView(viewName) {
    switch (viewName) {
      case 'dashboard':
        this.renderDashboard();
        break;
      case 'staff':
        this.renderStaff();
        break;
      case 'reports':
        this.renderReports();
        break;
      case 'logs':
        this.renderLogs();
        break;
    }
  }

  // --- DASHBOARD VIEW ---
  renderDashboard() {
    const staff = window.store.getStaff();
    const reports = window.store.getReports();
    const logs = window.store.getLogs();

    const onDutyCount = staff.filter(s => s.shiftStatus === 'On Duty').length;
    const urgentReportsCount = reports.filter(r => r.status === 'Urgent Review').length;

    // Update Stats
    document.getElementById('stat-staff-count').textContent = staff.length;
    document.getElementById('stat-onduty-count').textContent = onDutyCount;
    document.getElementById('stat-reports-count').textContent = reports.length;
    document.getElementById('stat-urgent-count').textContent = urgentReportsCount;

    // Render Recent Reports widget
    const recentReportsList = document.getElementById('dash-recent-reports');
    if (recentReportsList) {
      const top3 = reports.slice(0, 3);
      recentReportsList.innerHTML = top3.map(r => `
        <div class="report-card" onclick="window.ui.openPreviewModal('${r.id}')" style="cursor:pointer;">
          <div class="report-thumb">
            <i class="lucide-${r.category === 'Radiology' ? 'file-image' : 'file-text'}" style="font-size:22px;color:var(--primary);"></i>
            <span class="report-type-badge">${r.fileType}</span>
          </div>
          <div class="report-details">
            <div class="report-title">${this.escapeHTML(r.title)}</div>
            <div class="report-sub">
              <span class="patient-tag">${this.escapeHTML(r.patientName)}</span>
              <span>• ${r.uploadDate.split(' ')[0]}</span>
            </div>
            <span class="report-status ${r.status.replace(' ', '-')}">${r.status}</span>
          </div>
        </div>
      `).join('') || '<p style="color:var(--text-muted);font-size:12px;">No reports available.</p>';
    }

    // Render Recent Activity Logs widget
    const recentLogsList = document.getElementById('dash-recent-logs');
    if (recentLogsList) {
      const top4 = logs.slice(0, 4);
      recentLogsList.innerHTML = top4.map(l => `
        <div class="log-item ${l.severity}">
          <div class="log-header">
            <span class="log-type">${l.type} (${l.category})</span>
            <span class="log-time">${l.timestamp.split(' ')[1] || ''}</span>
          </div>
          <div class="log-desc">${this.escapeHTML(l.details)}</div>
          <span class="log-user">By ${this.escapeHTML(l.user)} (${l.role})</span>
        </div>
      `).join('');
    }
  }

  // --- STAFF DIRECTORY VIEW ---
  renderStaff() {
    const staffListEl = document.getElementById('staff-container');
    if (!staffListEl) return;

    let staff = window.store.getStaff();

    // Filtering
    if (this.staffFilterRole !== 'all') {
      staff = staff.filter(s => s.role.toLowerCase().includes(this.staffFilterRole.toLowerCase()));
    }
    if (this.staffSearchQuery.trim()) {
      const q = this.staffSearchQuery.toLowerCase();
      staff = staff.filter(s => s.name.toLowerCase().includes(q) || s.department.toLowerCase().includes(q) || s.id.toLowerCase().includes(q));
    }

    document.getElementById('staff-total-count').textContent = staff.length;

    if (!staff.length) {
      staffListEl.innerHTML = `
        <div style="text-align:center;padding:40px 20px;color:var(--text-muted);">
          <i class="lucide-user-x" style="font-size:36px;margin-bottom:8px;opacity:0.5;"></i>
          <p style="font-size:13px;font-weight:600;">No staff members found matching criteria.</p>
        </div>
      `;
      return;
    }

    staffListEl.innerHTML = staff.map(s => `
      <div class="staff-card">
        <div class="staff-avatar-wrap">
          <img src="${s.avatar}" alt="${this.escapeHTML(s.name)}" class="staff-avatar" onerror="this.src='https://images.unsplash.com/photo-1537368910025-700350fe46c7?w=150&auto=format&fit=crop&q=80'">
          <div class="status-dot ${s.shiftStatus.toLowerCase().replace(' ', '-')}" title="${s.shiftStatus}"></div>
        </div>
        <div class="staff-info">
          <div class="staff-name">${this.escapeHTML(s.name)}</div>
          <div class="staff-meta">
            <span class="role-badge ${s.role.replace(' ', '-')}">${s.role}</span>
            <span>${this.escapeHTML(s.department)}</span>
          </div>
          <div style="font-size:11px;color:var(--text-muted);margin-top:4px;">
            Shift: ${s.shift} | Patients: <strong>${s.assignedPatients}</strong>
          </div>
        </div>
        <div class="staff-actions">
          <button class="btn-mini" onclick="window.ui.toggleStaffShift('${s.id}')" title="Toggle Duty Status">
            <i class="lucide-rotate-cw" style="font-size:14px;"></i>
          </button>
          <button class="btn-mini" onclick="window.ui.openEditStaffModal('${s.id}')" title="Edit Employee">
            <i class="lucide-edit-3" style="font-size:14px;"></i>
          </button>
          <button class="btn-mini" onclick="window.ui.confirmDeleteStaff('${s.id}')" title="Remove Staff">
            <i class="lucide-trash-2" style="font-size:14px;color:#EF4444;"></i>
          </button>
        </div>
      </div>
    `).join('');
  }

  toggleStaffShift(id) {
    const staff = window.store.getStaff();
    const target = staff.find(s => s.id === id);
    if (target) {
      const statuses = ['On Duty', 'On Call', 'Off Duty'];
      const currentIdx = statuses.indexOf(target.shiftStatus);
      const nextStatus = statuses[(currentIdx + 1) % statuses.length];
      window.store.updateStaff(id, { shiftStatus: nextStatus });
      this.showToast(`${target.name} status changed to ${nextStatus}`, 'info');
      this.renderStaff();
    }
  }

  // --- PATIENT REPORTS VIEW ---
  renderReports() {
    const reportsListEl = document.getElementById('reports-container');
    if (!reportsListEl) return;

    let reports = window.store.getReports();

    if (this.reportFilterCategory !== 'all') {
      reports = reports.filter(r => r.category.toLowerCase().includes(this.reportFilterCategory.toLowerCase()));
    }
    if (this.reportSearchQuery.trim()) {
      const q = this.reportSearchQuery.toLowerCase();
      reports = reports.filter(r => r.title.toLowerCase().includes(q) || r.patientName.toLowerCase().includes(q) || r.patientId.toLowerCase().includes(q));
    }

    document.getElementById('reports-total-count').textContent = reports.length;

    if (!reports.length) {
      reportsListEl.innerHTML = `
        <div style="text-align:center;padding:40px 20px;color:var(--text-muted);">
          <i class="lucide-folder-open" style="font-size:36px;margin-bottom:8px;opacity:0.5;"></i>
          <p style="font-size:13px;font-weight:600;">No medical reports found.</p>
        </div>
      `;
      return;
    }

    reportsListEl.innerHTML = reports.map(r => `
      <div class="report-card">
        <div class="report-thumb" onclick="window.ui.openPreviewModal('${r.id}')" style="cursor:pointer;">
          <img src="${r.fileUrl}" alt="Preview" onerror="this.style.display='none';this.nextElementSibling.style.display='block';">
          <i class="lucide-file-text" style="font-size:24px;color:var(--primary);display:none;"></i>
          <span class="report-type-badge">${r.fileType}</span>
        </div>
        <div class="report-details">
          <div class="report-title" onclick="window.ui.openPreviewModal('${r.id}')" style="cursor:pointer;">${this.escapeHTML(r.title)}</div>
          <div class="report-sub">
            <span class="patient-tag">${this.escapeHTML(r.patientName)} (${r.patientId})</span>
            <span>Category: <strong>${r.category}</strong></span>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;margin-top:4px;">
            <span class="report-status ${r.status.replace(' ', '-')}">${r.status}</span>
            <div style="display:flex;gap:6px;">
              <button class="btn-mini" onclick="window.ui.openPreviewModal('${r.id}')" title="View Document">
                <i class="lucide-eye" style="font-size:14px;"></i>
              </button>
              <button class="btn-mini" onclick="window.ui.deleteReport('${r.id}')" title="Delete Report">
                <i class="lucide-trash-2" style="font-size:14px;color:#EF4444;"></i>
              </button>
            </div>
          </div>
        </div>
      </div>
    `).join('');
  }

  deleteReport(id) {
    if (confirm('Are you sure you want to remove this medical document?')) {
      window.store.deleteReport(id);
      this.showToast('Document deleted', 'warning');
      this.renderReports();
    }
  }

  // --- LOGS & AUDIT VIEW ---
  renderLogs() {
    const logsListEl = document.getElementById('logs-container');
    if (!logsListEl) return;

    let logs = window.store.getLogs();

    if (this.logFilterType !== 'all') {
      logs = logs.filter(l => l.severity === this.logFilterType || l.category.toLowerCase().includes(this.logFilterType.toLowerCase()));
    }

    if (!logs.length) {
      logsListEl.innerHTML = `
        <div style="text-align:center;padding:40px 20px;color:var(--text-muted);">
          <i class="lucide-clipboard-x" style="font-size:36px;margin-bottom:8px;opacity:0.5;"></i>
          <p style="font-size:13px;font-weight:600;">No activity logs recorded.</p>
        </div>
      `;
      return;
    }

    logsListEl.innerHTML = logs.map(l => `
      <div class="log-item ${l.severity}">
        <div class="log-header">
          <span class="log-type">${l.type} (${l.category})</span>
          <span class="log-time">${l.timestamp}</span>
        </div>
        <div class="log-desc">${this.escapeHTML(l.details)}</div>
        <span class="log-user">Logged by: ${this.escapeHTML(l.user)} [${l.role}]</span>
      </div>
    `).join('');
  }

  exportLogsCSV() {
    const csvContent = window.store.exportLogsCSV();
    if (!csvContent) {
      this.showToast('No logs available to export.', 'warning');
      return;
    }
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    link.setAttribute('href', url);
    link.setAttribute('download', `Hospital_Audit_Logs_${new Date().toISOString().substring(0,10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    this.showToast('Audit logs exported to CSV file!', 'info');
  }

  // --- MODAL CONTROLLERS ---
  openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.add('active');
  }

  closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.remove('active');
  }

  openAddStaffModal() {
    document.getElementById('form-staff-title').textContent = 'Add New Staff Member';
    document.getElementById('form-staff-id').value = '';
    document.getElementById('staff-input-name').value = '';
    document.getElementById('staff-input-role').value = 'Doctor';
    document.getElementById('staff-input-dept').value = 'General Medicine';
    document.getElementById('staff-input-email').value = '';
    document.getElementById('staff-input-phone').value = '';
    document.getElementById('staff-input-shift').value = 'Morning (08:00 - 16:00)';
    this.openModal('modal-staff');
  }

  openEditStaffModal(id) {
    const staff = window.store.getStaff();
    const member = staff.find(s => s.id === id);
    if (!member) return;

    document.getElementById('form-staff-title').textContent = 'Edit Staff Member';
    document.getElementById('form-staff-id').value = member.id;
    document.getElementById('staff-input-name').value = member.name;
    document.getElementById('staff-input-role').value = member.role;
    document.getElementById('staff-input-dept').value = member.department;
    document.getElementById('staff-input-email').value = member.email;
    document.getElementById('staff-input-phone').value = member.phone;
    document.getElementById('staff-input-shift').value = member.shift;
    this.openModal('modal-staff');
  }

  confirmDeleteStaff(id) {
    if (confirm('Are you sure you want to remove this staff member from records?')) {
      window.store.deleteStaff(id);
      this.showToast('Staff member removed', 'warning');
      this.renderStaff();
    }
  }

  openPreviewModal(reportId) {
    const reports = window.store.getReports();
    const report = reports.find(r => r.id === reportId);
    if (!report) return;

    const previewContainer = document.getElementById('preview-modal-body');
    previewContainer.innerHTML = `
      <div style="text-align:center;margin-bottom:16px;">
        <img src="${report.fileUrl}" alt="Medical Report" style="max-width:100%;max-height:240px;border-radius:var(--radius-md);border:1px solid var(--border);" onerror="this.style.display='none'">
      </div>
      <div style="background:var(--surface-alt);padding:14px;border-radius:var(--radius-md);margin-bottom:14px;">
        <h4 style="font-size:15px;font-weight:700;margin-bottom:6px;">${this.escapeHTML(report.title)}</h4>
        <p style="font-size:12px;color:var(--text-soft);margin-bottom:8px;">${this.escapeHTML(report.summary)}</p>
        <div style="font-size:11px;color:var(--text-muted);display:grid;grid-template-columns:1fr 1fr;gap:6px;">
          <div>Patient: <strong>${this.escapeHTML(report.patientName)}</strong></div>
          <div>Patient ID: <strong>${report.patientId}</strong></div>
          <div>Category: <strong>${report.category}</strong></div>
          <div>Status: <strong class="report-status ${report.status.replace(' ', '-')}">${report.status}</strong></div>
          <div>Uploaded By: <strong>${this.escapeHTML(report.uploadedBy)}</strong></div>
          <div>Date: <strong>${report.uploadDate}</strong></div>
        </div>
      </div>
    `;
    this.openModal('modal-preview');
  }

  showToast(message, type = 'info') {
    const toastContainer = document.getElementById('toast-container');
    if (!toastContainer) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `<i class="lucide-check-circle" style="color:var(--primary);"></i> <span>${this.escapeHTML(message)}</span>`;
    toastContainer.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(-10px)';
      setTimeout(() => toast.remove(), 300);
    }, 3000);
  }

  escapeHTML(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }
}

window.ui = new UIManager();
