/* ==========================================================================
   CareerPilot AI — Client Application Controller
   ========================================================================== */

(function () {
  'use strict';

  let state = window.__CAREERPILOT_INITIAL_STATE__ || {};
  let activeUploadText = '';
  let activeUploadFileName = '';
  let magicLinkToken = '';
  let magicLinkEmail = '';
  let widgetOpenedLogged = false;
  let interviewTimerId = null;
  let activeInterviewRecognition = null;

  function stopInterviewVoice(abortImmediate) {
    if (activeInterviewRecognition) {
      const rec = activeInterviewRecognition;
      activeInterviewRecognition = null;
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      try {
        if (abortImmediate && typeof rec.abort === 'function') {
          rec.abort();
        } else if (typeof rec.stop === 'function') {
          rec.stop();
        }
      } catch (e) {}
    }
    const voiceBtn = document.getElementById('interview-voice-btn');
    if (voiceBtn) {
      voiceBtn.textContent = '🎙 Voice Dictate';
      voiceBtn.setAttribute('aria-pressed', 'false');
    }
  }

  // Per-card UI state preserved across re-renders
  const uiPrefs = {
    resumeTab: 'mistakes',
    roadmapPhase: 'Foundation',
    jobsFilter: 'all'
  };

  const SAMPLE_RESUME_TEXT = [
    'RAHUL VERMA',
    'Email: rahul.verma@college.edu | Phone: +91 98765 43210',
    'B.Tech in Computer Science & Engineering (2023 - 2027) | CGPA: 7.8 / 10',
    '',
    'SKILLS:',
    'Languages: Java, JavaScript, Python, C++, SQL, HTML/CSS',
    'Frameworks & Tools: React.js, Node.js, Express, Git, GitHub, VS Code',
    '',
    'PROJECTS:',
    '1. Campus Food Ordering Web Portal',
    '- Built a web application using React and Node.js for college cafeteria orders.',
    '- Implemented user login system and shopping cart feature with local storage.',
    '- Created MongoDB database tables to store menu items and customer orders.',
    '',
    '2. Library Management System',
    '- Developed Java application for college library book issuance and tracking.',
    '- Used JDBC connection with MySQL database for book records and student info.',
    '- Helped classmates search books by title and author.',
    '',
    'EDUCATION & COURSEWORK:',
    'Data Structures, Operating Systems, Database Management Systems, Object Oriented Programming in Java.'
  ].join('\n');

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  async function apiJson(url, options) {
    const opts = Object.assign({ credentials: 'same-origin' }, options || {});
    if (opts.body && !(opts.body instanceof FormData)) {
      opts.headers = Object.assign({ 'Content-Type': 'application/json' }, opts.headers || {});
    }
    const resp = await fetch(url, opts);
    const contentType = resp.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await resp.json() : await resp.text();
    if (!resp.ok) {
      const msg = (data && data.error) || (typeof data === 'string' && data) || 'Request failed';
      throw new Error(msg);
    }
    return data;
  }

  function showToast(message) {
    let toast = document.getElementById('cp-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'cp-toast';
      toast.className = 'cp-toast';
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.classList.remove('hidden');
    clearTimeout(toast._hideTimer);
    toast._hideTimer = setTimeout(function () {
      toast.classList.add('hidden');
    }, 3000);
  }

  function logAnalytics(eventName, payload) {
    fetch('/api/analytics', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ eventName: eventName, payload: payload || {} })
    }).catch(function () {});
  }

  function openDialog(id) {
    const dlg = document.getElementById(id);
    if (!dlg) return;
    if (id === 'resume-dialog') {
      const errBox = document.getElementById('resume-modal-error');
      if (errBox) errBox.classList.add('hidden');
    }
    if (typeof dlg.showModal === 'function') {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.setAttribute('open', 'open');
    }
  }

  function closeDialog(id) {
    const dlg = document.getElementById(id);
    if (!dlg) return;
    if (id === 'interview-dialog') {
      stopInterviewVoice(true);
      if (interviewTimerId) {
        clearInterval(interviewTimerId);
        interviewTimerId = null;
      }
    }
    if (typeof dlg.close === 'function') {
      if (dlg.open) dlg.close();
    } else {
      dlg.removeAttribute('open');
    }
  }

  /* ------------------------------------------------------------------------
     Theme Switcher
     ------------------------------------------------------------------------ */
  function initThemeSwitcher() {
    const buttons = document.querySelectorAll('[data-theme-set]');
    function applyTheme(theme, persist) {
      const isDark = theme === 'dark';
      document.documentElement.classList.toggle('dark', isDark);
      if (persist) {
        try {
          localStorage.setItem('careerpilot_theme', isDark ? 'dark' : 'light');
        } catch (e) {}
      }
      buttons.forEach(function (btn) {
        const active = btn.getAttribute('data-theme-set') === (isDark ? 'dark' : 'light');
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
    }

    const currentIsDark = document.documentElement.classList.contains('dark');
    applyTheme(currentIsDark ? 'dark' : 'light', false);

    buttons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        applyTheme(btn.getAttribute('data-theme-set'), true);
      });
    });
  }

  /* ------------------------------------------------------------------------
     State Sync & Header Auth Slot
     ------------------------------------------------------------------------ */
  function updateNavAuthSlot() {
    const slot = document.getElementById('nav-auth-slot');
    if (!slot) return;
    if (state.isRegistered && state.user) {
      slot.innerHTML =
        '<a href="/dashboard" class="cp-user-pill">' +
        '<svg class="cp-icon cp-icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m16 11 2 2 4-4"/><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/></svg>' +
        '<span class="cp-user-pill-name">' + escapeHtml(state.user.name || 'Student') + '</span>' +
        '</a>' +
        '<button type="button" id="nav-logout-btn" class="cp-pill-outline cp-btn-sm" data-logout-btn>Logout</button>';
    } else {
      slot.innerHTML =
        '<button type="button" class="cp-save-pill" data-open-reg>' +
        '<span>SAVE PROGRESS</span>' +
        '<span class="cp-save-pill-dot" aria-hidden="true">' +
        '<svg class="cp-icon cp-icon-xs" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>' +
        '</span>' +
        '</button>';
    }
  }

  async function refreshState() {
    state = await apiJson('/api/state');
    updateNavAuthSlot();
    updateGeminiModalStatus();
    renderAllMountedChats();
    return state;
  }

  /* ------------------------------------------------------------------------
     Rich Chat Cards (Matching Reference UI)
     ------------------------------------------------------------------------ */
  const chatMounts = [];

  function renderResumeCard(res) {
    if (!res) return '';
    const activeTab = uiPrefs.resumeTab;
    const scoreClass = res.score >= 80 ? 'text-pass' : res.score >= 60 ? 'text-brand-ink' : 'text-fix';
    const mistakes = res.mistakes || [];
    const hasLocked = mistakes.some(function (m) { return m.isLocked; });
    const bd = res.breakdown || {};

    const mistakesHtml = mistakes
      .map(function (m) {
        if (m.isLocked) {
          return (
            '<div class="cp-locked-wrap">' +
            '<div class="cp-locked-blur">' +
            '<div style="font-weight:600; font-size:13px;">Mistake #' + escapeHtml(m.id) + ': ' + escapeHtml(m.title) + '</div>' +
            '<p style="font-size:12px; margin-top:0.25rem;">' + escapeHtml(m.whatIsWrong) + '</p>' +
            '<div class="cp-subcard" style="margin-top:0.45rem; font-size:11px;">' + escapeHtml(m.beforeExample) + '</div>' +
            '</div>' +
            '<div class="cp-locked-overlay">' +
            '<div class="cp-dialog-icon-box" style="width:32px; height:32px; border-radius:8px;">' +
            '<svg class="cp-icon cp-icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>' +
            '</div>' +
            '<div style="font-weight:600; font-size:13px;">Mistake #' + escapeHtml(m.id) + ' Locked (Guest Preview)</div>' +
            '<div class="text-ink-muted" style="font-size:11.5px; max-width:19rem;">Free sign-up unlocks the exact before-and-after bullet rewrite.</div>' +
            '<button type="button" class="cp-pill-brand cp-btn-sm" data-open-reg>Unlock Mistake #' + escapeHtml(m.id) + '</button>' +
            '</div>' +
            '</div>'
          );
        }
        return (
          '<div class="cp-subcard" style="display:flex; flex-direction:column; gap:0.55rem;">' +
          '<div style="display:flex; align-items:center; gap:0.5rem; font-weight:600; font-size:13.5px;">' +
          '<span class="font-mono" style="font-size:11px; padding:0.12rem 0.45rem; border-radius:4px; background:var(--accent-brand); color:#fff;">#' + escapeHtml(m.id) + '</span>' +
          '<span>' + escapeHtml(m.title) + '</span>' +
          '</div>' +
          '<div class="text-ink-muted" style="font-size:12px; line-height:1.55; display:flex; flex-direction:column; gap:0.25rem;">' +
          '<div><strong style="color:var(--text-primary);">Issue:</strong> ' + escapeHtml(m.whatIsWrong) + '</div>' +
          '<div><strong style="color:var(--text-primary);">Impact:</strong> ' + escapeHtml(m.whyItHurts) + '</div>' +
          '<div><strong class="text-brand-ink">Fix Strategy:</strong> ' + escapeHtml(m.howToFix) + '</div>' +
          '</div>' +
          '<div style="border-radius:8px; overflow:hidden; border:1px solid var(--border-subtle); font-family:var(--font-mono); font-size:11px;">' +
          '<div style="background:var(--status-fix-bg); padding:0.55rem 0.7rem; border-bottom:1px solid var(--border-subtle);">' +
          '<span class="text-fix" style="font-size:10px; font-weight:600; display:block; margin-bottom:0.2rem;">- BEFORE (WEAK BULLET)</span>' +
          '<div>' + escapeHtml(m.beforeExample) + '</div>' +
          '</div>' +
          '<div style="background:var(--status-pass-bg); padding:0.55rem 0.7rem;">' +
          '<span class="text-pass" style="font-size:10px; font-weight:600; display:block; margin-bottom:0.2rem;">+ AFTER (ATS CALIBRATED)</span>' +
          '<div style="font-weight:500;">' + escapeHtml(m.afterExample) + '</div>' +
          '</div>' +
          '</div>' +
          '</div>'
        );
      })
      .join('');

    const pillars = [
      { name: 'Target Keyword Match', score: bd.keywordMatch || 0, max: 30 },
      { name: 'Formatting & ATS Parseability', score: bd.formatting || 0, max: 20 },
      { name: 'Quantified Impact & Metrics', score: bd.quantifiedImpact || 0, max: 20 },
      { name: 'Section Completeness & Order', score: bd.sectionCompleteness || 0, max: 15 },
      { name: 'Length, Clarity & Grammar', score: bd.lengthAndClarity || 0, max: 15 }
    ];
    const breakdownHtml = pillars
      .map(function (p) {
        const pct = Math.min(100, Math.round((p.score / p.max) * 100));
        return (
          '<div style="display:flex; flex-direction:column; gap:0.3rem;">' +
          '<div style="display:flex; justify-content:space-between; font-size:12px;">' +
          '<span style="font-weight:500;">' + escapeHtml(p.name) + '</span>' +
          '<span class="font-mono text-brand-ink tabular-nums" style="font-weight:600;">' + escapeHtml(p.score) + ' / ' + escapeHtml(p.max) + ' pts</span>' +
          '</div>' +
          '<div class="cp-progress-track"><div class="cp-progress-fill" style="width:' + pct + '%;"></div></div>' +
          '</div>'
        );
      })
      .join('');

    return (
      '<div class="cp-rich-card">' +
      '<div class="cp-rich-card-head">' +
      '<div style="display:flex; justify-content:space-between; align-items:flex-start; gap:1rem;">' +
      '<div style="display:flex; flex-direction:column; gap:0.25rem;">' +
      '<div class="cp-section-eyebrow" style="margin-bottom:0;"><span class="cp-cta-dot"></span><span>ATS AUDIT REPORT</span></div>' +
      '<h3 style="font-size:1.05rem; font-weight:600;">Target: <span class="text-brand-ink">' + escapeHtml(res.targetRole || 'software-developer') + '</span></h3>' +
      '<div class="font-mono text-ink-subtle" style="font-size:11px;">Deterministic 100-point rubric · Fresher calibrated</div>' +
      '</div>' +
      '<div style="background:var(--surface-card); border:1px solid var(--border-subtle); border-radius:8px; padding:0.5rem 0.85rem; text-align:center; flex-shrink:0;">' +
      '<div class="font-mono tabular-nums ' + scoreClass + '" style="font-size:1.65rem; font-weight:700; line-height:1;">' + escapeHtml(res.score) + '</div>' +
      '<div class="font-mono text-ink-subtle" style="font-size:10px; margin-top:0.15rem;">/ 100 ATS</div>' +
      '</div>' +
      '</div>' +
      '<div style="margin-top:0.85rem; padding:0.7rem 0.85rem; border-radius:8px; background:var(--surface-card); border:1px solid var(--border-subtle); border-left:3px solid var(--accent-brand); font-size:12.5px; line-height:1.5;">' +
      '<span class="font-mono text-ink-subtle" style="font-size:10px; text-transform:uppercase; display:block; margin-bottom:0.2rem;">Advisor Verdict</span>' +
      '<div>' + escapeHtml(res.verdict || '') + '</div>' +
      '</div>' +
      '</div>' +
      '<div class="cp-card-tabs">' +
      '<button type="button" class="cp-card-tab-btn ' + (activeTab === 'mistakes' ? 'active' : '') + '" data-resume-card-tab="mistakes">3 Fixable Mistakes</button>' +
      '<button type="button" class="cp-card-tab-btn ' + (activeTab === 'breakdown' ? 'active' : '') + '" data-resume-card-tab="breakdown">Score Rubric (5 Pillars)</button>' +
      '</div>' +
      '<div class="cp-rich-card-body">' +
      (activeTab === 'mistakes' ? mistakesHtml : breakdownHtml) +
      '</div>' +
      '<div class="cp-rich-card-foot">' +
      '<button type="button" data-launch-intent="resume_check" class="font-mono text-ink-muted" style="border:none; background:transparent; font-size:11.5px; font-weight:500; display:inline-flex; align-items:center; gap:0.35rem;">↻ Upload Another Resume</button>' +
      (hasLocked ? '<button type="button" data-open-reg class="cp-pill-brand cp-btn-sm">Unlock All 3 Fixes →</button>' : '') +
      '</div>' +
      '</div>'
    );
  }

  function renderRoadmapCard(rm) {
    if (!rm) return '';
    const liveRoadmap = state.roadmap || rm;
    const weeks = liveRoadmap.weeks || [];
    let totalTasks = 0;
    let doneTasks = 0;
    weeks.forEach(function (w) {
      (w.tasks || []).forEach(function (t) {
        totalTasks += 1;
        if (t.completed) doneTasks += 1;
      });
    });
    const pct = totalTasks > 0 ? Math.round((doneTasks / totalTasks) * 100) : (liveRoadmap.progressPercent || 0);
    const activePhase = uiPrefs.roadmapPhase;
    const filteredWeeks = weeks.filter(function (w) { return w.phase === activePhase; });
    const hasLocked = weeks.some(function (w) { return w.isLocked; });

    const weeksHtml = filteredWeeks
      .map(function (wk) {
        if (wk.isLocked) {
          return (
            '<div class="cp-locked-wrap">' +
            '<div class="cp-locked-blur">' +
            '<div style="font-weight:600; font-size:13px;">Week ' + escapeHtml(wk.weekNumber) + ': ' + escapeHtml(wk.title) + '</div>' +
            '<p style="font-size:12px; margin-top:0.25rem;">' + escapeHtml(wk.description) + '</p>' +
            '</div>' +
            '<div class="cp-locked-overlay">' +
            '<div class="cp-dialog-icon-box" style="width:32px; height:32px; border-radius:8px;">' +
            '<svg class="cp-icon cp-icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>' +
            '</div>' +
            '<div style="font-weight:600; font-size:13px;">Week ' + escapeHtml(wk.weekNumber) + ' Locked (Guest Preview)</div>' +
            '<div class="text-ink-muted" style="font-size:11.5px; max-width:19rem;">Guest mode covers Weeks 1–2. Sign up free to unlock the full 12-week plan.</div>' +
            '<button type="button" class="cp-pill-brand cp-btn-sm" data-open-reg>Unlock 12 Weeks Free</button>' +
            '</div>' +
            '</div>'
          );
        }

        const topicsHtml = (wk.topics || [])
          .map(function (t) {
            return '<span class="cp-badge" style="font-size:10px; padding:0.15rem 0.5rem;">' + escapeHtml(t) + '</span>';
          })
          .join('');

        const tasksHtml = (wk.tasks || [])
          .map(function (t) {
            const mins = Number(t.estMinutes || 45);
            const durLabel = mins >= 60 ? (Number((mins / 60).toFixed(1)) + 'h') : (mins + 'm');
            return (
              '<label style="display:flex; align-items:center; gap:0.55rem; padding:0.45rem 0.6rem; border-radius:6px; background:var(--surface-card); border:1px solid var(--border-subtle); font-size:12px; cursor:pointer;">' +
              '<input type="checkbox" class="cp-chat-task-cb" data-week="' + escapeHtml(wk.weekNumber) + '" data-task="' + escapeHtml(t.id) + '" ' + (t.completed ? 'checked' : '') + ' style="accent-color:var(--accent-brand);" />' +
              '<span style="flex:1; ' + (t.completed ? 'text-decoration:line-through; opacity:0.58;' : '') + '">' + escapeHtml(t.title) + '</span>' +
              '<span class="font-mono text-ink-subtle tabular-nums" style="font-size:10px;">' + escapeHtml(durLabel) + '</span>' +
              '</label>'
            );
          })
          .join('');

        return (
          '<div class="cp-subcard" style="display:flex; flex-direction:column; gap:0.65rem;">' +
          '<div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem;">' +
          '<div>' +
          '<span class="font-mono text-brand-ink" style="font-size:10px; font-weight:600; text-transform:uppercase;">' + escapeHtml(wk.label || ('WEEK ' + wk.weekNumber)) + (wk.dayRange ? ' · ' + escapeHtml(wk.dayRange) : '') + '</span>' +
          '<h4 style="font-size:13.5px; font-weight:600;">' + escapeHtml(wk.title) + '</h4>' +
          '</div>' +
          '<span class="cp-badge" style="font-size:10px;">' + escapeHtml(wk.phase) + '</span>' +
          '</div>' +
          '<p class="text-ink-muted" style="font-size:12px; line-height:1.5;">' + escapeHtml(wk.description) + '</p>' +
          '<div style="display:flex; flex-wrap:wrap; gap:0.35rem;">' + topicsHtml + '</div>' +
          '<div style="display:flex; flex-direction:column; gap:0.4rem; padding-top:0.5rem; border-top:1px solid var(--border-subtle);">' +
          '<span class="font-mono text-ink-subtle" style="font-size:10px; font-weight:600; text-transform:uppercase;">Weekly Tasks</span>' +
          tasksHtml +
          '</div>' +
          (wk.resourceUrl
            ? '<div style="display:flex; justify-content:space-between; align-items:center; padding-top:0.45rem; border-top:1px solid var(--border-subtle); font-size:11.5px;">' +
              '<span class="font-mono text-ink-subtle" style="font-size:10px;">VETTED GUIDE</span>' +
              '<a href="' + escapeHtml(wk.resourceUrl) + '" target="_blank" rel="noopener noreferrer" class="text-brand-ink" style="font-weight:600; text-decoration:underline;">' + escapeHtml(wk.resourceTitle) + ' ↗</a>' +
              '</div>'
            : '') +
          '</div>'
        );
      })
      .join('');

    return (
      '<div class="cp-rich-card">' +
      '<div class="cp-rich-card-head">' +
      '<div style="display:flex; justify-content:space-between; align-items:flex-start; gap:1rem;">' +
      '<div style="display:flex; flex-direction:column; gap:0.25rem;">' +
      '<div class="cp-section-eyebrow" style="margin-bottom:0;"><span class="cp-cta-dot"></span><span>90-DAY ROADMAP</span></div>' +
      '<h3 style="font-size:1.05rem; font-weight:600;"><span class="text-brand-ink">' + escapeHtml(liveRoadmap.role) + '</span> Syllabus</h3>' +
      '<div class="font-mono text-ink-subtle" style="font-size:11px;">1–2 hrs/day · Vetted free resources only</div>' +
      '</div>' +
      '<div style="background:var(--surface-card); border:1px solid var(--border-subtle); border-radius:8px; padding:0.45rem 0.75rem; text-align:center; flex-shrink:0;">' +
      '<div class="font-mono text-brand-ink tabular-nums" style="font-size:1.25rem; font-weight:700; line-height:1;">' + pct + '%</div>' +
      '<div class="font-mono text-ink-subtle" style="font-size:10px; margin-top:0.15rem;">DONE</div>' +
      '</div>' +
      '</div>' +
      '<div class="cp-progress-track" style="margin-top:0.85rem;"><div class="cp-progress-fill" style="width:' + pct + '%;"></div></div>' +
      '</div>' +
      '<div class="cp-card-tabs">' +
      '<button type="button" class="cp-card-tab-btn ' + (activePhase === 'Foundation' ? 'active' : '') + '" data-roadmap-phase="Foundation">01. Foundation</button>' +
      '<button type="button" class="cp-card-tab-btn ' + (activePhase === 'Build' ? 'active' : '') + '" data-roadmap-phase="Build">02. Build</button>' +
      '<button type="button" class="cp-card-tab-btn ' + (activePhase === 'Job Ready' ? 'active' : '') + '" data-roadmap-phase="Job Ready">03. Job Ready</button>' +
      '</div>' +
      '<div class="cp-rich-card-body cp-rich-card-scroll">' + weeksHtml + '</div>' +
      '<div class="cp-rich-card-foot">' +
      (hasLocked
        ? '<span class="text-ink-muted" style="font-size:12px;">Weeks 3–12 &amp; Final Sprint locked for guest preview</span><button type="button" data-open-reg class="cp-pill-brand cp-btn-sm">Unlock 90-Day Plan →</button>'
        : '<span class="text-ink-muted" style="font-size:12px;">Full 90-day plan unlocked</span><a href="/dashboard?tab=roadmap" class="cp-pill-outline cp-btn-sm">Open in My Space</a>') +
      '</div>' +
      '</div>'
    );
  }

  function renderJobsCard(jobs) {
    if (!Array.isArray(jobs) || !jobs.length) return '';
    const isGuest = !state.isRegistered;
    const savedIds = new Set((state.savedJobs || []).map(function (j) { return j.id; }));
    const reportedIds = new Set(state.reportedJobIds || []);
    const activeFilter = uiPrefs.jobsFilter;
    const visibleJobs = isGuest ? jobs.slice(0, 3) : jobs;
    const filteredJobs =
      activeFilter === 'all'
        ? visibleJobs
        : visibleJobs.filter(function (j) {
            return String(j.jobType || '').toLowerCase() === activeFilter.toLowerCase();
          });

    const itemsHtml = filteredJobs
      .map(function (job) {
        const isSaved = savedIds.has(job.id);
        const isReported = reportedIds.has(job.id);

        if (job.isScamSuspicious) {
          const reasons = (job.scamReasons || [])
            .map(function (r) { return '<li>' + escapeHtml(r) + '</li>'; })
            .join('');
          return (
            '<div style="border-radius:10px; border:1px solid var(--status-fix-border); background:var(--status-fix-bg); padding:0.9rem; display:flex; flex-direction:column; gap:0.55rem;">' +
            '<div style="display:flex; justify-content:space-between; align-items:center; font-family:var(--font-mono); font-size:11px;" class="text-fix">' +
            '<span style="font-weight:600;">⚠ SUSPICIOUS POSTING FLAGGED</span>' +
            '<span class="text-ink-subtle" style="font-size:10px;">' + escapeHtml(job.postedDate || '') + '</span>' +
            '</div>' +
            '<div><div style="font-weight:600; font-size:13.5px; text-decoration:line-through; opacity:0.75;">' + escapeHtml(job.title) + '</div>' +
            '<div class="text-ink-muted" style="font-size:12px;">' + escapeHtml(job.company) + '</div></div>' +
            '<div style="background:var(--surface-card); border:1px solid var(--status-fix-border); border-radius:6px; padding:0.6rem; font-size:11.5px;" class="text-fix">' +
            '<div style="font-weight:600; margin-bottom:0.2rem;">Scam Shield Advisory:</div>' +
            '<ul style="margin:0; padding-left:1.1rem;">' + reasons + '</ul>' +
            '</div>' +
            '<div style="display:flex; justify-content:space-between; align-items:center; font-size:11px;">' +
            '<button type="button" class="cp-job-report-btn text-fix" data-job-id="' + escapeHtml(job.id) + '" ' + (isReported ? 'disabled' : '') + ' style="border:none; background:transparent; padding:0; font-weight:600; text-decoration:underline;">' +
            (isReported ? 'Reported for moderation' : 'Report listing') +
            '</button>' +
            '<span class="font-mono text-ink-subtle" style="font-size:10px;">Never pay fees for jobs</span>' +
            '</div>' +
            '</div>'
          );
        }

        const prepChips = (job.missingSkills || [])
          .map(function (s) {
            return '<span class="cp-badge" style="font-size:10px; padding:0.12rem 0.45rem;">' + escapeHtml(s) + '</span>';
          })
          .join('');

        return (
          '<div class="cp-subcard" style="display:flex; flex-direction:column; gap:0.55rem;">' +
          '<div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem;">' +
          '<div>' +
          '<h4 style="font-size:13.5px; font-weight:600;">' + escapeHtml(job.title) + '</h4>' +
          '<div class="text-ink-muted" style="font-size:12px; margin-top:0.15rem;">' + escapeHtml(job.company) + ' · ' + escapeHtml(job.location) + (job.isRemote ? ' · Remote' : '') + '</div>' +
          '</div>' +
          '<span class="cp-badge cp-badge-pass tabular-nums">' + escapeHtml(job.matchPercent) + '% Match</span>' +
          '</div>' +
          (job.hasCgpaFilter
            ? '<div class="cp-badge cp-badge-warn" style="align-self:flex-start;">Note: Employer requests ' + escapeHtml(job.minCgpaRequired || '7+') + '+ CGPA.</div>'
            : '') +
          '<p class="text-ink-muted" style="font-size:12px; line-height:1.5;"><strong style="color:var(--text-primary);">Rationale:</strong> ' + escapeHtml(job.whyItMatches || '') + '</p>' +
          (prepChips
            ? '<div style="display:flex; align-items:center; flex-wrap:wrap; gap:0.35rem;"><span class="font-mono text-ink-subtle" style="font-size:10px;">Prep:</span>' + prepChips + '</div>'
            : '') +
          '<div style="display:flex; justify-content:space-between; align-items:center; padding-top:0.55rem; border-top:1px solid var(--border-subtle);">' +
          '<span class="font-mono" style="font-size:12px; font-weight:600;">' + escapeHtml(job.salaryRange || '') + '</span>' +
          '<div style="display:flex; align-items:center; gap:0.45rem;">' +
          '<button type="button" class="cp-pill-outline cp-btn-sm cp-job-save-btn" data-job-id="' + escapeHtml(job.id) + '">' + (isSaved ? 'Saved ✓' : 'Save') + '</button>' +
          '<a href="' + escapeHtml(job.applyUrl) + '" target="_blank" rel="noopener noreferrer" class="cp-pill-brand cp-btn-sm">Apply ↗</a>' +
          '</div>' +
          '</div>' +
          '</div>'
        );
      })
      .join('');

    return (
      '<div class="cp-rich-card">' +
      '<div class="cp-rich-card-head">' +
      '<div style="display:flex; justify-content:space-between; align-items:flex-start; gap:1rem;">' +
      '<div style="display:flex; flex-direction:column; gap:0.25rem;">' +
      '<div class="cp-section-eyebrow" style="margin-bottom:0;"><span class="cp-cta-dot"></span><span>VERIFIED ROLES</span></div>' +
      '<h3 style="font-size:1.05rem; font-weight:600;">Curated Fresher Openings</h3>' +
      '<div class="font-mono text-ink-subtle" style="font-size:11px;">Skill-ranked · Scams flagged · Zero pedigree filter</div>' +
      '</div>' +
      '<span class="cp-badge text-brand-ink tabular-nums" style="background:var(--surface-card); font-weight:600;">' + jobs.length + ' Matches</span>' +
      '</div>' +
      '</div>' +
      '<div class="cp-filter-bar">' +
      '<button type="button" class="cp-filter-pill ' + (activeFilter === 'all' ? 'active' : '') + '" data-jobs-filter="all">All</button>' +
      '<button type="button" class="cp-filter-pill ' + (activeFilter === 'Fresher' ? 'active' : '') + '" data-jobs-filter="Fresher">Fresher Roles</button>' +
      '<button type="button" class="cp-filter-pill ' + (activeFilter === 'Internship' ? 'active' : '') + '" data-jobs-filter="Internship">Internships</button>' +
      '</div>' +
      '<div class="cp-rich-card-body cp-rich-card-scroll">' + itemsHtml + '</div>' +
      (isGuest && jobs.length > 3
        ? '<div class="cp-rich-card-foot">' +
          '<span class="text-ink-muted" style="font-size:12px;">Showing 3 preview roles of ' + jobs.length + '</span>' +
          '<button type="button" data-open-reg class="cp-pill-brand cp-btn-sm">Unlock All ' + jobs.length + ' Matches</button>' +
          '</div>'
        : '') +
      '</div>'
    );
  }

  function renderInterviewCard(rep) {
    if (!rep) return '';
    return (
      '<div class="cp-rich-card">' +
      '<div class="cp-rich-card-head" style="display:flex; justify-content:space-between; align-items:center;">' +
      '<div>' +
      '<div class="cp-section-eyebrow" style="margin-bottom:0;"><span class="cp-cta-dot"></span><span>MOCK INTERVIEW REPORT</span></div>' +
      '<strong style="font-size:1rem;">Overall Score: ' + escapeHtml(rep.overallScore) + ' / 10</strong>' +
      '</div>' +
      '<a href="/dashboard?tab=interviews" class="cp-pill-outline cp-btn-sm">View Report</a>' +
      '</div>' +
      '<div class="cp-rich-card-body">' +
      '<div class="cp-grid-4">' +
      '<div class="cp-subcard" style="text-align:center; padding:0.55rem;"><div class="font-mono text-ink-subtle" style="font-size:9.5px;">ACCURACY</div><strong>' + escapeHtml(rep.contentAccuracyScore) + '/10</strong></div>' +
      '<div class="cp-subcard" style="text-align:center; padding:0.55rem;"><div class="font-mono text-ink-subtle" style="font-size:9.5px;">CLARITY</div><strong>' + escapeHtml(rep.clarityScore) + '/10</strong></div>' +
      '<div class="cp-subcard" style="text-align:center; padding:0.55rem;"><div class="font-mono text-ink-subtle" style="font-size:9.5px;">CONFIDENCE</div><strong>' + escapeHtml(rep.confidenceScore) + '/10</strong></div>' +
      '<div class="cp-subcard" style="text-align:center; padding:0.55rem;"><div class="font-mono text-ink-subtle" style="font-size:9.5px;">COMM</div><strong>' + escapeHtml(rep.communicationScore) + '/10</strong></div>' +
      '</div>' +
      '</div>' +
      '</div>'
    );
  }

  function renderCardPayload(payload) {
    if (!payload || !payload.type) return '';
    if (payload.type === 'resume_preview') return renderResumeCard(payload.data);
    if (payload.type === 'roadmap_preview') return renderRoadmapCard(payload.data);
    if (payload.type === 'jobs_preview') return renderJobsCard(payload.data);
    if (payload.type === 'interview_invite') return renderInterviewCard(payload.data);
    return '';
  }

  function renderChatInto(container) {
    if (!container) return;
    const messages = state.messages || [];
    const profile = state.profile || {};
    const gemini = state.geminiStatus || {};
    const geminiLabel = gemini.configured
      ? 'Gemini · ' + (gemini.model || '3.5-flash-lite')
      : 'Advisor Ready (Mock AI)';

    const jobsById = {};
    messages.forEach(function (m) {
      if (m.cardPayload && m.cardPayload.type === 'jobs_preview' && Array.isArray(m.cardPayload.data)) {
        m.cardPayload.data.forEach(function (j) {
          jobsById[j.id] = j;
        });
      }
    });

    const messagesHtml = messages
      .map(function (msg) {
        const sender = msg.sender === 'user' ? 'user' : 'bot';
        const chipsHtml =
          sender === 'bot' && Array.isArray(msg.chips) && msg.chips.length
            ? '<div class="cp-chips-row">' +
              msg.chips
                .map(function (c) {
                  return (
                    '<button type="button" class="cp-chip" data-chip-value="' +
                    escapeHtml(c.value) +
                    '" data-chip-label="' +
                    escapeHtml(c.label) +
                    '">' +
                    escapeHtml(c.label) +
                    '</button>'
                  );
                })
                .join('') +
              '</div>'
            : '';
        const cardHtml = sender === 'bot' && msg.cardPayload ? renderCardPayload(msg.cardPayload) : '';
        return (
          '<div class="cp-msg-row ' + sender + '">' +
          '<div class="cp-msg-bubble">' + escapeHtml(msg.text || '') + '</div>' +
          cardHtml +
          chipsHtml +
          '</div>'
        );
      })
      .join('');

    container.innerHTML =
      '<div class="cp-chat-studio">' +
      '<div class="cp-chat-topbar">' +
      '<div style="display:flex; align-items:center; gap:0.5rem; flex-wrap:wrap;">' +
      '<span class="cp-status-dot ' + (gemini.configured ? 'online' : '') + '"></span>' +
      '<span class="font-sans text-ink-muted" style="font-size:12px;">CareerPilot Advisor Ready</span>' +
      (profile.targetRole ? '<span class="cp-badge font-mono">' + escapeHtml(profile.targetRole) + '</span>' : '') +
      '</div>' +
      '<div style="display:flex; align-items:center; gap:0.45rem;">' +
      '<button type="button" class="cp-chat-status-btn" data-open-gemini>' +
      '<span>' + escapeHtml(geminiLabel) + '</span>' +
      '</button>' +
      '<button type="button" class="cp-icon-btn" data-reset-chat title="Reset Conversation" aria-label="Reset Conversation">' +
      '<svg class="cp-icon cp-icon-xs" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>' +
      '</button>' +
      '</div>' +
      '</div>' +
      '<div class="cp-chat-messages" data-chat-scroll>' + messagesHtml + '</div>' +
      '<div class="cp-chat-composer">' +
      '<form class="cp-chat-form" data-chat-form>' +
      '<button type="button" class="cp-chat-attach-btn" data-launch-intent="resume_check" title="Upload or Paste Resume" aria-label="Upload or Paste Resume">' +
      '<svg class="cp-icon cp-icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>' +
      '</button>' +
      '<input type="text" class="cp-chat-input" placeholder="Ask about resume fixes, roadmaps, or interview prep..." required />' +
      '<button type="submit" class="cp-chat-send-btn" disabled aria-label="Send message">' +
      '<svg class="cp-icon cp-icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/><path d="m21.854 2.147-10.94 10.939"/></svg>' +
      '</button>' +
      '</form>' +
      '</div>' +
      '</div>';

    const scrollBox = container.querySelector('[data-chat-scroll]');
    if (scrollBox) {
      scrollBox.scrollTop = scrollBox.scrollHeight;
    }

    const geminiBtn = container.querySelector('[data-open-gemini]');
    if (geminiBtn) {
      geminiBtn.addEventListener('click', function () {
        updateGeminiModalStatus();
        openDialog('gemini-dialog');
      });
    }

    const resetBtn = container.querySelector('[data-reset-chat]');
    if (resetBtn) {
      resetBtn.addEventListener('click', async function () {
        try {
          await apiJson('/api/chat/reset', { method: 'POST' });
          await refreshState();
          showToast('Chat reset');
        } catch (err) {
          showToast(err.message);
        }
      });
    }

    container.querySelectorAll('[data-resume-card-tab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        uiPrefs.resumeTab = btn.getAttribute('data-resume-card-tab');
        renderChatInto(container);
      });
    });

    container.querySelectorAll('[data-roadmap-phase]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        uiPrefs.roadmapPhase = btn.getAttribute('data-roadmap-phase');
        renderChatInto(container);
      });
    });

    container.querySelectorAll('[data-jobs-filter]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        uiPrefs.jobsFilter = btn.getAttribute('data-jobs-filter');
        renderChatInto(container);
      });
    });

    container.querySelectorAll('.cp-chip').forEach(function (chip) {
      chip.addEventListener('click', function () {
        handleChipAction(
          chip.getAttribute('data-chip-value'),
          chip.getAttribute('data-chip-label'),
          container
        );
      });
    });

    container.querySelectorAll('.cp-chat-task-cb').forEach(function (cb) {
      cb.addEventListener('change', async function () {
        try {
          await apiJson('/api/roadmap/toggle-task', {
            method: 'POST',
            body: JSON.stringify({
              weekNumber: Number(cb.getAttribute('data-week')),
              taskId: cb.getAttribute('data-task')
            })
          });
          await refreshState();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    container.querySelectorAll('.cp-job-save-btn').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        const job = jobsById[btn.getAttribute('data-job-id')];
        if (!job) return;
        try {
          await apiJson('/api/jobs/save', {
            method: 'POST',
            body: JSON.stringify({ job: job })
          });
          await refreshState();
          showToast('Job bookmark updated');
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    container.querySelectorAll('.cp-job-report-btn').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        const jobId = btn.getAttribute('data-job-id');
        try {
          await apiJson('/api/jobs/report', {
            method: 'POST',
            body: JSON.stringify({ jobId: jobId })
          });
          await refreshState();
          showToast('Listing flagged for Scam Shield review');
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    const form = container.querySelector('[data-chat-form]');
    const input = container.querySelector('.cp-chat-input');
    const sendBtn = container.querySelector('.cp-chat-send-btn');
    if (input && sendBtn) {
      input.addEventListener('input', function () {
        sendBtn.disabled = !input.value.trim();
      });
    }
    if (form && input) {
      form.addEventListener('submit', async function (e) {
        e.preventDefault();
        const text = input.value.trim();
        if (!text) return;
        input.value = '';
        if (sendBtn) sendBtn.disabled = true;
        await sendChatMessage(text, container);
      });
    }
  }

  function renderAllMountedChats() {
    chatMounts.forEach(function (el) {
      renderChatInto(el);
    });
  }

  async function mountChat(container) {
    if (!container) return;
    if (!chatMounts.includes(container)) {
      chatMounts.push(container);
    }
    if (!state.messages || !state.messages.length) {
      try {
        state = await apiJson('/api/state');
      } catch (e) {}
    }
    renderChatInto(container);
  }

  async function sendChatMessage(text, container) {
    const scrollBox = container.querySelector('[data-chat-scroll]');
    const sendBtn = container.querySelector('.cp-chat-send-btn');
    if (sendBtn) sendBtn.disabled = true;

    const userRow = document.createElement('div');
    userRow.className = 'cp-msg-row user';
    userRow.innerHTML = '<div class="cp-msg-bubble">' + escapeHtml(text) + '</div>';

    const botRow = document.createElement('div');
    botRow.className = 'cp-msg-row bot';
    const botBubble = document.createElement('div');
    botBubble.className = 'cp-msg-bubble';
    botBubble.textContent = 'Reviewing data...';
    botRow.appendChild(botBubble);

    if (scrollBox) {
      scrollBox.appendChild(userRow);
      scrollBox.appendChild(botRow);
      scrollBox.scrollTop = scrollBox.scrollHeight;
    }

    try {
      const resp = await fetch('/api/chat', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, profile: state.profile || null })
      });
      if (!resp.ok) throw new Error('Chat request failed');

      if (resp.body && typeof resp.body.getReader === 'function') {
        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let acc = '';
        while (true) {
          const chunk = await reader.read();
          if (chunk.done) break;
          acc += decoder.decode(chunk.value, { stream: true });
          botBubble.textContent = acc || '...';
          if (scrollBox) scrollBox.scrollTop = scrollBox.scrollHeight;
        }
      } else {
        botBubble.textContent = await resp.text();
      }
      await refreshState();
    } catch (err) {
      botBubble.textContent = 'Sorry, something went wrong: ' + err.message;
    }
  }

  async function triggerLaunchIntent(intent) {
    if (intent === 'resume_check' || intent === 'feature_resume') {
      openDialog('resume-dialog');
      return;
    }
    if (intent === 'mock_interview' || intent === 'feature_interview') {
      openDialog('interview-dialog');
      startMockInterview();
      return;
    }
    if (intent === 'roadmap' || intent === 'feature_roadmap') {
      try {
        await apiJson('/api/roadmap', {
          method: 'POST',
          body: JSON.stringify({ appendChat: true })
        });
        await refreshState();
        openDrawerIfOnHome();
      } catch (err) {
        showToast(err.message);
      }
      return;
    }
    if (intent === 'jobs' || intent === 'feature_jobs') {
      try {
        await apiJson('/api/jobs', {
          method: 'POST',
          body: JSON.stringify({ appendChat: true })
        });
        await refreshState();
        openDrawerIfOnHome();
      } catch (err) {
        showToast(err.message);
      }
    }
  }

  function handleChipAction(value, label, container) {
    if (value === 'open_reg') {
      openDialog('reg-dialog');
      return;
    }
    if (value === 'go_dashboard') {
      window.location.href = '/dashboard';
      return;
    }
    if (
      value === 'feature_resume' ||
      value === 'feature_roadmap' ||
      value === 'feature_jobs' ||
      value === 'feature_interview'
    ) {
      triggerLaunchIntent(value);
      return;
    }
    sendChatMessage(label || value, container);
  }

  function openDrawerIfOnHome() {
    const drawer = document.getElementById('floating-widget-drawer');
    const launcher = document.getElementById('floating-widget-launcher');
    const root = document.getElementById('floating-chat-root');
    if (drawer && root) {
      drawer.classList.remove('hidden');
      if (launcher) launcher.classList.add('hidden');
      mountChat(root);
    }
  }

  /* ------------------------------------------------------------------------
     Resume Audit Modal
     ------------------------------------------------------------------------ */
  function initResumeModal() {
    const tabBtns = document.querySelectorAll('[data-resume-tab]');
    const pastePane = document.getElementById('resume-paste-pane');
    const uploadPane = document.getElementById('resume-upload-pane');
    const errBox = document.getElementById('resume-modal-error');
    const textInput = document.getElementById('resume-text-input');
    const fileInput = document.getElementById('resume-file-input');
    const fileLabel = document.getElementById('resume-file-label');
    const sampleBtn = document.getElementById('insert-sample-resume-btn');
    const sampleUploadBtn = document.getElementById('load-sample-upload-btn');
    const form = document.getElementById('resume-audit-form');

    function setTab(mode) {
      tabBtns.forEach(function (b) {
        b.classList.toggle('active', b.getAttribute('data-resume-tab') === mode);
      });
      if (pastePane) pastePane.classList.toggle('hidden', mode !== 'paste');
      if (uploadPane) uploadPane.classList.toggle('hidden', mode !== 'upload');
    }

    tabBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        setTab(btn.getAttribute('data-resume-tab'));
      });
    });

    if (sampleBtn && textInput) {
      sampleBtn.addEventListener('click', function () {
        textInput.value = SAMPLE_RESUME_TEXT;
        if (errBox) errBox.classList.add('hidden');
      });
    }

    if (sampleUploadBtn && textInput) {
      sampleUploadBtn.addEventListener('click', function () {
        textInput.value = SAMPLE_RESUME_TEXT;
        activeUploadText = '';
        activeUploadFileName = 'Rahul_Verma_CSE_Resume.docx';
        setTab('paste');
        if (errBox) errBox.classList.add('hidden');
      });
    }

    if (fileInput) {
      fileInput.addEventListener('change', async function () {
        const file = fileInput.files && fileInput.files[0];
        if (!file) return;
        if (errBox) errBox.classList.add('hidden');
        if (fileLabel) fileLabel.textContent = 'Scanning & extracting: ' + file.name + '...';
        try {
          const fd = new FormData();
          fd.append('file', file);
          const up = await apiJson('/api/upload', { method: 'POST', body: fd });
          activeUploadText = up.extractedText || '';
          activeUploadFileName = (up.securityCheck && up.securityCheck.sanitizedFilename) || file.name;
          if (textInput && activeUploadText) {
            textInput.value = activeUploadText;
          }
          if (fileLabel) {
            fileLabel.textContent = activeUploadText
              ? 'Ready: ' + activeUploadFileName
              : 'Uploaded ' + activeUploadFileName + ' (paste text if scanned image PDF)';
          }
        } catch (err) {
          if (fileLabel) fileLabel.textContent = 'Click to select PDF or DOCX file';
          if (errBox) {
            errBox.textContent = err.message;
            errBox.classList.remove('hidden');
          }
        }
      });
    }

    if (form) {
      form.addEventListener('submit', async function (e) {
        e.preventDefault();
        if (errBox) errBox.classList.add('hidden');
        const text = ((textInput && textInput.value) || activeUploadText || '').trim();
        if (text.length < 10) {
          if (errBox) {
            errBox.textContent = 'Please paste your resume text or upload a readable PDF/DOCX/TXT file.';
            errBox.classList.remove('hidden');
          }
          return;
        }
        const submitBtn = document.getElementById('resume-submit-btn');
        if (submitBtn) submitBtn.disabled = true;
        try {
          await apiJson('/api/resume', {
            method: 'POST',
            body: JSON.stringify({
              resumeText: text,
              fileName: activeUploadFileName || null,
              appendChat: true
            })
          });
          closeDialog('resume-dialog');
          await refreshState();
          openDrawerIfOnHome();
          showToast('ATS Resume Audit complete');
          if (document.body.getAttribute('data-page') === 'dashboard') {
            window.location.reload();
          }
        } catch (err) {
          if (errBox) {
            errBox.textContent = err.message;
            errBox.classList.remove('hidden');
          }
        } finally {
          if (submitBtn) submitBtn.disabled = false;
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     5-Minute Mock Interview Modal (Matching Reference UI)
     ------------------------------------------------------------------------ */
  async function startMockInterview() {
    const bodyEl = document.getElementById('interview-dialog-body');
    const timerEl = document.getElementById('interview-timer');
    if (!bodyEl) return;

    stopInterviewVoice(true);
    if (interviewTimerId) {
      clearInterval(interviewTimerId);
      interviewTimerId = null;
    }

    bodyEl.innerHTML = '<div class="font-mono text-ink-muted" style="font-size:12px;">Loading role-calibrated interview questions...</div>';

    try {
      const roleId = (state.profile && state.profile.targetRole) || 'software-developer';
      const data = await apiJson('/api/interview/questions?roleId=' + encodeURIComponent(roleId));
      const questions = data.questions || [];
      let idx = 0;
      const answers = [];
      let secondsLeft = 300;
      let questionStartedAt = Date.now();
      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

      function updateTimer() {
        const mins = String(Math.floor(secondsLeft / 60)).padStart(2, '0');
        const secs = String(secondsLeft % 60).padStart(2, '0');
        if (timerEl) timerEl.textContent = mins + ':' + secs;
        if (secondsLeft <= 0) {
          clearInterval(interviewTimerId);
          interviewTimerId = null;
          submitInterview();
        } else {
          secondsLeft -= 1;
        }
      }
      updateTimer();
      interviewTimerId = setInterval(updateTimer, 1000);

      function renderQuestion() {
        if (idx >= questions.length) {
          submitInterview();
          return;
        }
        const q = questions[idx];
        questionStartedAt = Date.now();
        const pct = Math.round(((idx + 1) / questions.length) * 100);
        bodyEl.innerHTML =
          '<div style="display:flex; flex-direction:column; gap:1rem;">' +
          '<div style="display:flex; justify-content:space-between; align-items:center;">' +
          '<span class="cp-badge">' + escapeHtml(q.category || 'Technical') + '</span>' +
          '<span class="font-mono text-ink-subtle" style="font-size:11px;">Question ' + (idx + 1) + ' of ' + questions.length + '</span>' +
          '</div>' +
          '<div class="cp-progress-track"><div class="cp-progress-fill" style="width:' + pct + '%;"></div></div>' +
          '<h4 style="font-size:1.05rem; line-height:1.45; font-weight:600;">' + escapeHtml(q.question) + '</h4>' +
          '<textarea id="interview-answer-input" class="cp-textarea" rows="5" placeholder="Type your structured answer (Situation, Action, Result)..."></textarea>' +
          '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.75rem; flex-wrap:wrap;">' +
          '<div style="display:flex; gap:0.5rem; flex-wrap:wrap;">' +
          '<button type="button" id="interview-skip-btn" class="cp-pill-outline cp-btn-sm">Skip</button>' +
          '<button type="button" id="interview-voice-btn" class="cp-pill-outline cp-btn-sm">🎙 Voice Dictate</button>' +
          '</div>' +
          '<button type="button" id="interview-next-btn" class="cp-pill-cta cp-btn-sm">' +
          (idx === questions.length - 1 ? 'Finish & Generate Report' : 'Submit & Next Question →') +
          '</button>' +
          '</div>' +
          '</div>';

        const ansInput = document.getElementById('interview-answer-input');
        const nextBtn = document.getElementById('interview-next-btn');
        const skipBtn = document.getElementById('interview-skip-btn');
        const voiceBtn = document.getElementById('interview-voice-btn');

        if (voiceBtn && ansInput) {
          let sessionBaseText = '';
          let finalTranscript = '';
          let lastFinalSegment = '';
          let lastProcessedIndex = -1;
          let lastInterim = '';

          function resetVoiceButton() {
            voiceBtn.textContent = '🎙 Voice Dictate';
            voiceBtn.setAttribute('aria-pressed', 'false');
          }

          voiceBtn.setAttribute('aria-pressed', 'false');
          voiceBtn.addEventListener('click', function () {
            if (!SpeechRec) {
              // Fallback simulated voice dictation only when Web Speech API is unavailable
              const samplePhrases = [
                'In my college project, I built a scalable REST backend with clean SQL indexing because latency was a key bottleneck.',
                'Specifically, I broke the problem down into modular functions, tested edge cases, and documented the tradeoffs clearly.'
              ];
              ansInput.value = (ansInput.value ? ansInput.value.trim() + ' ' : '') + samplePhrases[idx % samplePhrases.length];
              showToast('Sample voice transcript inserted');
              return;
            }

            // Toggle off if already listening so a second click stops cleanly instead of stacking recognizers
            if (activeInterviewRecognition) {
              const recToStop = activeInterviewRecognition;
              voiceBtn.textContent = 'Stopping...';
              try {
                recToStop.stop();
              } catch (e) {
                stopInterviewVoice(true);
              }
              return;
            }

            const rec = new SpeechRec();
            rec.lang = 'en-IN';
            rec.continuous = true;
            rec.interimResults = true;
            rec.maxAlternatives = 1;

            sessionBaseText = ansInput.value.trim();
            finalTranscript = '';
            lastFinalSegment = '';
            lastProcessedIndex = -1;
            lastInterim = '';

            activeInterviewRecognition = rec;
            voiceBtn.textContent = '⏹ Stop Voice';
            voiceBtn.setAttribute('aria-pressed', 'true');

            rec.onresult = function (evt) {
              if (activeInterviewRecognition !== rec) return;
              let interimTranscript = '';
              const startIdx = Math.max(evt.resultIndex || 0, lastProcessedIndex + 1);

              for (let i = startIdx; i < evt.results.length; i += 1) {
                const res = evt.results[i];
                const raw = (res && res[0] && res[0].transcript ? res[0].transcript : '').trim();
                if (!raw) {
                  if (res && res.isFinal) lastProcessedIndex = i;
                  continue;
                }

                if (res.isFinal) {
                  lastProcessedIndex = i;
                  const lowerRaw = raw.toLowerCase();
                  const lowerPrev = lastFinalSegment.toLowerCase();
                  let addition = raw;
                  if (lowerPrev && lowerRaw === lowerPrev) {
                    addition = '';
                  } else if (lowerPrev && lowerRaw.startsWith(lowerPrev) && raw.length > lastFinalSegment.length) {
                    addition = raw.slice(lastFinalSegment.length).trim();
                  }
                  if (addition) {
                    finalTranscript = finalTranscript ? finalTranscript + ' ' + addition : addition;
                    lastFinalSegment = raw;
                  }
                } else {
                  interimTranscript = interimTranscript ? interimTranscript + ' ' + raw : raw;
                }
              }

              lastInterim = interimTranscript;
              ansInput.value = [sessionBaseText, finalTranscript, interimTranscript]
                .filter(Boolean)
                .join(' ');
            };

            rec.onerror = function (evt) {
              if (activeInterviewRecognition !== rec) return;
              const code = evt && evt.error;
              if (code === 'not-allowed' || code === 'service-not-allowed') {
                showToast('Microphone permission denied. Please allow mic access in your browser.');
              } else if (code === 'audio-capture') {
                showToast('No microphone detected.');
              } else if (code === 'no-speech') {
                showToast('No speech detected. Try speaking closer to the mic.');
              } else if (code && code !== 'aborted') {
                showToast('Voice dictation error: ' + code);
              }
            };

            rec.onend = function () {
              if (activeInterviewRecognition === rec) {
                activeInterviewRecognition = null;
                ansInput.value = [sessionBaseText, finalTranscript, lastInterim]
                  .filter(Boolean)
                  .join(' ');
              }
              resetVoiceButton();
            };

            try {
              rec.start();
            } catch (e) {
              activeInterviewRecognition = null;
              resetVoiceButton();
              showToast('Could not start voice dictation. Please try again.');
            }
          });
        }

        function recordAndAdvance(isSkip) {
          stopInterviewVoice(true);
          const spent = Math.max(1, Math.round((Date.now() - questionStartedAt) / 1000));
          answers.push({
            questionId: q.id,
            userAnswer: isSkip ? 'skipped' : ((ansInput && ansInput.value.trim()) || 'skipped'),
            timeSpentSeconds: spent
          });
          idx += 1;
          renderQuestion();
        }

        if (nextBtn) nextBtn.addEventListener('click', function () { recordAndAdvance(false); });
        if (skipBtn) skipBtn.addEventListener('click', function () { recordAndAdvance(true); });
      }

      async function submitInterview() {
        stopInterviewVoice(true);
        if (interviewTimerId) {
          clearInterval(interviewTimerId);
          interviewTimerId = null;
        }
        bodyEl.innerHTML = '<div class="font-mono text-ink-muted" style="font-size:12px;">Evaluating responses across 4 pillars...</div>';
        try {
          const report = await apiJson('/api/interview', {
            method: 'POST',
            body: JSON.stringify({
              sessionId: state.sessionId,
              roleId: data.roleId || roleId,
              answers: answers,
              appendChat: true
            })
          });
          await refreshState();

          const strengthsHtml = (report.strengths || [])
            .map(function (s) {
              return '<li style="display:flex; gap:0.45rem;"><span class="text-pass" style="font-weight:700;">✓</span><span>' + escapeHtml(s) + '</span></li>';
            })
            .join('');
          const improvementsHtml = (report.improvements || [])
            .map(function (imp) {
              return '<li style="display:flex; gap:0.45rem;"><span class="text-warn" style="font-weight:700;">→</span><span>' + escapeHtml(imp) + '</span></li>';
            })
            .join('');

          bodyEl.innerHTML =
            '<div style="display:flex; flex-direction:column; gap:1rem;">' +
            '<div style="border-radius:12px; background:var(--manifesto-bg); border:1px solid var(--manifesto-border); padding:1.25rem; text-align:center; color:#F4EFEA;">' +
            '<span class="font-mono" style="font-size:11px; letter-spacing:0.1em; text-transform:uppercase; opacity:0.75;">Overall Interview Score</span>' +
            '<div class="font-mono tabular-nums" style="font-size:2.3rem; font-weight:700; margin:0.25rem 0;">' + escapeHtml(report.overallScore) + ' <span style="font-size:1rem; opacity:0.7; font-weight:400;">/ 10</span></div>' +
            '<div style="font-size:12px; opacity:0.82;">Solid fresher baseline for technical placement rounds.</div>' +
            '</div>' +
            '<div class="cp-grid-4">' +
            '<div class="cp-subcard" style="text-align:center;"><div class="font-mono text-brand-ink tabular-nums" style="font-size:1.1rem; font-weight:700;">' + escapeHtml(report.contentAccuracyScore) + '/10</div><div class="font-mono text-ink-subtle" style="font-size:10px; margin-top:0.15rem;">ACCURACY</div></div>' +
            '<div class="cp-subcard" style="text-align:center;"><div class="font-mono text-brand-ink tabular-nums" style="font-size:1.1rem; font-weight:700;">' + escapeHtml(report.clarityScore) + '/10</div><div class="font-mono text-ink-subtle" style="font-size:10px; margin-top:0.15rem;">CLARITY</div></div>' +
            '<div class="cp-subcard" style="text-align:center;"><div class="font-mono text-brand-ink tabular-nums" style="font-size:1.1rem; font-weight:700;">' + escapeHtml(report.confidenceScore) + '/10</div><div class="font-mono text-ink-subtle" style="font-size:10px; margin-top:0.15rem;">CONFIDENCE</div></div>' +
            '<div class="cp-subcard" style="text-align:center;"><div class="font-mono text-brand-ink tabular-nums" style="font-size:1.1rem; font-weight:700;">' + escapeHtml(report.communicationScore) + '/10</div><div class="font-mono text-ink-subtle" style="font-size:10px; margin-top:0.15rem;">COMM</div></div>' +
            '</div>' +
            '<div style="display:flex; flex-direction:column; gap:0.35rem;">' +
            '<div class="font-mono text-pass" style="font-size:11px; font-weight:600; text-transform:uppercase;">Top 3 Strengths</div>' +
            '<ul style="list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:0.3rem; font-size:12px;" class="text-ink-muted">' + strengthsHtml + '</ul>' +
            '</div>' +
            '<div style="display:flex; flex-direction:column; gap:0.35rem;">' +
            '<div class="font-mono text-warn" style="font-size:11px; font-weight:600; text-transform:uppercase;">Areas to Polish</div>' +
            '<ul style="list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:0.3rem; font-size:12px;" class="text-ink-muted">' + improvementsHtml + '</ul>' +
            '</div>' +
            '<div class="cp-subcard"><span class="font-mono text-ink-subtle" style="font-size:10px; font-weight:600; text-transform:uppercase;">Model Answer Example</span>' +
            '<p class="font-display" style="font-size:13px; font-style:italic; margin-top:0.35rem;">"' + escapeHtml(report.idealAnswerForWeakest || '') + '"</p></div>' +
            '<button type="button" class="cp-pill-brand" data-close-dialog="interview-dialog" style="width:100%;">Done &amp; Save to My Space</button>' +
            '</div>';
        } catch (err) {
          bodyEl.innerHTML = '<div class="cp-badge cp-badge-fix">' + escapeHtml(err.message) + '</div>';
        }
      }

      renderQuestion();
    } catch (err) {
      bodyEl.innerHTML = '<div class="cp-badge cp-badge-fix">' + escapeHtml(err.message) + '</div>';
    }
  }

  /* ------------------------------------------------------------------------
     Registration / Auth Modal
     ------------------------------------------------------------------------ */
  function initAuthModal() {
    const tabs = document.querySelectorAll('[data-auth-tab]');
    const panes = {
      phone: document.getElementById('auth-pane-phone'),
      google: document.getElementById('auth-pane-google'),
      magic_link: document.getElementById('auth-pane-magic')
    };
    const errBox = document.getElementById('reg-error');

    function showErr(msg) {
      if (!errBox) return;
      if (!msg) {
        errBox.classList.add('hidden');
        errBox.textContent = '';
      } else {
        errBox.textContent = msg;
        errBox.classList.remove('hidden');
      }
    }

    tabs.forEach(function (btn) {
      btn.addEventListener('click', function () {
        const target = btn.getAttribute('data-auth-tab');
        tabs.forEach(function (b) {
          b.classList.toggle('active', b.getAttribute('data-auth-tab') === target);
        });
        Object.keys(panes).forEach(function (k) {
          if (panes[k]) panes[k].classList.toggle('hidden', k !== target);
        });
        showErr('');
      });
    });

    const otpSendForm = document.getElementById('phone-otp-send-form');
    const otpVerifyForm = document.getElementById('phone-otp-verify-form');
    const phoneInput = document.getElementById('reg-phone-input');
    const otpInput = document.getElementById('reg-otp-input');
    const changeNumBtn = document.getElementById('otp-change-number-btn');

    if (otpSendForm && otpVerifyForm) {
      otpSendForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        showErr('');
        try {
          await apiJson('/api/auth/phone/initiate', {
            method: 'POST',
            body: JSON.stringify({ phone: phoneInput.value.trim() })
          });
          otpSendForm.classList.add('hidden');
          otpVerifyForm.classList.remove('hidden');
          if (otpInput) {
            otpInput.value = '7890';
            otpInput.focus();
          }
        } catch (err) {
          showErr(err.message);
        }
      });

      if (changeNumBtn) {
        changeNumBtn.addEventListener('click', function () {
          otpVerifyForm.classList.add('hidden');
          otpSendForm.classList.remove('hidden');
        });
      }

      otpVerifyForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        showErr('');
        try {
          await apiJson('/api/auth/phone/verify', {
            method: 'POST',
            body: JSON.stringify({
              phone: phoneInput.value.trim(),
              otp: otpInput.value.trim()
            })
          });
          await onAuthComplete();
        } catch (err) {
          showErr(err.message);
        }
      });
    }

    const googleBtn = document.getElementById('google-oauth-btn');
    if (googleBtn) {
      googleBtn.addEventListener('click', async function () {
        showErr('');
        try {
          await apiJson('/api/auth/google', { method: 'POST', body: JSON.stringify({}) });
          await onAuthComplete();
        } catch (err) {
          showErr(err.message);
        }
      });
    }

    const magicForm = document.getElementById('magic-link-send-form');
    const magicEmailInput = document.getElementById('reg-email-input');
    const magicVerifyBox = document.getElementById('magic-link-verify-box');
    const magicMsgEl = document.getElementById('magic-link-msg');
    const magicVerifyBtn = document.getElementById('magic-link-verify-btn');

    if (magicForm) {
      magicForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        showErr('');
        try {
          magicLinkEmail = magicEmailInput.value.trim();
          const res = await apiJson('/api/auth/magic-link/initiate', {
            method: 'POST',
            body: JSON.stringify({ email: magicLinkEmail })
          });
          magicLinkToken = res.demoToken || res.token || 'demo-magic-token';
          if (magicMsgEl && res.message) magicMsgEl.textContent = res.message;
          if (magicVerifyBox) magicVerifyBox.classList.remove('hidden');
        } catch (err) {
          showErr(err.message);
        }
      });
    }

    if (magicVerifyBtn) {
      magicVerifyBtn.addEventListener('click', async function () {
        showErr('');
        try {
          await apiJson('/api/auth/magic-link/verify', {
            method: 'POST',
            body: JSON.stringify({ email: magicLinkEmail, token: magicLinkToken })
          });
          await onAuthComplete();
        } catch (err) {
          showErr(err.message);
        }
      });
    }

    const demoBtn = document.getElementById('instant-demo-verify-btn');
    if (demoBtn) {
      demoBtn.addEventListener('click', async function () {
        showErr('');
        try {
          await apiJson('/api/auth/phone/initiate', {
            method: 'POST',
            body: JSON.stringify({ phone: '+91 98765 43210' })
          });
          await apiJson('/api/auth/phone/verify', {
            method: 'POST',
            body: JSON.stringify({ phone: '+91 98765 43210', otp: '7890', name: 'Demo Student Pilot' })
          });
          await onAuthComplete();
        } catch (err) {
          showErr(err.message);
        }
      });
    }

    async function onAuthComplete() {
      closeDialog('reg-dialog');
      await refreshState();
      showToast('Progress saved & full features unlocked!');
      const page = document.body.getAttribute('data-page');
      if (page === 'dashboard' || page === 'admin') {
        window.location.reload();
      }
    }
  }

  /* ------------------------------------------------------------------------
     Gemini Settings Modal
     ------------------------------------------------------------------------ */
  function updateGeminiModalStatus() {
    const statusEl = document.getElementById('gemini-current-status');
    const modelSel = document.getElementById('gemini-model-select');
    const g = state.geminiStatus || {};
    if (statusEl) {
      statusEl.textContent = g.configured
        ? 'Status: Active (' + (g.source || 'env') + ' · ' + (g.model || 'gemini-3.5-flash-lite') + ')'
        : 'Status: Mock Fallback (Zero-Key Mode)';
      statusEl.className = g.configured
        ? 'cp-badge cp-badge-pass font-mono'
        : 'cp-badge font-mono';
    }
    if (modelSel && g.model) {
      const optExists = Array.from(modelSel.options).some(function (o) {
        return o.value === g.model;
      });
      if (optExists) modelSel.value = g.model;
    }
  }

  function initGeminiModal() {
    const form = document.getElementById('gemini-settings-form');
    const keyInput = document.getElementById('gemini-key-input');
    const modelSel = document.getElementById('gemini-model-select');
    const feedback = document.getElementById('gemini-modal-feedback');
    const clearBtn = document.getElementById('gemini-clear-btn');

    function setFeedback(msg, isOk) {
      if (!feedback) return;
      feedback.textContent = msg;
      feedback.className = 'cp-badge ' + (isOk ? 'cp-badge-pass' : 'cp-badge-fix');
    }

    if (form) {
      form.addEventListener('submit', async function (e) {
        e.preventDefault();
        const saveBtn = document.getElementById('gemini-save-btn');
        if (saveBtn) saveBtn.disabled = true;
        try {
          const res = await apiJson('/api/settings/gemini', {
            method: 'POST',
            body: JSON.stringify({
              apiKey: keyInput ? keyInput.value.trim() : '',
              model: modelSel ? modelSel.value : 'gemini-3.5-flash-lite'
            })
          });
          if (keyInput) keyInput.value = '';
          setFeedback(res.message || 'Gemini key verified and saved.', true);
          await refreshState();
        } catch (err) {
          setFeedback(err.message, false);
        } finally {
          if (saveBtn) saveBtn.disabled = false;
        }
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener('click', async function () {
        try {
          await apiJson('/api/settings/gemini', { method: 'DELETE' });
          setFeedback('Saved Gemini key cleared.', true);
          await refreshState();
        } catch (err) {
          setFeedback(err.message, false);
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     Dashboard Page Controls
     ------------------------------------------------------------------------ */
  function initDashboardPage() {
    const tabBtns = document.querySelectorAll('[data-dash-tab]');
    const panes = {
      overview: document.getElementById('dash-pane-overview'),
      resume: document.getElementById('dash-pane-resume'),
      roadmap: document.getElementById('dash-pane-roadmap'),
      jobs: document.getElementById('dash-pane-jobs'),
      interviews: document.getElementById('dash-pane-interviews'),
      privacy: document.getElementById('dash-pane-privacy')
    };

    function switchTab(tabName) {
      if (!panes[tabName]) tabName = 'overview';
      tabBtns.forEach(function (b) {
        b.classList.toggle('active', b.getAttribute('data-dash-tab') === tabName);
      });
      Object.keys(panes).forEach(function (k) {
        if (panes[k]) panes[k].classList.toggle('hidden', k !== tabName);
      });
    }

    tabBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        switchTab(btn.getAttribute('data-dash-tab'));
      });
    });

    const params = new URLSearchParams(window.location.search);
    const initialTab = params.get('tab');
    if (initialTab && panes[initialTab]) {
      switchTab(initialTab);
    }

    document.querySelectorAll('.dash-toggle-fixes').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const target = document.getElementById(btn.getAttribute('data-target'));
        if (target) target.classList.toggle('hidden');
      });
    });

    document.querySelectorAll('.dash-task-checkbox').forEach(function (cb) {
      cb.addEventListener('change', async function () {
        const weekNumber = Number(cb.getAttribute('data-week'));
        const taskId = cb.getAttribute('data-task');
        const labelSpan = cb.nextElementSibling;
        if (labelSpan) {
          labelSpan.style.textDecoration = cb.checked ? 'line-through' : '';
          labelSpan.style.opacity = cb.checked ? '0.6' : '1';
        }
        try {
          await apiJson('/api/roadmap/toggle-task', {
            method: 'POST',
            body: JSON.stringify({ weekNumber: weekNumber, taskId: taskId })
          });
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    ['dash-start-interview-btn', 'dash-empty-interview-btn'].forEach(function (id) {
      const btn = document.getElementById(id);
      if (btn) {
        btn.addEventListener('click', function () {
          openDialog('interview-dialog');
          startMockInterview();
        });
      }
    });

    const cData = document.getElementById('consent-data-processing');
    const cWa = document.getElementById('consent-whatsapp');
    const cModel = document.getElementById('consent-model-training');
    [cData, cWa, cModel].forEach(function (el) {
      if (!el) return;
      el.addEventListener('change', async function () {
        try {
          await apiJson('/api/dashboard/consent', {
            method: 'POST',
            body: JSON.stringify({
              dataProcessing: cData ? cData.checked : true,
              whatsappUpdates: cWa ? cWa.checked : false,
              modelTraining: cModel ? cModel.checked : false
            })
          });
          showToast('Consent preferences saved');
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    const deleteBtn = document.getElementById('dpdp-delete-btn');
    const statusMsg = document.getElementById('dpdp-status-msg');
    if (deleteBtn) {
      deleteBtn.addEventListener('click', async function () {
        try {
          const res = await apiJson('/api/dashboard/delete', { method: 'POST' });
          if (statusMsg) statusMsg.textContent = res.message || 'Deletion request queued.';
          showToast('Deletion request recorded');
        } catch (err) {
          showToast(err.message);
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     Admin Page Controls
     ------------------------------------------------------------------------ */
  function initAdminPage() {
    const tabBtns = document.querySelectorAll('[data-admin-tab]');
    const panes = {
      funnel: document.getElementById('admin-pane-funnel'),
      flags: document.getElementById('admin-pane-flags'),
      resources: document.getElementById('admin-pane-resources'),
      audit: document.getElementById('admin-pane-audit')
    };

    tabBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        const target = btn.getAttribute('data-admin-tab');
        tabBtns.forEach(function (b) {
          b.classList.toggle('active', b.getAttribute('data-admin-tab') === target);
        });
        Object.keys(panes).forEach(function (k) {
          if (panes[k]) panes[k].classList.toggle('hidden', k !== target);
        });
      });
    });

    document.querySelectorAll('.admin-flag-toggle').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        const key = btn.getAttribute('data-flag');
        const current = btn.getAttribute('data-val') === 'true';
        const nextVal = !current;
        try {
          await apiJson('/api/admin/flags', {
            method: 'POST',
            body: JSON.stringify({ key: key, value: nextVal })
          });
          btn.setAttribute('data-val', nextVal ? 'true' : 'false');
          btn.className = 'admin-flag-toggle ' + (nextVal ? 'cp-pill-brand cp-btn-sm' : 'cp-pill-outline cp-btn-sm');
          const labelSpan = btn.querySelector('span');
          if (labelSpan) labelSpan.textContent = nextVal ? 'Enabled' : 'Disabled';
          showToast('Flag updated');
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  /* ------------------------------------------------------------------------
     Global Bootstrap
     ------------------------------------------------------------------------ */
  document.addEventListener('DOMContentLoaded', function () {
    initThemeSwitcher();
    initResumeModal();
    initAuthModal();
    initGeminiModal();

    document.addEventListener('click', function (e) {
      const regTrigger = e.target.closest('[data-open-reg]');
      if (regTrigger) {
        openDialog('reg-dialog');
        return;
      }
      const logoutTrigger = e.target.closest('[data-logout-btn]');
      if (logoutTrigger) {
        logoutTrigger.disabled = true;
        apiJson('/api/auth/logout', { method: 'POST' })
          .then(function () {
            showToast('Logged out successfully.');
            if (window.location.pathname === '/dashboard' || window.location.pathname === '/admin') {
              window.location.href = '/';
              return;
            }
            return refreshState();
          })
          .catch(function (err) {
            showToast(err && err.message ? err.message : 'Logout failed.');
          })
          .finally(function () {
            if (logoutTrigger) logoutTrigger.disabled = false;
          });
        return;
      }
      const closeTrigger = e.target.closest('[data-close-dialog]');
      if (closeTrigger) {
        closeDialog(closeTrigger.getAttribute('data-close-dialog'));
        return;
      }
      const intentTrigger = e.target.closest('[data-launch-intent]');
      if (intentTrigger) {
        triggerLaunchIntent(intentTrigger.getAttribute('data-launch-intent'));
        return;
      }
      const copyTrigger = e.target.closest('[data-copy-training-email]');
      if (copyTrigger) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText('training@careerpilot.ai').then(function () {
            showToast('Copied training@careerpilot.ai');
          });
        } else {
          showToast('training@careerpilot.ai');
        }
      }
    });

    document.querySelectorAll('dialog.cp-dialog').forEach(function (dlg) {
      dlg.addEventListener('click', function (e) {
        if (e.target === dlg) closeDialog(dlg.id);
      });
      if (dlg.id === 'interview-dialog') {
        dlg.addEventListener('close', function () {
          stopInterviewVoice(true);
          if (interviewTimerId) {
            clearInterval(interviewTimerId);
            interviewTimerId = null;
          }
        });
      }
    });

    const launcher = document.getElementById('floating-widget-launcher');
    const drawer = document.getElementById('floating-widget-drawer');
    const closeBtn = document.getElementById('floating-widget-close');
    const floatingRoot = document.getElementById('floating-chat-root');

    if (launcher && drawer && floatingRoot) {
      launcher.addEventListener('click', function () {
        drawer.classList.remove('hidden');
        launcher.classList.add('hidden');
        mountChat(floatingRoot);
        if (!widgetOpenedLogged) {
          widgetOpenedLogged = true;
          logAnalytics('chat_widget_opened');
        }
      });
    }
    if (closeBtn && drawer) {
      closeBtn.addEventListener('click', function () {
        drawer.classList.add('hidden');
        if (launcher) launcher.classList.remove('hidden');
      });
    }

    const fullChatRoot = document.getElementById('full-chat-root');
    if (fullChatRoot) {
      mountChat(fullChatRoot).then(function () {
        const params = new URLSearchParams(window.location.search);
        const intent = params.get('intent');
        if (intent) {
          triggerLaunchIntent(intent);
        }
      });
    }

    const page = document.body.getAttribute('data-page');
    if (page === 'dashboard') initDashboardPage();
    if (page === 'admin') initAdminPage();
  });
})();
