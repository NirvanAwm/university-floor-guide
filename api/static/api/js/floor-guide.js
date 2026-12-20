
const API_BASE = '/api';
const FLOOR = Number(new URLSearchParams(location.search).get('floor')) || 1;

const TOKEN_KEY = 'universityAuthToken';
const REFRESH_KEY = 'universityRefreshToken';

const $ = s => document.querySelector(s);
const app = $('#app');

const fa = s => String(s ?? '').replace(/\d/g, d => '۰۱۲۳۴۵۶۷۸۹'[d]);

const LABEL = {
  pending: 'تعیین نشده',
  confirmed: 'برگزار می‌شود',
  cancelled: 'لغو شده'
};

let TOKEN = localStorage.getItem(TOKEN_KEY) || '';
let USER = null;
let DAY = (new Date().getDay() + 1) % 7;
let AUTO = true;
let refreshing = null;


// ==============================
// Authentication & API
// ==============================

async function refreshAccessToken() {
  const refresh = localStorage.getItem(REFRESH_KEY);

  if (!refresh) {
    throw new Error('نشست شما منقضی شده است. دوباره وارد شوید.');
  }

  if (!refreshing) {
    refreshing = (async () => {
      const response = await fetch(API_BASE + '/token/refresh/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ refresh })
      });

      let data = {};

      try {
        data = await response.json();
      } catch (e) {}

      if (!response.ok || !data.access) {
        throw new Error(
          data.detail || 'نشست شما منقضی شده است. دوباره وارد شوید.'
        );
      }

      setToken(data.access);

      if (data.refresh) {
        setRefreshToken(data.refresh);
      }
    })().finally(() => {
      refreshing = null;
    });
  }

  return refreshing;
}


async function api(method, path, body, retry = true) {
  const response = await fetch(API_BASE + path, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(TOKEN ? { Authorization: 'Bearer ' + TOKEN } : {})
    },
    body: body !== undefined ? JSON.stringify(body) : undefined
  });

  // درخواست‌های ورود نباید با Refresh Token تکرار شوند.
  const isLoginRequest =
    path === '/student/login' ||
    path === '/professor/login';

  if (response.status === 401 && retry && !isLoginRequest && TOKEN) {
    try {
      await refreshAccessToken();

      return await api(method, path, body, false);

    } catch (e) {
      logout();
      throw e;
    }
  }

  let data = {};

  try {
    data = await response.json();
  } catch (e) {}

  if (!response.ok) {
    throw new Error(data.detail || 'درخواست ناموفق بود.');
  }

  return data;
}


function setToken(token) {
  TOKEN = token || '';

  if (TOKEN) {
    localStorage.setItem(TOKEN_KEY, TOKEN);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}


function setRefreshToken(token) {
  if (token) {
    localStorage.setItem(REFRESH_KEY, token);
  } else {
    localStorage.removeItem(REFRESH_KEY);
  }
}


// ==============================
// Theme
// ==============================

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;

  localStorage.setItem('theme', theme);

  $('#th').textContent = theme === 'dark' ? '☀️' : '🌙';
}

setTheme(
  localStorage.getItem('theme') ||
  (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
);

$('#th').onclick = () => {
  setTheme(
    document.documentElement.dataset.theme === 'dark'
      ? 'light'
      : 'dark'
  );
};


// ==============================
// General UI
// ==============================

function header(title, back) {
  $('#ht').textContent = 'دانشگاه آزاد اسلامی · دانشکده مهندسی';
  $('#hs').textContent = title;

  $('#bk').hidden = !back;

  $('#bk').onclick = () => {
    location.hash = back || '#/';
  };
}


function loading() {
  app.innerHTML = '<p class="sub c">در حال بارگذاری…</p>';
}


function errorBox(e) {
  app.innerHTML = `
    <div class="card">
      <p class="err">${e.message || 'خطا در دریافت اطلاعات'}</p>
      <button class="btn l" onclick="location.reload()">
        تلاش دوباره
      </button>
    </div>
  `;
}


function logout() {
  setToken('');
  setRefreshToken('');

  USER = null;
  AUTO = false;

  if (location.hash === '#/' || location.hash === '') {
    home();
  } else {
    location.hash = '#/';
  }
}


// ==============================
// Schedule Cards
// ==============================

function slotCard(s, editable = false, showClass = false) {
  if (s.free) {
    return `
      <div class="slot free">
        <div class="mid">
          <span class="badge b-free">بدون برنامه</span>
          <b>ساعت آزاد</b>
          <span class="time">${fa(s.time)}</span>
        </div>
      </div>
    `;
  }

  return `
    <div class="slot s-${s.status}">
      <div class="top">
        <span>
          ${showClass ? 'کلاس ' + s.classCode + ' · ' : ''}
          کد درس: ${fa(s.courseCode)}
        </span>
      </div>

      <div class="mid">
        <span class="badge b-${s.status}">
          ${LABEL[s.status] || s.status}
        </span>

        <h3>${s.title}</h3>

        <span class="time">${fa(s.time)}</span>
      </div>

      <div class="top">
        <span>استاد: ${s.teacher}</span>
      </div>

      <div class="top">
        <span>
          📅 ${s.weekdayLabel || 'روز نامشخص'}
          ${s.date ? ' · ' + fa(s.date) : ''}
        </span>
      </div>

      ${editable ? `
        <div class="acts">
          <button
            class="y ${s.status === 'confirmed' ? 'on' : ''}"
            data-id="${s.id}"
            data-st="confirmed"
          >
            ✓ برگزار می‌شود
          </button>

          <button
            class="n ${s.status === 'cancelled' ? 'on' : ''}"
            data-id="${s.id}"
            data-st="cancelled"
          >
            ✕ لغو کلاس
          </button>

          <button
            class="p ${s.status === 'pending' ? 'on' : ''}"
            data-id="${s.id}"
            data-st="pending"
          >
            ◷ تعیین نشده
          </button>
        </div>
      ` : ''}
    </div>
  `;
}

function bindStatus(reload) {
  app.querySelectorAll('.acts button').forEach(button => {
    button.onclick = async () => {
      button.disabled = true;

      try {
        await api(
          'POST',
          `/slots/${button.dataset.id}/status`,
          { status: button.dataset.st }
        );

        await reload();

      } catch (e) {
        alert(e.message);
        button.disabled = false;
      }
    };
  });
}


// ==============================
// Login Page
// ==============================

async function home() {
  header('سیستم راهنمای طبقات · طبقه ' + fa(FLOOR));

  app.innerHTML = `
    <p class="sub" style="color:var(--acc);margin:0">
      خوش آمدید
    </p>

    <h2>برای ورود، نوع کاربری خود را انتخاب کنید</h2>

    <p class="sub">
      این ایستگاه مخصوص طبقه ${fa(FLOOR)} است.
    </p>

    <div class="card c">
      <div class="big">🎓</div>

      <h2>ورود دانشجو</h2>

      <div style="text-align:right;font-weight:700;font-size:14px">
        شماره دانشجویی
      </div>

      <input id="sid" inputmode="numeric" placeholder="شماره دانشجویی">

      <div style="text-align:right;font-weight:700;font-size:14px">
        رمز عبور
      </div>

      <input id="spw" type="password" placeholder="رمز عبور">

      <div class="err" id="se"></div>

      <button class="btn" id="sl">ورود دانشجو</button>
    </div>

    <div class="card c">
      <div
        class="big"
        style="background:var(--soft2);color:var(--acc)"
      >
        👤
      </div>

      <h2>ورود استاد</h2>

      <div style="text-align:right;font-weight:700;font-size:14px">
        کد ملی
      </div>

      <input
        id="nc"
        inputmode="numeric"
        maxlength="10"
        placeholder="کد ملی"
      >

      <div style="text-align:right;font-weight:700;font-size:14px">
        رمز عبور
      </div>

      <input id="ppw" type="password" placeholder="رمز عبور">

      <div class="err" id="pe"></div>

      <button class="btn" id="pl">ورود به پنل استاد</button>
    </div>
  `;


  // Student Login

  $('#sl').onclick = async () => {
    const id = $('#sid').value.trim();
    const password = $('#spw').value;

    $('#se').textContent = '';

    try {
      const result = await api(
        'POST',
        '/student/login',
        {
          studentId: id,
          password
        }
      );

      setToken(result.token);
      setRefreshToken(result.refresh);

      USER = result.user;

      AUTO = false;
      location.hash = '#/floor';

      if (location.hash === '#/floor') {
        await floorPage();
      }

    } catch (e) {
      $('#se').textContent = e.message;
    }
  };


  // Professor Login

  $('#pl').onclick = async () => {
    const code = $('#nc').value.trim();
    const password = $('#ppw').value;

    $('#pe').textContent = '';

    try {
      const result = await api(
        'POST',
        '/professor/login',
        {
          nationalCode: code,
          password
        }
      );

      setToken(result.token);
      setRefreshToken(result.refresh);

      USER = result.user;

      AUTO = false;
      location.hash = '#/prof';

      if (location.hash === '#/prof') {
        await professorPage();
      }

    } catch (e) {
      $('#pe').textContent = e.message;
    }
  };
}


// ==============================
// Floor Page
// ==============================

async function floorPage() {
  header('طبقه ' + fa(FLOOR) + ' — کلاس‌ها', '#/');

  loading();

  const data = await api('GET', `/floors/${FLOOR}`);

  const sections = data.sections || [];

  app.innerHTML = `
    <h2>کلاس‌های طبقه ${fa(FLOOR)}</h2>

    <p class="sub">
      بخش مورد نظر خود را انتخاب کنید.

      <a
        href="#/"
        id="logout"
        style="color:var(--b1)"
      >
        خروج از حساب
      </a>
    </p>
  ` + sections.map(s => `
    <div class="card row" data-section="${s.id}">
      <div class="ic">${s.id}</div>

      <div class="t">
        <b>کلاس‌های بخش ${s.id}</b>

        <small>تعداد کلاس‌ها: ${fa(s.count)}</small>

        <br>

        <span class="pill">
          ${fa(s.from)} تا ${fa(s.to)}
        </span>
      </div>

      ‹
    </div>
  `).join('');

  $('#logout').onclick = e => {
    e.preventDefault();
    logout();
  };

  app.querySelectorAll('[data-section]').forEach(el => {
    el.onclick = () => {
      location.hash = `#/section/${encodeURIComponent(el.dataset.section)}`;
    };
  });
}


// ==============================
// Section Page
// ==============================

async function sectionPage(id) {
  header(`بخش ${id} — کلاس‌ها`, '#/floor');

  loading();

  const data = await api(
    'GET',
    `/floors/${FLOOR}/sections/${encodeURIComponent(id)}`
  );

  const classes = data.classes || [];

  app.innerHTML = `
    <h2>لیست کلاس‌های بخش ${id}</h2>

    <p class="sub">
      ${fa(classes.length)} کلاس در این بخش
    </p>
  ` + classes.map(code => `
    <div class="card row" data-class="${code}">
      <div class="ic">⌂</div>

      <div class="t">
        <b>${code}</b>
        <small>کلاس درس · طبقه ${fa(FLOOR)}</small>
      </div>

      ‹
    </div>
  `).join('');

  app.querySelectorAll('[data-class]').forEach(el => {
    el.onclick = () => {
      location.hash = `#/class/${encodeURIComponent(el.dataset.class)}`;
    };
  });
}


// ==============================
// Class Schedule Page
// ==============================

async function classPage(code) {
  header(`کلاس ${code}`, '#/floor');

  loading();

  const data = await api(
    'GET',
    `/classes/${encodeURIComponent(code)}/schedule?day=${DAY}`
  );

  if (!Number.isInteger(DAY)) {
    DAY = data.today;
  }

  app.innerHTML = `
    <h2>برنامه کلاس ${code}</h2>

    <div class="tabs">
      ${data.days.map((d, i) => `
        <button class="tab ${i === DAY ? 'on' : ''}" data-day="${i}">
          ${d.label}
          <small>${fa(d.date.slice(5))}</small>
        </button>
      `).join('')}
    </div>
  ` + (data.slots || []).map(s => slotCard(s, false)).join('');

  app.querySelectorAll('[data-day]').forEach(el => {
    el.onclick = () => {
      DAY = Number(el.dataset.day);
      route();
    };
  });
}


// ==============================
// Professor Page
// ==============================

async function professorPage() {
  if (USER?.role !== 'professor') {
    USER = null;
    location.hash = '#/';
    return;
  }

  header('پنل استاد', '#/');

  loading();

  const data = await api('GET', '/professor/today');

  const slots = data.slots || [];

  app.innerHTML = `
    <div class="card">
      <b style="font-size:18px">${data.professor.name}</b>

      <p class="sub" style="margin:4px 0 0">
        ${data.professor.faculty || ''}
      </p>
    </div>

    <p class="sub">
    <a href="#/" id="logout" style="color:var(--b1)">
      خروج از حساب
    </a>
    </p>

    <h2>برنامه هفتگی</h2>
  ` + (
    slots.length
      ? slots.map(s => slotCard(s, true, true)).join('')
      : '<p class="sub">در این هفته کلاسی ندارید.</p>'
  );

  $('#logout').onclick = e => {
  e.preventDefault();
  logout();
  };

  bindStatus(professorPage);
}


// ==============================
// Main Router
// ==============================

async function route() {
  try {
    // بررسی نشست قبلی فقط یک بار انجام می‌شود.
    if (AUTO) {
      AUTO = false;

      if (TOKEN) {
        try {
          USER = await api('GET', '/me');

          const target =
            USER.role === 'professor' ? '#/prof' : '#/floor';

          // فقط در صورت تفاوت آدرس، مسیر را تغییر بده.
          if (location.hash !== target) {
            location.hash = target;
            return;
          }

          // اگر آدرس از قبل درست است، ادامه بده.
          // این همان اصلاح اصلی مشکل قبلی است.

        } catch (e) {
          setToken('');
          setRefreshToken('');
          USER = null;
        }
      }
    }

    const parts = location.hash
      .replace(/^#\/?/, '')
      .split('/')
      .filter(Boolean);

    if (!parts.length) {
      return home();
    }

    if (parts[0] === 'floor') {
      return await floorPage();
    }

    if (parts[0] === 'section') {
      return await sectionPage(
        decodeURIComponent(parts[1] || '')
      );
    }

    if (parts[0] === 'class') {
      return await classPage(
        decodeURIComponent(parts[1] || '')
      );
    }

    if (parts[0] === 'prof') {
      return await professorPage();
    }

    return home();

  } catch (e) {
    errorBox(e);
  }
}


// ==============================
// Browser Events
// ==============================

window.addEventListener('hashchange', () => {
  route();
});


// ==============================
// Application Start
// ==============================

route();

