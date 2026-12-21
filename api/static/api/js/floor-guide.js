
const API_BASE = '/api';
const FLOOR = Number(new URLSearchParams(location.search).get('floor')) || 1;

const TOKEN_KEY = 'universityAuthToken';
const REFRESH_KEY = 'universityRefreshToken';

const $ = s => document.querySelector(s);
const app = $('#app');

const fa = s => String(s ?? '').replace(/\d/g, d => '۰۱۲۳۴۵۶۷۸۹'[d]);

function toJalaliDate(isoDate) {
  if (!isoDate) return '';

  const date = new Date(`${isoDate}T12:00:00Z`);

  const parts = new Intl.DateTimeFormat(
    'en-US-u-ca-persian-nu-latn',
    {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      timeZone: 'UTC'
    }
  ).formatToParts(date);

  const values = Object.fromEntries(
    parts.map(part => [part.type, part.value])
  );

  return `${values.year}/${values.month}/${values.day}`;
}

const LABEL = {
  pending: 'تعیین نشده',
  confirmed: 'برگزار می‌شود',
  cancelled: 'لغو شده'
};

let TOKEN = localStorage.getItem(TOKEN_KEY) || '';
let USER = null;
let DAY = null;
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
    path === '/professor/login' ||
    path === '/education/login';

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
          ${s.date ? ' · ' + fa(toJalaliDate(s.date)) : ''}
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

      const scrollPosition = window.scrollY;

      try {
        await api(
          'POST',
          `/slots/${button.dataset.id}/status`,
          { status: button.dataset.st }
        );

        await reload();

        window.scrollTo({
          top: scrollPosition,
          behavior: 'instant'
        });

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

    <div class="card c">
      <div
        class="big"
        style="background:var(--soft2);color:var(--acc)"
      >
        🏫
      </div>

      <h2>ورود مسئول آموزش</h2>

      <div style="text-align:right;font-weight:700;font-size:14px">
        نام کاربری
      </div>

      <input id="eduuser" placeholder="نام کاربری">

      <div style="text-align:right;font-weight:700;font-size:14px">
        رمز عبور
      </div>

      <input id="edupw" type="password" placeholder="رمز عبور">

      <div class="err" id="ede"></div>

      <button class="btn" id="edl">ورود به پنل آموزش</button>
    </div>
    




  `
  ;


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

      await professorPage();

    } catch (e) {
      $('#pe').textContent = e.message;
    }
  };


  // Education Login

  $('#edl').onclick = async () => {
    const username = $('#eduuser').value.trim();
    const password = $('#edupw').value;

    $('#ede').textContent = '';

    try {
      const result = await api(
        'POST',
        '/education/login',
        {
          username,
          password
        }
      );

      setToken(result.token);
      setRefreshToken(result.refresh);

      USER = result.user;

      AUTO = false;
      location.hash = '#/education';

      await educationPage();

    } catch (e) {
      $('#ede').textContent = e.message;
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

  const dayQuery = DAY === null ? '' : `?day=${DAY}`;

  const data = await api(
    'GET',
    `/classes/${encodeURIComponent(code)}/schedule${dayQuery}`
  );

  if (DAY === null) {
    DAY = data.today;
  }

  app.innerHTML = `
    <h2>برنامه کلاس ${code}</h2>

    <div class="tabs">
      ${data.days.map((d, i) => `
        <button class="tab ${i === DAY ? 'on' : ''}" data-day="${i}">
          ${d.label}
          <small>${fa(toJalaliDate(d.date))}</small>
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



async function educationPage() {
  if (!['education', 'admin'].includes(USER?.role)) {
    USER = null;
    location.hash = '#/';
    return;
  }

  header('پنل مدیریت آموزش', '#/');

  let options = null;
  let schedules = [];
  let editing = null;

  const weekdays = [
    'شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه',
    'چهارشنبه', 'پنجشنبه', 'جمعه'
  ];

  const escapeHTML = value => String(value ?? '').replace(
    /[&<>"']/g,
    char => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;'
    })[char]
  );

  const loadSchedules = async (filters = {}) => {
  const params = new URLSearchParams();

  if (filters.search) {
    params.set('search', filters.search);
  }

  if (filters.weekday !== '') {
    params.set('weekday', filters.weekday);
  }

  if (filters.professor) {
    params.set('professor', filters.professor);
  }

  if (filters.semester) {
    params.set('semester', filters.semester);
  }

  const query = params.toString();

  const result = await api(
    'GET',
    '/education/schedules' + (query ? '?' + query : '')
  );

  schedules = result.schedules || [];
};

  const render = async () => {
  const filters = {
    search: $('#edu-search')?.value?.trim() || '',
    weekday: $('#edu-weekday')?.value || '',
    professor: $('#edu-professor-filter')?.value || '',
    semester: $('#edu-semester-filter')?.value || ''
  };

  loading();

  options = await api('GET', '/education/options');
  await loadSchedules(filters);

    app.innerHTML = `
      <div class="card">
        <h2>🏫 پنل مدیریت آموزش</h2>
        <p class="sub">
          خوش آمدید، ${escapeHTML(USER.name)}
        </p>

        <div style="
          display:grid;
          grid-template-columns:repeat(3,minmax(0,1fr));
          gap:8px;
          text-align:center;
        ">
          <div class="card">
            <b>${fa(schedules.length)}</b>
            <small style="display:block">برنامه نمایش‌داده‌شده</small>
          </div>

          <div class="card">
            <b>${fa(options.professors.length)}</b>
            <small style="display:block">استاد</small>
          </div>

          <div class="card">
            <b>${fa(options.classrooms.length)}</b>
            <small style="display:block">کلاس</small>
          </div>
        </div>

        <p>
          <a href="#/" id="logout" style="color:var(--b1)">
            خروج از حساب
          </a>
        </p>
      </div>

      <div class="card">
        <h2>جست‌وجو و فیلتر برنامه‌ها</h2>

        <button class="btn" id="edu-add" style="margin:12px 0 16px">
          ＋ افزودن برنامه جدید
        </button>

        <input
          id="edu-search"
          placeholder="نام درس، استاد یا کد کلاس"
          value="${escapeHTML(filters.search)}"
        >

        <select id="edu-weekday">
          <option value="" selected>همه روزها</option>
          ${weekdays.map((day, i) => `
            <option value="${i}" ${filters.weekday === String(i) ? 'selected' : ''}>
              ${day}
            </option>
          `).join('')}
        </select>

        <select id="edu-professor-filter">
          <option value="">همه استادها</option>
          ${options.professors.map(p => `
            <option value="${p.id}" ${filters.professor === String(p.id) ? 'selected' : ''}>
              ${escapeHTML(p.name)}
            </option>
          `).join('')}
        </select>

        <select id="edu-semester-filter">
          <option value="">همه نیم‌سال‌ها</option>
          ${options.semesters.map(s => `
            <option value="${s.id}" ${filters.semester === String(s.id) ? 'selected' : ''}>
              ${escapeHTML(s.title)}
            </option>
          `).join('')}
        </select>

        <button class="btn" id="edu-filter">
          اعمال فیلتر
        </button>

        <button class="btn l" id="edu-reset">
          پاک کردن فیلترها
        </button>
      </div>

      <div id="edu-form-container"></div>

      <h2>فهرست برنامه‌های کلاسی</h2>

      <p class="sub">
        تعداد نتایج: ${fa(schedules.length)}
      </p>

      <div id="edu-list">
        ${schedules.length ? schedules.map(s => `
          <div class="card">
            <div class="row" style="justify-content:space-between">
              <h3>${escapeHTML(s.classroom)}</h3>
              <span class="pill">${escapeHTML(s.weekdayLabel)}</span>
            </div>

            <b>${escapeHTML(s.courseTitle)}</b>

            <p class="sub">
              کد درس: ${escapeHTML(s.courseCode)}
            </p>

            <p>
              استاد: ${escapeHTML(s.professorName)}
            </p>

            <p>
              ساعت:
              ${fa(s.startTime)} تا ${fa(s.endTime)}
            </p>

            <p class="sub">
              ${escapeHTML(s.weekTypeLabel)}
              ·
              ${escapeHTML(s.semesterTitle)}
            </p>

            <div class="acts">
              <button
                class="y"
                data-edit="${s.id}"
              >
                ویرایش
              </button>

              <button
                class="n"
                data-delete="${s.id}"
              >
                حذف
              </button>
            </div>
          </div>
        `).join('') : `
          <div class="card c">
            برنامه‌ای پیدا نشد.
          </div>
        `}
      </div>
    `;

    $('#logout').onclick = e => {
      e.preventDefault();
      logout();
    };

    $('#edu-add').onclick = () => {
      editing = null;
      showForm();

      setTimeout(() => {
        $('#edu-form-container')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        });
      }, 100);
    };
    $('#edu-filter').onclick = render;
    
    $('#edu-reset').onclick = () => {
      $('#edu-search').value = '';
      $('#edu-weekday').value = '';
      $('#edu-professor-filter').value = '';
      $('#edu-semester-filter').value = '';
      render();
    };

    $('#edu-search').onkeydown = e => {
      if (e.key === 'Enter') render();
    };

    app.querySelectorAll('[data-edit]').forEach(button => {
  button.addEventListener('click', () => {
    const id = Number(button.dataset.edit);

    editing = schedules.find(s => Number(s.id) === id);

    if (!editing) {
      console.error('Schedule not found:', id, schedules);
      alert('اطلاعات این برنامه پیدا نشد.');
      return;
    }

    console.log('Editing schedule:', editing);
    showForm();

    document.querySelector('#edu-form-container')
      ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
});

    app.querySelectorAll('[data-delete]').forEach(button => {
      button.onclick = async () => {
        const id = Number(button.dataset.delete);

        if (!confirm(
          'از حذف این برنامه مطمئن هستید؟\n' +
          'سوابق وقوع کلاس وابسته به آن نیز حذف خواهد شد.'
        )) return;

        try {
          await api('DELETE', `/education/schedules/${id}`);
          alert('برنامه با موفقیت حذف شد.');
          editing = null;
          await render();
        } catch (e) {
          alert(e.message);
        }
      };
    });
  };

  const showForm = () => {
    const item = editing;

    const getTimeParts = (value, fallback) => {
  const time = (value || fallback).slice(0, 5);
  const [hour, minute] = time.split(':');

  return { hour, minute };
};

const hourOptions = selected => {
  return Array.from({ length: 15 }, (_, i) => {
    const value = String(i + 8).padStart(2, '0');

    return `
      <option value="${value}" ${selected === value ? 'selected' : ''}>
        ${value}
      </option>
    `;
  }).join('');
};

const minuteOptions = selected => {
  return [0, 15, 30, 45].map(i => {
    const value = String(i).padStart(2, '0');

    return `
      <option value="${value}" ${selected === value ? 'selected' : ''}>
        ${value}
      </option>
    `;
  }).join('');
};

const start = getTimeParts(item?.startTime, '08:00');
const end = getTimeParts(item?.endTime, '10:00');

    $('#edu-form-container').innerHTML = `
      <div class="card">
        <h2>
          ${item ? 'ویرایش برنامه' : 'ثبت برنامه جدید'}
        </h2>

        <form id="edu-schedule-form">

          <label>نیم‌سال</label>
          <select name="semesterId" required>
            ${options.semesters.map(s => `
              <option value="${s.id}"
                ${item?.semesterId === s.id ? 'selected' : ''}>
                ${escapeHTML(s.title)}
              </option>
            `).join('')}
          </select>

          <label>کلاس</label>
          <select name="classroomId" required>
            ${options.classrooms.map(c => `
              <option value="${c.id}"
                ${item?.classroomId === c.id ? 'selected' : ''}>
                ${escapeHTML(c.code)}
                · بخش ${escapeHTML(c.section)}
                · طبقه ${fa(c.floor)}
              </option>
            `).join('')}
          </select>

          <label>درس</label>
          <select name="courseId" required>
            ${options.courses.map(c => `
              <option value="${c.id}"
                ${item?.courseId === c.id ? 'selected' : ''}>
                ${escapeHTML(c.title)}
                (${escapeHTML(c.code)})
              </option>
            `).join('')}
          </select>

          <label>استاد</label>
          <select name="professorId" required>
            ${options.professors.map(p => `
              <option value="${p.id}"
                ${item?.professorId === p.id ? 'selected' : ''}>
                ${escapeHTML(p.name)}
              </option>
            `).join('')}
          </select>

          <label>روز هفته</label>
          <select name="weekday" required>
            ${weekdays.map((day, i) => `
              <option value="${i}"
                ${item?.weekday === i ? 'selected' : ''}>
                ${day}
              </option>
            `).join('')}
          </select>

          <label>نوع هفته</label>
          <select name="weekType" required>
            <option value="all"
              ${!item || item.weekType === 'all' ? 'selected' : ''}>
              تمام هفته‌ها
            </option>
            <option value="even"
              ${item?.weekType === 'even' ? 'selected' : ''}>
              هفته زوج
            </option>
            <option value="odd"
              ${item?.weekType === 'odd' ? 'selected' : ''}>
              هفته فرد
            </option>
          </select>

          
        <label>ساعت شروع کلاس</label>
          <div class="time-picker">
            <div class="time-field">
              <span>ساعت</span>
              <select name="startHour" required>
                ${hourOptions(start.hour)}
              </select>
            </div>

            <span class="time-separator">:</span>

            <div class="time-field">
              <span>دقیقه</span>
              <select name="startMinute" required>
                ${minuteOptions(start.minute)}
              </select>
            </div>
          </div>

          <label>ساعت پایان کلاس</label>
          <div class="time-picker">
            <div class="time-field">
              <span>ساعت</span>
              <select name="endHour" required>
                ${hourOptions(end.hour)}
              </select>
            </div>

            <span class="time-separator">:</span>

            <div class="time-field">
              <span>دقیقه</span>
              <select name="endMinute" required>
                ${minuteOptions(end.minute)}
              </select>
            </div>
          </div>

          <label>تاریخ شروع (اختیاری)</label>
            <input
              type="text"
              data-jdp
              data-jdp-target-value-input="#valid-from-gregorian"
              data-jdp-target-value-type="gregorian"
              placeholder="انتخاب تاریخ شمسی"
              value="${item?.validFrom ? toJalaliDate(item.validFrom) : ''}"
            >
            <input
              type="hidden"
              id="valid-from-gregorian"
              name="validFrom"
              value="${item?.validFrom || ''}"
            >

            <label>تاریخ پایان (اختیاری)</label>
            <input
              type="text"
              data-jdp
              data-jdp-target-value-input="#valid-until-gregorian"
              data-jdp-target-value-type="gregorian"
              placeholder="انتخاب تاریخ شمسی"
              value="${item?.validUntil ? toJalaliDate(item.validUntil) : ''}"
            >
            <input
              type="hidden"
              id="valid-until-gregorian"
              name="validUntil"
              value="${item?.validUntil || ''}"
            >
          <div class="err" id="edu-form-error"></div>

          <button class="btn" type="submit">
            ${item ? 'ذخیره تغییرات' : 'ثبت برنامه'}
          </button>

          <button
            class="btn l"
            type="button"
            id="edu-cancel"
          >
            انصراف
          </button>
        </form>
      </div>
    `;

    jalaliDatepicker.startWatch({
      targetValueInput: 'attr',
      targetValueType: 'attr',
      persianDigits: true
    });

    $('#edu-cancel').onclick = () => {
      $('#edu-form-container').innerHTML = '';
      editing = null;
    };

    $('#edu-schedule-form').onsubmit = async e => {
      e.preventDefault();

      const form = e.currentTarget;
      const values = Object.fromEntries(new FormData(form));

      const payload = {
        semesterId: Number(values.semesterId),
        classroomId: Number(values.classroomId),
        courseId: Number(values.courseId),
        professorId: Number(values.professorId),
        weekday: Number(values.weekday),
        weekType: values.weekType,
        startTime: `${values.startHour}:${values.startMinute}`,
        endTime: `${values.endHour}:${values.endMinute}`,
        validFrom: values.validFrom || null,
        validUntil: values.validUntil || null
      };

      const submit = form.querySelector('[type="submit"]');
      const error = $('#edu-form-error');

      submit.disabled = true;
      error.textContent = '';

      try {
        await api(
          item ? 'PUT' : 'POST',
          item
            ? `/education/schedules/${item.id}`
            : '/education/schedules',
          payload
        );

        alert(item ? 'برنامه ویرایش شد.' : 'برنامه ثبت شد.');

        editing = null;
        await render();

      } catch (e) {
        error.textContent = e.message;
        submit.disabled = false;
      }
    };
  };

  try {
    await render();
  } catch (e) {
    errorBox(e);
  }
}



async function route() {
  try {
    // بررسی نشست قبلی فقط یک بار انجام می‌شود.
    if (AUTO) {
      AUTO = false;

      if (TOKEN) {
        try {
          USER = await api('GET', '/me');

          const targets = {
              professor: '#/prof',
              education: '#/education',
              student: '#/floor',
              admin: '#/education'
          };

          const target = targets[USER.role] || '#/';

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

    if (parts[0] === 'education') {
      return await educationPage();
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

