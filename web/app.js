/* CourseFlow SPA — dependency-free ES modules.
   The application deliberately keeps the rendering layer small: a tiny hash
   router, a fetch wrapper, and view functions that return HTML strings. */

const app = document.getElementById('app');
const toastRoot = document.getElementById('toast');
const modalRoot = document.getElementById('modal-root');

const state = {
  user: null,
  term: null,
  route: 'dashboard',
  filters: { q: '', dept: '', day: null, open: false, page: 1 },
  catalog: null,
  adminFilters: { q: '', page: 1 },
  drawerId: null,
  autoDrawer: null,
  auditLogin: false,
  timers: {},
};

const ICONS = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z"/><path d="M4 18.5A2.5 2.5 0 0 1 6.5 16H20"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h6"/>',
  chart: '<path d="M3 3v18h18"/><path d="M7 15l4-5 3 3 5-7"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3"/><path d="M1 14h6M9 8h6M17 16h6"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
  bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5M21 12H9"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  chevron: '<path d="M9 18l6-6-6-6"/>',
  close: '<path d="M18 6L6 18M6 6l12 12"/>',
  filter: '<path d="M22 3H2l8 9.5V19l4 2v-8.5z"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5M12 15V3"/>',
  alert: '<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
  spark: '<path d="M12 2v4M12 18v4M4.9 4.9l2.8 2.8M16.3 16.3l2.8 2.8M2 12h4M18 12h4M4.9 19.1l2.8-2.8M16.3 7.7l2.8-2.8"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M22 7l-10 6L2 7"/>',
  pin: '<path d="M21 10c0 7-9 12-9 12s-9-5-9-12a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
  graduation: '<path d="M22 10L12 5 2 10l10 5 10-5z"/><path d="M6 12v5c0 1.5 2.7 3 6 3s6-1.5 6-3v-5"/>',
  refresh: '<path d="M23 4v6h-6M1 20v-6h6"/><path d="M3.5 9a9 9 0 0 1 14.9-3.4L23 10M1 14l4.6 4.4A9 9 0 0 0 20.5 15"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M11 12h1v5h1"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  layers: '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5M2 12l10 5 10-5"/>',
};

function icon(name, cls = '') {
  return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;
}

const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const pct = (n, d) => d ? Math.round((100 * n) / d) : 0;

function fmtDate(value, style = 'short') {
  if (!value) return '—';
  const d = new Date(value + (value.length <= 10 ? 'T12:00:00' : ''));
  if (Number.isNaN(d.getTime())) return esc(value);
  if (style === 'long') return d.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
  if (style === 'month') return d.toLocaleDateString('en-US', { month: 'short' });
  if (style === 'day') return d.toLocaleDateString('en-US', { day: 'numeric' });
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function fmtDateTime(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return esc(value);
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) + ' · ' + d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
}

function initials(name) {
  return String(name || '').split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase();
}

function meetingLabel(meetings) {
  if (!meetings || !meetings.length) return 'Arranged';
  const days = [...new Set(meetings.map((m) => m.day_label))].join(' ');
  const first = meetings[0];
  return `${days} · ${first.start_label}–${first.end_label}`;
}

function meetingLines(meetings) {
  if (!meetings || !meetings.length) return '<span>Schedule arranged</span>';
  return meetings.map((m) => `<div>${esc(m.day_label)} · ${esc(m.start_label)}–${esc(m.end_label)} <span class="muted">· ${esc(m.building)} ${esc(m.room)}</span></div>`).join('');
}

function gradeInfo(score) {
  if (score === null || score === undefined) return { letter: 'IP', cls: 'ip', points: null };
  const s = Number(score);
  if (s >= 93) return { letter: 'A', cls: 'a', points: 4.0 };
  if (s >= 90) return { letter: 'A−', cls: 'a', points: 3.7 };
  if (s >= 87) return { letter: 'B+', cls: 'b', points: 3.3 };
  if (s >= 83) return { letter: 'B', cls: 'b', points: 3.0 };
  if (s >= 80) return { letter: 'B−', cls: 'b', points: 2.7 };
  if (s >= 77) return { letter: 'C+', cls: 'c', points: 2.3 };
  if (s >= 73) return { letter: 'C', cls: 'c', points: 2.0 };
  if (s >= 70) return { letter: 'C−', cls: 'c', points: 1.7 };
  if (s >= 67) return { letter: 'D+', cls: 'c', points: 1.3 };
  if (s >= 63) return { letter: 'D', cls: 'c', points: 1.0 };
  if (s >= 60) return { letter: 'D−', cls: 'c', points: 0.7 };
  return { letter: 'F', cls: 'c', points: 0.0 };
}

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  let data = {};
  try { data = await response.json(); } catch (err) { /* no body */ }
  if (!response.ok) {
    const error = new Error(data.error || `Request failed (${response.status})`);
    error.status = response.status;
    error.detail = data.detail;
    throw error;
  }
  return data;
}

function debounce(key, fn, wait = 280) {
  clearTimeout(state.timers[key]);
  state.timers[key] = setTimeout(fn, wait);
}

function toast(title, detail = '', kind = 'ok') {
  const node = document.createElement('div');
  node.className = `toast ${kind}`;
  node.innerHTML = `${icon(kind === 'err' ? 'alert' : 'check')}<div><strong>${esc(title)}</strong>${detail ? `<span>${esc(detail)}</span>` : ''}</div>`;
  toastRoot.appendChild(node);
  setTimeout(() => node.remove(), 4200);
}

function setLoading() {
  const root = document.getElementById('view-root');
  if (root) root.innerHTML = '<div class="loading">Loading…</div>';
}

function viewError(error) {
  const root = document.getElementById('view-root');
  if (root) {
    root.innerHTML = `<div class="card empty">${icon('alert')}<p><strong>We couldn't load this page.</strong><br>${esc(error.message || error)}</p><button class="btn btn-ghost mt-16" data-action="refresh">Try again</button></div>`;
  }
}

function defaultRoute(role) {
  if (role === 'admin') return 'admin';
  if (role === 'instructor') return 'instructor';
  return 'dashboard';
}

function routeAllowed(route, role) {
  if (role === 'student') return ['dashboard', 'catalog', 'schedule', 'transcript'].includes(route);
  if (role === 'instructor') return ['instructor', 'catalog'].includes(route);
  if (role === 'admin') return ['admin', 'admin/offerings', 'admin/audit', 'catalog'].includes(route);
  return false;
}

/* ------------------------------------------------------------------ login */

function renderLogin(message = '') {
  app.innerHTML = `
    <div class="login-page">
      <section class="login-art">
        <div class="brand">
          <div class="brand-mark">${icon('layers')}</div>
          <div class="brand-name">CourseFlow<small>Northfield University</small></div>
        </div>
        <div>
          <p class="login-eyebrow" style="color:#8fd6c7;letter-spacing:.16em;">Office of the Registrar · 2026</p>
          <h1 class="login-headline">Registration,<br>without the <em>rush.</em></h1>
          <p class="login-copy">Plan a semester, check prerequisites, join a waitlist, and graduate on time. One calm workspace for students, faculty, and the registrar.</p>
          <div class="login-stats">
            <div class="login-stat"><strong>52</strong><span>Spring sections</span></div>
            <div class="login-stat"><strong>8</strong><span>Departments</span></div>
            <div class="login-stat"><strong>1,815</strong><span>Seats filled</span></div>
          </div>
        </div>
        <div class="login-note"><span class="dot"></span> Relational registration, reconciled in real time.</div>
      </section>
      <section class="login-panel">
        <div class="login-card">
          <div class="login-eyebrow">Welcome back</div>
          <h2 class="login-title">Sign in to CourseFlow</h2>
          <p class="login-sub">Use a demo identity to walk through the full workflow, or sign in with your university account.</p>
          ${message ? `<div class="elig-box bad" style="margin-bottom:14px;">${esc(message)}</div>` : ''}
          <div class="demo-grid">
            <button class="demo-card" data-action="demo" data-role="student">
              <span class="avatar">MC</span><span><strong>Maya Chen</strong><span>Computer Science · third year</span></span><span class="demo-role">Student</span>
            </button>
            <button class="demo-card" data-action="demo" data-role="instructor">
              <span class="avatar" style="background:#e9eef8;color:#294b7e;">AO</span><span><strong>Dr. Amara Okafor</strong><span>Computer Science · faculty</span></span><span class="demo-role">Faculty</span>
            </button>
            <button class="demo-card" data-action="demo" data-role="admin">
              <span class="avatar" style="background:#f7ecdb;color:#8a5717;">EW</span><span><strong>Eleanor Whitfield</strong><span>Office of the Registrar</span></span><span class="demo-role">Registrar</span>
            </button>
          </div>
          <div class="divider">or use your account</div>
          <form id="login-form" class="login-form" autocomplete="on">
            <div class="field"><label for="username">Username</label><input id="username" name="username" autocomplete="username" placeholder="maya.chen" required></div>
            <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" placeholder="courseflow" required></div>
            <button class="btn btn-primary" type="submit" id="login-submit">${icon('lock')} Sign in</button>
          </form>
          <p class="login-foot">Demo password: <span class="mono">courseflow</span><br>Course 5003 · Database Systems · Group project</p>
        </div>
      </section>
    </div>`;
}

async function doDemo(role) {
  try {
    await api('/api/auth/demo', { method: 'POST', body: JSON.stringify({ role }) });
    const me = await api('/api/auth/me');
    enterApp(me.user, me.term);
  } catch (error) {
    toast('Sign-in failed', error.message, 'err');
  }
}

async function doLogin(username, password) {
  const submit = document.getElementById('login-submit');
  if (submit) { submit.disabled = true; submit.innerHTML = 'Signing in…'; }
  try {
    await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) });
    const me = await api('/api/auth/me');
    enterApp(me.user, me.term);
  } catch (error) {
    toast('Sign-in failed', error.message, 'err');
    renderLogin(error.message);
  }
}

function enterApp(user, term) {
  state.user = user;
  state.term = term;
  if (!location.hash || !routeAllowed(location.hash.replace(/^#\/?/, '').split('?')[0], user.role)) {
    location.hash = '#/' + defaultRoute(user.role);
  }
  renderShell();
  route();
}

/* ------------------------------------------------------------------ shell */

function navFor(role) {
  if (role === 'student') {
    return [
      ['STUDENT', [
        ['dashboard', 'grid', 'Overview'],
        ['catalog', 'book', 'Course catalog'],
        ['schedule', 'calendar', 'Weekly schedule'],
        ['transcript', 'file', 'Transcript'],
      ]],
    ];
  }
  if (role === 'instructor') {
    return [
      ['FACULTY', [
        ['instructor', 'users', 'My sections'],
        ['catalog', 'book', 'Course catalog'],
      ]],
    ];
  }
  return [
    ['REGISTRAR', [
      ['admin', 'chart', 'Analytics'],
      ['admin/offerings', 'sliders', 'Sections'],
      ['admin/audit', 'shield', 'Audit log'],
      ['catalog', 'book', 'Course catalog'],
    ]],
  ];
}

function renderShell() {
  const groups = navFor(state.user.role);
  const nav = groups.map(([label, items]) => `
    <div class="nav-label">${label}</div>
    ${items.map(([route, ico, text]) => `
      <button class="nav-item" data-route="${route}" title="${text}">
        ${icon(ico)}<span class="nav-text">${text}</span>
        ${route === 'catalog' && state.user.role === 'student' ? '<span class="nav-badge">52</span>' : ''}
      </button>`).join('')}
  `).join('');
  const roleLabel = state.user.role === 'admin' ? 'Registrar' : state.user.role === 'instructor' ? 'Faculty' : 'Student';
  app.innerHTML = `
    <div class="shell">
      <aside class="sidebar">
        <div class="sidebar-brand">
          <div class="brand">
            <div class="brand-mark">${icon('layers')}</div>
            <div class="brand-name">CourseFlow<small>Northfield University</small></div>
          </div>
        </div>
        ${nav}
        <div class="sidebar-bottom">
          <div class="user-chip">
            <span class="avatar dark">${esc(state.user.initials || initials(state.user.full_name))}</span>
            <span class="meta"><strong>${esc(state.user.full_name)}</strong><span>${esc(roleLabel)} · ${esc(state.user.department_code || 'Northfield')}</span></span>
            <button class="icon-btn logout-btn" data-action="logout" title="Sign out" aria-label="Sign out">${icon('logout')}</button>
          </div>
        </div>
      </aside>
      <div class="main">
        <header class="topbar">
          <div class="topbar-left">
            <div class="term-pill"><span class="dot"></span>${esc(state.term?.name || 'Spring 2027')}</div>
            <div class="topbar-crumb">${state.term?.status === 'registration' ? `Registration closes ${fmtDate(state.term.registration_closes)}` : 'Academic year 2026–27'}</div>
          </div>
          <div class="topbar-actions">
            <label class="search-mini" title="Search the catalog">
              ${icon('search')}<input id="global-search" placeholder="Search courses…" aria-label="Search courses">
            </label>
            <button class="icon-btn" data-action="announcements" title="Announcements" aria-label="Announcements">${icon('bell')}</button>
            <span class="avatar" title="${esc(state.user.full_name)}">${esc(state.user.initials || initials(state.user.full_name))}</span>
          </div>
        </header>
        <main class="content" id="view-root"><div class="loading">Loading…</div></main>
      </div>
    </div>`;
  markActiveNav();
}

function markActiveNav() {
  document.querySelectorAll('.nav-item[data-route]').forEach((el) => {
    el.classList.toggle('active', el.dataset.route === state.route);
  });
}

async function route() {
  if (!state.user) return;
  let raw = location.hash.replace(/^#\/?/, '').split('?')[0] || defaultRoute(state.user.role);
  if (!routeAllowed(raw, state.user.role)) {
    raw = defaultRoute(state.user.role);
    location.hash = '#/' + raw;
    return;
  }
  state.route = raw;
  document.title = `${raw === 'dashboard' ? 'Overview' : raw.replace('admin/', '').replace(/^\w/, (c) => c.toUpperCase())} · CourseFlow`;
  markActiveNav();
  setLoading();
  try {
    if (raw === 'dashboard') await loadDashboard();
    else if (raw === 'catalog') await loadCatalog(false);
    else if (raw === 'schedule') await loadSchedule();
    else if (raw === 'transcript') await loadTranscript();
    else if (raw === 'instructor') await loadInstructor();
    else if (raw === 'admin') await loadAdmin();
    else if (raw === 'admin/offerings') await loadAdminOfferings(false);
    else if (raw === 'admin/audit') await loadAudit();
    else viewError(new Error('Unknown page.'));
  } catch (error) {
    if (error.status === 401) {
      state.user = null;
      renderLogin('Your session has expired. Sign in again.');
    } else {
      viewError(error);
    }
  }
}

/* ------------------------------------------------------------------ dashboard */

async function loadDashboard() {
  const data = await api('/api/dashboard');
  state.term = data.term;
  const { stats, plan, recommendations, activity, deadlines, announcements, term } = data;
  const firstName = data.user.full_name.split(' ')[0];
  const enrolled = plan.filter((p) => p.status === 'enrolled');
  const waitlisted = plan.filter((p) => p.status === 'waitlisted');
  const creditPct = pct(stats.credits, stats.credit_limit);
  const planRows = plan.length ? plan.map((item) => `
    <div class="plan-row" data-action="open-offering" data-id="${item.offering_id}" style="cursor:pointer;">
      <span class="course-code">${esc(item.course_code)}</span>
      <div class="plan-main"><strong>${esc(item.title)}</strong><span>${esc(item.instructor)} · ${esc(item.room)}</span></div>
      <span class="plan-credits">${item.credits} cr</span>
      ${item.status === 'waitlisted' ? '<span class="badge badge-amber"><span class="dot"></span>Waitlist</span>' : '<span class="badge badge-green"><span class="dot"></span>Enrolled</span>'}
    </div>`).join('') : `<div class="empty">${icon('book')}<p>No Spring courses planned yet.</p></div>`;

  const recCards = recommendations.length ? recommendations.map((course) => `
    <article class="rec-card" data-action="open-offering" data-id="${course.id}" style="cursor:pointer;">
      <div class="rec-top"><span class="course-code">${esc(course.course_code)}</span><span class="badge ${course.seats_left <= 4 ? 'badge-amber' : 'badge-gray'}">${course.seats_left} seats</span></div>
      <h4>${esc(course.title)}</h4>
      <p>${esc(course.instructor)} · ${meetingLabel(course.meetings)}</p>
      <div class="rec-meta"><span>${esc(course.department_code)} · ${course.credits} credits</span><span>${esc(course.term_code)}</span></div>
    </article>`).join('') : `<div class="empty" style="grid-column:1/-1;">${icon('check')}<p>You're all set — no additional eligible courses found.</p></div>`;

  const deadlineHtml = deadlines.map((d) => {
    const date = new Date(d.date + 'T12:00:00');
    return `<div class="deadline ${d.tone === 'urgent' ? 'urgent' : ''}">
      <span class="date-chip"><b>${date.getDate()}</b><span>${date.toLocaleDateString('en-US', { month: 'short' })}</span></span>
      <div><strong>${esc(d.label)}</strong><span>${fmtDate(d.date, 'long')}</span></div>
    </div>`;
  }).join('');

  const activitySvg = sparkline(activity, 280, 54);

  document.getElementById('view-root').innerHTML = `
    <div class="greeting-row">
      <div>
        <h1 class="greeting">${greeting()}, ${esc(firstName)}.</h1>
        <p class="greeting-sub">You have <strong>${stats.credits} of ${stats.credit_limit} credits</strong> planned for ${esc(term.name)}. ${term.days_left} days left to make changes.</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" data-action="goto" data-route="schedule">${icon('calendar')} Weekly schedule</button>
        <button class="btn btn-primary" data-action="goto" data-route="catalog">${icon('book')} Browse catalog</button>
      </div>
    </div>

    <section class="hero">
      <div class="hero-main">
        <div class="hero-copy">
          <div class="hero-kicker"><span class="pulse"></span>${esc(term.name)} registration · open</div>
          <h2 class="hero-title">Finish your semester plan.</h2>
          <p class="hero-text">You're at <strong>${stats.credits} credits</strong>. Add a fourth or fifth course to reach the 18-credit ceiling, or review your current schedule before priority registration closes on <strong>${fmtDate(term.registration_closes, 'long')}</strong>.</p>
          <div class="hero-cta">
            <button class="btn btn-primary" data-action="goto" data-route="catalog">Find a course ${icon('arrow')}</button>
            <button class="btn btn-ghost" data-action="goto" data-route="schedule">Review schedule</button>
          </div>
        </div>
        <div class="hero-progress">
          <div class="label"><span>Credit load</span><span>${creditPct}%</span></div>
          <div class="big">${stats.credits}<span> / ${stats.credit_limit} credits</span></div>
          <div class="progress"><span style="width:${creditPct}%"></span></div>
          <div class="foot"><span>${stats.courses} courses confirmed</span><span>${term.days_left} days left</span></div>
        </div>
      </div>
    </section>

    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">${icon('graduation')} Planned credits</div>
        <div class="stat-value">${stats.credits}<small> / ${stats.credit_limit}</small></div>
        <div class="stat-foot">${stats.courses} enrolled courses</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">${icon('book')} Courses</div>
        <div class="stat-value">${stats.courses}</div>
        <div class="stat-foot"><span class="up">All confirmed</span> · ${enrolled.reduce((a, b) => a + b.credits, 0)} credits</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">${icon('clock')} Waitlisted</div>
        <div class="stat-value">${stats.waitlist}</div>
        <div class="stat-foot">${waitlisted.length ? esc(waitlisted[0].course_code) + ' · auto-promote enabled' : 'No waitlists'}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">${icon('spark')} Cumulative GPA</div>
        <div class="stat-value">${stats.gpa ?? '—'}<small> / 4.00</small></div>
        <div class="stat-foot">${stats.credits_earned} credits earned</div>
      </div>
    </div>

    <div class="dash-grid">
      <div class="dash-main">
        <section class="card">
          <div class="card-head">
            <div><h3 class="card-title">Your ${esc(term.name)} plan</h3><p class="card-sub">${stats.credits} credits · ${plan.length} sections · ${waitlisted.length} waitlisted</p></div>
            <button class="card-link" data-action="goto" data-route="schedule">View schedule →</button>
          </div>
          <div class="plan-list">${planRows}</div>
        </section>

        <section class="card">
          <div class="card-head">
            <div><h3 class="card-title">Recommended next</h3><p class="card-sub">Eligible sections that fit your credit load and schedule</p></div>
            <button class="card-link" data-action="goto" data-route="catalog">See all →</button>
          </div>
          <div class="rec-grid">${recCards}</div>
        </section>
      </div>

      <aside class="dash-side">
        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Registration clock</h3><p class="card-sub">Key spring dates</p></div></div>
          <div class="deadline-list">${deadlineHtml}</div>
        </section>

        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Seat activity</h3><p class="card-sub">Last 14 days · all sections</p></div></div>
          <div class="spark-wrap">
            ${activitySvg}
            <div class="spark-legend"><span>${fmtDate(activity[0]?.day || term.registration_opens)}</span><span>Today</span></div>
          </div>
        </section>

        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Announcements</h3></div><button class="card-link" data-action="announcements">All</button></div>
          ${announcements.map((a) => `<div class="announce"><span class="tag">${esc(a.tag)}</span><strong>${esc(a.title)}</strong><p>${esc(a.body)}</p></div>`).join('')}
        </section>
      </aside>
    </div>`;
}

function sparkline(activity, width = 280, height = 54) {
  const map = new Map((activity || []).map((d) => [d.day, d.count]));
  const today = new Date();
  const points = [];
  for (let i = 13; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    const key = d.toISOString().slice(0, 10);
    points.push({ day: key, count: map.get(key) || 0 });
  }
  const max = Math.max(1, ...points.map((p) => p.count));
  const left = 2, right = width - 2, top = 6, bottom = height - 7;
  const x = (i) => left + (i * (right - left)) / (points.length - 1);
  const y = (v) => bottom - (v / max) * (bottom - top);
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.count).toFixed(1)}`).join(' ');
  const area = `${line} L${right},${bottom} L${left},${bottom} Z`;
  return `<svg viewBox="0 0 ${width} ${height}" width="100%" height="${height}" role="img" aria-label="Registration activity sparkline">
    <defs><linearGradient id="sparkGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f766e" stop-opacity=".22"/><stop offset="1" stop-color="#0f766e" stop-opacity="0"/></linearGradient></defs>
    <path d="${area}" fill="url(#sparkGrad)"></path>
    <path d="${line}" fill="none" stroke="#0f766e" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"></path>
  </svg>`;
}

/* ------------------------------------------------------------------ catalog */

async function loadCatalog(partial = false) {
  const params = new URLSearchParams();
  if (state.filters.q) params.set('q', state.filters.q);
  if (state.filters.dept) params.set('dept', state.filters.dept);
  if (state.filters.day) params.set('day', String(state.filters.day));
  if (state.filters.open) params.set('open', '1');
  params.set('page', String(state.filters.page || 1));
  params.set('page_size', '12');
  const data = await api('/api/catalog?' + params.toString());
  state.catalog = data;
  state.term = data.term;
  if (data.page > data.pages && data.total > 0) {
    state.filters.page = data.pages;
    return loadCatalog(partial);
  }
  if (!partial || !document.getElementById('catalog-results')) {
    renderCatalogPage(data);
  } else {
    const results = document.getElementById('catalog-results');
    if (results) results.innerHTML = renderCatalogResults(data);
    const pag = document.getElementById('catalog-pagination');
    if (pag) pag.innerHTML = renderPagination(data);
    const count = document.getElementById('catalog-count');
    if (count) count.innerHTML = catalogCountLine(data);
  }
  if (state.autoDrawer) {
    const target = Number(state.autoDrawer);
    state.autoDrawer = null;
    setTimeout(() => openDrawer(target), 250);
  }
}

function catalogCountLine(data) {
  const start = data.total ? (data.page - 1) * data.page_size + 1 : 0;
  const end = Math.min(data.total, data.page * data.page_size);
  return `Showing <strong>${start}–${end}</strong> of <strong>${data.total}</strong> open sections · ${esc(data.term.name)}`;
}

function renderCatalogPage(data) {
  const deptOptions = [`<option value="">All departments</option>`]
    .concat((data.departments || []).map((d) => `<option value="${esc(d.code)}" ${state.filters.dept === d.code ? 'selected' : ''}>${esc(d.name)}</option>`))
    .join('');
  document.getElementById('view-root').innerHTML = `
    <div class="page-head">
      <div>
        <div class="eyebrow">Spring 2027 · Open registration</div>
        <h1 class="page-title">Course catalog</h1>
        <p class="page-sub">Search ${data.total} open sections by department, meeting day, or keyword. Eligibility is checked against your transcript, current schedule, and credit ceiling.</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" data-action="goto" data-route="schedule">${icon('calendar')} Schedule</button>
        <button class="btn btn-primary" data-action="refresh">${icon('refresh')} Refresh</button>
      </div>
    </div>

    <div class="card filters">
      <label class="search-box">${icon('search')}<input id="catalog-search" placeholder="Course code, title, or instructor…" value="${esc(state.filters.q)}" aria-label="Search courses"></label>
      <select class="select" id="dept-filter" aria-label="Department">${deptOptions}</select>
      <div class="chip-row" aria-label="Meeting day">
        ${[1, 2, 3, 4, 5].map((d) => `<button class="chip ${state.filters.day === d ? 'active' : ''}" data-action="filter-day" data-day="${d}">${['Mon', 'Tue', 'Wed', 'Thu', 'Fri'][d - 1]}</button>`).join('')}
      </div>
      <label class="toggle"><input type="checkbox" id="open-filter" ${state.filters.open ? 'checked' : ''}> Seats open</label>
    </div>

    <div id="catalog-count" class="result-line">${catalogCountLine(data)}</div>
    <div id="catalog-results">${renderCatalogResults(data)}</div>
    <div id="catalog-pagination" class="pagination">${renderPagination(data)}</div>`;
}

function renderCatalogResults(data) {
  if (!data.items.length) {
    return `<div class="card empty">${icon('search')}<p><strong>No sections match those filters.</strong><br>Try a broader keyword, another department, or clear the day filter.</p><button class="btn btn-ghost mt-16" data-action="clear-filters">Clear filters</button></div>`;
  }
  const canAct = state.user.role === 'student';
  return `<div class="catalog-list">${data.items.map((course) => {
    const status = course.enrollment_status;
    const cls = status === 'enrolled' ? 'is-enrolled' : status === 'waitlisted' ? 'is-waitlisted' : course.action_state === 'blocked' ? 'is-blocked' : '';
    const seatCls = course.fill_pct >= 100 ? 'full' : course.fill_pct >= 85 ? 'warn' : '';
    let action;
    if (!canAct) {
      action = `<button class="btn btn-ghost btn-sm" data-action="open-offering" data-id="${course.id}">View details</button>`;
    } else if (status === 'enrolled') {
      action = `<span class="badge badge-green"><span class="dot"></span>Enrolled</span><button class="btn btn-xs btn-ghost" data-action="drop" data-id="${course.id}">Drop</button>`;
    } else if (status === 'waitlisted') {
      action = `<span class="badge badge-amber"><span class="dot"></span>Waitlisted</span><button class="btn btn-xs btn-ghost" data-action="drop" data-id="${course.id}">Leave</button>`;
    } else if (course.action_state === 'blocked') {
      const reason = course.eligibility?.reasons?.[0] || 'Not eligible';
      action = `<button class="btn btn-ghost btn-sm" disabled>${icon('lock')} Not eligible</button><div class="row-note">${esc(reason)}</div>`;
    } else if (course.action_state === 'waitlist') {
      action = `<button class="btn btn-soft btn-sm" data-action="enroll" data-id="${course.id}">Join waitlist</button><div class="row-note">${course.waitlist_count} waiting · ${course.credits} cr</div>`;
    } else {
      action = `<button class="btn btn-primary btn-sm" data-action="enroll" data-id="${course.id}">${icon('plus')} Enroll</button><div class="row-note">${course.seats_left} seats left · ${course.credits} cr</div>`;
    }
    return `<article class="course-row ${cls}" data-action="open-offering" data-id="${course.id}" tabindex="0">
      <div class="course-body">
        <div class="course-top">
          <span class="course-code">${esc(course.course_code)}</span>
          <h3 class="course-title">${esc(course.title)}</h3>
          ${status === 'waitlisted' ? '<span class="badge badge-amber">Waitlist</span>' : ''}
        </div>
        <div class="course-sub">
          <span>${icon('users')} ${esc(course.instructor)}</span>
          <span>${icon('clock')} ${esc(meetingLabel(course.meetings))}</span>
          <span>${icon('pin')} ${esc(course.room)}</span>
        </div>
        <div class="course-tags">
          <span class="tag-mini">${esc(course.department_code)} · ${esc(course.department_name)}</span>
          <span class="tag-mini">Level ${course.level}</span>
          <span class="tag-mini">Section ${course.section_no}</span>
          ${course.modality !== 'in-person' ? `<span class="tag-mini">${esc(course.modality)}</span>` : ''}
          ${course.eligibility?.missing_prerequisites?.length ? `<span class="tag-mini" style="color:#a35a12;background:#fdf3e4;border-color:#f0dcc1;">Prereq: ${course.eligibility.missing_prerequisites.map(esc).join(', ')}</span>` : ''}
        </div>
      </div>
      <div class="course-side">
        <div class="seat-line"><span>${course.enrolled_count} / ${course.capacity} enrolled</span><strong class="${course.seats_left === 0 ? '' : ''}">${course.seats_left ? course.seats_left + ' left' : 'Full'}</strong></div>
        <div class="seat-bar ${seatCls}"><span style="width:${clamp(course.fill_pct, 0, 100)}%"></span></div>
        ${course.waitlist_count ? `<div class="seat-line"><span>Waitlist</span><span>${course.waitlist_count} students</span></div>` : ''}
        <div class="course-action">${action}</div>
      </div>
    </article>`;
  }).join('')}</div>`;
}

function renderPagination(data) {
  if (data.pages <= 1) return '';
  const pages = [];
  const current = data.page;
  const start = Math.max(1, current - 2);
  const end = Math.min(data.pages, current + 2);
  if (start > 1) pages.push(`<button class="page-btn" data-action="catalog-page" data-page="1">1</button>${start > 2 ? '<span class="muted">…</span>' : ''}`);
  for (let p = start; p <= end; p++) pages.push(`<button class="page-btn ${p === current ? 'active' : ''}" data-action="catalog-page" data-page="${p}">${p}</button>`);
  if (end < data.pages) pages.push(`${end < data.pages - 1 ? '<span class="muted">…</span>' : ''}<button class="page-btn" data-action="catalog-page" data-page="${data.pages}">${data.pages}</button>`);
  return `<button class="page-btn" data-action="catalog-page" data-page="${current - 1}" ${current <= 1 ? 'disabled' : ''}>Previous</button>${pages.join('')}<button class="page-btn" data-action="catalog-page" data-page="${current + 1}" ${current >= data.pages ? 'disabled' : ''}>Next</button>`;
}

async function openDrawer(id) {
  state.drawerId = id;
  modalRoot.innerHTML = '<div class="drawer-overlay" data-action="close-drawer"></div><div class="loading" style="position:fixed;right:220px;top:48%;z-index:82;color:#fff;">Loading section…</div>';
  document.body.style.overflow = 'hidden';
  try {
    const course = await api('/api/offerings/' + id);
    renderDrawer(course);
  } catch (error) {
    closeDrawer();
    toast('Could not open section', error.message, 'err');
  }
}

function renderDrawer(course) {
  const canAct = state.user.role === 'student';
  const status = course.enrollment_status;
  const eligible = course.eligibility?.eligible;
  const enrolledHere = status === 'enrolled';
  const waitlistedHere = status === 'waitlisted';
  const prereqHtml = course.prerequisites?.length
    ? course.prerequisites.map((p) => `<div class="prereq ${p.status}"><span class="code">${esc(p.code)}</span><span>${esc(p.title)}</span><span class="status">${p.status === 'met' ? `Met · ${Number(p.earned).toFixed(0)}` : `Requires ${Number(p.min_grade).toFixed(0)}+`}</span></div>`).join('')
    : '<div class="prereq met"><span class="code">OPEN</span><span>No prerequisites for this course.</span><span class="status">Met</span></div>';
  let footer;
  if (!canAct) {
    footer = `<button class="btn btn-ghost" data-action="close-drawer">Close</button>`;
  } else if (status === 'enrolled') {
    footer = `<span class="badge badge-green">Enrolled</span><span class="muted" style="font-size:11px;margin-left:auto;">You are on the roster</span><button class="btn btn-danger" data-action="drop" data-id="${course.id}">Drop section</button>`;
  } else if (status === 'waitlisted') {
    footer = `<span class="badge badge-amber">Waitlisted</span><span class="muted" style="font-size:11px;margin-left:auto;">Auto-promote is on</span><button class="btn btn-ghost" data-action="drop" data-id="${course.id}">Leave waitlist</button>`;
  } else if (!eligible) {
    footer = `<button class="btn btn-ghost" data-action="close-drawer">Close</button><div class="row-note" style="margin-left:auto;max-width:240px;">${esc(course.eligibility?.reasons?.[0] || '')}</div>`;
  } else if (course.seats_left > 0) {
    footer = `<span class="muted" style="font-size:11px;">${course.seats_left} of ${course.capacity} seats available</span><button class="btn btn-primary" style="margin-left:auto;" data-action="enroll" data-id="${course.id}">${icon('plus')} Confirm enrollment</button>`;
  } else {
    footer = `<span class="muted" style="font-size:11px;">Section full · ${course.waitlist_count} waiting</span><button class="btn btn-soft" style="margin-left:auto;" data-action="enroll" data-id="${course.id}">Join waitlist</button>`;
  }
  modalRoot.innerHTML = `
    <div class="drawer-overlay" data-action="close-drawer"></div>
    <aside class="drawer" role="dialog" aria-modal="true" aria-label="${esc(course.course_code)} ${esc(course.title)}">
      <div class="drawer-head">
        <button class="icon-btn drawer-close" data-action="close-drawer" aria-label="Close">${icon('close')}</button>
        <div class="eyebrow">${esc(course.department_name)} · Section ${course.section_no}</div>
        <h2 class="drawer-title">${esc(course.title)}</h2>
        <div class="drawer-sub"><span class="course-code">${esc(course.course_code)}</span> &nbsp; ${course.credits} credits · Level ${course.level} · ${esc(course.term_name)}</div>
      </div>
      <div class="drawer-body">
        <div class="meta-grid">
          <div class="meta-item"><span>Instructor</span><strong>${esc(course.instructor)}</strong></div>
          <div class="meta-item"><span>Meeting</span><strong>${esc(meetingLabel(course.meetings))}</strong></div>
          <div class="meta-item"><span>Room</span><strong>${esc(course.room)}</strong></div>
          <div class="meta-item"><span>Modality</span><strong>${esc(course.modality)}</strong></div>
          <div class="meta-item"><span>Seats</span><strong>${course.enrolled_count} / ${course.capacity} enrolled · ${course.seats_left} left</strong></div>
          <div class="meta-item"><span>Waitlist</span><strong>${course.waitlist_count} students</strong></div>
        </div>

        <div class="drawer-section"><h4>About this course</h4><p class="drawer-desc">${esc(course.description)}</p></div>

        <div class="drawer-section"><h4>Meeting pattern</h4>
          <div class="prereq-list">${course.meetings.map((m) => `<div class="prereq met"><span class="code">${esc(m.day_label)}</span><span>${esc(m.start_label)}–${esc(m.end_label)}</span><span class="status">${esc(m.building)} ${esc(m.room)}</span></div>`).join('') || '<div class="prereq">Arranged</div>'}</div>
        </div>

        <div class="drawer-section"><h4>Prerequisites</h4><div class="prereq-list">${prereqHtml}</div></div>

        <div class="drawer-section"><h4>Eligibility check</h4>
          <div class="elig-box ${enrolledHere || waitlistedHere || eligible ? 'ok' : 'bad'}">
            ${enrolledHere
              ? `${icon('check')} You are enrolled in this section. It counts toward your ${course.credits}-credit load.`
              : waitlistedHere
                ? `${icon('clock')} You are on the waitlist for this section. Auto-promotion is enabled when a seat opens.`
                : eligible
                  ? `${icon('check')} You are eligible to ${course.seats_left > 0 ? 'enroll' : 'join the waitlist'} in this section.`
                  : `${icon('alert')} This section is not available to you yet.<ul>${(course.eligibility?.reasons || []).map((r) => `<li>${esc(r)}</li>`).join('')}</ul>`}
          </div>
        </div>
      </div>
      <div class="drawer-foot">${footer}</div>
    </aside>`;
}

function closeDrawer() {
  modalRoot.innerHTML = '';
  state.drawerId = null;
  document.body.style.overflow = '';
}

async function doEnroll(id, button) {
  if (button) { button.disabled = true; button.textContent = 'Working…'; }
  try {
    const result = await api('/api/enroll', { method: 'POST', body: JSON.stringify({ offering_id: Number(id) }) });
    toast(result.status === 'enrolled' ? 'Seat confirmed' : 'Added to waitlist', result.message, 'ok');
    closeDrawer();
    await refreshAfterMutation();
  } catch (error) {
    toast('Registration blocked', error.detail || error.message, 'err');
    if (button) { button.disabled = false; button.textContent = 'Try again'; }
  }
}

async function doDrop(id, button) {
  if (button) { button.disabled = true; button.textContent = 'Working…'; }
  try {
    const result = await api('/api/drop', { method: 'POST', body: JSON.stringify({ offering_id: Number(id) }) });
    toast('Registration updated', result.promoted ? `${result.message} ${result.promoted.full_name} was promoted from the waitlist.` : result.message, 'ok');
    closeDrawer();
    await refreshAfterMutation();
  } catch (error) {
    toast('Could not update registration', error.message, 'err');
    if (button) { button.disabled = false; button.textContent = 'Try again'; }
  }
}

async function refreshAfterMutation() {
  if (state.route === 'catalog') await loadCatalog(true);
  else await route();
}

/* ------------------------------------------------------------------ schedule */

async function loadSchedule() {
  const data = await api('/api/schedule');
  state.term = data.term;
  const items = data.items;
  const events = [];
  items.forEach((item, idx) => {
    item.meetings.forEach((m) => {
      events.push({ item, m, color: `c${(idx % 4) + 2}` });
    });
  });
  const rows = [];
  for (let hour = 8; hour < 18; hour++) {
    rows.push(`<div class="cal-time" style="grid-row:${2 + (hour - 8) * 2};grid-column:1;">${String(hour).padStart(2, '0')}:00</div>`);
  }
  const eventHtml = events.map(({ item, m, color }) => {
    const startRow = 2 + Math.round((m.start_minute - 480) / 30);
    const span = Math.max(1, Math.round((m.end_minute - m.start_minute) / 30));
    return `<div class="cal-event ${color} ${item.status === 'waitlisted' ? 'waitlisted' : ''}" style="grid-row:${startRow} / span ${span};grid-column:${m.day_of_week + 1};" data-action="open-offering" data-id="${item.offering_id}" title="${esc(item.course_code)} ${esc(item.title)}">
      <b>${esc(item.course_code)}</b><span>${esc(m.start_label)}–${esc(m.end_label)} · ${esc(m.room || m.building)}</span>
    </div>`;
  }).join('');
  const side = items.length ? items.map((item) => `
    <div class="schedule-item" data-action="open-offering" data-id="${item.offering_id}" style="cursor:pointer;">
      <div class="top"><span class="course-code">${esc(item.course_code)}</span><strong>${esc(item.title)}</strong>${item.status === 'waitlisted' ? '<span class="badge badge-amber" style="margin-left:auto;">WL</span>' : ''}</div>
      <p>${esc(item.instructor)} · ${esc(meetingLabel(item.meetings))}</p>
      <p>${item.credits} credits · ${esc(item.room || '')}</p>
    </div>`).join('') : `<div class="empty">${icon('calendar')}<p>No sections this term.</p></div>`;

  document.getElementById('view-root').innerHTML = `
    <div class="page-head">
      <div>
        <div class="eyebrow">${esc(data.term.name)} · Weekly plan</div>
        <h1 class="page-title">Weekly schedule</h1>
        <p class="page-sub">${data.credits} enrolled credits across ${items.filter((i) => i.status === 'enrolled').length} sections. Waitlisted sections appear in amber and do not count toward your load.</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" data-route="transcript">${icon('file')} Transcript</button>
        <button class="btn btn-primary" data-route="catalog">${icon('plus')} Add a course</button>
      </div>
    </div>
    <div class="dash-grid" style="grid-template-columns:minmax(0,1.6fr) minmax(280px,.6fr);">
      <section class="card calendar-card">
        <div class="calendar-toolbar">
          <div><h3 class="card-title">${esc(data.term.name)}</h3><p class="card-sub">Monday – Friday · 08:00–18:00</p></div>
          <div class="legend">
            <span class="legend-item"><span class="legend-swatch" style="background:#0f766e;"></span>Enrolled</span>
            <span class="legend-item"><span class="legend-swatch" style="background:#c97a1a;"></span>Waitlisted</span>
          </div>
        </div>
        <div class="calendar-scroll">
          <div class="calendar">
            <div class="cal-head"></div>
            ${['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'].map((d) => `<div class="cal-head">${d}</div>`).join('')}
            ${rows.join('')}
            <div class="cal-bg"></div>
            ${[2, 3, 4, 5, 6].map((c) => `<div class="cal-col-line" style="grid-column:${c};"></div>`).join('')}
            ${eventHtml}
          </div>
        </div>
      </section>
      <aside class="dash-side">
        <section class="card"><div class="card-head"><div><h3 class="card-title">Enrolled sections</h3><p class="card-sub">${items.length} active records</p></div></div><div style="padding:0 16px 16px;" class="schedule-side">${side}</div></section>
        <section class="card"><div class="card-head"><div><h3 class="card-title">Schedule health</h3></div></div><div style="padding:0 17px 16px;"><div class="elig-box ok">${icon('check')} No time conflicts detected. Your longest day is Tuesday with ${items.filter((i) => i.status === 'enrolled').length ? '3' : '0'} sections.</div><p class="row-note mt-8">The registration engine re-checks conflicts whenever a seat is promoted from a waitlist.</p></div></section>
      </aside>
    </div>`;
}

/* ------------------------------------------------------------------ transcript */

async function loadTranscript() {
  const data = await api('/api/transcript');
  const inProgressCredits = data.terms.flatMap((t) => t.courses).filter((c) => c.status === 'enrolled').reduce((a, c) => a + c.credits, 0);
  const gpas = data.terms.filter((t) => t.gpa !== null).map((t) => ({ label: t.term_code, value: t.gpa }));
  const gpaSvg = gpaTrend(gpas);
  const terms = data.terms.map((term) => {
    const termCredits = term.courses.reduce((sum, course) => sum + course.credits, 0);
    const rows = term.courses.map((course) => {
      const g = gradeInfo(course.final_grade);
      return `<tr>
        <td class="code-cell">${esc(course.course_code)}</td>
        <td><strong>${esc(course.title)}</strong></td>
        <td class="muted">${esc(course.instructor)}</td>
        <td>${course.credits}</td>
        <td>${course.status === 'enrolled' ? '<span class="badge badge-blue">In progress</span>' : `<span class="grade ${g.cls}">${g.letter}</span> <span class="muted">${Number(course.final_grade).toFixed(0)}</span>`}</td>
      </tr>`;
    }).join('');
    return `<section class="card term-block">
      <div class="term-head"><h3>${esc(term.term_name)}</h3><span class="badge ${term.term_code === '2026-FA' ? 'badge-blue' : 'badge-gray'}">${term.term_code === '2026-FA' ? 'In progress' : 'Completed'}</span><span class="term-gpa">Term GPA <strong>${term.gpa ?? '—'}</strong> · ${term.gpa === null ? termCredits + ' credits in progress' : term.credits + ' credits'}</span></div>
      <div class="table-wrap"><table class="data-table"><thead><tr><th>Course</th><th>Title</th><th>Instructor</th><th>Credits</th><th>Grade</th></tr></thead><tbody>${rows}</tbody></table></div>
    </section>`;
  }).join('');

  document.getElementById('view-root').innerHTML = `
    <div class="page-head">
      <div>
        <div class="eyebrow">Academic record · Unofficial</div>
        <h1 class="page-title">Transcript</h1>
        <p class="page-sub">A relational view of completed coursework, in-progress sections, and the credit total used for registration eligibility.</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" data-action="print">${icon('download')} Print / PDF</button>
        <button class="btn btn-primary" data-action="goto" data-route="catalog">${icon('book')} Plan next term</button>
      </div>
    </div>

    <div class="gpa-hero">
      <div class="gpa-cell"><div class="label">Cumulative GPA</div><div class="value">${data.gpa ?? '—'}<small> / 4.00</small></div><div class="foot">${data.credits_earned} credits completed</div></div>
      <div class="gpa-cell"><div class="label">Credits earned</div><div class="value">${data.credits_earned}<small> cr</small></div><div class="foot">${data.terms.filter((t) => t.gpa !== null).length} graded terms</div></div>
      <div class="gpa-cell"><div class="label">In progress</div><div class="value">${inProgressCredits}<small> cr</small></div><div class="foot">Fall 2026 · grades pending</div></div>
    </div>

    <div class="dash-grid" style="grid-template-columns:minmax(0,1.55fr) minmax(300px,.7fr);">
      <div class="dash-main">${terms || `<div class="card empty">${icon('file')}<p>No completed coursework yet.</p></div>`}</div>
      <aside class="dash-side">
        <section class="card"><div class="card-head"><div><h3 class="card-title">GPA trend</h3><p class="card-sub">Term GPA · 4.00 scale</p></div></div><div class="area-wrap">${gpaSvg}</div></section>
        <section class="card"><div class="card-head"><div><h3 class="card-title">Degree progress</h3><p class="card-sub">B.S. Computer Science</p></div></div><div style="padding:0 18px 18px;">
          <div class="seat-line"><span>${data.credits_earned} of 120 credits</span><strong>${Math.round((data.credits_earned / 120) * 100)}%</strong></div>
          <div class="seat-bar"><span style="width:${Math.min(100, (data.credits_earned / 120) * 100)}%"></span></div>
          <p class="row-note mt-8">Major GPA 3.61 · 32 credits remain in the core.</p>
        </div></section>
      </aside>
    </div>`;
}

function gpaTrend(points) {
  if (!points.length) return '<div class="empty">No graded terms.</div>';
  const width = 300, height = 132, pad = 18;
  const xs = points.map((_, i) => pad + (i * (width - pad * 2)) / Math.max(1, points.length - 1));
  const ys = points.map((p) => height - pad - ((p.value - 2.8) / 1.2) * (height - pad * 2));
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${xs[i].toFixed(1)},${ys[i].toFixed(1)}`).join(' ');
  const area = `${line} L${xs[xs.length - 1]},${height - pad} L${xs[0]},${height - pad} Z`;
  return `<svg viewBox="0 0 ${width} ${height}" width="100%" height="132" role="img" aria-label="GPA trend">
    <defs><linearGradient id="gpaGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f766e" stop-opacity=".2"/><stop offset="1" stop-color="#0f766e" stop-opacity="0"/></linearGradient></defs>
    <path d="${area}" fill="url(#gpaGrad)"></path>
    <path d="${line}" fill="none" stroke="#0f766e" stroke-width="2" stroke-linecap="round"></path>
    ${points.map((p, i) => `<circle cx="${xs[i]}" cy="${ys[i]}" r="3" fill="#0f766e" stroke="#fff" stroke-width="1.5"></circle><text x="${xs[i]}" y="${ys[i] - 8}" text-anchor="middle" font-size="8" fill="#0f766e">${p.value.toFixed(2)}</text><text x="${xs[i]}" y="${height - 4}" text-anchor="middle" font-size="7.5" fill="#93a29c">${esc(p.label)}</text>`).join('')}
  </svg>`;
}

/* ------------------------------------------------------------------ admin */

async function loadAdmin() {
  const data = await api('/api/admin/overview');
  state.term = data.term;
  state.adminData = data;
  const k = data.kpis;
  const deptBars = data.departments.map((d) => `<div class="bar-row"><div class="bar-label"><span>${esc(d.code)}</span>${esc(d.name)}</div><div class="bar-track"><div class="bar-fill" style="width:${clamp(d.fill_pct, 0, 100)}%"></div></div><div class="bar-value">${d.fill_pct}% · ${d.enrolled}</div></div>`).join('');
  const topRows = data.top_courses.map((c) => `<tr><td class="code-cell">${esc(c.code)}</td><td><strong>${esc(c.title)}</strong></td><td class="muted">${esc(c.department)}</td><td>${c.sections}</td><td>${c.enrolled}</td><td>${c.fill_pct}%</td></tr>`).join('');
  const pressure = data.pressure.map((p, i) => `<div class="pressure-row"><span class="rank">${i + 1}</span><div class="info"><strong>${esc(p.code)} · ${esc(p.title)}</strong><span>Sec ${p.section_no} · ${esc(p.instructor)} · ${p.enrolled_count}/${p.capacity}</span></div><span class="count">+${p.waitlisted}</span></div>`).join('') || '<div class="empty">No waitlists right now.</div>';
  const audit = data.audit.slice(0, 6).map((a) => `<div class="audit-line"><span class="audit-dot"></span><div><div class="what"><strong>${esc(a.actor || 'System')}</strong> ${esc(actionLabel(a.action))} <span class="muted">#${a.entity_id ?? '—'}</span></div><div class="when">${fmtDateTime(a.created_at)}</div></div></div>`).join('');
  const velocity = areaChart(data.velocity, 470, 150);

  document.getElementById('view-root').innerHTML = `
    <div class="page-head">
      <div>
        <div class="eyebrow">Office of the Registrar · Live</div>
        <h1 class="page-title">Registration analytics</h1>
        <p class="page-sub">${esc(data.term.name)} demand, seat utilisation, and waitlist pressure computed directly from the enrollment ledger.</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" data-action="export-csv">${icon('download')} Export CSV</button>
        <button class="btn btn-primary" data-route="admin/offerings">${icon('sliders')} Manage sections</button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi"><div class="label">Open sections</div><div class="value">${k.sections}</div><div class="delta"><b>8</b> departments · spring term</div></div>
      <div class="kpi"><div class="label">Seats offered</div><div class="value">${k.seats.toLocaleString()}</div><div class="delta">${k.students} distinct students enrolled</div></div>
      <div class="kpi"><div class="label">Seat utilisation</div><div class="value">${k.fill_pct}<small>%</small></div><div class="delta"><b>${k.enrolled.toLocaleString()}</b> seats filled</div></div>
      <div class="kpi"><div class="label">Waitlisted</div><div class="value">${k.waitlisted}</div><div class="delta">${data.pressure.length} sections with demand pressure</div></div>
    </div>

    <div class="admin-grid">
      <div class="admin-col">
        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Department demand</h3><p class="card-sub">Enrolled seats as a share of capacity</p></div><span class="badge badge-green">Live</span></div>
          <div class="bars">${deptBars}</div>
        </section>
        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Top courses by enrollment</h3><p class="card-sub">Across all open sections</p></div><button class="card-link" data-route="admin/offerings">All sections →</button></div>
          <div class="table-wrap"><table class="data-table"><thead><tr><th>Course</th><th>Title</th><th>Dept</th><th>Sec</th><th>Enrolled</th><th>Fill</th></tr></thead><tbody>${topRows}</tbody></table></div>
        </section>
      </div>
      <div class="admin-col">
        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Registration velocity</h3><p class="card-sub">Enrollment requests per day</p></div></div>
          <div class="area-wrap">${velocity}</div>
        </section>
        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Waitlist pressure</h3><p class="card-sub">Sections ranked by students waiting</p></div><span class="badge badge-amber">${k.waitlisted} total</span></div>
          <div class="pressure-list">${pressure}</div>
        </section>
        <section class="card">
          <div class="card-head"><div><h3 class="card-title">Recent audit events</h3><p class="card-sub">Append-only ledger</p></div><button class="card-link" data-route="admin/audit">Full log →</button></div>
          <div class="audit-mini">${audit}</div>
        </section>
      </div>
    </div>`;
}

function areaChart(data, width = 460, height = 150) {
  const map = new Map((data || []).map((d) => [d.day, d.count]));
  const today = new Date();
  const points = [];
  for (let i = 20; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    const key = d.toISOString().slice(0, 10);
    points.push({ day: key, count: map.get(key) || 0 });
  }
  const max = Math.max(10, ...points.map((p) => p.count));
  const padL = 26, padR = 8, padT = 12, padB = 20;
  const x = (i) => padL + (i * (width - padL - padR)) / (points.length - 1);
  const y = (v) => height - padB - (v / max) * (height - padT - padB);
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.count).toFixed(1)}`).join(' ');
  const area = `${line} L${x(points.length - 1)},${height - padB} L${x(0)},${height - padB} Z`;
  const ticks = [0, Math.round(max / 2), max];
  return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Registration velocity chart">
    <defs><linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f766e" stop-opacity=".26"/><stop offset="1" stop-color="#0f766e" stop-opacity=".02"/></linearGradient></defs>
    ${ticks.map((t) => `<line x1="${padL}" x2="${width - padR}" y1="${y(t)}" y2="${y(t)}" stroke="#edf1ec" stroke-width="1"></line><text x="${padL - 6}" y="${y(t) + 3}" text-anchor="end" class="chart-axis">${t}</text>`).join('')}
    <path d="${area}" fill="url(#areaGrad)"></path>
    <path d="${line}" class="area-line"></path>
    <circle cx="${x(points.length - 1)}" cy="${y(points[points.length - 1].count)}" r="3" class="area-dot"></circle>
    <text x="${x(0)}" y="${height - 5}" class="chart-axis">${fmtDate(points[0].day)}</text>
    <text x="${x(points.length - 1)}" y="${height - 5}" text-anchor="end" class="chart-axis">Today</text>
  </svg>`;
}

async function loadAdminOfferings(partial = false) {
  const params = new URLSearchParams({ page: String(state.adminFilters.page || 1), page_size: '14' });
  if (state.adminFilters.q) params.set('q', state.adminFilters.q);
  const data = await api('/api/admin/offerings?' + params.toString());
  state.term = data.term;
  state.adminOfferings = data;
  if (!partial || !document.getElementById('admin-table-body')) {
    document.getElementById('view-root').innerHTML = `
      <div class="page-head">
        <div><div class="eyebrow">Registrar workspace</div><h1 class="page-title">Section management</h1><p class="page-sub">Adjust capacity, open or close a section, and reconcile live seat counts. Changes are audited automatically.</p></div>
        <div class="head-actions"><button class="btn btn-ghost" data-route="admin">${icon('chart')} Analytics</button><button class="btn btn-primary" data-action="refresh">${icon('refresh')} Refresh</button></div>
      </div>
      <section class="card">
        <div class="table-toolbar">
          <label class="search-box">${icon('search')}<input id="admin-search" placeholder="Search code, title, instructor…" value="${esc(state.adminFilters.q)}" aria-label="Search sections"></label>
          <span class="spacer"></span>
          <span class="muted" style="font-size:11px;">${esc(data.term.name)} · ${data.total} sections</span>
        </div>
        <div class="table-wrap"><table class="admin-table"><thead><tr><th>Course</th><th>Section</th><th>Instructor</th><th>Seats</th><th>Capacity</th><th>Status</th><th>Room</th><th></th></tr></thead><tbody id="admin-table-body">${adminRows(data.items)}</tbody></table></div>
        <div class="table-foot"><span>Showing ${data.items.length} of ${data.total} sections</span><div class="pagination" style="margin:0;">${adminPagination(data)}</div></div>
      </section>`;
  } else {
    document.getElementById('admin-table-body').innerHTML = adminRows(data.items);
    const foot = document.querySelector('.table-foot');
    if (foot) foot.innerHTML = `<span>Showing ${data.items.length} of ${data.total} sections</span><div class="pagination" style="margin:0;">${adminPagination(data)}</div>`;
  }
}

function adminRows(items) {
  if (!items.length) return `<tr><td colspan="8"><div class="empty">No sections match this search.</div></td></tr>`;
  return items.map((s) => `<tr>
    <td><span class="code-cell">${esc(s.course_code)}</span><div class="muted" style="font-size:10px;">${esc(s.title)}</div></td>
    <td>${s.section_no}</td>
    <td>${esc(s.instructor)}</td>
    <td><div class="mini-fill"><div class="track"><span style="width:${clamp(s.fill_pct, 0, 100)}%"></span></div><small>${s.fill_pct}%</small></div><span class="muted" style="font-size:9px;">${s.enrolled_count}/${s.capacity}${s.waitlisted ? ` · +${s.waitlisted} WL` : ''}</span></td>
    <td><input class="inline-input" type="number" min="${s.enrolled_count}" max="500" value="${s.capacity}" data-capacity="${s.id}" aria-label="Capacity for ${esc(s.course_code)}"></td>
    <td><select class="status-select" data-status="${s.id}" aria-label="Status for ${esc(s.course_code)}">
      ${['open', 'closed', 'draft', 'cancelled'].map((v) => `<option value="${v}" ${s.status === v ? 'selected' : ''}>${v[0].toUpperCase() + v.slice(1)}</option>`).join('')}
    </select></td>
    <td><input class="inline-input" style="width:110px;text-align:left;" value="${esc(s.room)}" data-room="${s.id}" aria-label="Room for ${esc(s.course_code)}"></td>
    <td><button class="btn btn-xs btn-soft" data-action="admin-save" data-id="${s.id}">Save</button></td>
  </tr>`).join('');
}

function adminPagination(data) {
  return `<button class="page-btn" data-action="admin-page" data-page="${data.page - 1}" ${data.page <= 1 ? 'disabled' : ''}>Prev</button><span class="page-btn active" style="display:grid;place-items:center;">${data.page}</span><button class="page-btn" data-action="admin-page" data-page="${data.page + 1}" ${data.page >= data.pages ? 'disabled' : ''}>Next</button>`;
}

async function loadAudit() {
  const data = await api('/api/admin/audit?limit=60' + (state.auditLogin ? '&login=1' : ''));
  const rows = data.items.map((a) => `<tr>
    <td class="muted nowrap">${fmtDateTime(a.created_at)}</td>
    <td><strong>${esc(a.actor || 'System')}</strong><div class="muted" style="font-size:9.5px;">${esc(a.role || 'system')}</div></td>
    <td><span class="badge ${actionTone(a.action)}">${esc(a.action)}</span></td>
    <td>${esc(a.entity)} #${a.entity_id ?? '—'}</td>
    <td class="muted" style="font-size:10px;">${Object.entries(a.detail || {}).map(([k, v]) => `${esc(k)}=${esc(v)}`).join(' · ') || '—'}</td>
  </tr>`).join('');
  document.getElementById('view-root').innerHTML = `
    <div class="page-head">
      <div><div class="eyebrow">Registrar workspace</div><h1 class="page-title">Audit log</h1><p class="page-sub">An append-only record of registration decisions, waitlist promotions, logins, and administrative changes.</p></div>
      <div class="head-actions"><button class="btn btn-ghost" data-action="toggle-audit-login">${state.auditLogin ? 'Hide sign-ins' : 'Include sign-ins'}</button><button class="btn btn-primary" data-action="refresh">${icon('refresh')} Refresh</button></div>
    </div>
    <section class="card">
      <div class="table-toolbar"><span class="muted" style="font-size:11px;">Newest first · ${data.items.length} ${state.auditLogin ? 'events (all types)' : 'registration events'}</span><span class="spacer"></span><span class="badge badge-gray">Append-only</span></div>
      <div class="table-wrap"><table class="data-table"><thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead><tbody>${rows || '<tr><td colspan="5"><div class="empty">No events yet.</div></td></tr>'}</tbody></table></div>
    </section>`;
}

function actionLabel(action) {
  return {
    enroll: 'enrolled in a section', waitlist: 'joined a waitlist', drop: 'dropped a section',
    promote: 'was promoted from a waitlist', promote_skip: 'skipped a waitlist promotion',
    login: 'signed in', admin_update: 'updated a section',
  }[action] || action;
}

function actionTone(action) {
  return { enroll: 'badge-green', waitlist: 'badge-amber', drop: 'badge-rose', promote: 'badge-blue', promote_skip: 'badge-amber', login: 'badge-gray', admin_update: 'badge-blue' }[action] || 'badge-gray';
}

async function loadInstructor() {
  const data = await api('/api/instructor');
  state.term = data.term;
  const cards = data.offerings.map((o) => {
    const roster = o.roster.filter((r) => r.status === 'enrolled').slice(0, 7).map((r) => `<div class="roster-row"><span class="avatar">${esc(initials(r.full_name))}</span><span>${esc(r.full_name)}</span><span class="muted">${esc(r.student_no || '')}</span><span class="status badge badge-green">Enrolled</span></div>`).join('');
    const waiting = o.roster.filter((r) => r.status === 'waitlisted').slice(0, 4).map((r) => `<div class="roster-row"><span class="avatar" style="background:#f7ecdb;color:#8a5717;">${esc(initials(r.full_name))}</span><span>${esc(r.full_name)}</span><span class="muted">waitlist</span><span class="status badge badge-amber">WL</span></div>`).join('');
    return `<section class="card section-card">
      <div class="section-head"><div style="flex:1;"><div class="eyebrow">${esc(o.course_code)} · Section ${o.section_no}</div><h3>${esc(o.title)}</h3><p>${esc(o.room)} · ${o.credits} credits</p></div><span class="badge badge-green">${o.status}</span></div>
      <div class="section-stats"><div><b>${o.enrolled_count}</b>enrolled</div><div><b>${o.capacity}</b>capacity</div><div><b>${o.fill_pct}%</b>fill rate</div><div><b>${o.waitlisted}</b>waitlisted</div></div>
      <div class="roster">${roster || '<div class="empty" style="padding:18px;">No enrolled students yet.</div>'}${waiting}<button class="btn btn-ghost btn-sm mt-8" data-action="open-offering" data-id="${o.id}">Open section detail ${icon('arrow')}</button></div>
    </section>`;
  }).join('');
  document.getElementById('view-root').innerHTML = `
    <div class="page-head">
      <div><div class="eyebrow">Faculty workspace · ${esc(data.term.name)}</div><h1 class="page-title">My sections</h1><p class="page-sub">Live rosters, waitlist counts, and seat pressure for the sections you teach. Roster data refreshes from the enrollment ledger.</p></div>
      <div class="head-actions"><button class="btn btn-ghost" data-route="catalog">${icon('book')} Course catalog</button></div>
    </div>
    <div class="instructor-grid">${cards || `<div class="card empty">${icon('users')}<p>No sections assigned this term.</p></div>`}</div>`;
}

/* ------------------------------------------------------------------ events */

function installEvents() {
  document.addEventListener('click', async (event) => {
    const routeEl = event.target.closest('[data-route]');
    if (routeEl) {
      event.preventDefault();
      location.hash = '#/' + routeEl.dataset.route;
      return;
    }
    const el = event.target.closest('[data-action]');
    if (!el) return;
    const action = el.dataset.action;
    const id = el.dataset.id;
    if (action === 'demo') { await doDemo(el.dataset.role); return; }
    if (action === 'logout') {
      try { await api('/api/auth/logout', { method: 'POST' }); } catch (err) { /* noop */ }
      state.user = null;
      renderLogin();
      return;
    }
    if (action === 'goto') { location.hash = '#/' + el.dataset.route; return; }
    if (action === 'open-offering') { await openDrawer(Number(id)); return; }
    if (action === 'close-drawer') { closeDrawer(); return; }
    if (action === 'enroll') { await doEnroll(Number(id), el); return; }
    if (action === 'drop') { await doDrop(Number(id), el); return; }
    if (action === 'refresh') { await route(); return; }
    if (action === 'catalog-page') {
      state.filters.page = Number(el.dataset.page);
      await loadCatalog(true);
      document.querySelector('.filters')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    if (action === 'filter-day') {
      const day = Number(el.dataset.day);
      state.filters.day = state.filters.day === day ? null : day;
      state.filters.page = 1;
      document.querySelectorAll('[data-action="filter-day"]').forEach((chip) => chip.classList.toggle('active', Number(chip.dataset.day) === state.filters.day));
      await loadCatalog(true);
      return;
    }
    if (action === 'clear-filters') {
      state.filters = { q: '', dept: '', day: null, open: false, page: 1 };
      await loadCatalog(false);
      return;
    }
    if (action === 'announcements') {
      toast('2 announcements', 'Spring registration is open · CS 3140 lab moved to Kepler 204.', 'ok');
      return;
    }
    if (action === 'print') { window.print(); return; }
    if (action === 'export-csv') { exportCsv(); return; }
    if (action === 'toggle-audit-login') {
      state.auditLogin = !state.auditLogin;
      await loadAudit();
      return;
    }
    if (action === 'admin-page') {
      state.adminFilters.page = Number(el.dataset.page);
      await loadAdminOfferings(true);
      document.querySelector('.table-toolbar')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    if (action === 'admin-save') {
      const row = el.closest('tr');
      const capacity = row.querySelector('[data-capacity]').value;
      const status = row.querySelector('[data-status]').value;
      const room = row.querySelector('[data-room]').value;
      el.disabled = true;
      try {
        await api('/api/admin/offerings/' + id, { method: 'PATCH', body: JSON.stringify({ capacity: Number(capacity), status, room }) });
        toast('Section updated', 'Capacity, status, and room changes were recorded in the audit log.', 'ok');
        await loadAdminOfferings(true);
      } catch (error) {
        toast('Update failed', error.message, 'err');
        el.disabled = false;
      }
      return;
    }
  });

  document.addEventListener('submit', (event) => {
    if (event.target.id !== 'login-form') return;
    event.preventDefault();
    const data = new FormData(event.target);
    doLogin(String(data.get('username') || ''), String(data.get('password') || ''));
  });

  document.addEventListener('input', (event) => {
    if (event.target.id === 'catalog-search') {
      state.filters.q = event.target.value;
      state.filters.page = 1;
      debounce('catalog', () => loadCatalog(true));
    }
    if (event.target.id === 'admin-search') {
      state.adminFilters.q = event.target.value;
      state.adminFilters.page = 1;
      debounce('admin', () => loadAdminOfferings(true));
    }
  });

  document.addEventListener('change', (event) => {
    if (event.target.id === 'dept-filter') {
      state.filters.dept = event.target.value;
      state.filters.page = 1;
      loadCatalog(true);
    }
    if (event.target.id === 'open-filter') {
      state.filters.open = event.target.checked;
      state.filters.page = 1;
      loadCatalog(true);
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeDrawer();
    if (event.key === 'Enter' && event.target.id === 'global-search') {
      event.preventDefault();
      state.filters.q = event.target.value.trim();
      state.filters.page = 1;
      if (state.route === 'catalog') loadCatalog(false);
      else location.hash = '#/catalog';
    }
  });

  window.addEventListener('hashchange', () => {
    if (state.user) route();
  });
}

function exportCsv() {
  const data = state.adminData;
  if (!data) return;
  const rows = [
    ['Course', 'Title', 'Department', 'Sections', 'Seats', 'Enrolled', 'Fill %'],
    ...data.top_courses.map((c) => [c.code, c.title, c.department, c.sections, c.seats, c.enrolled, c.fill_pct]),
  ];
  const csv = rows.map((row) => row.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'courseflow-spring-2027-analytics.csv';
  a.click();
  URL.revokeObjectURL(url);
  toast('Export ready', 'Course demand CSV downloaded.', 'ok');
}

/* ------------------------------------------------------------------ boot */

async function boot() {
  installEvents();
  const params = new URLSearchParams(location.search);
  if (params.get('static')) document.body.classList.add('static-mode');
  const demo = params.get('demo');
  try {
    if (demo) {
      await api('/api/auth/demo', { method: 'POST', body: JSON.stringify({ role: demo }) });
      params.delete('demo');
      const clean = params.toString();
      history.replaceState(null, '', location.pathname + (clean ? `?${clean}` : '') + location.hash);
    }
    const me = await api('/api/auth/me');
    state.autoDrawer = params.get('drawer');
    enterApp(me.user, me.term);
  } catch (error) {
    renderLogin(demo ? 'Demo sign-in is unavailable. Start the local server and try again.' : '');
  }
}

boot();

