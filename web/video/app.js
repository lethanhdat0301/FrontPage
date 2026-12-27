/* Trang thiết lập và tạo video bản tin. Cần máy chủ video/server.py (chạy video\run.bat).
   Bản tin tuần: tin và lời nằm trong issue-tuan.js; không có file đó thì lấy issue.js, lời đọc từ autovtv/from-issue.js. Bản tin ngày: issue-ngay.js.
   Thiết lập và lời đã sửa được nhớ trong trình duyệt theo từng số bản tin. */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const daily = window.DAILY_PAGE && new URLSearchParams(location.search).get('ky') !== 'tuan' ? window.DAILY_PAGE : null;   // có bản tin ngày thì mở trước
  const newer = window.WEEKLY_PAGE && !(window.FRONT_PAGE && window.FRONT_PAGE.issue.week > window.WEEKLY_PAGE.issue.week);
  const weekPage = newer ? window.WEEKLY_PAGE : window.FRONT_PAGE;   // server.py chọn giống vậy
  const page = daily || weekPage, spoken = window.AUTOVTV, form = $('form');
  const STEP = { giong: 'Đọc thử giọng', xem: 'Xem trước hình', video: 'Dựng video' };
  const DONE = { giong: 'Giọng đọc đã xong', xem: 'Ảnh xem trước đã xong', video: 'Video đã xong' };

  function notice(html) { $('notice').innerHTML = html; $('notice').hidden = false; }
  if (!page || !spoken) { notice('Chưa có số bản tin. Kiểm tra file web/issue.js.'); return; }

  const week = Number((/W(\d+)/.exec(page.issue.week) || [])[1]) || page.issue.week;
  const dayName = (p) => p.issue.day.split('-').slice(1).reverse().map(Number).join('/');
  const issueName = daily ? `ngày ${dayName(daily)}` : `tuần ${week}`;
  $('intro').textContent = `Chọn tin của ${issueName}, chỉnh lời đọc, giọng và hình, rồi dựng thành video để chiếu trong giao ban.`;

  if (window.DAILY_PAGE && weekPage) {
    const weekly = Number((/W(\d+)/.exec(weekPage.issue.week) || [])[1]);
    $('issues').innerHTML = [['./', `Ngày ${dayName(window.DAILY_PAGE)}`, daily], ['./?ky=tuan', `Tuần ${weekly}`, !daily]]
      .map(([href, name, on]) => `<a class="chip" href="${href}"${on ? ' aria-current="page"' : ''}>${name}</a>`).join('');
    $('issues').hidden = false;
  }

  /* Lời mở và lời kết không nhắc số tin cụ thể, để đổi lựa chọn thì lời vẫn đúng. */
  const SOURCE_LINE = /^Tin do \d+ nguồn đưa\.?$/;   // người dẫn không đọc số nguồn; số này vẫn hiện trên hình
  const written = Boolean(page.opening);           // số bản tin có sẵn lời đọc cho video
  const parts = written ? [
    { key: 'mo', id: null, name: 'Lời mở đầu', lines: page.opening },
    ...page.stories.map((s) => ({ key: String(s.id), id: s.id, name: s.headline || s.title, note: s.source || `${s.sources} nguồn`, lines: s.lines })),
    { key: 'ket', id: null, name: 'Lời kết', lines: page.closing }
  ] : [
    { key: 'mo', id: null, name: 'Lời mở đầu', lines: [`Kính chào quý vị đến với bản tin công nghệ tuần ${week}.`, 'Sau đây là những tin đáng chú ý trong tuần.'] },
    ...page.stories.map((s, i) => ({ key: String(s.id), id: s.id, name: s.title, note: `${s.sources} nguồn`, lines: spoken.stories[i].script.filter((l) => !SOURCE_LINE.test(l)) })),
    { key: 'ket', id: null, name: 'Lời kết', lines: ['Cảm ơn quý vị đã theo dõi.'] }
  ];
  const storyKeys = parts.filter((p) => p.id !== null).map((p) => p.key);

  let server = null, job = null, timer = 0, sending = false, shownJob = '';
  const memory = `tech-pulse-video:${page.issue.week}${page === window.WEEKLY_PAGE ? ':tuan' : ''}`;
  const FORMAT = 3;   // tăng số này khi đổi mặc định của tin, ảnh người dẫn và cách đọc tên riêng; lời đã sửa vẫn được giữ
  const fresh = { on: ['mo', ...(written ? storyKeys : storyKeys.slice(0, 3)), 'ket'], photo: '', format: FORMAT };
  const state = { ...fresh, text: {}, open: '', form: {}, voice: {}, format: 0 };
  try { Object.assign(state, JSON.parse(localStorage.getItem(memory)) || {}); } catch (error) { /* bản nhớ hỏng thì dùng mặc định */ }
  if (state.format !== FORMAT) { Object.assign(state, fresh); delete state.form.words; }
  const save = () => { try { localStorage.setItem(memory, JSON.stringify(state)); } catch (error) { /* trình duyệt chặn thì thôi */ } };

  if (typeof state.voice !== 'object') state.voice = {};   // bản nhớ cũ chỉ có một giọng

  const DEFAULTS = {
    presenter: 'that', mode: 'fast',
    pitch: '1', music: written ? '0.5' : '1', listen: true, title: `Bản tin công nghệ ${issueName}`, shirt: 'xanh', hair: 'nau',
    images: true, captions: true
  };

  const presenter = () => form.elements.presenter.value;
  const textOf = (p) => state.text[p.key] ?? p.lines.join('\n');
  const linesOf = (p) => textOf(p).split('\n').map((l) => l.trim()).filter((l) => l && !SOURCE_LINE.test(l));
  const chosen = () => parts.filter((p) => state.on.includes(p.key) && linesOf(p).length);

  // ---- vẽ ----
  function drawParts() {
    $('parts').innerHTML = parts.map((p) => {
      const on = state.on.includes(p.key), open = state.open === p.key;
      return `<div class="part${on ? '' : ' off'}">
        <div class="part-h">
          <label><input type="checkbox" data-on="${p.key}"${on ? ' checked' : ''}><span>${esc(p.name)}</span></label>
          ${p.note ? `<small>${esc(p.note)}</small>` : ''}
          <button type="button" class="link" data-open="${p.key}" aria-expanded="${open}" aria-label="${open ? 'Đóng' : 'Sửa lời'}: ${esc(p.name)}">${open ? 'Đóng' : 'Sửa lời'}</button>
        </div>
        ${open ? `<textarea data-text="${p.key}" rows="${Math.min(12, p.lines.length + 4)}" aria-label="Lời đọc: ${esc(p.name)}">${esc(textOf(p))}</textarea>` : ''}
      </div>`;
    }).join('');
  }

  function drawVoices() {
    const select = form.elements.voice, list = server.voices.filter((v) => presenter() === 'that' || v.gender === 'nữ');
    select.innerHTML = list.map((v) => `<option value="${esc(v.name)}">${esc(v.name)} (${v.gender}, miền ${v.region}, ${v.style})</option>`).join('');
    select.value = list.some((v) => v.name === state.voice[presenter()]) ? state.voice[presenter()] : 'Trúc Ly';   // giọng nữ trẻ, sáng nhất trong các giọng miền Bắc
  }

  function drawPhotos() {
    if (!server.photos.includes(state.photo)) state.photo = server.photos[0];
    $('photos').innerHTML = server.photos.map((name, i) => `<label class="photo"><input type="radio" name="photo" value="${esc(name)}"${name === state.photo ? ' checked' : ''} aria-label="Ảnh ${i + 1}"><img src="/api/video/photo/${encodeURIComponent(name)}" alt=""></label>`).join('');
  }

  function drawPresenter() {
    form.querySelectorAll('[data-for]').forEach((el) => { el.hidden = el.dataset.for !== presenter(); });
    drawVoices();
    const lack = [];
    if (server.missing.length) lack.push(`Chưa dựng được hình, máy còn thiếu: ${esc(server.missing.join(', '))}.`);
    if (presenter() === 'that' && server.gpu) lack.push(`Chưa dựng được video người thật: ${esc(server.gpu)}. Chép <code>video/.env.example</code> thành <code>video/.env</code>, đặt <code>GPU_GIT=origin</code> (qua GitHub) hoặc <code>GPU_HOST</code> (SSH) rồi tải lại trang. Đọc thử giọng và xem trước hình vẫn dùng được.`);
    $('notice').innerHTML = lack.join('<br>');
    $('notice').hidden = !lack.length;
    drawRun();
  }

  const clock = (s) => (s < 60 ? `${Math.round(s)} giây` : `${Math.floor(s / 60)} phút ${Math.round(s % 60)} giây`);

  function drawRun() {
    const picked = chosen(), stories = picked.filter((p) => p.id !== null).length;
    const lines = picked.flatMap(linesOf);
    const seconds = lines.reduce((sum, l) => sum + l.replace(/\{([^|{}]+)\|[^|{}]+\}/g, '$1').split(/\s+/).length / 3.8 + 0.5, presenter() === 'that' ? 6.5 : 2.3);
    $('estimate').innerHTML = stories ? `<b>${stories} tin, khoảng ${clock(seconds)}</b>${presenter() === 'that' ? 'Người dẫn tạo trên server GPU. Ảnh xem trước để người dẫn ngồi yên.' : 'Dựng miễn phí trên máy này.'}` : '<b>Chưa chọn tin nào</b>Đánh dấu ít nhất một tin.';
    const busy = sending || (job && job.state === 'running');
    $('actions').innerHTML = ['giong', 'xem', 'video'].map((s) => `<button type="button" class="btn${s === 'video' ? ' main' : ''}" data-step="${s}"${busy || !stories || (s !== 'giong' && server.missing.length) || (s === 'video' && presenter() === 'that' && server.gpu) ? ' disabled' : ''}>${STEP[s]}</button>`).join('');
  }

  const url = (id, name, time) => `/api/video/file/${id}/${name}?${time}`;

  function drawJob() {
    const box = $('job');
    box.hidden = !job;
    if (!job) return;
    const running = job.state === 'running', last = job.log[job.log.length - 1] || 'Đang chuẩn bị...';
    const head = running ? STEP[job.step] : job.state === 'done' ? DONE[job.step] : job.state === 'cancelled' ? 'Đã dừng' : `${STEP[job.step]} không thành công`;
    const key = `${job.id} ${job.step} ${job.state}`;
    if (key !== shownJob) {   // chỉ dựng lại khung khi đổi trạng thái, để không ngắt tiếng đang nghe
      shownJob = key;
      let media = '';
      if (job.state === 'done') {
        const f = job.files, name = job.step;
        if (name === 'giong' && f.giong) media = `<audio controls src="${url(job.id, 'giong', f.giong)}"></audio><button type="button" class="link" data-renew>Đọc lại bản khác</button>`;
        else if (name === 'xem' && f.xem) media = `<a href="${url(job.id, 'xem', f.xem)}" target="_blank"><img src="${url(job.id, 'xem', f.xem)}" alt="Các khung hình tiêu biểu của video"></a>`;
        else if (f[name]) media = `<video controls preload="metadata" src="${url(job.id, name, f[name])}"></video>`;
      }
      box.innerHTML = `<div class="job-h"><h2 class="sec-t">${esc(head)}</h2>${running ? '<button type="button" class="btn" data-cancel>Dừng</button>' : ''}</div>
        ${running ? '<progress max="1"></progress>' : ''}<p class="now"></p>${media}
        <details${job.state === 'failed' ? ' open' : ''}><summary>Nhật ký</summary><pre class="log" tabindex="0"></pre></details>`;
    }
    const bar = box.querySelector('progress');
    if (bar) { if (job.progress === null) bar.removeAttribute('value'); else bar.value = job.progress; }
    box.querySelector('.now').textContent = running
      ? `${last.trim()}${job.progress === null ? '' : ` ${Math.round(job.progress * 100)}%`} (${clock(job.seconds)})`
      : job.state === 'failed' ? last.trim() : `Mất ${clock(job.seconds)}.`;
    const log = box.querySelector('.log'), text = job.log.join('\n');
    if (log.textContent !== text) { log.textContent = text; log.scrollTop = log.scrollHeight; }
  }

  function drawMade() {
    $('made').innerHTML = server.videos.length ? `<h2 class="sec-t">Video đã dựng</h2><ul>${server.videos.map((v) => {
      const link = url(v.id, 'video', v.files.video);
      const when = new Date(v.files.video * 1000).toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
      return `<li><div><b>${esc(v.title || v.id)}</b><small>${v.stories} tin, ${when}</small></div>
        <div class="get"><a href="${link}" target="_blank">Xem</a><a href="${link}" download="${esc(v.id)}.mp4">Tải về</a></div></li>`;
    }).join('')}</ul>` : '';
  }

  // ---- gọi máy chủ ----
  async function api(path, options) {
    const reply = await fetch('/api/video/' + path, options);
    const data = await reply.json();
    if (!reply.ok) throw new Error(data.error || 'Máy chủ báo lỗi.');
    return data;
  }
  const post = (path, data) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  function fail(error) {
    $('error').textContent = error ? (error instanceof TypeError ? 'Mất kết nối với máy chủ. Kiểm tra cửa sổ đang chạy video\\run.bat.' : error.message) : '';
    $('error').hidden = !error;
  }

  function settings() {
    const f = form.elements, words = {};
    f.words.value.split('\n').forEach((line) => {
      if (!line.trim()) return;
      const at = line.indexOf('='), name = line.slice(0, at).trim(), read = line.slice(at + 1).trim();
      if (at < 1 || !name || !read) throw new Error(`Cách đọc chưa đúng dạng "Tên = cách đọc": ${line.trim()}`);
      words[name] = read;
    });
    return { presenter: presenter(), photo: state.photo, mode: f.mode.value, title: f.title.value, words, voice: f.voice.value,
      pitch: Number(f.pitch.value), music: Number(f.music.value), shirt: f.shirt.value, hair: f.hair.value,
      captions: f.captions.checked, images: f.images.checked, listen: f.listen.checked };
  }

  async function start(step, renew) {
    if (sending) return;
    fail();
    sending = true;
    drawRun();
    try {
      const data = await post('start', {
        step, renew: Boolean(renew), week: page.issue.week, settings: settings(),
        parts: chosen().map((p) => ({ id: p.id, lines: linesOf(p) }))
      });
      job = data.job;
      shownJob = '';
      watch();
    } catch (error) { fail(error); }
    sending = false;
    drawRun();
    drawJob();
  }

  function watch() {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      try {
        job = (await api('job')).job;
        if (!job || job.state !== 'running') { server = await api('state'); drawMade(); drawRun(); }
        fail();
      } catch (error) { fail(error); }
      drawJob();
      if (job && job.state === 'running') watch();
    }, 1000);
  }

  // ---- sự kiện ----
  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('input', (e) => {
    const t = e.target;
    if (t.dataset.on) {
      state.on = t.checked ? [...state.on, t.dataset.on] : state.on.filter((k) => k !== t.dataset.on);
      t.closest('.part').classList.toggle('off', !t.checked);
    } else if (t.dataset.text) state.text[t.dataset.text] = t.value;
    else if (t.name === 'voice') state.voice[presenter()] = t.value;
    else if (t.name === 'photo') state.photo = t.value;
    else if (t.name) state.form[t.name] = t.type === 'checkbox' ? t.checked : t.value;
    save();
    if (t.id === 'agreed') $('photo-file').disabled = !t.checked;
    if (t.name === 'presenter') drawPresenter(); else drawRun();
  });
  form.addEventListener('click', (e) => {
    const top = e.target.closest('[data-top]'), open = e.target.closest('[data-open]');
    if (top) state.on = [...state.on.filter((k) => !storyKeys.includes(k)), ...storyKeys.slice(0, Number(top.dataset.top))];
    else if (open) state.open = state.open === open.dataset.open ? '' : open.dataset.open;
    else if (e.target.id === 'reset') {
      if (Object.keys(state.text).length && !window.confirm('Bỏ mọi câu bạn đã sửa và lấy lại lời đọc gốc?')) return;
      state.text = {};
    } else return;
    save();
    drawParts();
    drawRun();
    if (open) { const box = form.querySelector('textarea[data-text]') || form.querySelector(`[data-open="${open.dataset.open}"]`); box.focus({ preventScroll: true }); }
  });
  $('photo-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const data = await api('photo', { method: 'POST', headers: { 'Content-Type': file.type || 'image/jpeg' }, body: file });
      server.photos = data.photos;
      state.photo = data.name;
      save();
      drawPhotos();
      fail();
    } catch (error) { fail(error); }
    e.target.value = '';
  });
  document.querySelector('.panel').addEventListener('click', async (e) => {
    const step = e.target.closest('[data-step]');
    if (step) start(step.dataset.step);
    else if (e.target.closest('[data-renew]')) start('giong', true);
    else if (e.target.closest('[data-cancel]')) {
      e.target.disabled = true;
      try { job = (await post('cancel', {})).job; fail(); } catch (error) { fail(error); }
      drawJob();
      drawRun();
    }
  });

  async function open() {
    try { server = await api('state'); } catch (error) {
      notice('Trang này cần máy chủ tạo video. Tắt máy chủ web đang chạy, chạy <code>video\\run.bat</code> (Linux, macOS: <code>bash video/run.sh</code>) rồi tải lại trang.');
      return;
    }
    const remembered = { ...DEFAULTS, words: Object.entries(server.words).map(([k, v]) => `${k} = ${v}`).join('\n'), ...state.form };
    Object.entries(remembered).forEach(([name, value]) => {
      const field = form.elements[name];
      if (!field) return;
      if (field.type === 'checkbox') field.checked = value; else field.value = value;
    });
    drawParts();
    drawPhotos();
    drawPresenter();
    drawMade();
    $('studio').hidden = false;
    job = server.job;
    drawJob();
    if (job && job.state === 'running') watch();
  }
  open();
})();
