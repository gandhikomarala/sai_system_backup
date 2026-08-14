"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

/* ---------- tabs ---------- */
$$('.tab').forEach(t => t.addEventListener('click', () => {
  $$('.tab').forEach(x => x.classList.remove('active'));
  t.classList.add('active');
  $$('.panel').forEach(p => p.classList.remove('active'));
  $('#tab-' + t.dataset.tab).classList.add('active');
}));

/* ---------- upload ---------- */
const dz = $('#dropzone'), fi = $('#fileInput');
let currentFile = null;

dz.addEventListener('click', () => fi.click());
fi.addEventListener('change', () => setFile(fi.files[0]));
['dragover', 'dragenter'].forEach(ev => dz.addEventListener(ev, e => { e.preventDefault(); dz.classList.add('dragover'); }));
['dragleave', 'drop'].forEach(ev => dz.addEventListener(ev, e => { e.preventDefault(); dz.classList.remove('dragover'); }));
dz.addEventListener('drop', e => setFile(e.dataTransfer.files[0]));

function setFile(f) {
  if (!f) return;
  currentFile = f;
  $('#fileMeta').hidden = false;
  $('#fileName').textContent = f.name;
  $('#fileSize').textContent = (f.size / 1024 / 1024).toFixed(2) + ' MB';
  $('#auditBtn').disabled = false;
  $('#oracleBtn').disabled = false;
  $('#banner').textContent = 'Ready: ' + f.name;
}

function spinner(txt, on) {
  $('#spinner').hidden = !on;
  $('#spinnerText').textContent = txt;
}

/* ---------- audit ---------- */
$('#auditBtn').addEventListener('click', async () => {
  if (!currentFile) return;
  spinner('Running 127-check audit…', true);
  try {
    const res = await fetch('/api/audit', { method: 'POST', body: currentFile });
    const data = await res.json();
    renderAudit(data);
  } catch (e) {
    showBanner('Audit failed: ' + e, false);
  } finally { spinner('', false); }
});

function renderAudit(d) {
  $('#scoreCard').hidden = false;
  $('#resultsCard').hidden = false;
  if (!d.ok) { showBanner('Error: ' + d.error, false); return; }

  $('#taskBadge').textContent = 'Task: ' + (currentFile ? currentFile.name : '?');
  const pct = d.score;
  $('#gauge').style.background =
    `conic-gradient(${pct >= 90 ? 'var(--green)' : pct >= 70 ? 'var(--blue)' : 'var(--red)'} ${pct * 3.6}deg, #e2e8f0 0deg)`;
  $('.gauge-num').textContent = pct;
  $('#mPass').textContent = d.passed;
  $('#mFail').textContent = d.failed;
  $('#mWarn').textContent = d.findings.filter(f => f.kind === 'WARN').length;
  $('#mHigh').textContent = d.high_failures;

  const verdict = d.high_failures === 0
    ? (pct >= 100 ? 'READY TO SUBMIT — all checks pass.' : 'No high-severity issues. Review warnings.')
    : d.high_failures + ' high-severity issue(s) must be fixed before submission.';
  showBanner(verdict, d.high_failures === 0);

  const list = $('#findings');
  list.innerHTML = '';
  d.findings.sort((a, b) => (a.kind === 'PASS') - (b.kind === 'PASS'));
  d.findings.forEach(f => {
    const ic = { PASS: '✔', FAIL: '✘', WARN: '!' }[f.kind];
    const el = document.createElement('div');
    el.className = 'finding ' + f.kind;
    el.dataset.kind = f.kind;
    el.innerHTML = `<span class="ic">${ic}</span><div>
      <div class="fname">${esc(f.name)}</div>
      ${f.message ? `<div class="fmsg">${esc(f.message)}</div>` : ''}
      ${f.file_ref ? `<div class="fref">${esc(f.file_ref)}</div>` : ''}
    </div>`;
    list.appendChild(el);
  });

  $('#tree').innerHTML = '';
  (d.file_tree || []).forEach(n => {
    $('#tree').insertAdjacentHTML('beforeend',
      `<div class="tree-item"><span class="${n.dir ? 'd' : 'f'}">${n.dir ? '📁' : '📄'} ${esc(n.path)}</span></div>`);
  });

  $('#manualList').innerHTML = '';
  (d.manual || []).forEach(([t, desc]) => {
    $('#manualList').insertAdjacentHTML('beforeend', `<li><b>${esc(t)}</b> — ${esc(desc)}</li>`);
  });

  applyFilter($('.fbtn.active'));
}

$$('.fbtn').forEach(b => b.addEventListener('click', () => {
  $$('.fbtn').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  applyFilter(b);
}));
function applyFilter(btn) {
  const k = btn.dataset.filter;
  $$('#findings .finding').forEach(el => {
    el.style.display = (k === 'all' || el.dataset.kind === k) ? '' : 'none';
  });
}

$$('.t2').forEach(b => b.addEventListener('click', () => {
  $$('.t2').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  $$('.tab2-body').forEach(x => x.classList.remove('active'));
  $('#' + b.dataset.tab2).classList.add('active');
}));

/* ---------- oracle (docker) ---------- */
$('#oracleBtn').addEventListener('click', async () => {
  if (!currentFile) return;
  $('#oracleCard').hidden = false;
  $('#oracleLog').textContent = 'Building env image, running solve.sh, building tests image, running verifier…';
  showBanner('Oracle run in progress — this can take several minutes.', false);
  spinner('Oracle verification (Docker build + run)…', true);
  try {
    const res = await fetch('/api/oracle', { method: 'POST', body: currentFile });
    const d = await res.json();
    $('#oracleLog').textContent = d.error || d.summary || '';
    if (d.ok) {
      const pass = d.reward === '1';
      showBanner('Oracle result: reward = ' + (d.reward === null ? 'MISSING' : d.reward)
        + (pass ? ' — oracle passes, task is solvable.' : ' — oracle failed; fix before submitting.'), pass);
    } else {
      showBanner('Oracle failed: ' + d.error, false);
    }
  } catch (e) {
    showBanner('Oracle run error: ' + e, false);
  } finally { spinner('', false); }
});

function showBanner(text, good) {
  const b = $('#banner');
  b.className = 'banner ' + (good ? 'good' : 'bad');
  b.textContent = text;
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/* ---------- structure & ideas ---------- */
(async () => {
  try {
    const st = await (await fetch('/api/structure')).json();
    renderTree(st.structure, $('#treeView'));
    $('#ruleList').innerHTML = '';
    st.rules.forEach(([t, sev, desc]) => {
      $('#ruleList').insertAdjacentHTML('beforeend',
        `<div class="rule"><h4>${esc(t)}<span class="sev ${sev}">${esc(sev)}</span></h4><p>${esc(desc)}</p></div>`);
    });

    const id = await (await fetch('/api/ideas')).json();
    $('#ideaList').innerHTML = '';
    id.ideas.forEach(i => {
      $('#ideaList').insertAdjacentHTML('beforeend', `
        <div class="idea">
          <div class="ihead">
            <h3>${esc(i.title)}</h3>
            <span class="cat">${esc(i.category)} / ${esc(i.subcategory)}</span>
          </div>
          <div class="st">${esc(i.status)}</div>
          <p><b>Mechanism:</b> ${esc(i.mechanism)}</p>
          <p><b>Why hard:</b> ${esc(i.why_hard)}</p>
        </div>`);
    });
  } catch (e) { console.error(e); }
})();

function renderTree(node, container) {
  const el = document.createElement('div');
  el.className = 'tn';
  el.textContent = (node.dir ? '📁 ' : '📄 ') + node.name + (node.dir ? '/' : '');
  if (node.note) el.innerHTML += ` <span class="note">— ${esc(node.note)}</span>`;
  container.appendChild(el);
  if (node.children) {
    const ul = document.createElement('ul');
    node.children.forEach(c => { const li = document.createElement('li'); renderTree(c, li); ul.appendChild(li); });
    container.appendChild(ul);
  }
}
