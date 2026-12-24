/* Hiển thị số bản tin trong issue.js thành ba tab: Bản tin, Tín hiệu, Con số.
   Địa chỉ trang: #ban-tin, #tin-hieu, #tin-hieu/<id tin>, #con-so. */
(() => {
  const D = window.FRONT_PAGE;
  const view = document.getElementById('view');
  if (!D || !Array.isArray(D.stories) || !D.stories.length) {
    view.innerHTML = '<p class="empty">Chưa có dữ liệu bản tin. Kiểm tra file issue.js.</p>';
    return;
  }

  const TABS = { 'ban-tin': 'Bản tin', 'tin-hieu': 'Tín hiệu', 'con-so': 'Con số' };
  const WORDS = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín', 'mười', 'mười một', 'mười hai'];
  const stories = D.stories;
  const lead = stories.find((s) => s.lead) || stories[0];
  const state = { tab: 'ban-tin', field: -1, id: lead.id };

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const byId = (id) => stories.find((s) => s.id === id);
  const count = (n) => { const w = WORDS[n] || String(n); return w[0].toUpperCase() + w.slice(1); };
  const prio = (s) => D.priorities[s.priority];
  const field = (s) => D.fields[s.field];
  const link = (s, text) => `<a class="open" href="#tin-hieu/${s.id}">${esc(text)}</a>`;

  /* Link tới bài gốc của một tin. Hiện bốn bài đầu, phần còn lại nằm trong mục mở rộng. */
  function sourceLinks(s) {
    const all = (s.links || []).filter((l) => /^https?:\/\//i.test(l.url));
    if (!all.length) return `<p class="src">Nguồn: ${esc(s.from)}</p>`;
    const row = (l) => `<li><a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer"><b>${esc(l.source)}</b> ${esc(l.title)}</a></li>`;
    const first = all.slice(0, 4), more = all.slice(4);
    return `<div class="links"><h3>Bài gốc</h3><ul>${first.map(row).join('')}</ul>${more.length
      ? `<details><summary>Xem thêm ${more.length} bài</summary><ul>${more.map(row).join('')}</ul></details>` : ''}</div>`;
  }

  function chart(c, cols) {
    if (!c) return '';
    if (c.type === 'bars') {
      return `<div class="viz" role="img" aria-label="${esc(c.caption)}">` + c.rows.map((r) =>
        `<div class="bar-row"><span>${esc(r.label)}</span><span class="bar-track"><span style="width:${r.percent}%"></span>${r.range ? `<span class="rng" style="width:${r.range}%"></span>` : ''}</span><span>${esc(r.value)}</span></div>`).join('') + '</div>';
    }
    const empty = c.empty || 0;
    const cells = Array.from({ length: c.total }, (_, i) => (c.emptyAt === 'first' ? i < empty : i >= c.total - empty) ? '<span class="off"></span>' : '<span></span>').join('');
    return `<div class="viz"><div class="cells${c.shape === 'dot' ? ' dot' : ''}" role="img" aria-label="${esc(c.caption)}" style="grid-template-columns:repeat(${cols || c.cols},minmax(0,1fr));--ar:${c.ratio || '1 / 1'}">${cells}</div><p class="vcap">${esc(c.caption)}</p></div>`;
  }

  const key = () => '<p class="key">' + D.priorities.map((name, p) => {
    const n = stories.filter((s) => s.priority === p).length;
    return `<span class="p${p}"><i class="sq"></i>${n} tin ${esc(name.toLowerCase())}</span>`;
  }).join('') + '</p>';

  const card = (s) => `<article class="card p${s.priority}">
    <p class="tag"><i class="sq"></i>${esc(prio(s))}, ${esc(field(s))}</p>
    <h3>${link(s, s.title)}</h3>
    <p class="what">${esc(s.what)}</p>
    <p class="todo">FPT nên làm gì: ${esc(s.todo)}</p>
    <p class="src">${s.sources} nguồn: ${esc(s.from)}</p>
  </article>`;

  function banTin() {
    const acts = stories.filter((s) => s.priority === lead.priority && s !== lead);
    const rows = stories.filter((s) => state.field === -1 ? s !== lead && !acts.includes(s) : s.field === state.field);
    const chip = (i, name) => `<button type="button" class="chip" data-field="${i}" data-k="f${i}" aria-pressed="${state.field === i}">${esc(name)}</button>`;
    const heading = state.field === -1 ? `${count(rows.length)} tin còn lại` : `${D.fields[state.field]}: ${rows.length} tin`;
    return `${key()}
    <section class="hero">
      <article class="lead p${lead.priority}">
        <p class="meta">${esc(prio(lead))}, ${esc(field(lead))}, ${lead.sources} nguồn đưa tin</p>
        <h1>${link(lead, lead.headline || lead.title)}</h1>
        ${chart(lead.chart, 16)}
        <p class="stand">${esc(lead.summary || lead.what)}</p>
        <div class="do"><h2>FPT nên làm gì</h2><p>${esc(lead.todo)}</p></div>
      </article>
      ${acts.length ? `<div class="side">
        <h2 class="sec-t">${count(acts.length)} việc khác cần làm ngay</h2>
        ${acts.map((s) => `<article class="act p${s.priority}">
          <p class="tag">${esc(field(s))}, ${s.sources} nguồn</p>
          <h3>${link(s, s.title)}</h3>
          <p class="why">${esc(s.why)}</p>
          <p class="todo">FPT nên làm gì: ${esc(s.todo)}</p>
        </article>`).join('')}
      </div>` : ''}
    </section>
    <section class="more">
      <div class="more-h">
        <h2 class="sec-t">${esc(heading)}</h2>
        <div class="chips" role="group" aria-label="Lọc theo lĩnh vực">${chip(-1, 'Tất cả')}${D.fields.map((name, i) => chip(i, name)).join('')}</div>
      </div>
      ${rows.length ? `<div class="grid">${rows.map(card).join('')}</div>` : '<p class="empty">Tuần này chưa có tin thuộc lĩnh vực này.</p>'}
    </section>`;
  }

  function tinHieu() {
    const cur = byId(state.id) || lead;
    const size = (s, base, k, max) => Math.max(44, Math.min(max, Math.round(base + Math.sqrt(s.sources) * k)));
    const bubble = (s) => `<button type="button" class="bub" data-story="${s.id}" data-k="b${s.id}" aria-label="${esc(s.title)}" aria-pressed="${s === cur}" style="--z:${size(s, 40, 4.5, 72)}px;--zm:${size(s, 40, 1.7, 48)}px">${s.id}</button>`;
    return `<div class="title"><h1>Bảng tín hiệu tuần</h1><p>${stories.length} tin xếp theo lĩnh vực và mức ưu tiên. Chấm càng lớn, càng nhiều nguồn đưa tin.</p></div>
    <section class="mxw">
      <div class="mx">
        <div class="mx-head"><span class="sp"></span>${D.priorities.map((name, p) => `<span class="mx-col p${p}">${esc(name)}</span>`).join('')}</div>
        ${D.fields.map((name, f) => `<div class="mx-row"><h2 class="mx-dim">${esc(name)}</h2>${D.priorities.map((_, p) =>
          `<div class="mx-cell p${p}">${stories.filter((s) => s.field === f && s.priority === p).map(bubble).join('')}</div>`).join('')}</div>`).join('')}
        <p class="note">Chọn một chấm để đọc tin và đề xuất cho FPT.</p>
      </div>
      <article class="detail p${cur.priority}" id="detail" aria-live="polite">
        <p class="tag"><i class="sq"></i>${esc(prio(cur))}, ${esc(field(cur))}, ${cur.sources} nguồn</p>
        <h2>${esc(cur.title)}</h2>
        <p>${esc(cur.what)}</p>
        <div><h3>Vì sao quan trọng</h3><p>${esc(cur.why)}</p></div>
        <div class="do"><h3>FPT nên làm gì</h3><p>${esc(cur.todo)}</p></div>
        ${sourceLinks(cur)}
      </article>
      <div class="idxw">
        <h2 class="sec-t">Danh sách ${stories.length} tin</h2>
        <div class="idx">${stories.map((s) => `<button type="button" class="p${s.priority}" data-story="${s.id}" data-k="i${s.id}" aria-pressed="${s === cur}"><span class="no">${s.id}</span>${esc(s.short || s.title)}</button>`).join('')}</div>
      </div>
    </section>`;
  }

  function conSo() {
    const order = (D.numberOrder || []).map(byId).filter((s) => s && s.number);
    const tiles = order.length ? order : stories.filter((s) => s.number);
    const rest = stories.filter((s) => !tiles.includes(s));
    return `<div class="title"><h1>${count(tiles.length)} con số của tuần</h1><p>Mỗi tin một con số, kèm việc FPT nên làm.</p></div>
    ${key()}
    <section class="bento">${tiles.map((s, i) => `<article class="tile p${s.priority}${i === 0 ? ' big solid' : s.number.highlight ? ' solid' : ''}">
      <p class="tag">${esc(prio(s))}, ${esc(field(s))}</p>
      <p class="num">${esc(s.number.value)}</p>
      <h2 class="mean">${link(s, s.number.meaning)}</h2>
      <div class="btm">${chart(s.chart)}<p class="todo">FPT nên làm gì: ${esc(s.todo)}</p></div>
    </article>`).join('')}</section>
    ${rest.length ? `<section class="more"><h2 class="sec-t">${count(rest.length)} tin còn lại</h2><div class="grid">${rest.map(card).join('')}</div></section>` : ''}`;
  }

  function render(keepFocus) {
    const k = keepFocus && document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.k : null;
    view.innerHTML = { 'ban-tin': banTin, 'tin-hieu': tinHieu, 'con-so': conSo }[state.tab]();
    document.querySelectorAll('.tabs a').forEach((a) => {
      if (a.dataset.tab === state.tab) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    document.title = `${TABS[state.tab]} | ${D.issue.name}`;
    if (k) { const el = view.querySelector(`[data-k="${k}"]`); if (el) el.focus({ preventScroll: true }); }
  }

  function route() {
    const [tab, id] = location.hash.replace(/^#/, '').split('/');
    const changed = tab !== state.tab;
    state.tab = TABS[tab] ? tab : 'ban-tin';
    if (state.tab === 'tin-hieu' && byId(Number(id))) state.id = Number(id);
    render(false);
    if (changed) window.scrollTo(0, 0);
  }

  view.addEventListener('click', (e) => {
    const chip = e.target.closest('[data-field]');
    if (chip) { state.field = Number(chip.dataset.field); render(true); return; }
    const pick = e.target.closest('[data-story]');
    if (pick) {
      state.id = Number(pick.dataset.story);
      history.replaceState(null, '', `#tin-hieu/${state.id}`);
      render(true);
      if (window.matchMedia('(max-width: 760px)').matches) {
        const smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        document.getElementById('detail').scrollIntoView({ block: 'start', behavior: smooth ? 'smooth' : 'auto' });
      }
    }
  });

  document.getElementById('brand-name').textContent = D.issue.name;
  document.getElementById('date-long').textContent = D.issue.meeting;
  document.getElementById('date-short').textContent = D.issue.meetingShort;
  document.getElementById('foot').textContent = `Chốt tin lúc ${D.issue.updated}. Chọn từ ${D.issue.sources}. ${D.issue.note}`;
  window.addEventListener('hashchange', route);
  route();
})();
