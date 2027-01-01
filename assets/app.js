// AI가 놓친 인기: 화면 스크립트
// 1. 상태 알림: 불러오는 중, 응답이 늦을 때, 불러오기 실패(다시 불러오기), 빈 결과, 찾는 이름이 없을 때, 갱신이 늦을 때
// 2. 가수 찾기: 이름을 넣거나 단추를 누르면 그 자리에서 결과가 바뀌고 주소에 ?a=가수이름 이 붙는다
// 3. 내 가수 저장: 브라우저 저장소에 두고, 다시 열면 첫 화면 맨 위에 그 주 자리와 지난번 자리를 보여 준다
// 4. 결과 뒤에 할 일: 공유, 질문 복사, 장르 거르기
(function () {
  var KEY = 'aimissed.mine';
  var GR = 'https://www.genrank.com/ko-kr';
  var body = document.body;
  var up = body.dataset.up || '';
  var DATA = null;   // data.json 을 읽은 값
  var want = null;   // 값을 읽기 전에 누른 가수

  function $(sel, el) { return (el || document).querySelector(sel); }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch];
    });
  }

  // ---------- 저장소: 막혀 있거나 값이 깨져 있어도 화면이 멈추지 않게 한다 ----------
  function load() {
    try {
      var o = JSON.parse(localStorage.getItem(KEY));
      if (!o || typeof o !== 'object' || Array.isArray(o)) return {};
      Object.keys(o).forEach(function (k) { if (!o[k] || typeof o[k] !== 'object') delete o[k]; });
      return o;
    } catch (e) { return {}; }
  }
  function store(o) {
    try { localStorage.setItem(KEY, JSON.stringify(o)); return true; } catch (e) { return false; }
  }

  // ---------- 단추 글을 잠깐 바꿔 결과를 알린다 ----------
  function say(el, text) {
    if (!el.dataset.t) el.dataset.t = el.textContent;
    el.textContent = text;
    setTimeout(function () { el.textContent = el.dataset.t; mark(); }, 1800);
  }
  function copy(text, el, ok) {
    var p = navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject();
    p.then(function () { say(el, ok || '복사했습니다'); },
           function () { window.prompt('아래 글을 복사하세요', text); });
  }
  function mark() {
    var mine = load();
    document.querySelectorAll('[data-save]').forEach(function (b) {
      var on;
      try { on = !!mine[JSON.parse(b.dataset.save).n]; } catch (e) { on = false; }
      if (!b.classList.contains('rm')) b.textContent = on ? '내 가수에서 빼기' : '내 가수로 저장';
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  // ---------- 누르는 것 한곳에서 받기 ----------
  document.addEventListener('click', function (ev) {
    var el = ev.target.closest('[data-copy],[data-share],[data-save],[data-pick],#retry');
    if (!el) return;
    if (el.id === 'retry') { fetchData(); return; }
    if (el.dataset.pick !== undefined) { pick(el.dataset.pick); return; }
    if (el.dataset.copy !== undefined) { copy(el.dataset.copy || location.href, el); return; }
    if (el.dataset.share !== undefined) {
      var text = el.dataset.share, url = el.dataset.url || location.href;
      if (navigator.share) navigator.share({ title: document.title, text: text, url: url }).catch(function () {});
      else copy(text + ' ' + url, el, '공유 글을 복사했습니다');
      return;
    }
    var snap, mine = load();
    try { snap = JSON.parse(el.dataset.save); } catch (e) { return; }
    if (!snap || !snap.n) return;
    if (mine[snap.n]) delete mine[snap.n]; else mine[snap.n] = { cur: snap };
    if (!store(mine)) { say(el, '이 브라우저에서는 저장할 수 없습니다'); return; }
    mark();
    renderMine();
  });

  // ---------- 상태 알림: 갱신이 늦을 때 ----------
  (function () {
    var week = body.dataset.week, box = $('#notice');
    if (!week || !box) return;
    var days = (Date.now() - Date.parse(week)) / 864e5;
    if (days > 17) {
      box.className = 'notice';
      box.setAttribute('role', 'status');
      box.textContent = '갱신이 늦어지고 있습니다. 화면의 값은 ' + week + ' 주에 잰 값이고, 새 값이 들어오면 바뀝니다.';
    }
  })();

  var input = $('#finder'), found = $('#found'), fstate = $('#fstate'), sug = $('#sug'), mineBox = $('#mine');

  // ---------- 상태 알림: 불러오는 중, 늦을 때, 실패, 빈 결과 ----------
  function state(text, retry) {
    if (!fstate) return;
    fstate.innerHTML = text
      ? '<p class="state" role="status">' + esc(text) + (retry ? ' <button class="btn" id="retry" type="button">다시 불러오기</button>' : '') + '</p>'
      : '';
  }
  function fetchData() {
    state('가수 값을 불러오는 중입니다.');
    var done = false;
    var ctl = window.AbortController ? new AbortController() : null;
    var slow = setTimeout(function () { if (!done) state('응답이 늦어지고 있습니다. 조금만 기다려 주세요.'); }, 2500);
    var kill = setTimeout(function () { if (ctl) ctl.abort(); }, 9000);
    function finish() { done = true; clearTimeout(slow); clearTimeout(kill); }
    fetch(up + 'data.json', ctl ? { signal: ctl.signal } : {})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        if (!d || !d.artists || !d.artists.length) throw new Error('empty');   // 빈 결과
        finish(); DATA = d; state(''); ready();
      })
      .catch(function () {
        finish();
        state('가수 값을 불러오지 못했습니다. 연결을 확인한 뒤 다시 불러오거나 아래 전체 표에서 골라 보세요.', true);
      });
  }

  // ---------- 결과 칸 ----------
  function norm(s) { return String(s).toLowerCase().replace(/[\s()\[\]{}.,·&+_\-]+/g, ''); }
  function snapOf(a) { return { n: a.n, week: DATA.week, g: a.g, gr: a.gr, gt: a.gt, m: a.m, t: a.t }; }
  function place(o) { return o.gr ? o.g + ' ' + o.gt + '팀 중 ' + o.gr + '위, AI ' + o.t + '번 중 ' + o.m + '번' : 'AI 추천 순위에 없음'; }
  function bar(cls, v) { return '<div class="bar ' + cls + '"><i style="width:' + v + '%"></i></div>'; }
  function pageUrl(a) { return up + 'a/' + encodeURIComponent(a.s) + '.html'; }

  // 결과에 따라 달라지는 다음 할 일
  function nextStep(a) {
    if (!a.gr) return '다음 할 일: 이 가수가 답에 나올 만한 질문을 <a href="' + GR + '/proposals">GenRank에 제안</a>합니다.';
    var silent = a.md.filter(function (x) { return x[2] && !x[1]; }).map(function (x) { return x[0]; });
    if (a.gap >= 10) {
      return '다음 할 일: 같은 질문을 AI에게 직접 물어 답을 확인하고' +
        (silent.length ? ', 한 번도 말하지 않은 곳(' + esc(silent.join(', ')) + ')이 읽는 글을 ' : ', AI가 읽는 글을 ') +
        '<a href="' + up + 'sources.html">AI가 읽는 출처</a>에서 살펴봅니다.';
    }
    return '다음 할 일: 저장해 두고 다음 주에 자리가 움직이는지 봅니다.';
  }

  function card(a) {
    var ranked = !!a.gr;
    var h = '<div class="case res"><div class="kicker">' + esc(DATA.week) + ' 주 측정, ' +
      (ranked ? '<a href="' + GR + '/c/' + encodeURIComponent(a.gk) + '">' + esc(a.g) + ' ' + a.gt + '팀</a> 중 ' + a.gr + '위' : 'AI 추천 음악 순위에 없음') +
      '</div><h3>' + esc(a.n) + '</h3>';
    h += '<p class="say">' +
      (ranked ? 'AI 6곳에 ' + a.t + '번 물어 <b>' + a.m + '번</b> 나왔습니다. ' : 'AI 추천 음악 순위에 아직 이름이 없습니다. ') +
      '표는 최고 <b>' + a.max + '배</b>에 불렸고 재판매 글은 ' + a.l.toLocaleString() + '건입니다.</p>';
    h += '<div class="duo"><div>' + bar('hot', a.heat) + '<div class="cap">표 열기 ' + a.heat + '점, ' + esc(a.hl) + '</div></div>' +
      '<div>' + bar('ai', a.ai) + '<div class="cap">AI 추천 ' + a.ai + '점</div></div></div>';
    if (ranked) {
      h += '<div class="chips">';
      a.md.forEach(function (x) {
        h += '<div class="chip ' + (x[1] ? 'hit' : 'zero') + '"><b>' + esc(x[0]) + '</b><span>' + x[1] + '</span> / ' + x[2] + '번</div>';
      });
      h += '</div>';
    }
    h += '<p class="verdict">' + (!ranked ? '표는 팔리는데 AI는 아직 모릅니다.'
      : a.gap >= 10 ? '표는 뜨거운데 AI는 덜 말합니다. 틈 +' + a.gap + '점.'
      : a.gap <= -10 ? 'AI가 표 열기보다 앞에서 말합니다. 틈 ' + a.gap + '점.'
      : '표 열기와 AI 추천이 비슷합니다. 틈 ' + (a.gap > 0 ? '+' : '') + a.gap + '점.') + '</p>';
    if (a.p) h += '<p class="hint">지난주(' + esc(DATA.prev) + ' 주): ' + esc(place(a.p)) + '</p>';
    h += '<p class="nextstep">' + nextStep(a) + '</p>';
    h += '<div class="cta"><button class="btn fill" type="button" data-save="' + esc(JSON.stringify(snapOf(a))) + '">내 가수로 저장</button>' +
      '<button class="btn" type="button" data-share="' + esc(a.n + ': AI는 ' + (ranked ? a.t + '번 중 ' + a.m + '번' : '아직 모름') + ', 표는 최고 ' + a.max + '배. 출처: GenRank.com') +
      '" data-url="' + esc(new URL(pageUrl(a), location.href).href) + '">결과 공유</button>';
    if (a.q) {
      h += '<button class="btn" type="button" data-copy="' + esc(a.q) + '">AI에게 물을 질문 복사</button>' +
        '<a class="btn" rel="noopener" href="https://search.naver.com/search.naver?query=' + encodeURIComponent(a.q) + '">네이버에 묻기</a>';
    }
    h += '<a class="btn" href="' + pageUrl(a) + '">AI 6곳의 답 자세히</a>' +
      (a.e ? '<a class="btn" href="' + GR + '/e/' + encodeURIComponent(a.e) + '">GenRank에서 보기</a>'
           : '<a class="btn" href="' + GR + '/proposals">GenRank에 질문 제안</a>') + '</div></div>';
    return h;
  }

  // ---------- 가수 찾기 ----------
  function byName(n) { return DATA.artists.filter(function (x) { return x.n === n || x.s === n; })[0]; }
  function show(a, keep) {
    found.innerHTML = card(a);
    state('');
    mark();
    if (keep) return;
    try {
      var u = '?a=' + encodeURIComponent(a.n);
      if (location.search !== u) history.pushState(null, '', u);   // 뒤로 가기로 앞서 본 가수에 돌아간다
    } catch (e) {}
  }
  function fromUrl() {
    var a = new URLSearchParams(location.search).get('a');
    if (!a) { input.value = ''; return; }
    var x = byName(a);
    if (x) { input.value = x.n; sug.innerHTML = ''; show(x, true); }
    else { input.value = a; find(true); }
  }
  window.addEventListener('popstate', function () { if (DATA && input) fromUrl(); });

  function pick(n) {
    if (!DATA) { want = n; return; }
    var a = byName(n);
    if (!a) return;
    if (input) input.value = a.n;
    if (sug) sug.innerHTML = '';
    show(a);
    found.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
  function find(go) {
    if (!DATA) return;
    var v = norm(input.value);
    if (!v) {
      sug.innerHTML = '';
      state(go ? '가수 이름을 넣어 주세요. 아래 단추에서 골라도 됩니다.' : '');
      return;
    }
    var hit = DATA.artists.filter(function (x) { return norm(x.n).indexOf(v) >= 0; });
    if (!hit.length) {   // 찾는 이름이 없을 때
      sug.innerHTML = '';
      fstate.innerHTML = '<p class="state" role="status">"' + esc(input.value.trim()) + '" 이름은 재판매 글을 본 가수 ' + DATA.artists.length +
        '명 안에 없습니다. 이름을 줄여 다시 찾거나 <a href="artists.html#rank">전체 표</a>에서 골라 보세요. AI 추천만 보려면 <a href="' + GR +
        '/c/content-music">GenRank 음악 아티스트 순위</a>에서 찾을 수 있습니다.</p>';
      return;
    }
    if (hit.length === 1 || go) { sug.innerHTML = ''; show(hit[0]); return; }
    state('');
    sug.innerHTML = hit.slice(0, 8).map(function (x) {
      return '<button type="button" data-pick="' + esc(x.n) + '">' + esc(x.n) + '</button>';
    }).join('');
  }

  // ---------- 내 가수: 다시 열면 맨 위에 그 주 자리와 지난번 자리 ----------
  function renderMine() {
    if (!mineBox || !DATA) return;
    var mine = load(), h = '', changed = false;
    Object.keys(mine).forEach(function (n) {
      var a = byName(n);
      if (!a) return;
      var e = mine[n], now = snapOf(a);
      if (e.cur && e.cur.week !== DATA.week) { e.old = e.cur; changed = true; }   // 주가 바뀌면 지난번 값을 남긴다
      e.cur = now;
      var old = e.old && e.old.week !== DATA.week ? e.old : null;
      h += '<div><b>' + esc(n) + '</b><span>' + esc(place(now)) + '</span><small>' +
        (old ? '저장해 둔 ' + esc(old.week) + ' 주에는 ' + esc(place(old)) : a.p ? '지난주 ' + esc(place(a.p)) : '지난주 값 없음') +
        '</small><a href="' + pageUrl(a) + '">자세히 보기</a> <button type="button" class="rm" data-save="' + esc(JSON.stringify(now)) + '">빼기</button></div>';
    });
    if (changed) store(mine);
    mineBox.innerHTML = h ? '<p class="minehead">내 가수, ' + esc(DATA.week) + ' 주 자리</p><div class="mine">' + h + '</div>' : '';
  }

  function ready() {
    renderMine();
    if (!input) return;   // 첫 화면(게임)에는 찾기 칸이 없고 내 가수만 보인다
    if (want) { pick(want); want = null; }
    else if (new URLSearchParams(location.search).get('a')) fromUrl();
    else if (input.value) find();
  }

  // ---------- 순위표를 장르로 거르기 ----------
  var filter = $('#filter');
  if (filter) {
    filter.addEventListener('click', function (ev) {
      var b = ev.target.closest('button');
      if (!b) return;
      var g = b.dataset.g, n = 0;
      filter.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      filter.nextElementSibling.querySelectorAll('tr.row').forEach(function (row) {
        var on = !g || row.dataset.g === g;
        row.hidden = !on;
        if (on) n++;
      });
      $('#fcount').textContent = (g || '전체') + ' ' + n + '명';
    });
  }

  mark();
  if (input) {
    input.addEventListener('input', function () { find(false); });
    input.form.addEventListener('submit', function (ev) { ev.preventDefault(); find(true); });
    fetchData();
  } else if (mineBox) {
    fetchData();
  }
})();
