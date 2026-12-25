/* AutoVTV: dựng trang từ window.AUTOVTV và điều khiển trình phát mô phỏng.
   Dữ liệu là tin của tuần (from-issue.js đổi từ ../issue.js) hoặc kỳ mẫu CES trong data.js khi địa chỉ có ?ky=mau.
   Mẫu giao diện nằm trong địa chỉ trang: #A, #B hoặc #C.
   Mọi nút mang data-act (việc cần làm) và data-k (khóa để giữ focus sau mỗi lần dựng lại). */
(() => {
  'use strict';

  const D = window.AUTOVTV;
  const app = document.getElementById('app');
  const detail = document.getElementById('detail');
  const root = document.documentElement;

  if (!D || !D.issue || !D.overview || !Array.isArray(D.stories) || !D.stories.length) {
    app.innerHTML = '<p class="empty">Chưa có số bản tin của tuần. Chạy <code>python collector/build_issue.py build</code> rồi tải lại trang, hoặc <a href="index.html?ky=mau">xem kỳ mẫu CES</a>.</p>';
    return;
  }

  const MODES = ['A', 'B', 'C'];
  const stories = D.stories;
  const many = stories.length > 4; // nhiều hơn bốn tin thì hàng đợi cuộn, không chia đều bốn ô như kỳ mẫu
  const weekly = Array.isArray(D.chapters) && D.chapters.length > 0; // tin của tuần, không phải kỳ mẫu
  const speech = window.speechSynthesis;
  const $ = (selector) => app.querySelector(selector);

  /* ---------- Chữ và icon ---------- */

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const clock = (t) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
  const two = (n) => String(n).padStart(2, '0');

  const ICONS = {
    play: 'M6 4L20 12 6 20Z',
    pause: 'M6 4H10V20H6ZM14 4H18V20H14Z',
    next: 'M5 5L16 12 5 19ZM18 5H20V19H18Z',
    full: 'M3 9V4H9M15 4H21V9M3 15V20H9M15 20H21V15',
    sound: 'M3 9H7L12 5V19L7 15H3ZM16 8Q20 12 16 16M19 5Q25 12 19 19',
    mute: 'M3 9H7L12 5V19L7 15H3ZM16 9L22 15M22 9L16 15',
    audio: 'M3 14V12A9 9 0 0 1 21 12V14M3 13H7V21H5Q3 21 3 19ZM21 13H17V21H19Q21 21 21 19Z',
    date: 'M3 5H21V21H3ZM8 3V7M16 3V7M3 10H21',
    back: 'M20 12H4M10 5L3 12 10 19'
  };
  const SOLID = ['play', 'pause', 'next'];
  const icon = (name) => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="${SOLID.includes(name) ? 'currentColor' : 'none'}" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="${ICONS[name]}"/></svg>`;

  /* Logo FPT dựng lại bằng ba ô màu. Thay bằng tệp thương hiệu chính thức khi đưa vào sử dụng. */
  const LOGO = '<svg viewBox="0 0 116 54" aria-hidden="true">' + ['#0066b3', '#f37021', '#0db14b'].map((color, i) =>
    `<g transform="translate(${9 + 36 * i} 2) skewX(-12)"><rect width="34" height="49" rx="7" fill="${color}"/><text x="17" y="35" font-family="Inter, Arial, sans-serif" text-anchor="middle" font-weight="900" font-size="31" fill="#fff">${'FPT'[i]}</text></g>`).join('') + '</svg>';

  /* ---------- Lời đọc và thời lượng ----------
     Bài 0 là phần mở đầu, bài 1 trở đi là từng tin. Mỗi bài là một dãy câu.
     Chưa có video thật nên thời lượng tính từ số từ của lời đọc. */

  let tracks;
  try {
    tracks = [D.overview.script, ...stories.map((s) => s.script || [s.title + '.', s.summary, ...s.body, s.fpt])];
    if (tracks.some((lines) => !lines.length || lines.some((line) => typeof line !== 'string' || !line))) throw new Error('thiếu lời đọc');
    [...D.overview.stageTitle, ...D.overview.wideTitle].join('');
  } catch (error) {
    app.innerHTML = '<p class="empty">Dữ liệu bản tin thiếu trường. Dựng lại số bản tin rồi tải lại trang.</p>';
    return;
  }
  const lengths = tracks.map((lines) => lines.map((line) => Math.ceil(line.split(' ').length / 3.7) + 1));
  const total = (i) => lengths[i].reduce((a, b) => a + b, 0);
  const lineStart = (i, line) => lengths[i].slice(0, line).reduce((a, b) => a + b, 0);

  /* Mẫu C chia bản tin thành các nút. Kỳ mẫu: mỗi tin một nút. Tin của tuần: mỗi lĩnh vực một nút. */
  const chapterList = weekly
    ? D.chapters
    : stories.map((s, i) => ({ label: s.chip, to: i + 1, stories: [i + 1] }));

  /* ---------- Trạng thái ---------- */

  const modeFromHash = () => MODES.find((m) => m === location.hash.slice(1, 2)) || 'A';
  const S = {
    mode: modeFromHash(),
    index: 0,        // bài đang phát
    segment: 0,      // câu đang đọc trong bài
    elapsed: 0,      // số giây đã phát của bài
    stamp: 0,        // mốc thời gian của lần cập nhật gần nhất
    playing: false,
    auto: true,      // hết tin thì tự sang tin kế
    muted: false,
    rate: 1,
    captions: false,
    noVoice: false,  // thiết bị không có giọng tiếng Việt
    listen: false,   // Chỉ nghe: ẩn hình, giữ điều khiển
    big: false       // khung phát phủ kín cửa sổ
  };
  let spoken = null;  // câu đang được đọc thành tiếng
  let spokenAt = 0;
  let reading = null; // bài đang mở trong màn hình đọc: vị trí cuộn và nút đã bấm

  /* ---------- Các khối giao diện ---------- */

  /* Ảnh tin. Kỳ mẫu dùng một trong bốn ô của news.jpg. Tin của tuần dùng ảnh của bài gốc, tải thẳng từ trang báo,
     đặt trên một ô chữ ghi số nguồn: ảnh không có hoặc tải lỗi thì ô chữ lộ ra. */
  const broken = new Set();
  const photo = (story) => {
    const url = story.image && story.image.url;
    return typeof url === 'string' && /^https:\/\//i.test(url) && !broken.has(url) ? url : '';
  };
  const byline = (story) => story.byline || [story.source, story.date].filter(Boolean).join(' · ');
  function art(story, length) {
    const len = length ? `<span class="len">${length}</span>` : '';
    if (Number.isInteger(story.image)) return `<span class="art p${story.image}">${len}</span>`;
    const url = photo(story);
    const img = url ? `<img src="${esc(url)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : '';
    const count = story.sources ? `<b>${esc(story.sources)}</b> nguồn` : esc(story.topic || '');
    return `<span class="art tile"${url ? ` title="Ảnh: ${esc(story.image.source)}"` : ''}><span class="tile-text">${count}</span>${img}${len}</span>`;
  }
  /* Ảnh lỗi hoặc bị trang báo thay bằng ảnh tí hon: gỡ ảnh, nhớ lại để lần dựng sau không tải nữa. */
  function dropImage(img) {
    broken.add(img.getAttribute('src'));
    const tile = img.closest('.art');
    if (tile) tile.removeAttribute('title'); // ô chữ không còn ảnh thì không ghi nguồn ảnh
    (img.closest('figure') || img).remove();
  }
  const imageFailed = (e) => { if (e.target instanceof HTMLImageElement) dropImage(e.target); };
  const imageLoaded = (e) => { if (e.target instanceof HTMLImageElement && e.target.naturalWidth < 200) dropImage(e.target); };
  const dateLine = () => `<p class="date">${icon('date')}${esc(D.issue.date)}</p>`;
  const listenButton = (key) => `<button class="primary" data-act="listen" data-k="${key}">${icon('audio')}<span class="listen-label"></span></button>`;

  function header() {
    return `<header><div class="wrap">
      <button class="brand" data-act="home" data-k="brand" aria-label="AutoVTV, về đầu bản tin">${LOGO}<span aria-hidden="true">Auto<i>VTV</i></span></button>
      <nav aria-label="Mục chính">
        <button class="here" data-act="home" data-k="nav-home" aria-current="page">Bản tin</button>
        <button data-act="feed" data-k="nav-feed">Tin chi tiết</button>
        <button data-act="listen" data-k="nav-listen">${icon('audio')}Nghe tin</button>
      </nav>
      <div class="modes" role="group" aria-label="Chọn mẫu giao diện"><small aria-hidden="true">Mẫu</small>${MODES.map((m) =>
        `<button class="${S.mode === m ? 'on' : ''}" data-act="mode" data-arg="${m}" data-k="mode-${m}" aria-label="Mẫu ${m}" aria-pressed="${S.mode === m}">${m}</button>`).join('')}</div>
    </div></header>`;
  }

  /* Chữ đặt trên hình: phần mở đầu dùng tên bản tin, từng tin dùng chủ đề và tên ngắn. */
  function stageText() {
    if (S.index) {
      const s = stories[S.index - 1];
      return { kicker: s.topic, lines: [s.chip], long: weekly };
    }
    return S.mode === 'B'
      ? { kicker: D.issue.dateStage, lines: D.overview.wideTitle }
      : { kicker: D.overview.kicker, lines: D.overview.stageTitle };
  }

  function stage() {
    const text = stageText();
    return `<section class="stage${S.big ? ' big' : ''}" id="stage" aria-label="Trình phát bản tin">
      <div class="picture"></div><div class="shade"></div>
      <p class="tag">Phóng viên AI</p>
      <div class="title${text.long ? ' long' : ''}"><b>${esc(text.kicker)}</b><span>${text.lines.map(esc).join('<br> ')}</span></div>
      <button class="start" data-act="toggle" data-k="start"></button>
      <p class="subtitle" id="subtitle"></p>
      <div class="controls">
        <input class="seek" id="seek" data-k="seek" type="range" min="0" max="${total(S.index)}" step="1" value="0" aria-label="Tua bản tin">
        <div class="ctrl">
          <button id="pp" data-act="toggle" data-k="pp"></button>
          <button data-act="next" data-k="next" aria-label="Tin tiếp theo">${icon('next')}</button>
          <button id="vol" data-act="mute" data-k="vol"></button>
          <span id="clock"></span>
          <span class="grow"></span>
          ${S.mode === 'B' ? `<button id="ear" data-act="listen" data-k="ear" aria-label="Chỉ nghe">${icon('audio')}</button>` : ''}
          <button id="speed" data-act="speed" data-k="speed"></button>
          <button id="cc" data-act="cc" data-k="cc" aria-label="Phụ đề">CC</button>
          <button id="big" data-act="big" data-k="big">${icon('full')}</button>
        </div>
      </div>
    </section>`;
  }

  function queue() {
    return `<div class="queue">
      <div class="cap">
        <h2>${S.mode === 'A' ? 'Tiếp theo' : 'Trong bản tin'}</h2>
        <button class="toggle" role="switch" aria-checked="${S.auto}" data-act="auto" data-k="auto">Tự động phát <span class="switch"></span></button>
      </div>
      <div class="clips">${stories.map((s, i) => {
        const on = S.index === i + 1;
        return `<button class="clip${on ? ' selected' : ''}" data-act="pick" data-arg="${i + 1}" data-k="clip-${i + 1}"${on ? ' aria-current="true"' : ''}>${art(s, clock(total(i + 1)))}<span><small>${esc(s.topic)}</small>${esc(s.short)}</span></button>`;
      }).join('')}</div>
    </div>`;
  }

  /* Mẫu C: khối giới thiệu bên cạnh khung phát. Chọn chủ đề thì đổi tiêu đề và nhận định tương ứng. */
  function brief() {
    const s = stories[S.index - 1];
    return `<div class="brief">
      <p class="meta">${esc(D.issue.event)}<span class="sep">/</span>${s ? 'Tin ' + two(S.index) : 'Tổng hợp'}</p>
      <h1>${esc(s ? s.title : D.overview.title)}</h1>
      ${dateLine()}
      <p>${esc(s ? s.fpt || s.summary : D.overview.summary)}</p>
      <div class="row"><button class="outline" id="pp-brief" data-act="toggle" data-k="pp-brief"></button>${listenButton('listen-brief')}</div>
    </div>`;
  }

  function chapters() {
    return `<div class="chapters wrap" style="--cols: ${Math.min(chapterList.length, 6)}">${chapterList.map((c, i) => {
      const on = c.stories.includes(S.index);
      const length = clock(c.stories.reduce((sum, track) => sum + total(track), 0));
      return `<button class="chapter${on ? ' selected' : ''}" data-act="pick" data-arg="${c.to}" data-k="chapter-${i + 1}"${on ? ' aria-current="true"' : ''}><b>${two(i + 1)}</b><small>${weekly ? `${c.stories.length} tin · ` : ''}${length}</small><strong>${esc(c.label)}</strong></button>`;
    }).join('')}</div>`;
  }

  function feed() {
    const note = S.mode === 'B' ? esc(D.issue.date) : `${esc(D.issue.event)}<span class="sep">/</span>${two(stories.length)} tin`;
    return `<section class="feed wrap" id="feed">
      <div class="cap"><h2>Tin nổi bật</h2><small>${note}</small></div>
      ${stories.map((s, i) => `<article class="story">
        <div class="desc">
          <p class="meta">${esc(s.topic)}<span>${esc(byline(s))}</span></p>
          <h3><button data-act="read" data-arg="${i + 1}" data-k="story-${i + 1}">${esc(s.title)}</button></h3>
          <p>${esc(s.summary)}</p>
        </div>
        ${art(s)}
      </article>`).join('')}
    </section>`;
  }

  function render() {
    const key = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.k : '';
    const clips = $('.clips');
    const swiped = clips ? { left: clips.scrollLeft, top: clips.scrollTop } : { left: 0, top: 0 };
    document.body.className = S.mode + (many ? ' many' : '');
    app.innerHTML = header() + '<main>'
      + (S.mode === 'A' ? `<div class="bar wrap"><h1>Bản tin công nghệ</h1>${dateLine()}${listenButton('listen-bar')}</div>` : '')
      + (S.mode === 'B' ? '<h1 class="sr">AutoVTV: bản tin công nghệ</h1>' : '')
      + `<div class="layout">${stage()}${S.mode === 'C' ? brief() : queue()}</div>`
      + (S.mode === 'C' ? chapters() : '')
      + feed()
      + `<footer class="wrap"><b>QACI · FPT<span class="sep">/</span>AutoVTV</b>${esc(D.issue.note)}${
        D.issue.other ? ` <a href="${esc(D.issue.other.href)}#${S.mode}">${esc(D.issue.other.label)}</a>` : ''}</footer></main>`;
    paint();
    keepClipInView(swiped);
    if (key) {
      const again = $(`[data-k="${key}"]`);
      if (again) again.focus({ preventScroll: true });
    }
  }

  /* Hàng đợi cuộn được (ngang trên màn hình hẹp, dọc ở cột bên phải của mẫu A): giữ chỗ đang cuộn,
     chỉ dịch khi tin đang phát nằm ngoài tầm nhìn. */
  function keepClipInView(swiped) {
    const clips = $('.clips'), on = $('.clip.selected');
    if (!clips) return;
    clips.scrollLeft = swiped.left;
    clips.scrollTop = swiped.top;
    if (!on) return;
    const box = clips.getBoundingClientRect(), item = on.getBoundingClientRect();
    if (clips.scrollWidth > clips.clientWidth) {
      if (item.left < box.left) clips.scrollLeft += item.left - box.left;
      else if (item.right > box.right) clips.scrollLeft += item.right - box.right;
    }
    if (clips.scrollHeight > clips.clientHeight) {
      if (item.top < box.top) clips.scrollTop += item.top - box.top;
      else if (item.bottom > box.bottom) clips.scrollTop += item.bottom - box.bottom;
    }
  }

  /* Cập nhật những phần đổi theo trạng thái mà không dựng lại trang. */
  function paint() {
    const el = $('#stage');
    el.classList.toggle('playing', S.playing);
    el.classList.toggle('listen', S.listen);
    el.classList.toggle('big', S.big);
    root.classList.toggle('big', S.big);

    const pp = $('#pp');
    pp.innerHTML = icon(S.playing ? 'pause' : 'play');
    pp.setAttribute('aria-label', S.playing ? 'Tạm dừng' : 'Phát');
    const ppBrief = $('#pp-brief');
    if (ppBrief) ppBrief.innerHTML = icon(S.playing ? 'pause' : 'play') + (S.playing ? 'Tạm dừng' : 'Phát tin');
    $('.start').innerHTML = icon('play') + (S.elapsed ? 'Tiếp tục' : 'Phát bản tin');

    const vol = $('#vol');
    vol.innerHTML = icon(S.muted ? 'mute' : 'sound');
    vol.setAttribute('aria-label', S.muted ? 'Bật tiếng' : 'Tắt tiếng');

    const speed = $('#speed');
    speed.textContent = S.rate.toLocaleString('vi-VN') + '×';
    speed.setAttribute('aria-label', `Tốc độ đọc ${S.rate.toLocaleString('vi-VN')} lần`);

    $('#cc').setAttribute('aria-pressed', S.captions);
    const big = $('#big');
    big.setAttribute('aria-label', S.big ? 'Thu nhỏ' : 'Phóng to');
    const ear = $('#ear');
    if (ear) ear.setAttribute('aria-pressed', S.listen);
    app.querySelectorAll('.listen-label').forEach((label) => { label.textContent = S.listen ? 'Xem hình' : 'Chỉ nghe'; });

    paintClock();
  }

  /* Phần chạy theo thời gian: đồng hồ, thanh tua, phụ đề. */
  function paintClock() {
    const seek = $('#seek');
    const now = clock(S.elapsed), end = clock(total(S.index));
    $('#clock').textContent = `${now} / ${end}`;
    seek.value = S.elapsed;
    seek.setAttribute('aria-valuetext', `${now} trên ${end}`);
    /* Phụ đề hiện khi người dùng bật, khi đang Chỉ nghe, hoặc khi thiết bị không đọc được tiếng Việt. */
    const show = S.playing && (S.listen || S.captions || !speech);
    $('#subtitle').innerHTML = show ? `<span>${esc(tracks[S.index][S.segment])}</span>` : '';
  }

  /* ---------- Trình phát ---------- */

  /* Đọc câu hiện tại. Giọng đọc chỉ bắt đầu được từ đầu câu, nên đồng hồ lùi về đầu câu;
     đọc xong sớm hay muộn hơn ước tính thì đồng hồ theo giọng đọc (xem vòng lặp bên dưới). */
  function say() {
    spoken = null;
    if (!speech) return;
    speech.cancel();
    if (!S.playing || S.muted) return;
    const voice = speech.getVoices().find((v) => v.lang.toLowerCase().startsWith('vi'));
    if (!voice) {
      if (!S.noVoice) S.noVoice = S.captions = true; // lần đầu thì bật phụ đề thay cho tiếng
      return;
    }
    const line = new SpeechSynthesisUtterance(tracks[S.index][S.segment]);
    line.lang = 'vi-VN';
    line.voice = voice;
    line.rate = S.rate;
    line.onend = () => {
      if (spoken !== line) return;
      spoken = null;
      S.elapsed = lineStart(S.index, S.segment + 1);
      S.stamp = performance.now();
    };
    line.onerror = (e) => {
      if (spoken !== line) return;
      spoken = null;
      if (e.error === 'canceled' || e.error === 'interrupted') return;
      S.captions = true;
      paint();
    };
    S.elapsed = lineStart(S.index, S.segment);
    S.stamp = spokenAt = performance.now();
    spoken = line;
    speech.speak(line);
  }

  function stop() {
    S.playing = false;
    spoken = null;
    if (speech) speech.cancel();
  }

  function play() {
    S.playing = true;
    S.stamp = performance.now();
    say();
  }

  function toggle() {
    const fromStart = document.activeElement === $('.start');
    if (S.playing) stop(); else play();
    paint();
    if (fromStart && S.playing) $('#pp').focus(); // nút Phát bản tin vừa ẩn đi
  }

  /* Chuyển sang bài i và phát luôn. */
  function pick(i, scroll) {
    stop();
    S.index = i;
    S.elapsed = S.segment = 0;
    play();
    render();
    if (scroll) scrollTo(0, 0);
  }

  function seek(seconds) {
    const lines = lengths[S.index], before = S.segment;
    const forwardInVoice = spoken && seconds > S.elapsed;
    S.elapsed = Math.max(0, Math.min(seconds, total(S.index) - .01));
    let rest = S.elapsed;
    S.segment = 0;
    while (S.segment < lines.length - 1 && rest >= lines[S.segment]) rest -= lines[S.segment++];
    S.stamp = performance.now();
    /* Đang đọc thành tiếng mà tua tới trong cùng một câu: sang câu sau, vì đọc lại câu này là tua lùi. */
    if (forwardInVoice && S.segment === before) {
      if (before === lines.length - 1) { stopVoice(); S.elapsed = total(S.index) - .01; paint(); return; }
      S.segment++;
    }
    say();
    paint();
  }

  function stopVoice() {
    spoken = null;
    if (speech) speech.cancel();
  }

  function listen() {
    const wasMuted = S.muted;
    S.listen = !S.listen;
    S.muted = false;
    if (!S.playing) play(); else if (wasMuted) say();
    paint();
    scrollTo(0, 0);
  }

  function setMode(mode) {
    stop();
    S.mode = mode;
    S.index = S.elapsed = S.segment = 0;
    S.listen = S.big = false;
    if (location.hash !== '#' + mode) history.replaceState(null, '', '#' + mode);
    render();
    scrollTo(0, 0);
  }

  setInterval(() => {
    if (!S.playing) return;
    const now = performance.now();
    S.elapsed += (now - S.stamp) * S.rate / 1000;
    S.stamp = now;
    const lines = lengths[S.index];
    const lineEnd = lineStart(S.index, S.segment + 1);
    if (spoken) {
      /* Giọng đọc chưa xong câu: đồng hồ chờ ở cuối câu. Chờ quá lâu (trình duyệt kẹt) thì đi tiếp. */
      const patience = (lines[S.segment] * 2 + 3) * 1000 / S.rate;
      if (now - spokenAt > patience) spoken = null;
      else S.elapsed = Math.min(S.elapsed, lineEnd - .05);
    }
    if (S.elapsed >= total(S.index)) {
      if (S.auto && S.index < tracks.length - 1) { pick(S.index + 1, false); return; }
      stop();
      S.elapsed = S.segment = 0;
      paint();
      return;
    }
    if (S.elapsed >= lineEnd && S.segment < lines.length - 1) { S.segment++; say(); paint(); return; }
    paintClock();
  }, 200);

  /* ---------- Màn hình đọc chi tiết ---------- */

  function read(i, from) {
    const s = stories[i - 1];
    if (!s) return;
    stop();
    reading = { y: scrollY, key: from ? from.dataset.k : '', toPlayer: false };
    const link = /^https?:\/\//i.test(s.url) ? `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">Đọc nguồn gốc tại ${esc(s.source)} ↗</a>` : '';
    const sample = Number.isInteger(s.image);
    const figure = sample || photo(s)
      ? `<figure>${art(s)}<figcaption>${sample ? 'Ảnh minh họa do AI tạo' : 'Ảnh: ' + esc(s.image.source)}</figcaption></figure>` : '';
    const number = s.number ? `<aside class="note number"><b>${esc(s.number.value)}</b><p>${esc(s.number.meaning)}</p></aside>` : '';
    const origin = s.links && s.links.length ? `<section class="origin"><h2>Bài gốc</h2><ul>${s.links.map((l) =>
      `<li><a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.title)}</a><span>${esc(l.source)}</span></li>`).join('')}</ul></section>` : '';
    detail.innerHTML = `<div class="cap">
        <button class="back" data-act="close">${icon('back')}Bản tin</button>
        <button class="primary" data-act="hear" data-arg="${i}">${icon('audio')}Nghe tin</button>
      </div>
      <article class="read">
        <p class="meta">${esc(s.topic)}<span>${esc(byline(s))}</span></p>
        <h1 id="read-title">${esc(s.title)}</h1>
        <p class="lead">${esc(s.summary)}</p>
        ${figure}
        ${s.body.map((p) => `<p>${esc(p)}</p>`).join('')}
        ${number}
        ${s.fpt ? `<aside class="note"><b>Góc nhìn cho FPT</b><p>${esc(s.fpt)}</p></aside>` : ''}
        ${link}
        ${origin}
      </article>`;
    detail.setAttribute('aria-labelledby', 'read-title');
    paint();
    detail.showModal();
    detail.scrollTop = 0;
  }

  /* Đóng bằng nút quay lại, phím Esc hay bấm nền tối đều chạy qua đây: về đúng chỗ đang đọc dở. */
  detail.addEventListener('close', () => {
    const was = reading;
    reading = null;
    if (!was || was.toPlayer) return;
    scrollTo(0, was.y);
    const invoker = was.key && $(`[data-k="${was.key}"]`);
    if (invoker) invoker.focus({ preventScroll: true });
  });

  /* Trang phía sau đứng yên khi lăn chuột hay vuốt trên nền tối hoặc khi bài đã cuộn hết. */
  const holdPage = (e) => { if (e.target === detail || detail.scrollHeight <= detail.clientHeight) e.preventDefault(); };
  detail.addEventListener('wheel', holdPage, { passive: false });
  detail.addEventListener('touchmove', holdPage, { passive: false });

  let pressedBackdrop = false;
  detail.addEventListener('pointerdown', (e) => { pressedBackdrop = e.target === detail; });
  detail.addEventListener('click', (e) => {
    if (e.target === detail) { if (pressedBackdrop) detail.close(); return; }
    const button = e.target.closest('[data-act]');
    if (!button) return;
    if (button.dataset.act === 'close') detail.close();
    if (button.dataset.act === 'hear') {
      /* Nghe tin: phát riêng bài đang đọc ở chế độ Chỉ nghe. */
      reading.toPlayer = true;
      detail.close();
      S.listen = true;
      S.muted = false;
      pick(Number(button.dataset.arg), true);
      $('#pp').focus({ preventScroll: true });
    }
  });

  /* ---------- Sự kiện ---------- */

  const actions = {
    home: () => setMode(S.mode),
    mode: (arg) => setMode(arg),
    feed: () => document.getElementById('feed').scrollIntoView(),
    listen,
    toggle,
    next: () => pick((S.index + 1) % tracks.length, true),
    pick: (arg) => pick(Number(arg), true),
    mute: () => { S.muted = !S.muted; say(); paint(); },
    speed: () => { S.rate = S.rate >= 1.5 ? 1 : S.rate + .25; say(); paint(); },
    cc: () => { S.captions = !S.captions; paint(); },
    big: () => { S.big = !S.big; paint(); },
    auto: (arg, button) => { S.auto = !S.auto; button.setAttribute('aria-checked', S.auto); },
    read: (arg, button) => read(Number(arg), button)
  };

  app.addEventListener('click', (e) => {
    const button = e.target.closest('[data-act]');
    if (button && actions[button.dataset.act]) actions[button.dataset.act](button.dataset.arg, button);
  });
  app.addEventListener('input', (e) => { if (e.target.id === 'seek') seek(Number(e.target.value)); });
  /* error và load của ảnh không nổi bọt nên phải bắt ở pha đi xuống. */
  [app, detail].forEach((host) => {
    host.addEventListener('error', imageFailed, true);
    host.addEventListener('load', imageLoaded, true);
  });

  /* Phím tắt khi focus nằm trong khung phát hoặc chưa ở đâu cả. */
  document.addEventListener('keydown', (e) => {
    if (detail.open || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'Escape' && S.big) { actions.big(); return; }
    const target = e.target;
    if (!(target instanceof Element) || target.matches('input, textarea, select')) return;
    if (target !== document.body && !target.closest('#stage')) return;
    const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (key === ' ' && target.closest('button')) return; // phím cách đã bấm chính nút đang focus
    const run = { ' ': toggle, k: toggle, ArrowRight: () => seek(S.elapsed + 5), ArrowLeft: () => seek(S.elapsed - 5), m: actions.mute, c: actions.cc, f: actions.big }[key];
    if (!run) return;
    e.preventDefault();
    run();
  });

  addEventListener('hashchange', () => { if (modeFromHash() !== S.mode) setMode(modeFromHash()); });
  addEventListener('pagehide', () => { stop(); paint(); });

  render();
  if (speech) speech.getVoices(); // một số trình duyệt chỉ nạp danh sách giọng sau lần gọi đầu
})();
