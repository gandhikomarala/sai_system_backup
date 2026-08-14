
initSidebar();
(function() {
  var usersList = [];
  var deptsList = [];
  var projectsList = [];
  var currentTasks = [];

  function priorityBadge(p) {
    if (!p) return '—';
    var lower = String(p).toLowerCase();
    var colors = { urgent: '#DC2626', high: '#EF4444', medium: '#F59E0B', low: '#0052D4' };
    var c = colors[lower] || '#64748B';
    return '<span style="display:inline-block;padding:2px 8px;border-radius:10px;font-size:0.7rem;font-weight:700;background:' + c + '22;color:' + c + '">' + lower.toUpperCase() + '</span>';
  }

  function formatDate(d) {
    if (!d) return '—';
    var dt = new Date(d);
    return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  }

  function escapeHtml(str) {
    var div = document.createElement('div');
    div.textContent = str || '';
    return div.innerHTML;
  }

  function loadMetadata() {
    api('/api/tasks/next-number').then(function(res) {
      usersList = res.users || [];
      deptsList = res.departments || [];
      projectsList = res.projects || [];
      populateUserDropdowns();
      populateDeptDropdowns();
      populateProjectDropdowns();
    }).catch(function() {});
  }

  function populateUserDropdowns() {
    var filterSel = document.getElementById('filterEmployee');
    var ntSel = document.getElementById('ntAssignedUser');
    var etSel = document.getElementById('etAssignedUser');

    var defaultGroups = ['Engineering', 'Human Resources', 'Sales', 'Business Development', 'Marketing', 'DevOps', 'Finance', 'Design', 'Operations', 'All Staff'];
    var combinedDepts = Array.from(new Set(defaultGroups.concat(deptsList || [])));

    var filterOpts = '<option value="">All Assigned Staff / Groups</option>';
    filterOpts += '<optgroup label="Groups &amp; Departments">';
    combinedDepts.forEach(function(d) {
      filterOpts += '<option value="GROUP:' + escapeHtml(d) + '">Group: ' + escapeHtml(d) + '</option>';
    });
    filterOpts += '</optgroup><optgroup label="Individual Staff">';
    usersList.forEach(function(u) {
      filterOpts += '<option value="' + u.id + '">' + escapeHtml(u.name) + ' (' + (u.role || 'Staff') + ') - ' + (u.department || 'General') + '</option>';
    });
    filterOpts += '</optgroup>';
    if (filterSel) filterSel.innerHTML = filterOpts;

    var ntOpts = '<option value="">-- Select Employee or Group --</option>';
    ntOpts += '<optgroup label="Assign to Group / Department">';
    combinedDepts.forEach(function(d) {
      ntOpts += '<option value="GROUP:' + escapeHtml(d) + '">GROUP: ' + escapeHtml(d) + '</option>';
    });
    ntOpts += '</optgroup><optgroup label="Assign to Individual Employee">';
    usersList.forEach(function(u) {
      ntOpts += '<option value="' + u.id + '">' + escapeHtml(u.name) + ' (' + (u.role || 'Staff') + ') [' + (u.department || 'No Dept') + ']</option>';
    });
    ntOpts += '</optgroup>';

    if (ntSel) ntSel.innerHTML = ntOpts;
    if (etSel) etSel.innerHTML = ntOpts;
  }

  function populateDeptDropdowns() {
    var filterDept = document.getElementById('filterDepartment');
    if (!filterDept) return;
    var opts = '<option value="">All Departments</option>';
    deptsList.forEach(function(d) {
      opts += '<option value="' + escapeHtml(d) + '">' + escapeHtml(d) + '</option>';
    });
    filterDept.innerHTML = opts;
  }

  function populateProjectDropdowns() {
    var ntProj = document.getElementById('ntProject');
    var etProj = document.getElementById('etProject');
    var opts = '<option value="">-- Standalone Task (No Project) --</option>';
    projectsList.forEach(function(p) {
      opts += '<option value="' + p.id + '">' + escapeHtml(p.name) + '</option>';
    });
    if (ntProj) ntProj.innerHTML = opts;
    if (etProj) etProj.innerHTML = opts;
  }

  function loadBoard() {
    var container = document.getElementById('boardContainer');
    container.innerHTML = '<div class="spinner"></div>';

    var search = document.getElementById('filterSearch').value.trim();
    var dept = document.getElementById('filterDepartment').value;
    var status = document.getElementById('filterStatus').value;
    var priority = document.getElementById('filterPriority').value;
    var emp = document.getElementById('filterEmployee').value;

    var query = [];
    if (search) query.push('search=' + encodeURIComponent(search));
    if (dept) query.push('department=' + encodeURIComponent(dept));
    if (status) query.push('status=' + encodeURIComponent(status));
    if (priority) query.push('priority=' + encodeURIComponent(priority));
    if (emp) query.push('assigned_to=' + encodeURIComponent(emp));

    var url = '/api/tasks' + (query.length ? '?' + query.join('&') : '');

    api(url).then(function(results) {
      var tasks = results.data || results;
      currentTasks = tasks;
      if (!tasks || !tasks.length) {
        container.innerHTML = '<div class="empty-state"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 11l3 3L22 4M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg><br>No tasks matching the selected criteria</div>';
        return;
      }
      renderBoard(tasks);
    }).catch(function(e) {
      container.innerHTML = '<div class="empty-state" style="color:#EF4444">Error loading tasks: ' + e.message + '</div>';
    });
  }

  function renderBoard(tasks) {
    var cols = [
      { key: 'pending', label: 'Pending', headerBg: 'rgba(245, 158, 11, 0.15)', badgeBg: '#F59E0B' },
      { key: 'in_progress', label: 'In Progress', headerBg: 'rgba(0, 210, 255, 0.15)', badgeBg: '#00D2FF' },
      { key: 'completed', label: 'Completed', headerBg: 'rgba(16, 185, 129, 0.15)', badgeBg: '#10B981' },
      { key: 'cancelled', label: 'Cancelled', headerBg: 'rgba(239, 68, 68, 0.15)', badgeBg: '#EF4444' }
    ];

    var grouped = { pending: [], in_progress: [], completed: [], cancelled: [] };
    tasks.forEach(function(t) {
      var s = String(t.status || '').toLowerCase().replace(/\s+/g, '_');
      if (s === 'todo' || s === 'pending') s = 'pending';
      else if (s === 'done' || s === 'completed') s = 'completed';

      if (grouped[s]) grouped[s].push(t);
      else grouped.pending.push(t);
    });

    var html = '<div class="kanban-board" style="display:flex;gap:1.25rem;overflow-x:auto;">';
    cols.forEach(function(col) {
      var items = grouped[col.key] || [];
      html += '<div class="kanban-column" style="flex:1;min-width:240px;background:rgba(13,18,36,0.5);border:1px solid rgba(0,210,255,0.15);border-radius:14px;padding:1.25rem;">';
      html += '<div class="kanban-column-header" style="display:flex;justify-content:space-between;align-items:center;margin-bottom:1rem;padding-bottom:0.75rem;border-bottom:1px solid rgba(0,210,255,0.15);background:' + col.headerBg + ';padding:0.6rem 0.8rem;border-radius:8px;">';
      html += '<h3 style="font-size:0.95rem;color:#fff;font-weight:700;">' + col.label + '</h3><span class="count" style="background:' + col.badgeBg + ';color:#fff;padding:2px 8px;border-radius:10px;font-size:0.75rem;font-weight:800;">' + items.length + '</span></div>';
      
      if (!items.length) {
        html += '<div class="empty-state" style="padding:1.5rem;font-size:0.8rem">No tasks</div>';
      } else {
        items.forEach(function(t) {
          var taskNum = t.task_number || ('TSK-2026-' + String(t.id).padStart(4, '0'));
          var assignee = t.assigned_to_name || 'Unassigned';
          var dept = t.department || 'General';
          var deadlineStr = formatDate(t.deadline || t.due_date);

          html += '<div class="kanban-card" onclick="showEditTaskModal(' + t.id + ')" style="background:rgba(13,18,36,0.85);border:1px solid rgba(0,210,255,0.2);border-radius:10px;padding:1rem;margin-bottom:0.85rem;cursor:pointer;transition:all 0.2s;">';
          html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">';
          html += '<span style="font-size:0.75rem;font-weight:800;color:#00D2FF;background:rgba(0,210,255,0.12);padding:2px 8px;border-radius:6px;border:1px solid rgba(0,210,255,0.3);display:inline-flex;align-items:center;gap:4px;"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#00D2FF" stroke-width="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg> ' + escapeHtml(taskNum) + '</span>';
          html += priorityBadge(t.priority);
          html += '</div>';

          html += '<div class="kanban-card-title" style="font-weight:700;font-size:0.95rem;color:#F1F5F9;margin-bottom:6px;">' + escapeHtml(t.title || 'Untitled') + '</div>';
          if (t.project_name) {
            html += '<div style="font-size:0.75rem;color:#00D2FF;margin-bottom:6px;display:flex;align-items:center;gap:4px;"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#00D2FF" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg> Project: ' + escapeHtml(t.project_name) + '</div>';
          }
          if (t.description) {
            html += '<div style="font-size:0.8rem;color:#94A3B8;margin-bottom:8px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;">' + escapeHtml(t.description) + '</div>';
          }

          html += '<div class="kanban-card-meta" style="display:flex;flex-direction:column;gap:4px;font-size:0.75rem;color:#94A3B8;margin-bottom:8px;">';
          html += '<div style="display:flex;align-items:center;gap:4px;"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#94A3B8" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg> <strong>Assigned:</strong> ' + escapeHtml(assignee) + '</div>';
          html += '<div style="display:flex;align-items:center;gap:4px;flex-wrap:wrap;"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#94A3B8" stroke-width="2"><rect x="4" y="2" width="16" height="20" rx="2" ry="2"/><line x1="9" y1="6" x2="9.01" y2="6"/><line x1="15" y1="6" x2="15.01" y2="6"/></svg> <strong>Dept:</strong> ' + escapeHtml(dept) + ' · <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#94A3B8" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg> <strong>Deadline:</strong> ' + deadlineStr + '</div>';
          html += '</div>';

          html += '<div class="kanban-card-actions" style="display:flex;gap:4px;flex-wrap:wrap;margin-top:6px;">';
          if (col.key !== 'pending') html += '<button class="btn btn-xs btn-warning" onclick="event.stopPropagation();moveTask(' + t.id + ',\'pending\')">Pending</button>';
          if (col.key !== 'in_progress') html += '<button class="btn btn-xs btn-primary" onclick="event.stopPropagation();moveTask(' + t.id + ',\'in_progress\')">In Progress</button>';
          if (col.key !== 'completed') html += '<button class="btn btn-xs btn-success" onclick="event.stopPropagation();moveTask(' + t.id + ',\'completed\')">Completed</button>';
          if (col.key !== 'cancelled') html += '<button class="btn btn-xs btn-danger" onclick="event.stopPropagation();moveTask(' + t.id + ',\'cancelled\')">Cancel</button>';
          html += '</div>';

          html += '</div>';
        });
      }
      html += '</div>';
    });
    html += '</div>';
    document.getElementById('boardContainer').innerHTML = html;
  }

  window.moveTask = function(id, newStatus) {
    api('/api/tasks/' + id, { method: 'PUT', body: JSON.stringify({ status: newStatus }) }).then(function() {
      toast('Task updated successfully', 'success');
      loadBoard();
    }).catch(function(e) {
      toast(e.message || 'Failed to update task', 'error');
  window.showNewTaskModal = function() {
    api('/api/tasks/next-number').then(function(res) {
      try {
        usersList = res.users || usersList;
        deptsList = res.departments || deptsList;
        projectsList = res.projects || projectsList;
        populateUserDropdowns();
        populateDeptDropdowns();
        populateProjectDropdowns();
        
        if (document.getElementById('ntTaskNumber')) document.getElementById('ntTaskNumber').value = res.nextTaskNumber || 'TSK-2026-0001';
        if (document.getElementById('ntTitle')) document.getElementById('ntTitle').value = '';
        if (document.getElementById('ntDesc')) document.getElementById('ntDesc').value = '';
        if (document.getElementById('ntDepartment')) document.getElementById('ntDepartment').value = '';
        if (document.getElementById('ntDeadline')) document.getElementById('ntDeadline').value = '';
        if (document.getElementById('ntPriority')) document.getElementById('ntPriority').value = 'medium';
        if (document.getElementById('ntStatus')) document.getElementById('ntStatus').value = 'pending';
        if (document.getElementById('ntProject')) document.getElementById('ntProject').value = '';
        if (document.getElementById('ntAssignedUser')) document.getElementById('ntAssignedUser').value = '';
      } catch (err) {
        console.error('Error populating task modal:', err);
      } finally {
        if (document.getElementById('newTaskModal')) document.getElementById('newTaskModal').style.display = 'flex';
      }
    }).catch(function(err) {
      console.error('API Error in showNewTaskModal:', err);
      if (document.getElementById('newTaskModal')) document.getElementById('newTaskModal').style.display = 'flex';
    });
  };

  window.createTask = function() {
    var title = document.getElementById('ntTitle').value;
    var description = document.getElementById('ntDesc').value;
    var assignedVal = document.getElementById('ntAssignedUser').value;
    var department = document.getElementById('ntDepartment').value;
    var deadline = document.getElementById('ntDeadline').value;
    var priority = document.getElementById('ntPriority').value;
    var status = document.getElementById('ntStatus').value;
    var project_id = document.getElementById('ntProject') ? document.getElementById('ntProject').value : '';
    var task_number = document.getElementById('ntTaskNumber').value;

    if (!title) { toast('Task title is required', 'error'); return; }

    var btn = document.getElementById('ntSubmitBtn');
    btn.disabled = true;
    btn.textContent = 'Creating Task...';

    var assign_type = String(assignedVal).startsWith('GROUP:') ? 'group' : 'individual';
    var assigned_to = String(assignedVal).startsWith('GROUP:') ? null : (assignedVal ? parseInt(assignedVal) : null);
    var targetDept = String(assignedVal).startsWith('GROUP:') ? String(assignedVal).replace('GROUP:', '').trim() : department;

    api('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({
        task_number: task_number,
        project_id: project_id ? parseInt(project_id) : null,
        title: title,
        description: description,
        assign_type: assign_type,
        assigned_to: assigned_to,
        department: targetDept,
        deadline: deadline || null,
        priority: priority,
        status: status
      })
    }).then(function(res) {
      toast('Task ' + (res.task_number || '') + ' created successfully!', 'success');
      closeModal('newTaskModal');
      loadBoard();
    }).catch(function(e) {
      toast(e.message || 'Failed to create task', 'error');
    }).finally(function() {
      btn.disabled = false;
      btn.textContent = 'Create & Assign Task';
    });
  };

  window.switchTaskTab = function(tab) {
    var editTab = document.getElementById('tabTaskEdit');
    var auditTab = document.getElementById('tabTaskAudit');
    var editContent = document.getElementById('taskTabEditContent');
    var auditContent = document.getElementById('taskTabAuditContent');

    if (tab === 'edit') {
      editTab.className = 'btn btn-sm btn-primary';
      auditTab.className = 'btn btn-sm btn-secondary';
      editContent.style.display = 'block';
      auditContent.style.display = 'none';
    } else {
      auditTab.className = 'btn btn-sm btn-primary';
      editTab.className = 'btn btn-sm btn-secondary';
      editContent.style.display = 'none';
      auditContent.style.display = 'block';
      loadTaskHistory(document.getElementById('etId').value);
    }
  };

  function loadTaskHistory(taskId) {
    var container = document.getElementById('taskAuditContainer');
    container.innerHTML = '<div class="spinner"></div>';
    api('/api/tasks/' + taskId + '/history').then(function(res) {
      var history = res.data || [];
      if (!history.length) {
        container.innerHTML = '<div class="empty-state">No audit logs recorded for this task.</div>';
        return;
      }
      var html = '<div style="display:flex;flex-direction:column;gap:10px;">';
      history.forEach(function(h) {
        var timeStr = new Date(h.created_at).toLocaleString();
        html += '<div style="background:rgba(255,255,255,0.06);border:1px solid rgba(0,210,255,0.2);border-radius:8px;padding:0.75rem;font-size:0.85rem;">';
        html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">';
        html += '<strong style="color:#00D2FF;">⚡ ' + escapeHtml(h.action) + '</strong>';
        html += '<span style="font-size:0.75rem;color:#94A3B8;">' + timeStr + '</span>';
        html += '</div>';
        html += '<div>👤 <strong>By:</strong> ' + escapeHtml(h.changed_by_name || 'Staff') + '</div>';
        if (h.details) html += '<div style="color:#F1F5F9;margin-top:4px;">' + escapeHtml(h.details) + '</div>';
        html += '</div>';
      });
      html += '</div>';
      container.innerHTML = html;
    }).catch(function() {
      container.innerHTML = '<div class="empty-state" style="color:#EF4444">Could not load audit history</div>';
    });
  }

  window.showEditTaskModal = function(id) {
    switchTaskTab('edit');
    api('/api/tasks/' + id).then(function(task) {
      if (!task || task.error) { toast('Task not found', 'error'); return; }
      var taskNum = task.task_number || ('TSK-2026-' + String(task.id).padStart(4, '0'));
      var titleElem = document.getElementById('etModalTitle');
      if (titleElem) {
        titleElem.innerHTML = '⚡ Task Details &amp; Preview — <span style="color:#00D2FF;font-weight:800;">' + escapeHtml(taskNum) + '</span>';
      }

      document.getElementById('etId').value = task.id;
      document.getElementById('etTaskNumber').value = taskNum;
      document.getElementById('etTitle').value = task.title || '';
      document.getElementById('etDesc').value = task.description || '';
      document.getElementById('etDepartment').value = task.department || '';
      if (document.getElementById('etProject')) document.getElementById('etProject').value = task.project_id || '';
      
      var assignedVal = task.assigned_to ? String(task.assigned_to) : (task.department ? 'GROUP:' + task.department : '');
      if (document.getElementById('etAssignedUser')) document.getElementById('etAssignedUser').value = assignedVal;
      
      document.getElementById('etDeadline').value = (task.deadline || task.due_date) ? String(task.deadline || task.due_date).substring(0, 10) : '';
      document.getElementById('etPriority').value = String(task.priority || 'medium').toLowerCase();
      
      var s = String(task.status || 'pending').toLowerCase().replace(/\s+/g, '_');
      if (s === 'todo') s = 'pending';
      if (s === 'done') s = 'completed';
      document.getElementById('etStatus').value = s;
      
      document.getElementById('editTaskModal').style.display = 'flex';
    }).catch(function(e) {
      toast(e.message || 'Failed to load task', 'error');
    });
  };

  window.updateTask = function() {
    var id = document.getElementById('etId').value;
    var title = document.getElementById('etTitle').value;
    var description = document.getElementById('etDesc').value;
    var assignedVal = document.getElementById('etAssignedUser').value;
    var department = document.getElementById('etDepartment').value;
    var deadline = document.getElementById('etDeadline').value;
    var priority = document.getElementById('etPriority').value;
    var status = document.getElementById('etStatus').value;
    var project_id = document.getElementById('etProject') ? document.getElementById('etProject').value : '';

    if (!title) { toast('Task title is required', 'error'); return; }

    var btn = document.getElementById('etSubmitBtn');
    btn.disabled = true;
    btn.textContent = 'Saving Changes...';

    var isGroup = String(assignedVal).startsWith('GROUP:');
    var assigned_to = isGroup ? null : (assignedVal ? parseInt(assignedVal) : null);
    var targetDept = isGroup ? String(assignedVal).replace('GROUP:', '').trim() : department;

    var body = {
      title: title,
      description: description,
      status: status,
      priority: priority,
      department: targetDept,
      project_id: project_id ? parseInt(project_id) : null,
      deadline: deadline || null,
      assigned_to: assigned_to
    };

    api('/api/tasks/' + id, { method: 'PUT', body: JSON.stringify(body) }).then(function() {
      toast('Task updated successfully', 'success');
      closeModal('editTaskModal');
      loadBoard();
    }).catch(function(e) {
      toast(e.message || 'Failed to update task', 'error');
    }).finally(function() {
      btn.disabled = false;
      btn.textContent = 'Save Task Changes';
    });
  };

  window.resetFilters = function() {
    document.getElementById('filterSearch').value = '';
    document.getElementById('filterDepartment').value = '';
    document.getElementById('filterStatus').value = '';
    document.getElementById('filterPriority').value = '';
    document.getElementById('filterEmployee').value = '';
    loadBoard();
  };

  document.getElementById('filterSearch').addEventListener('input', function() { loadBoard(); });
  document.getElementById('filterDepartment').addEventListener('change', function() { loadBoard(); });
  document.getElementById('filterStatus').addEventListener('change', function() { loadBoard(); });
  document.getElementById('filterPriority').addEventListener('change', function() { loadBoard(); });
  document.getElementById('filterEmployee').addEventListener('change', function() { loadBoard(); });

  var ntAss = document.getElementById('ntAssignedUser');
  if (ntAss) {
    ntAss.addEventListener('change', function() {
      var val = this.value;
      if (val.startsWith('GROUP:')) {
        document.getElementById('ntDepartment').value = val.replace('GROUP:', '').trim();
      } else {
        var uid = parseInt(val);
        var user = usersList.find(function(u) { return u.id === uid; });
        if (user && user.department) {
          document.getElementById('ntDepartment').value = user.department;
        }
      }
    });
  }

  window.closeModal = function(id) {
    var elem = document.getElementById(id);
    if (elem) elem.style.display = 'none';
  };

  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      closeModal('newTaskModal');
      closeModal('editTaskModal');
    }
  });

  loadMetadata();
  loadBoard();
})();
