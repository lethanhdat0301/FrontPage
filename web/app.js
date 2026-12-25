/* Hiển thị số bản tin trong issue.js thành ba tab: Bản tin, Tín hiệu, Con số.
   Địa chỉ trang: #ban-tin, #tin-hieu, #tin-hieu/<id tin>, #con-so.
   issue.js đã xếp tin theo số nguồn đưa tin, nhiều nhất đứng đầu. Trang giữ nguyên thứ tự đó và chỉ đưa tin: không có mức ưu tiên, phần nhận định hay đề xuất việc phải làm.
   Màu của một tin chỉ nói thứ hạng theo số nguồn: tin nóng nhất, các tin nóng tiếp theo, các tin còn lại. */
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
  const NEXT = 3;  // số tin nóng đứng cạnh tin chính
  const next = stories.filter((s) => s !== lead).slice(0, NEXT);
  const rank = (s) => stories.indexOf(s) + 1;  // thứ hạng theo số nguồn đưa tin
  const tier = (s) => s === lead ? 0 : next.includes(s) ? 1 : 2;  // nhóm màu: nóng nhất, nóng tiếp theo, còn lại
  const state = { tab: 'ban-tin', field: -1, id: lead.id };

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const byId = (id) => stories.find((s) => s.id === id);
  const count = (n) => { const w = WORDS[n] || String(n); return w[0].toUpperCase() + w.slice(1); };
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

  const key = () => '<p class="key">' + ['Tin nhiều nguồn đưa nhất', `${next.length} tin nóng tiếp theo`, `${stories.length - 1 - next.length} tin còn lại`]
    .map((name, t) => stories.some((s) => tier(s) === t) ? `<span class="h${t}"><i class="sq"></i>${esc(name)}</span>` : '').join('') + '</p>';

  const card = (s) => `<article class="card h${tier(s)}">
    <p class="tag"><i class="sq"></i>${esc(field(s))}</p>
    <h3>${link(s, s.title)}</h3>
    <p class="what">${esc(s.what)}</p>
    <p class="src">${s.sources} nguồn: ${esc(s.from)}</p>
  </article>`;

  function banTin() {
    const rows = stories.filter((s) => state.field === -1 ? s !== lead && !next.includes(s) : s.field === state.field);
    const chip = (i, name) => `<button type="button" class="chip" data-field="${i}" data-k="f${i}" aria-pressed="${state.field === i}">${esc(name)}</button>`;
    const heading = state.field === -1 ? `${count(rows.length)} tin còn lại` : `${D.fields[state.field]}: ${rows.length} tin`;
    return `${key()}
    <section class="hero">
      <article class="lead h0">
        <p class="meta">Tin nóng nhất tuần, ${lead.sources} nguồn đưa tin. ${esc(field(lead))}</p>
        <h1>${link(lead, lead.headline || lead.title)}</h1>
        ${chart(lead.chart, 16)}
        <p class="stand">${esc(lead.summary || lead.what)}</p>
        <p class="meta by">Nguồn đưa tin: ${esc(lead.from)}</p>
      </article>
      ${next.length ? `<div class="side">
        <h2 class="sec-t">${count(next.length)} tin nóng tiếp theo</h2>
        ${next.map((s) => `<article class="act h1">
          <p class="tag">${s.sources} nguồn đưa tin, ${esc(field(s))}</p>
          <h3>${link(s, s.title)}</h3>
          <p class="sum">${esc(s.summary || s.what)}</p>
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
    const bubble = (s) => `<button type="button" class="bub h${tier(s)}" data-story="${s.id}" data-k="b${s.id}" aria-label="${esc(s.title)}" aria-pressed="${s === cur}" style="--z:${size(s, 40, 4.5, 72)}px;--zm:${size(s, 40, 1.7, 48)}px">${rank(s)}</button>`;
    return `<div class="title"><h1>Bảng tín hiệu tuần</h1><p>${stories.length} tin xếp theo lĩnh vực. Số trên chấm là thứ hạng theo số nguồn đưa tin; chấm càng lớn, càng nhiều nguồn.</p></div>
    <section class="mxw">
      <div class="mx">
        ${D.fields.map((name, f) => `<div class="mx-row"><h2 class="mx-dim">${esc(name)}</h2>
          <div class="mx-cell">${stories.filter((s) => s.field === f).map(bubble).join('')}</div></div>`).join('')}
        <p class="note">Chọn một chấm để đọc tin.</p>
      </div>
      <article class="detail h${tier(cur)}" id="detail" aria-live="polite">
        <p class="tag"><i class="sq"></i>${esc(field(cur))}, ${cur.sources} nguồn đưa tin</p>
        <h2>${esc(cur.title)}</h2>
        <p>${esc(cur.what)}</p>
        ${sourceLinks(cur)}
      </article>
      <div class="idxw">
        <h2 class="sec-t">${stories.length} tin, nhiều nguồn đưa nhất đứng đầu</h2>
        <div class="idx">${stories.map((s) => `<button type="button" class="h${tier(s)}" data-story="${s.id}" data-k="i${s.id}" aria-pressed="${s === cur}"><span class="no">${rank(s)}</span>${esc(s.short || s.title)}</button>`).join('')}</div>
      </div>
    </section>`;
  }

  function conSo() {
    const order = (D.numberOrder || []).map(byId).filter((s) => s && s.number);
    const tiles = order.length ? order : stories.filter((s) => s.number);
    const rest = stories.filter((s) => !tiles.includes(s));
    return `<div class="title"><h1>${count(tiles.length)} con số của tuần</h1><p>Mỗi tin một con số đáng nhớ.</p></div>
    ${key()}
    <section class="bento">${tiles.map((s, i) => `<article class="tile h${tier(s)}${i === 0 ? ' big solid' : s.number.highlight ? ' solid' : ''}">
      <p class="tag">${esc(field(s))}, ${s.sources} nguồn đưa tin</p>
      <p class="num">${esc(s.number.value)}</p>
      <h2 class="mean">${link(s, s.number.meaning)}</h2>
      ${s.chart ? `<div class="btm">${chart(s.chart)}</div>` : ''}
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
