/**
 * Hospital Management System - Initial Mock Data & LocalStorage Store
 */

const DEFAULT_STAFF = [
  {
    id: "STF-101",
    name: "Dr. Sarah Jenkins",
    role: "Doctor",
    department: "Cardiology",
    shiftStatus: "On Duty",
    email: "s.jenkins@cityhospital.med",
    phone: "+1 (555) 234-5678",
    avatar: "https://images.unsplash.com/photo-1559839734-2b71ea197ec2?w=150&auto=format&fit=crop&q=80",
    experience: "12 Years",
    assignedPatients: 8,
    shift: "Morning (08:00 - 16:00)"
  },
  {
    id: "STF-102",
    name: "Marcus Vance, RN",
    role: "Nurse",
    department: "Emergency Care",
    shiftStatus: "On Duty",
    email: "m.vance@cityhospital.med",
    phone: "+1 (555) 345-6789",
    avatar: "https://images.unsplash.com/photo-1622253692010-333f2da6031d?w=150&auto=format&fit=crop&q=80",
    experience: "7 Years",
    assignedPatients: 14,
    shift: "Day Shift (07:00 - 19:00)"
  },
  {
    id: "STF-103",
    name: "Dr. Robert Chen",
    role: "Doctor",
    department: "Pediatrics",
    shiftStatus: "On Call",
    email: "r.chen@cityhospital.med",
    phone: "+1 (555) 456-7890",
    avatar: "https://images.unsplash.com/photo-1612349317150-e413f6a5b16d?w=150&auto=format&fit=crop&q=80",
    experience: "15 Years",
    assignedPatients: 6,
    shift: "Night Shift (19:00 - 07:00)"
  },
  {
    id: "STF-104",
    name: "Elena Rostova",
    role: "Lab Technician",
    department: "Radiology & Pathology",
    shiftStatus: "On Duty",
    email: "e.rostova@cityhospital.med",
    phone: "+1 (555) 567-8901",
    avatar: "https://images.unsplash.com/photo-1594824813566-88855ce78946?w=150&auto=format&fit=crop&q=80",
    experience: "5 Years",
    assignedPatients: 0,
    shift: "Morning (08:00 - 16:00)"
  },
  {
    id: "STF-105",
    name: "Dr. Amanda Torres",
    role: "Doctor",
    department: "Neurology",
    shiftStatus: "Off Duty",
    email: "a.torres@cityhospital.med",
    phone: "+1 (555) 678-9012",
    avatar: "https://images.unsplash.com/photo-1594824813566-88855ce78946?w=150&auto=format&fit=crop&q=80",
    experience: "9 Years",
    assignedPatients: 4,
    shift: "Off Duty"
  },
  {
    id: "STF-106",
    name: "David Kim",
    role: "Admin Staff",
    department: "Patient Admissions",
    shiftStatus: "On Duty",
    email: "d.kim@cityhospital.med",
    phone: "+1 (555) 789-0123",
    avatar: "https://images.unsplash.com/photo-1537368910025-700350fe46c7?w=150&auto=format&fit=crop&q=80",
    experience: "4 Years",
    assignedPatients: 0,
    shift: "General (09:00 - 17:00)"
  }
];

const DEFAULT_REPORTS = [
  {
    id: "REP-9041",
    patientId: "PAT-2024-089",
    patientName: "Eleanor Vance",
    patientAge: 45,
    patientGender: "Female",
    title: "Chest Radiograph X-Ray Report",
    category: "Radiology",
    uploadedBy: "Elena Rostova (Lab Tech)",
    doctorAssigned: "Dr. Sarah Jenkins",
    uploadDate: "2026-08-04 14:15",
    fileType: "PDF",
    fileSize: "3.4 MB",
    fileUrl: "https://images.unsplash.com/photo-1530497610245-94d3c16cda28?w=800&auto=format&fit=crop&q=80",
    summary: "Bilateral lung expansion within normal limits. Mild costophrenic angle blunting noted on right side.",
    status: "Reviewed"
  },
  {
    id: "REP-9042",
    patientId: "PAT-2024-112",
    patientName: "James Harrison",
    patientAge: 62,
    patientGender: "Male",
    title: "Comprehensive Metabolic Panel & CBC",
    category: "Lab Results",
    uploadedBy: "Marcus Vance, RN",
    doctorAssigned: "Dr. Robert Chen",
    uploadDate: "2026-08-04 12:30",
    fileType: "PDF",
    fileSize: "1.8 MB",
    fileUrl: "https://images.unsplash.com/photo-1579154204601-01588f351e67?w=800&auto=format&fit=crop&q=80",
    summary: "Elevated WBC count (14.2 K/uL). Blood glucose slightly elevated at 142 mg/dL.",
    status: "Urgent Review"
  },
  {
    id: "REP-9043",
    patientId: "PAT-2024-055",
    patientName: "Sophia Martinez",
    patientAge: 29,
    patientGender: "Female",
    title: "Informed Surgical Consent Form",
    category: "Consent Form",
    uploadedBy: "David Kim (Admin)",
    doctorAssigned: "Dr. Amanda Torres",
    uploadDate: "2026-08-04 10:05",
    fileType: "DOCX",
    fileSize: "850 KB",
    fileUrl: "https://images.unsplash.com/photo-1584515979956-d9f6e5d09982?w=800&auto=format&fit=crop&q=80",
    summary: "Patient and legal guardian signed consent for laparoscopic appendectomy procedure.",
    status: "Approved"
  },
  {
    id: "REP-9044",
    patientId: "PAT-2024-089",
    patientName: "Eleanor Vance",
    patientAge: 45,
    patientGender: "Female",
    title: "12-Lead Electrocardiogram (ECG)",
    category: "Cardiology",
    uploadedBy: "Dr. Sarah Jenkins",
    doctorAssigned: "Dr. Sarah Jenkins",
    uploadDate: "2026-08-03 16:45",
    fileType: "PNG",
    fileSize: "2.1 MB",
    fileUrl: "https://images.unsplash.com/photo-1516549655169-df83a0774514?w=800&auto=format&fit=crop&q=80",
    summary: "Normal sinus rhythm at 72 bpm. PR interval 160ms. QRS duration 88ms.",
    status: "Archived"
  }
];

const DEFAULT_LOGS = [
  {
    id: "LOG-5001",
    timestamp: "2026-08-04 14:15:22",
    type: "Report Upload",
    category: "Radiology",
    user: "Elena Rostova",
    role: "Lab Tech",
    details: "Uploaded 'Chest Radiograph X-Ray Report' for Patient Eleanor Vance (PAT-2024-089)",
    severity: "info"
  },
  {
    id: "LOG-5002",
    timestamp: "2026-08-04 13:40:10",
    type: "Vitals Recorded",
    category: "Clinical",
    user: "Marcus Vance, RN",
    role: "Nurse",
    details: "Vitals logged for James Harrison: BP 138/88 mmHg, HR 84 bpm, SpO2 98%, Temp 98.6°F",
    severity: "info"
  },
  {
    id: "LOG-5003",
    timestamp: "2026-08-04 12:30:00",
    type: "Report Upload",
    category: "Lab Results",
    user: "Marcus Vance, RN",
    role: "Nurse",
    details: "Uploaded 'Comprehensive Metabolic Panel' for Patient James Harrison (PAT-2024-112). Flagged for Urgent Review.",
    severity: "warning"
  },
  {
    id: "LOG-5004",
    timestamp: "2026-08-04 08:00:00",
    type: "Shift Change",
    category: "Staff Management",
    user: "System Administrator",
    role: "Admin",
    details: "Morning Shift initiated. 4 staff members marked On Duty.",
    severity: "info"
  },
  {
    id: "LOG-5005",
    timestamp: "2026-08-03 17:10:45",
    type: "Staff Added",
    category: "Staff Management",
    user: "David Kim",
    role: "Admin Staff",
    details: "Added new staff member: Elena Rostova (Lab Technician - Radiology)",
    severity: "info"
  }
];

// LocalStorage Persistence Wrapper
class DataStore {
  constructor() {
    this.init();
  }

  init() {
    if (!localStorage.getItem("HM_STAFF")) {
      localStorage.setItem("HM_STAFF", JSON.stringify(DEFAULT_STAFF));
    }
    if (!localStorage.getItem("HM_REPORTS")) {
      localStorage.setItem("HM_REPORTS", JSON.stringify(DEFAULT_REPORTS));
    }
    if (!localStorage.getItem("HM_LOGS")) {
      localStorage.setItem("HM_LOGS", JSON.stringify(DEFAULT_LOGS));
    }
  }

  // --- STAFF ---
  getStaff() {
    try {
      return JSON.parse(localStorage.getItem("HM_STAFF")) || DEFAULT_STAFF;
    } catch (e) {
      return DEFAULT_STAFF;
    }
  }

  saveStaff(staffArray) {
    localStorage.setItem("HM_STAFF", JSON.stringify(staffArray));
  }

  addStaff(member) {
    const staff = this.getStaff();
    const newMember = {
      id: `STF-${Math.floor(100 + Math.random() * 900)}`,
      assignedPatients: 0,
      ...member
    };
    staff.unshift(newMember);
    this.saveStaff(staff);
    this.addLog({
      type: "Staff Added",
      category: "Staff Management",
      user: "Current User",
      role: "Admin",
      details: `Added new staff: ${newMember.name} (${newMember.role} - ${newMember.department})`,
      severity: "info"
    });
    return newMember;
  }

  updateStaff(id, updatedData) {
    let staff = this.getStaff();
    const idx = staff.findIndex(s => s.id === id);
    if (idx !== -1) {
      staff[idx] = { ...staff[idx], ...updatedData };
      this.saveStaff(staff);
      this.addLog({
        type: "Staff Updated",
        category: "Staff Management",
        user: "Current User",
        role: "Admin",
        details: `Updated records for ${staff[idx].name} (${staff[idx].id})`,
        severity: "info"
      });
      return staff[idx];
    }
    return null;
  }

  deleteStaff(id) {
    let staff = this.getStaff();
    const target = staff.find(s => s.id === id);
    staff = staff.filter(s => s.id !== id);
    this.saveStaff(staff);
    if (target) {
      this.addLog({
        type: "Staff Removed",
        category: "Staff Management",
        user: "Current User",
        role: "Admin",
        details: `Removed staff member: ${target.name} (${id})`,
        severity: "warning"
      });
    }
  }

  // --- REPORTS ---
  getReports() {
    try {
      return JSON.parse(localStorage.getItem("HM_REPORTS")) || DEFAULT_REPORTS;
    } catch (e) {
      return DEFAULT_REPORTS;
    }
  }

  saveReports(reportsArray) {
    localStorage.setItem("HM_REPORTS", JSON.stringify(reportsArray));
  }

  addReport(reportData) {
    const reports = this.getReports();
    const now = new Date();
    const dateStr = now.toISOString().replace("T", " ").substring(0, 16);
    
    const newReport = {
      id: `REP-${Math.floor(9000 + Math.random() * 999)}`,
      uploadDate: dateStr,
      status: "Reviewed",
      ...reportData
    };
    
    reports.unshift(newReport);
    this.saveReports(reports);
    this.addLog({
      type: "Report Upload",
      category: newReport.category || "General",
      user: newReport.uploadedBy || "Current User",
      role: "Medical Staff",
      details: `Uploaded document '${newReport.title}' for Patient ${newReport.patientName} (${newReport.patientId})`,
      severity: newReport.status === "Urgent Review" ? "warning" : "info"
    });
    return newReport;
  }

  deleteReport(id) {
    let reports = this.getReports();
    const target = reports.find(r => r.id === id);
    reports = reports.filter(r => r.id !== id);
    this.saveReports(reports);
    if (target) {
      this.addLog({
        type: "Report Deleted",
        category: "Record Removal",
        user: "Current User",
        role: "Admin",
        details: `Deleted document '${target.title}' (${id})`,
        severity: "warning"
      });
    }
  }

  // --- LOGS ---
  getLogs() {
    try {
      return JSON.parse(localStorage.getItem("HM_LOGS")) || DEFAULT_LOGS;
    } catch (e) {
      return DEFAULT_LOGS;
    }
  }

  addLog(logData) {
    const logs = this.getLogs();
    const now = new Date();
    const dateStr = now.toISOString().replace("T", " ").substring(0, 19);

    const newLog = {
      id: `LOG-${Math.floor(5000 + Math.random() * 9000)}`,
      timestamp: dateStr,
      severity: "info",
      ...logData
    };

    logs.unshift(newLog);
    localStorage.setItem("HM_LOGS", JSON.stringify(logs));
    return newLog;
  }

  // --- EXPORT & RESET ---
  exportLogsCSV() {
    const logs = this.getLogs();
    if (!logs.length) return "";
    
    const headers = ["Log ID", "Timestamp", "Type", "Category", "User", "Role", "Details", "Severity"];
    const rows = logs.map(l => [
      l.id,
      `"${l.timestamp}"`,
      `"${l.type}"`,
      `"${l.category}"`,
      `"${l.user}"`,
      `"${l.role}"`,
      `"${l.details.replace(/"/g, '""')}"`,
      l.severity
    ]);

    return [headers.join(","), ...rows.map(r => r.join(","))].join("\n");
  }

  resetAllData() {
    localStorage.setItem("HM_STAFF", JSON.stringify(DEFAULT_STAFF));
    localStorage.setItem("HM_REPORTS", JSON.stringify(DEFAULT_REPORTS));
    localStorage.setItem("HM_LOGS", JSON.stringify(DEFAULT_LOGS));
  }
}

window.store = new DataStore();
