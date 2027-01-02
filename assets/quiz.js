// AI가 놓친 인기: 첫 화면의 맞히기 게임
// quiz.json(매주 GenRank 값과 표 집계에서 만든 문제)을 읽어 다섯 문제를 내고, 답을 고르면 실제 값을 보여 준다.
// 두 방향으로 맞힌다: 표를 보고 AI의 답(duel), AI의 답을 보고 표값(price 는 둘 중 하나, mark 는 눈금을 밀어 몇 배인지)
// 상태 알림: 불러오는 중, 응답이 늦을 때, 불러오기 실패(다시 불러오기), 문제가 없는 주
// 다시 올 이유: 문제는 주마다 바뀌고, 이번 주 내 최고 점수를 이 기기에 남긴다
(function () {
  var KEY = 'aimissed.quiz';
  var GR = 'https://www.genrank.com/ko-kr';
  var ROUND = 5;
  var root = document.getElementById('quiz');
  if (!root) return;
  var box = document.getElementById('qbox');
  var stateBox = document.getElementById('qstate');
  var bestBox = document.getElementById('qbest');
  var Q = null;        // quiz.json
  var round = [];      // 이번 판의 문제
  var at = 0, right = 0, missSeen = 0, missRight = 0;
  var aiSeen = 0, aiRight = 0, tkSeen = 0, tkRight = 0;   // 방향별 점수: AI의 답 맞히기, 표값 맞히기
  var NEAR = 0.5;      // 눈금 문제에서 맞은 것으로 치는 거리(배)
  var waiting = null;  // 문제를 읽기 전에 누른 답
  var genre = '';      // 고른 장르(빈 값은 전체)

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch];
    });
  }
  function num(n) { return Number(n).toLocaleString(); }

  // ---------- 이 기기에 남기는 이번 주 최고 점수 ----------
  function loadBest() {
    try {
      var o = JSON.parse(localStorage.getItem(KEY));
      return o && typeof o === 'object' && o.week === Q.week ? o : null;
    } catch (e) { return null; }
  }
  function saveBest(score) {
    var o = loadBest() || { week: Q.week, best: 0, plays: 0 };
    o.best = Math.max(o.best, score);
    o.plays += 1;
    try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) {}
    return o;
  }
  function showBest() {
    var o = loadBest();
    if (o && bestBox) bestBox.textContent = '표를 보고 AI의 답을, AI의 답을 보고 표값을 맞히는 다섯 문제입니다. ' + Q.week + ' 주 내 최고 점수는 ' + ROUND + '문제 중 ' + o.best + '개입니다(' + o.plays + '판). 문제는 GenRank 값이 바뀌는 주마다 새로 나옵니다.';
  }

  // ---------- 상태 알림 ----------
  function state(text, retry) {
    stateBox.innerHTML = text
      ? '<p class="state" role="status">' + esc(text) + (retry ? ' <button class="btn" id="qretry" type="button">다시 불러오기</button>' : '') + '</p>'
      : '';
  }
  function fetchQuiz() {
    var done = false;
    var ctl = window.AbortController ? new AbortController() : null;
    var slow = setTimeout(function () { if (!done) state('문제를 불러오는 중입니다. 응답이 늦어지고 있습니다.'); }, 2500);
    var kill = setTimeout(function () { if (ctl) ctl.abort(); }, 9000);
    function finish() { done = true; clearTimeout(slow); clearTimeout(kill); }
    fetch('quiz.json', ctl ? { signal: ctl.signal } : {})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        finish();
        if (!d || !d.duels || !d.duels.length) {   // 문제가 없는 주
          state('이번 주에는 낼 문제가 없습니다. 위 메뉴의 가수 자료에서 가수를 골라 보세요.');
          return;
        }
        Q = d; state(''); start(true);
        if (waiting) { answer(waiting); waiting = null; }
      })
      .catch(function () {
        finish();
        state('문제를 불러오지 못했습니다. 연결을 확인한 뒤 다시 불러오거나 위 메뉴의 가수 자료에서 골라 보세요.', true);
      });
  }

  // ---------- 한 판 꾸리기 ----------
  function shuffle(list) {
    var a = list.slice();
    for (var i = a.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1)), t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }
  function start(keepFirst) {
    function inGenre(d) { return !genre || d.g === genre; }   // 고른 장르의 문제만
    var miss = shuffle(Q.duels.filter(function (d) { return d.miss && inGenre(d); }));
    var known = shuffle(Q.duels.filter(function (d) { return !d.miss && inGenre(d); }));
    var byMiss = function (x, y) { return (y.miss ? 1 : 0) - (x.miss ? 1 : 0); };   // 표와 AI가 어긋난 문제를 앞에
    var prices = shuffle((Q.prices || []).filter(inGenre)).sort(byMiss);
    var marks = shuffle((Q.marks || []).filter(inGenre)).sort(byMiss);
    // 처음 열었을 때는 화면에 이미 그려 둔 문제에서 시작한다
    if (keepFirst && root.dataset.first) {
      var f = root.dataset.first.split('|');
      miss.sort(function (x, y) {
        var fx = x.qs === f[0] && x.a.n === f[1] && x.b.n === f[2], fy = y.qs === f[0] && y.a.n === f[1] && y.b.n === f[2];
        return fx === fy ? 0 : fx ? -1 : 1;
      });
    }
    // 한 판: 표 보고 AI 맞히기, AI 보고 웃돈 쪽 맞히기, 웃돈 눈금, 웃돈 쪽, AI 맞히기
    // 앞 문제에서 웃돈이 이미 드러난 가수는 뒤의 표값 문제에 다시 내지 않는다
    var shown = {};
    function take(list) {
      for (var i = 0; i < list.length; i++) {
        var x = list[i], names = x.b ? [x.a.n, x.b.n] : [x.a.n];
        if (round.indexOf(x) >= 0) continue;
        if (x.type !== 'duel' && names.some(function (n) { return shown[n]; })) continue;
        if (x.type !== 'duel') names.forEach(function (n) { shown[n] = 1; });
        round.push(x);
        return true;
      }
      return false;
    }
    round = [];
    [miss.concat(known), prices, marks, prices, known.concat(miss)].forEach(take);
    var rest = marks.concat(prices, miss, known);
    while (round.length < ROUND && take(rest)) { /* 장르에 문제가 모자라면 남은 것으로 채운다 */ }
    at = 0; right = 0; missSeen = 0; missRight = 0; aiSeen = 0; aiRight = 0; tkSeen = 0; tkRight = 0;
    ask();
    showBest();
  }

  // ---------- 문제 ----------
  function clue(s) { return s.t ? 'AI ' + s.t + '번 중 ' + s.m + '번' : 'AI 추천 순위에 없음'; }
  function ask() {
    var it = round[at], h;
    h = '<div class="kicker">' + (at + 1) + '번 문제' + (genre ? ', ' + esc(genre) : '') + ', ' + esc(Q.week) + ' 주 측정</div>';
    if (it.type === 'duel') {
      h += '<p class="qq">AI 6곳에 물었습니다. "' + esc(it.q) + '"</p>' +
        '<p class="sub" style="margin:0 0 12px">최근 4주 답 ' + it.a.t + '개에서 AI가 더 자주 말한 쪽을 누르세요. 실마리는 공연 표에 붙은 웃돈입니다.</p><div class="opts">';
      ['a', 'b'].forEach(function (k) {
        h += '<button type="button" class="opt" data-ans="' + k + '"><b>' + esc(it[k].n) + '</b><span>재판매 글 ' + num(it[k].l) + '건, 최고 ' + it[k].max + '배</span></button>';
      });
      h += '</div>';
    } else if (it.type === 'price') {
      h += '<p class="qq">이번에는 거꾸로입니다. 표에 웃돈이 더 높게 붙은 쪽은?</p>' +
        '<p class="sub" style="margin:0 0 12px">실마리는 AI의 답입니다. "' + esc(it.q) + '"에 AI 6곳이 말한 횟수를 보고, 재판매 글에 적힌 값(가운데 값)이 정가보다 더 많이 뛴 쪽을 누르세요.</p><div class="opts">';
      ['a', 'b'].forEach(function (k) {
        h += '<button type="button" class="opt" data-ans="' + k + '"><b>' + esc(it[k].n) + '</b><span class="ai">' + clue(it[k]) + '</span></button>';
      });
      h += '</div>';
    } else {
      h += '<p class="qq">' + esc(it.a.n) + '의 공연 표는 정가의 몇 배에 나왔을까요?</p>' +
        '<p class="sub" style="margin:0 0 12px">' + (it.a.t
          ? '실마리는 AI의 답입니다. "' + esc(it.q) + '"의 최근 4주 답 ' + it.a.t + '개 가운데 이 이름은 <b class="ai">' + it.a.m + '번</b> 나왔습니다.'
          : '실마리는 AI의 답입니다. AI 추천 순위(GenRank 음악 아티스트)에 이 이름은 <b class="ai">없습니다</b>.') +
        ' 재판매 글에 적힌 값의 가운데 값을 눈금으로 맞혀 보세요. ' + NEAR + '배 안쪽이면 맞은 것으로 칩니다.</p>' +
        '<div class="mk"><output id="qout" for="qrange">정가의 3.0배</output>' +
        '<input type="range" id="qrange" min="1.5" max="6" step="0.1" value="3" aria-label="웃돈 눈금, 정가의 몇 배">' +
        '<div class="ticks"><span>1.5배</span><span>3배</span><span>4.5배</span><span>6배</span></div>' +
        '<button type="button" class="btn fill" id="qmark">이 값으로 답하기</button></div>';
    }
    box.innerHTML = h;
  }

  // ---------- 답을 고르면 실제 값을 보여 준다 ----------
  function line(s) {
    var pct = Math.round(100 * s.m / s.t);
    return '<div class="rv"><b><a href="a/' + encodeURIComponent(s.s) + '.html">' + esc(s.n) + '</a></b>' +
      '<div class="bar ai"><i style="width:' + pct + '%"></i></div><div class="cnt">AI ' + s.t + '번 중 <strong>' + s.m + '번</strong></div>' +
      '<div class="cap">재판매 글 ' + num(s.l) + '건, 최고 ' + s.max + '배' +
      (s.e ? ' <a class="gl" href="' + GR + '/e/' + encodeURIComponent(s.e) + '">GenRank에서 보기</a>' : '') + '</div></div>';
  }
  // 표값 쪽 답: 웃돈(빨강)이 알맹이, AI 횟수는 그 아래 작게
  function priceLine(s, mine) {
    var pos = function (v) { return Math.max(0, Math.min(100, Math.round(100 * (v - 1) / 5))); };   // 1배에서 6배까지의 눈금
    return '<div class="rv"><b><a href="a/' + encodeURIComponent(s.s) + '.html">' + esc(s.n) + '</a></b>' +
      '<div class="bar hot"><i style="width:' + pos(s.med) + '%"></i>' + (mine ? '<u style="left:' + pos(mine) + '%"></u>' : '') + '</div>' +
      '<div class="cnt hot">웃돈 가운데 값 <strong>' + s.med + '배</strong>' + (mine ? ' <span class="mine-v">내 눈금 ' + mine + '배</span>' : '') + '</div>' +
      '<div class="cap">' + clue(s) + ', 재판매 글 ' + num(s.l) + '건, 최고 ' + s.max + '배' +
      (s.e ? ' <a class="gl" href="' + GR + '/e/' + encodeURIComponent(s.e) + '">GenRank에서 보기</a>' : '') + '</div></div>';
  }
  function answer(val) {
    var it = round[at], ok, h;
    if (it.type === 'duel') {
      var top = it.a.m > it.b.m ? 'a' : 'b';
      ok = val === top;
      aiSeen++; if (ok) aiRight++;
    } else if (it.type === 'price') {
      ok = val === (it.a.med > it.b.med ? 'a' : 'b');
      tkSeen++; if (ok) tkRight++;
    } else {
      val = Math.round(Number(val) * 10) / 10;
      ok = Math.abs(val - it.a.med) <= NEAR + 1e-9;
      tkSeen++; if (ok) tkRight++;
    }
    if (ok) right++;
    if (it.miss) { missSeen++; if (ok) missRight++; }
    h = '<div class="kicker">' + (at + 1) + '번 문제, ' + esc(Q.week) + ' 주 측정</div>' + (it.q && it.type !== 'mark' ? '<p class="qq">"' + esc(it.q) + '"</p>' : '') +
      '<p class="verdict ' + (ok ? 'ok' : 'no') + '">' + (ok ? '맞혔습니다.' : '틀렸습니다.') + ' ';
    if (it.type === 'duel') {
      h += it.miss
        ? '표는 ' + esc(it.a.n) + ' 쪽이 훨씬 뜨거운데, AI는 ' + esc(it.b.n) + ' 쪽을 더 자주 말했습니다.'
        : '표가 더 뜨거운 ' + esc(it.a.n) + ' 쪽을 AI도 더 자주 말했습니다.';
      h += '</p>' + line(it.a) + line(it.b);
    } else if (it.type === 'price') {
      h += it.miss
        ? 'AI는 ' + esc(it.a.n) + ' 쪽을 더 자주 말했지만, 표의 웃돈은 ' + esc(it.b.n) + ' 쪽이 더 높았습니다.'
        : 'AI가 더 자주 말한 ' + esc(it.a.n) + ' 쪽 표에 웃돈도 더 높게 붙었습니다.';
      h += '</p>' + priceLine(it.a) + priceLine(it.b);
    } else {
      h += esc(it.a.n) + '의 표는 정가의 ' + it.a.med + '배(가운데 값)에 나왔습니다. ' +
        (it.a.t ? 'AI는 ' + it.a.t + '번 중 ' + it.a.m + '번 말했습니다.' : 'AI 추천 순위에는 이름이 없습니다.') + '</p>' + priceLine(it.a, val);
    }
    h += '<div class="cta"><button class="btn fill" type="button" id="qnext">' + (at + 1 < round.length ? '다음 문제' : '결과 보기') + '</button>' +
      (it.qs ? '<a class="btn" href="' + GR + '/q/' + encodeURIComponent(it.qs) + '">GenRank에서 이 질문 보기</a>' : '<a class="btn" href="' + GR + '/proposals">GenRank에 질문 제안하기</a>') + '</div>';
    box.innerHTML = h;
    var nx = document.getElementById('qnext');
    if (nx) nx.focus();
  }

  // ---------- 결과와 다음 할 일 ----------
  function finish() {
    var o = saveBest(right);
    var text = 'AI가 놓친 인기 맞히기: ' + round.length + '문제 중 ' + right + '개. 표를 보고 AI의 답 맞히기 ' + aiSeen + '개 중 ' + aiRight + '개, AI의 답을 보고 표값 맞히기 ' + tkSeen + '개 중 ' + tkRight + '개. 출처: GenRank.com';
    var h = '<div class="kicker">' + esc(Q.week) + ' 주 결과</div><p class="score"><b>' + right + '</b> / ' + round.length + '</p>' +
      '<div class="two"><div><b>' + aiRight + ' / ' + aiSeen + '</b><span>표를 보고 AI의 답 맞히기</span></div><div><b>' + tkRight + ' / ' + tkSeen + '</b><span>AI의 답을 보고 표값 맞히기</span></div></div>' +
      '<p class="qq">표와 AI가 어긋난 문제가 ' + missSeen + '개 있었고, 그중 ' + missRight + '개를 맞혔습니다.</p>' +
      (Q.note ? '<p class="sub" style="margin:0 0 10px">' + esc(Q.note) + ' <a href="findings.html">이번 주 찾은 것</a></p>' : '') +
      '<p class="nextstep">다음 할 일: ' +
      (missRight < missSeen ? '틀린 문제의 가수를 내 가수 찾기에서 찾아 AI 6곳이 각각 어떻게 답했는지 봅니다. ' : '표 시장과 AI를 함께 읽는 편입니다. 결과를 공유해 다른 팬과 견줘 봅니다. ') +
      '내 가수가 AI에 덜 나온다면 저장해 두고 다음 주에 자리가 움직이는지 봅니다.</p>' +
      '<div class="cta"><button class="btn fill" type="button" data-share="' + esc(text) + '" data-url="' + esc(location.origin + location.pathname) + '">결과 공유</button>' +
      '<button class="btn" type="button" id="qagain">다른 문제로 한 판 더</button><a class="btn" href="artists.html#finder">내 가수 찾기</a><a class="btn" href="weekly.ics" download>다음 주 문제 달력에 넣기</a></div>' +
      '<p class="hint">이번 주 내 최고 점수: ' + round.length + '문제 중 ' + o.best + '개(' + o.plays + '판)</p>';
    box.innerHTML = h;
    showBest();
  }

  root.addEventListener('click', function (ev) {
    var el = ev.target.closest('.opt,#qnext,#qagain,#qretry,#qmark,[data-genre]');
    if (!el) return;
    if (el.dataset.genre !== undefined) {   // 장르를 고르면 그 장르 문제로 새 판을 시작한다
      if (!Q) return;
      genre = el.dataset.genre;
      root.querySelectorAll('[data-genre]').forEach(function (x) { x.setAttribute('aria-pressed', x === el ? 'true' : 'false'); });
      start(false);
      return;
    }
    if (el.id === 'qretry') { fetchQuiz(); return; }
    if (el.id === 'qagain') { start(false); box.scrollIntoView({ block: 'nearest' }); return; }
    if (el.id === 'qnext') { at++; if (at < round.length) ask(); else finish(); return; }
    if (el.id === 'qmark') { answer(document.getElementById('qrange').value); return; }
    if (!Q) { waiting = el.dataset.ans; state('문제를 불러오는 중입니다.'); return; }
    answer(el.dataset.ans);
  });

  root.addEventListener('input', function (ev) {   // 눈금을 밀면 값이 바로 글로 보인다
    if (ev.target.id !== 'qrange') return;
    document.getElementById('qout').textContent = '정가의 ' + Number(ev.target.value).toFixed(1) + '배';
  });

  fetchQuiz();
})();
