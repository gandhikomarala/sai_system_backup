/**
 * Hospital Management System - Core App Initialization & Event Listeners
 */

document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide Icons
  if (window.lucide) {
    lucide.createIcons();
  }

  // Initialize UI
  window.ui.init();

  // --- LIVE CLOCK ---
  function updateClock() {
    const clockEl = document.getElementById('header-clock');
    if (clockEl) {
      const now = new Date();
      clockEl.textContent = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    }
  }
  updateClock();
  setInterval(updateClock, 1000);

  // --- NAVIGATION TAB EVENT LISTENERS ---
  document.querySelectorAll('.nav-item').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const targetView = btn.dataset.view;
      window.ui.switchView(targetView);
    });
  });

  // --- SEARCH & FILTER INPUT LISTENERS ---
  const staffSearchInput = document.getElementById('staff-search');
  if (staffSearchInput) {
    staffSearchInput.addEventListener('input', (e) => {
      window.ui.staffSearchQuery = e.target.value;
      window.ui.renderStaff();
    });
  }

  const staffRoleFilter = document.getElementById('staff-role-filter');
  if (staffRoleFilter) {
    staffRoleFilter.addEventListener('change', (e) => {
      window.ui.staffFilterRole = e.target.value;
      window.ui.renderStaff();
    });
  }

  const reportSearchInput = document.getElementById('report-search');
  if (reportSearchInput) {
    reportSearchInput.addEventListener('input', (e) => {
      window.ui.reportSearchQuery = e.target.value;
      window.ui.renderReports();
    });
  }

  const reportCategoryFilter = document.getElementById('report-category-filter');
  if (reportCategoryFilter) {
    reportCategoryFilter.addEventListener('change', (e) => {
      window.ui.reportFilterCategory = e.target.value;
      window.ui.renderReports();
    });
  }

  const logTypeFilter = document.getElementById('log-type-filter');
  if (logTypeFilter) {
    logTypeFilter.addEventListener('change', (e) => {
      window.ui.logFilterType = e.target.value;
      window.ui.renderLogs();
    });
  }

  // --- FORM SUBMIT HANDLERS ---

  // 1. Staff Add / Edit Form
  const staffForm = document.getElementById('form-staff');
  if (staffForm) {
    staffForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const id = document.getElementById('form-staff-id').value;
      const name = document.getElementById('staff-input-name').value.trim();
      const role = document.getElementById('staff-input-role').value;
      const dept = document.getElementById('staff-input-dept').value.trim();
      const email = document.getElementById('staff-input-email').value.trim();
      const phone = document.getElementById('staff-input-phone').value.trim();
      const shift = document.getElementById('staff-input-shift').value;

      if (!name || !dept) return;

      if (id) {
        // Edit
        window.store.updateStaff(id, { name, role, department: dept, email, phone, shift });
        window.ui.showToast(`Updated record for ${name}`, 'info');
      } else {
        // Add
        const newStaff = window.store.addStaff({
          name,
          role,
          department: dept,
          email,
          phone,
          shift,
          shiftStatus: 'On Duty',
          avatar: `https://images.unsplash.com/photo-${1537368910025 + Math.floor(Math.random()*1000)}?w=150&auto=format&fit=crop&q=80`
        });
        window.ui.showToast(`Added new ${role}: ${newStaff.name}`, 'info');
      }

      window.ui.closeModal('modal-staff');
      window.ui.renderStaff();
    });
  }

  // 2. Upload Report Form
  const reportForm = document.getElementById('form-upload-report');
  if (reportForm) {
    reportForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const title = document.getElementById('report-input-title').value.trim();
      const category = document.getElementById('report-input-category').value;
      const patientName = document.getElementById('report-input-patient-name').value.trim();
      const patientId = document.getElementById('report-input-patient-id').value.trim();
      const doctorAssigned = document.getElementById('report-input-doctor').value;
      const status = document.getElementById('report-input-status').value;
      const summary = document.getElementById('report-input-summary').value.trim();
      const uploader = document.getElementById('report-input-uploader').value.trim() || 'Marcus Vance, RN';

      if (!title || !patientName) return;

      const sampleImages = [
        "https://images.unsplash.com/photo-1530497610245-94d3c16cda28?w=800&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1579154204601-01588f351e67?w=800&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1584515979956-d9f6e5d09982?w=800&auto=format&fit=crop&q=80"
      ];
      const randomImg = sampleImages[Math.floor(Math.random() * sampleImages.length)];

      const newReport = window.store.addReport({
        title,
        category,
        patientName,
        patientId: patientId || `PAT-2024-${Math.floor(100+Math.random()*800)}`,
        doctorAssigned,
        status,
        summary: summary || 'Document uploaded and logged into hospital EMR records.',
        uploadedBy: uploader,
        fileType: category === 'Radiology' ? 'PNG' : 'PDF',
        fileSize: `${(Math.random() * 3 + 0.5).toFixed(1)} MB`,
        fileUrl: randomImg
      });

      window.ui.showToast(`Uploaded '${newReport.title}' for ${newReport.patientName}`, 'info');
      window.ui.closeModal('modal-upload');
      reportForm.reset();
      window.ui.switchView('reports');
    });
  }

  // 3. Vitals & Clinical Log Form
  const vitalsForm = document.getElementById('form-vitals');
  if (vitalsForm) {
    vitalsForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const patientName = document.getElementById('vitals-patient-name').value.trim();
      const bp = document.getElementById('vitals-bp').value.trim();
      const hr = document.getElementById('vitals-hr').value.trim();
      const spo2 = document.getElementById('vitals-spo2').value.trim();
      const temp = document.getElementById('vitals-temp').value.trim();
      const notes = document.getElementById('vitals-notes').value.trim();
      const nurseName = document.getElementById('vitals-nurse-name').value.trim() || 'Marcus Vance, RN';

      if (!patientName) return;

      const details = `Vitals logged for ${patientName}: BP ${bp || '120/80'} mmHg, HR ${hr || '75'} bpm, SpO2 ${spo2 || '99'}%, Temp ${temp || '98.6'}°F. Notes: ${notes || 'Normal progress'}`;

      window.store.addLog({
        type: 'Vitals Recorded',
        category: 'Clinical Rounds',
        user: nurseName,
        role: 'Nurse',
        details: details,
        severity: (hr > 110 || spo2 < 95) ? 'warning' : 'info'
      });

      window.ui.showToast(`Logged clinical vitals for ${patientName}`, 'info');
      window.ui.closeModal('modal-vitals');
      vitalsForm.reset();
      window.ui.switchView('logs');
    });
  }

  // --- DEVICE FRAME VIEWPORT TOGGLE ---
  const toggleFrameBtn = document.getElementById('toggle-frame-btn');
  if (toggleFrameBtn) {
    toggleFrameBtn.addEventListener('click', () => {
      document.body.classList.toggle('full-screen-mode');
      const isFull = document.body.classList.contains('full-screen-mode');
      toggleFrameBtn.title = isFull ? 'Switch to Mobile Frame Mode' : 'Switch to Full Screen Mode';
      window.ui.showToast(isFull ? 'Switched to Full Screen Mode' : 'Switched to Mobile Shell Mode', 'info');
    });
  }
});
