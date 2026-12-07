// The pages a child uses: Letter Explorer (AR table), Word Builder and My Stars.

const Child = { round: null };

const SECTION_COLORS = ["#F97316", "#22C55E", "#3B82F6"];       // letter, picture, sentence
const SECTION_NAMES = ["Letter", "Picture", "Sentence"];

function letterData(letter) {
  return (AB.lettersMap && AB.lettersMap[letter]) || null;
}

// =====================================================================
// Letter Explorer: each letter on the table gets a card on the virtual table.
// Turning the letter changes what the card shows (3 sections of 120 degrees).
// =====================================================================
function arcPath(startAngle, endAngle, radius) {
  const point = function (a) {
    return [110 + radius * Math.sin(a * Math.PI / 180), 110 - radius * Math.cos(a * Math.PI / 180)];
  };
  const s = point(startAngle);
  const e = point(endAngle);
  return "M " + s[0].toFixed(1) + " " + s[1].toFixed(1) + " A " + radius + " " + radius + " 0 0 1 " + e[0].toFixed(1) + " " + e[1].toFixed(1);
}

function ringHtml() {
  let arcs = "";
  for (let i = 0; i < 3; i++) {
    arcs += '<path class="arc" data-i="' + i + '" d="' + arcPath(i * 120 + 4, i * 120 + 116, 100) +
            '" stroke="' + SECTION_COLORS[i] + '" stroke-width="12" stroke-linecap="round" fill="none" opacity="0.4"/>';
  }
  return '<svg class="ring" viewBox="0 0 220 220"><circle cx="110" cy="110" r="106" fill="rgba(255,255,255,0.12)"/>' +
         arcs + '<g class="pointer"><polygon points="110,-2 99,20 121,20" fill="#FFFFFF" stroke="#1F2A44" stroke-width="2"/></g></svg>';
}

function sectionHtml(letter, section) {
  const data = letterData(letter);
  if (section === 0) {
    return '<div class="big-letter" style="color:' + letterColor(letter) + '">' + esc(letter) +
           "<small>" + esc(letter.toLowerCase()) + "</small></div>";
  }
  if (!data) return '<div class="caption">No content for ' + esc(letter) + "</div>";
  if (section === 1) {
    return '<img src="' + esc(data.image_path) + '" alt="' + esc(data.example_word) + '">' +
           '<div class="caption" style="color:' + letterColor(letter) + '">' + esc(data.example_word) + "</div>";
  }
  const word = data.example_word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const sentence = esc(data.sentence).replace(new RegExp("(" + word + ")", "i"), "<b>$1</b>");
  return '<div class="sentence">' + sentence + "</div>";
}

Child.explorer = function () {
  $("view").innerHTML =
    '<div class="page">' +
    '<div class="section-head"><div><h2>Letter Explorer</h2>' +
    '<p class="muted" style="margin:0">Put a letter on the table, then turn it around to see more!</p></div>' +
    '<div class="legend">' +
    SECTION_NAMES.map(function (n, i) { return '<span class="chip" style="background:' + SECTION_COLORS[i] + '">' + (i + 1) + ". " + n + "</span>"; }).join("") +
    "</div></div>" +
    '<div class="ar-table" id="arTable" data-zone="ar_table">' +
    '<div class="ar-empty" id="arEmpty">Put a letter under the camera<small>Each letter has a marker next to it</small></div></div>' +
    '<div class="explore-tip">Turn the letter: the ring shows which part you see.</div></div>';

  const table = $("arTable");
  const cards = {};

  function createCard(m) {
    const el = document.createElement("div");
    el.className = "ar-card";
    el.innerHTML = ringHtml() + '<div class="ar-body"></div><div class="ar-step"></div>';
    table.appendChild(el);
    return {el: el, body: el.querySelector(".ar-body"), step: el.querySelector(".ar-step"),
            pointer: el.querySelector(".pointer"), arcs: el.querySelectorAll(".arc"),
            section: -1, timer: null};
  }

  function setSection(card, m) {
    card.section = m.section;
    card.body.innerHTML = sectionHtml(m.letter, m.section);
    card.body.classList.remove("flip");
    void card.body.offsetWidth;                       // restart the animation
    card.body.classList.add("flip");
    card.step.textContent = (m.section + 1) + " of 3";
    card.arcs.forEach(function (arc) {
      arc.setAttribute("opacity", Number(arc.getAttribute("data-i")) === m.section ? "1" : "0.4");
    });
    clearTimeout(card.timer);                          // remember what the child looked at
    card.timer = setTimeout(function () {
      AB.send({type: "event", event_type: "section_view", detail: {letter: m.letter, section: m.section}});
    }, 1200);
  }

  function update(markers) {
    const seen = {};
    markers.forEach(function (m) {
      seen[m.id] = true;
      let card = cards[m.id];
      if (!card) {
        card = createCard(m);
        cards[m.id] = card;
      }
      card.el.style.left = (m.x * 100) + "%";
      card.el.style.top = (m.y * 100) + "%";
      card.pointer.style.transform = "rotate(" + m.angle + "deg)";
      if (card.section !== m.section) setSection(card, m);
    });
    Object.keys(cards).forEach(function (id) {
      if (!seen[id]) {
        clearTimeout(cards[id].timer);
        cards[id].el.remove();
        delete cards[id];
      }
    });
    $("arEmpty").classList.toggle("hidden", markers.length > 0);
  }

  AB.view = {
    name: "explore",
    onMarkers: update,
    onGesture: function (name) { if (name === "switch") AB.go("words"); },
    destroy: function () { Object.keys(cards).forEach(function (id) { clearTimeout(cards[id].timer); }); }
  };
  update(AB.markers);
};

// =====================================================================
// Word Builder: build the word shown in the picture, then check it.
// =====================================================================
Child.newRound = function () {
  const pool = AB.content.words.slice();
  if (pool.length === 0) { Child.round = null; return; }
  for (let i = pool.length - 1; i > 0; i--) {                  // shuffle
    const j = Math.floor(Math.random() * (i + 1));
    const t = pool[i]; pool[i] = pool[j]; pool[j] = t;
  }
  const words = pool.slice(0, Math.min(6, pool.length));
  words.sort(function (a, b) { return a.word.length - b.word.length; });   // short words first
  Child.round = {words: words, index: 0, correct: 0, tries: 0, answered: false, done: false,
                 feedback: "", good: false, wordStart: Date.now(), summaryTime: 0};
  AB.send({type: "round_start", total: words.length});
};

Child.words = function () {
  if (!Child.round) Child.newRound();
  if (!Child.round) {
    $("view").innerHTML = '<div class="page"><div class="card center"><h2>No words yet</h2><p class="muted">Ask the teacher to add words.</p></div></div>';
    AB.view = {name: "words", onGesture: function (n) { if (n === "switch") AB.go("explore"); }};
    return;
  }
  AB.view = {
    name: "words",
    onLetters: function () {
      const r = Child.round;
      if (r && !r.done) {
        if (!r.answered) r.feedback = "";                    // remove "Try again" when letters move
        Child.drawSlots();
        Child.drawFeedback();
      }
    },
    onGesture: Child.gesture,
    onHelp: function () { if (Child.round && !Child.round.done) Child.drawWords(); }
  };
  Child.drawWords();
};

Child.gesture = function (name) {
  const r = Child.round;
  if (!r) return;
  if (name === "switch") { AB.go("explore"); return; }
  if (r.done) {
    if (Date.now() - r.summaryTime > 2000 && (name === "submit" || name === "next")) {
      Child.newRound();
      Child.drawWords();
    }
    return;
  }
  if (name === "submit") Child.submit();
  else if (name === "next") Child.next();
};

Child.submit = function () {
  const r = Child.round;
  if (!r || r.done || r.answered) return;
  if (!AB.letters) {
    r.feedback = "Put the letters on the table first";
    r.good = false;
    Child.drawFeedback();
    return;
  }
  const target = r.words[r.index].word;
  const correct = AB.letters === target;
  r.tries++;
  AB.send({type: "answer", word: target, submitted: AB.letters, correct: correct,
           seconds: Math.round((Date.now() - r.wordStart) / 100) / 10});
  if (correct) {
    r.correct++;
    r.answered = true;
    r.feedback = "Great job!";
    r.good = true;
    confetti();
    const row = $("starRow");
    if (row) row.innerHTML = Child.starRow(true);
  } else {
    r.feedback = "Try again!";
    r.good = false;
  }
  Child.drawFeedback();
};

Child.next = function () {
  const r = Child.round;
  if (!r || r.done) return;
  r.index++;
  r.answered = false;
  r.feedback = "";
  r.wordStart = Date.now();
  if (r.index >= r.words.length) {
    r.done = true;
    r.summaryTime = Date.now();
    AB.send({type: "round_end"});
  }
  Child.drawWords();
};

Child.starRow = function (popLast) {
  const r = Child.round;
  let html = "";
  for (let i = 0; i < r.words.length; i++) {
    html += starSvg(i < r.correct, popLast && i === r.correct - 1 ? "pop" : "");
  }
  return html;
};

Child.drawWords = function () {
  const r = Child.round;
  if (r.done) { Child.drawSummary(); return; }
  const w = r.words[r.index];
  $("view").innerHTML =
    '<div class="page">' +
    (AB.needsHelp ? '<div class="help-banner">It is okay, take your time! Look at the picture and find the first letter.</div>' : "") +
    '<div class="words-grid">' +
    '<div class="card pic-card" data-zone="picture"><img src="' + esc(w.image_path) + '" alt="Picture of the word">' +
    '<div class="label">Word ' + (r.index + 1) + " of " + r.words.length + ": spell it!</div>" +
    '<div class="progress-stars" id="starRow">' + Child.starRow(false) + "</div></div>" +
    '<div class="card"><div class="slots" id="slots" data-zone="word_slots"></div>' +
    '<div class="feedback" id="feedback" data-zone="feedback"></div>' +
    '<div class="hint-row"><button class="btn green big" id="btnSubmit">Check (swipe)</button>' +
    '<button class="btn light big" id="btnNext">Next (circle)</button></div>' +
    '<p class="muted center">Put the letters on the table, from left to right.</p></div>' +
    "</div></div>";
  $("btnSubmit").onclick = Child.submit;
  $("btnNext").onclick = Child.next;
  Child.drawSlots();
  Child.drawFeedback();
};

Child.drawSlots = function () {
  const box = $("slots");
  if (!box) return;
  const r = Child.round;
  const target = r.words[r.index].word;
  const slots = Math.max(target.length, AB.letters.length);
  let html = "";
  for (let i = 0; i < slots; i++) {
    const letter = AB.letters[i];
    if (letter) {
      html += '<div class="slot filled" style="color:' + letterColor(letter) + '">' + esc(letter) + "</div>";
    } else if (AB.needsHelp && i === 0) {
      html += '<div class="slot ghost">' + esc(target[0]) + "</div>";           // a hint for a sad child
    } else {
      html += '<div class="slot"></div>';
    }
  }
  box.innerHTML = html;
};

Child.drawFeedback = function () {
  const box = $("feedback");
  if (!box) return;
  const r = Child.round;
  box.textContent = r.feedback;
  box.className = "feedback " + (r.feedback ? (r.good ? "good" : "bad") : "");
};

Child.drawSummary = function () {
  const r = Child.round;
  const total = r.words.length;
  const percent = Math.round(100 * r.correct / total);
  let message = "Good try! Let us practice more.";
  if (percent >= 80) message = "Amazing work!";
  else if (percent >= 50) message = "Great effort!";
  $("view").innerHTML =
    '<div class="page"><div class="card summary" data-zone="feedback"><h2>' + message + "</h2>" +
    '<div class="big-stars">' + Child.starRow(false) + "</div>" +
    '<div class="grade">You got ' + r.correct + " of " + total + " words right (" + percent + "%)</div>" +
    '<p class="muted">Total tries: ' + r.tries + "</p>" +
    '<div class="hint-row"><button class="btn green big" id="btnAgain">Play again</button>' +
    '<button class="btn light big" id="btnExplore">Letter Explorer</button></div>' +
    '<p class="muted">Swipe or circle with your hand to play again.</p></div></div>';
  $("btnAgain").onclick = function () { Child.newRound(); Child.drawWords(); };
  $("btnExplore").onclick = function () { AB.go("explore"); };
  if (percent >= 50) confetti();
};

// =====================================================================
// My Stars: the progress of the child
// =====================================================================
Child.stars = async function () {
  $("view").innerHTML = '<div class="page"><div class="card center">Loading...</div></div>';
  AB.view = {name: "stars", onGesture: function (n) { if (n === "switch") AB.go("explore"); }};
  let p;
  try {
    p = await api("GET", "/api/me/progress");
  } catch (e) {
    toast(e.message, "bad");
    return;
  }
  let bars = "";
  p.rounds.slice(-10).forEach(function (r) {
    bars += '<div class="bar-col"><div class="v">' + Math.round(r.percent) + '%</div><div class="bar" style="height:' +
            Math.max(2, r.percent * 1.5) + 'px"></div><div class="d">' + shortDate(r.ended_at) + "</div></div>";
  });
  let message = "Play a round of Word Builder to earn stars!";
  if (p.total_rounds > 0) message = p.last_percent >= 80 ? "You are a star speller!" : "Keep going, you are getting better!";
  $("view").innerHTML =
    '<div class="page"><div class="section-head"><div><h2>My Stars</h2><p class="muted" style="margin:0">' + esc(message) + "</p></div></div>" +
    '<div class="stat-grid">' +
    '<div class="stat"><div class="num">' + p.stars + '</div><div class="lab">Stars collected</div></div>' +
    '<div class="stat"><div class="num">' + (p.last_percent == null ? "-" : Math.round(p.last_percent) + "%") + '</div><div class="lab">Last grade</div></div>' +
    '<div class="stat"><div class="num">' + Math.round(p.best) + '%</div><div class="lab">Best grade</div></div>' +
    '<div class="stat"><div class="num">' + p.total_rounds + '</div><div class="lab">Rounds played</div></div></div>' +
    '<div class="card"><h3>My last rounds</h3><div class="bars">' + (bars || '<p class="muted">No rounds yet.</p>') + "</div></div></div>";
};
