/* Đổi số bản tin của tuần (web/issue.js, do `python collector/build_issue.py build` dựng) sang dạng dữ liệu của AutoVTV.
   Thêm ?ky=mau vào địa chỉ để xem kỳ mẫu CES trong data.js.
   Lời đọc ghép từ tiêu đề và nội dung của bản biên tập, thêm câu cho biết số nguồn đưa tin.
   File này không viết thêm nhận định hay đề xuất nào. */
(() => {
  'use strict';

  if (new URLSearchParams(location.search).get('ky') === 'mau') {
    window.AUTOVTV = window.AUTOVTV_SAMPLE;
    return;
  }

  /* Dấu chấm không kết thúc câu: sau chữ viết tắt quen thuộc, sau một chữ cái hoa đứng riêng (Donald J. Trump),
     và sau cụm chữ có chấm ở giữa (PGS.TS., U.S., A.I.). Số có chấm như 3.000 không thuộc nhóm này. */
  const ABBREVIATION = /(?:^|[\s("“‘])(?:(?:TP|Tp|TS|PGS|GS|ThS|BS|Mr|Mrs|Ms|Dr|Prof|St|No|vs|Inc|Corp|Ltd|Co|Jr|Sr)|\p{Lu}|(?:\p{L}+\.)+\p{L}+)\.$/u;

  /* Tách đoạn văn thành câu để đọc và hiện phụ đề từng câu. Dấu chấm trong số (3.000) và sau chữ viết tắt không ngắt câu. */
  function sentences(text) {
    const parts = String(text || '').trim().split(/([.!?…]+["”’)]*)\s+(?=["“‘(]?[\p{Lu}\d])/u);
    const out = [];
    for (let i = 0; i < parts.length; i += 2) {
      const piece = parts[i] + (parts[i + 1] || '');
      if (out.length && ABBREVIATION.test(out[out.length - 1])) out[out.length - 1] += ' ' + piece;
      else if (piece) out.push(piece);
    }
    return out;
  }

  const closed = (text) => (/[.!?…]["”’)]*$/.test(text) ? text : text + '.');
  const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

  function convert(page) {
    const issue = page.issue, fields = page.fields;
    const week = (/W(\d+)/.exec(issue.week) || [])[1];
    const weekName = week ? 'tuần ' + Number(week) : 'tuần này';
    const day = (/(\d{2})\/(\d{2})\/(\d{4})/.exec(issue.meeting) || []);
    const weekday = capital(((/thứ\s+\S+?(?=,|\s|$)|chủ nhật/i.exec(issue.meeting) || [''])[0]).toLowerCase());
    const dayText = day[0] ? `${weekday ? weekday + ', ' : ''}${day[0]}` : issue.week;

    const stories = page.stories.map((s) => {
      const lines = sentences(s.what);
      const count = Number(s.sources) || 0;
      const links = (s.links || []).filter((l) => l && /^https?:\/\//i.test(l.url));
      return {
        topic: fields[s.field],
        field: s.field,
        chip: s.short,
        short: s.title,
        title: s.title,
        summary: lines[0],
        body: lines.length > 1 ? [lines.slice(1).join(' ')] : [],
        byline: `${count} nguồn đưa tin`,
        sources: count,
        image: s.image && /^https:\/\//i.test(s.image.url) ? { url: s.image.url, source: s.image.source } : null,
        number: s.number && s.number.value ? { value: s.number.value, meaning: s.number.meaning } : null,
        links,
        script: [closed(s.title), ...lines, `Tin do ${count} nguồn đưa.`]
      };
    });

    const top = stories.slice(0, 3);
    const script = [
      `Kính chào quý vị đến với AutoVTV, bản tin công nghệ ${weekName}.`,
      `Kỳ này có ${stories.length} tin, xếp theo số nguồn cùng đưa.`,
      `Dẫn đầu với ${top[0].sources} nguồn: ${closed(top[0].title)}`,
      ...top.slice(1).map((s, i) => `${i === top.length - 2 ? 'Và' : 'Tiếp theo'}: ${closed(s.title)}`),
      'Mời quý vị theo dõi.'
    ];

    /* Mẫu C: mỗi nút là một lĩnh vực, bấm thì phát tin nhiều nguồn nhất của lĩnh vực đó. */
    const chapters = fields.map((label, f) => {
      const members = stories.map((s, i) => (s.field === f ? i + 1 : 0)).filter(Boolean);
      return { label, to: members[0], stories: members };
    }).filter((c) => c.stories.length);

    return {
      issue: {
        date: dayText,
        dateStage: day[0] ? `${weekday} / ${day[1]}.${day[2]}.${day[3]}` : issue.week,
        event: capital(weekName),
        note: `${issue.sources}, cập nhật ${issue.updated}. Tin xếp theo số nguồn cùng đưa. Ảnh lấy từ bài gốc và ghi nguồn trong từng tin. Trình phát mô phỏng, giọng đọc phụ thuộc thiết bị.`,
        other: { href: 'index.html?ky=mau', label: 'Xem kỳ mẫu CES' }
      },
      overview: {
        title: `${stories.length} tin công\u00a0nghệ ${weekName.replace(' ', '\u00a0')}`,
        summary: `Tin xếp theo số nguồn cùng đưa. Dẫn đầu với ${top[0].sources} nguồn: ${closed(top[0].title)}`,
        kicker: weekday ? 'Giao ban ' + weekday.toLowerCase() : 'Giao ban',
        stageTitle: ['Điểm tin', 'công nghệ'],
        wideTitle: ['Toàn cảnh', weekName],
        script
      },
      chapters,
      stories
    };
  }

  try {
    window.AUTOVTV = convert(window.FRONT_PAGE);
  } catch (error) {
    window.AUTOVTV = null; // app.js báo cho người xem biết chưa có số bản tin
  }
})();
