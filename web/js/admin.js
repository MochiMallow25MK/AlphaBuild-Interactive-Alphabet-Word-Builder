// The pages the teacher (admin) uses: Children, Content, Results and Settings.

const Admin = {};

const ZONE_NAMES = {picture: "Picture", word_slots: "Word boxes", feedback: "Feedback text",
                    ar_table: "Letter table", header: "Top bar", other: "Somewhere else"};

function pageHead(title, text, rightHtml) {
  return '<div class="section-head"><div><h2>' + title + '</h2><p class="muted" style="margin:0">' + text +
         "</p></div><div>" + (rightHtml || "") + "</div></div>";
}

function hbars(rows, unit) {
  // rows: [{name, value}] -> horizontal bars (the biggest value is a full bar)
  if (!rows.length) return '<p class="muted">No data yet.</p>';
  const max = Math.max.apply(null, rows.map(function (r) { return r.value; })) || 1;
  return rows.map(function (r) {
    return '<div class="hbar"><div class="name">' + esc(r.name) + '</div><div class="track"><div class="fill" style="width:' +
           Math.round(100 * r.value / max) + '%"></div></div><div class="val">' + r.value + (unit || "") + "</div></div>";
  }).join("");
}

function letterChips(word) {
  const w = word.toUpperCase();
  return w.split("").map(function (c) {
    const dup = w.split(c).length - 1 > 1;
    return '<span class="' + (dup ? "dup" : "") + '" style="background:' + (/[A-Z]/.test(c) ? letterColor(c) : "#999") + '">' + esc(c) + "</span>";
  }).join("");
}

// =====================================================================
// Children: Create, Read, Update, Delete
// =====================================================================
Admin.children = function () {
  $("view").innerHTML = '<div class="page">' +
    pageHead("Children", "Create, edit and review the profiles. The saved face is used to log the child in.",
             '<button class="btn green" id="btnAdd">Add child</button>') +
    '<div class="child-grid" id="childGrid"><div class="card">Loading...</div></div></div>';
  $("btnAdd").onclick = function () { Admin.childForm(null); };
  AB.view = {name: "children", onEnroll: function (m) { if (m.status !== "scanning") Admin.loadChildren(); }};
  Admin.loadChildren();
};

Admin.loadChildren = async function () {
  const grid = $("childGrid");
  if (!grid) return;
  let list;
  try { list = await api("GET", "/api/children"); } catch (e) { toast(e.message, "bad"); return; }
  if (!list.length) { grid.innerHTML = '<div class="card">No children yet. Press "Add child".</div>'; return; }
  grid.innerHTML = list.map(function (c) {
    const last = c.last_percent == null ? null : Math.round(c.last_percent);
    return '<div class="card child-card" style="--c:' + esc(c.favorite_color) + '" data-id="' + c.id + '">' +
      '<div class="top"><img class="pfp" src="' + esc(c.photo_path || "images/avatars/boy.png") + '" alt="">' +
      "<div><h3>" + esc(c.full_name) + '</h3><div class="meta">' + ageOf(dateOnly(c.date_of_birth)) + " years old, " + esc(c.gender) +
      '</div><div class="meta">' + esc(c.school_name || "") + '</div><div class="meta">Hobby: ' + esc(c.hobby || "-") + "</div></div></div>" +
      '<div><div class="meta">Last grade: ' + (last == null ? "no rounds yet" : last + "%") + '</div><div class="grade-bar"><div style="width:' + (last || 0) + '%"></div></div></div>' +
      '<div class="pill-row"><span class="chip ' + (c.has_face ? "ok" : "warn") + '">' + (c.has_face ? "Face saved" : "No face yet") + "</span>" +
      '<span class="chip">' + esc(c.parent_phone || "no phone") + "</span></div>" +
      '<div class="actions"><button class="btn small" data-act="history">History</button>' +
      '<button class="btn small purple" data-act="edit">Edit</button>' +
      '<button class="btn small green" data-act="play">Play as</button>' +
      '<button class="btn small orange" data-act="delete">Delete</button></div></div>';
  }).join("");
  grid.querySelectorAll("button[data-act]").forEach(function (b) {
    b.onclick = function () {
      const id = Number(b.closest(".child-card").getAttribute("data-id"));
      const child = list.filter(function (c) { return c.id === id; })[0];
      const act = b.getAttribute("data-act");
      if (act === "history") Admin.history(child);
      else if (act === "edit") Admin.childForm(child);
      else if (act === "play") Admin.playAs(child);
      else if (act === "delete") Admin.deleteChild(child);
    };
  });
};

Admin.playAs = async function (child) {
  try {
    const r = await api("POST", "/api/admin/play-as/" + child.id);
    AB.token = null;                    // the admin session was replaced by the child session
    await AB.enterSession(r.user, r.token);
  } catch (e) { toast(e.message, "bad"); }
};

Admin.deleteChild = async function (child) {
  if (!confirm("Delete " + child.full_name + " and all the records of this child?")) return;
  try {
    await api("DELETE", "/api/children/" + child.id);
    toast("Deleted.", "good");
    Admin.loadChildren();
  } catch (e) { toast(e.message, "bad"); }
};

Admin.childForm = function (child) {
  const c = child || {full_name: "", date_of_birth: "", gender: "male", favorite_color: "#3B82F6", hobby: "",
                      parent_email: "", parent_phone: "", school_name: ""};
  const m = openModal(
    "<h2>" + (child ? "Edit child" : "Add child") + "</h2>" +
    '<div class="row"><div><label for="fName">Full name</label><input id="fName" type="text" value="' + esc(c.full_name) + '"></div>' +
    '<div><label for="fDob">Date of birth</label><input id="fDob" type="date" value="' + esc(dateOnly(c.date_of_birth)) + '"></div></div>' +
    '<div class="row"><div><label for="fGender">Gender</label><select id="fGender"><option value="male">Male</option><option value="female">Female</option></select></div>' +
    '<div><label for="fColor">Favorite color</label><input id="fColor" type="color" value="' + esc(c.favorite_color) + '"></div>' +
    '<div><label for="fHobby">Hobby</label><input id="fHobby" type="text" value="' + esc(c.hobby || "") + '"></div></div>' +
    '<div class="row"><div><label for="fEmail">Parent email</label><input id="fEmail" type="email" value="' + esc(c.parent_email || "") + '"></div>' +
    '<div><label for="fPhone">Parent phone number</label><input id="fPhone" type="text" value="' + esc(c.parent_phone || "") + '"></div></div>' +
    '<label for="fSchool">Daycare or kindergarten name</label><input id="fSchool" type="text" value="' + esc(c.school_name || "") + '">' +
    '<label for="fPhoto">Profile picture</label><input id="fPhoto" type="file" accept="image/*">' +
    (child ? '<h3 style="margin-top:18px">Face for login</h3><p class="muted" style="margin:0 0 8px">Save a clear picture first, then use it, or let the webcam look at the face.</p>' +
      '<div class="pill-row"><button class="btn small" id="btnFacePhoto">Enroll face from picture</button>' +
      '<button class="btn small purple" id="btnFaceCam">Enroll with webcam</button>' +
      '<button class="btn small grey" id="btnFaceClear">Remove face</button></div>' : "") +
    '<div class="error" id="fError" style="margin-top:10px"></div>' +
    '<div class="pill-row" style="margin-top:6px"><button class="btn green" id="btnSave">Save</button><button class="btn grey" id="btnCancel">Cancel</button></div>');
  $("fGender").value = c.gender;
  $("btnCancel").onclick = m.close;

  $("btnSave").onclick = async function () {
    const body = {full_name: $("fName").value, date_of_birth: $("fDob").value, gender: $("fGender").value,
                  favorite_color: $("fColor").value, hobby: $("fHobby").value, parent_email: $("fEmail").value,
                  parent_phone: $("fPhone").value, school_name: $("fSchool").value};
    try {
      let id;
      if (child) { await api("PUT", "/api/children/" + child.id, body); id = child.id; }
      else { id = (await api("POST", "/api/children", body)).id; }
      const file = $("fPhoto").files[0];
      if (file) {
        const form = new FormData();
        form.append("file", file);
        await api("POST", "/api/children/" + id + "/photo", undefined, form);
      }
      m.close();
      toast("Saved.", "good");
      Admin.loadChildren();
    } catch (e) { $("fError").textContent = e.message; }
  };

  if (child) {
    $("btnFacePhoto").onclick = async function () {
      toast("Looking for the face in the picture...", "", 10000);
      try {
        const r = await api("POST", "/api/children/" + child.id + "/enroll-face?source=photo");
        toast("Face saved from the picture (" + r.samples + " samples).", "good");
        Admin.loadChildren();
      } catch (e) { $("fError").textContent = e.message; }
    };
    $("btnFaceCam").onclick = async function () {
      try {
        await api("POST", "/api/children/" + child.id + "/enroll-face?source=webcam");
        m.close();                           // the result arrives as a message
      } catch (e) { $("fError").textContent = e.message; }
    };
    $("btnFaceClear").onclick = async function () {
      try {
        await api("DELETE", "/api/children/" + child.id + "/face");
        toast("Face removed.", "good");
        Admin.loadChildren();
      } catch (e) { $("fError").textContent = e.message; }
    };
  }
};

Admin.history = async function (child) {
  let h;
  try { h = await api("GET", "/api/children/" + child.id + "/history"); } catch (e) { toast(e.message, "bad"); return; }
  const p = h.progress;
  const moodTotal = h.moods.reduce(function (a, r) { return a + r.n; }, 0) || 1;
  const moodRows = ["happy", "neutral", "sad"].map(function (name) {
    const found = h.moods.filter(function (r) { return r.mood === name; })[0];
    return {name: name.charAt(0).toUpperCase() + name.slice(1), value: found ? Math.round(100 * found.n / moodTotal) : 0};
  });
  const gazeRows = h.gaze.map(function (g) { return {name: ZONE_NAMES[g.zone] || g.zone, value: g.hits}; });
  let bars = "";
  p.rounds.forEach(function (r) {
    bars += '<div class="bar-col"><div class="v">' + Math.round(r.percent) + '%</div><div class="bar" style="height:' +
            Math.max(2, r.percent * 1.3) + 'px"></div><div class="d">' + shortDate(r.ended_at) + "</div></div>";
  });
  const sessions = h.sessions.map(function (s) {
    const minutes = s.ended_at ? Math.max(1, Math.round((new Date(s.ended_at) - new Date(s.started_at)) / 60000)) : "-";
    return "<tr><td>" + esc(dateOnly(s.started_at)) + "</td><td>" + esc(s.login_method) + "</td><td>" + minutes +
           " min</td><td>" + s.rounds + "</td><td>" + Math.round(s.average) + "%</td></tr>";
  }).join("");
  const m = openModal(
    '<div class="history-head" style="--c:' + esc(child.favorite_color) + '">' +
    '<img src="' + esc(child.photo_path) + '" alt="">' +
    "<div><h2 style=\"margin:0\">" + esc(child.full_name) + "</h2><div class=\"muted\">Progress and records</div></div></div>" +
    '<div class="stat-grid">' +
    '<div class="stat"><div class="num">' + (p.last_percent == null ? "-" : Math.round(p.last_percent) + "%") + '</div><div class="lab">Last grade</div></div>' +
    '<div class="stat"><div class="num">' + Math.round(p.average) + '%</div><div class="lab">Average grade</div></div>' +
    '<div class="stat"><div class="num">' + Math.round(p.best) + '%</div><div class="lab">Best grade</div></div>' +
    '<div class="stat"><div class="num">' + p.total_rounds + '</div><div class="lab">Rounds</div></div>' +
    '<div class="stat"><div class="num">' + p.stars + '</div><div class="lab">Stars</div></div></div>' +
    '<h3>Overall progress</h3><div class="bars">' + (bars || '<p class="muted">No rounds yet.</p>') + "</div>" +
    "<h3>Mood while playing</h3>" + hbars(moodRows, "%") +
    "<h3>Where the child looked</h3>" + hbars(gazeRows, "") +
    "<h3>Words that were hard</h3>" + (h.hard_words.length ? '<div class="pill-row">' + h.hard_words.map(function (w) {
      return '<span class="chip warn">' + esc(w.word) + " (" + w.wrong + " wrong)</span>"; }).join("") + "</div>" : '<p class="muted">None yet.</p>') +
    "<h3>Sessions</h3>" + (sessions ? '<table class="list"><tr><th>Date</th><th>Login</th><th>Time</th><th>Rounds</th><th>Average</th></tr>' + sessions + "</table>" : '<p class="muted">No sessions yet.</p>') +
    '<div class="pill-row" style="margin-top:16px"><button class="btn grey" id="btnClose">Close</button></div>');
  $("btnClose").onclick = m.close;
};

// =====================================================================
// Content: letters and words (Create, Read, Update, Delete)
// =====================================================================
Admin.contentTab = "words";

Admin.content = function () {
  $("view").innerHTML = '<div class="page">' +
    pageHead("Content", "Change what the children see. Each letter can be used only once in a word.", "") +
    '<div class="tabs"><button data-tab="words">Challenge words</button><button data-tab="letters">Letters</button></div>' +
    '<div id="contentBody"></div></div>';
  document.querySelectorAll(".tabs button").forEach(function (b) {
    b.onclick = function () { Admin.contentTab = b.getAttribute("data-tab"); Admin.drawContent(); };
  });
  AB.view = {name: "content"};
  Admin.drawContent();
};

Admin.drawContent = function () {
  document.querySelectorAll(".tabs button").forEach(function (b) {
    b.classList.toggle("active", b.getAttribute("data-tab") === Admin.contentTab);
  });
  if (Admin.contentTab === "words") Admin.drawWords(); else Admin.drawLetters();
};

Admin.drawWords = async function () {
  const body = $("contentBody");
  body.innerHTML = '<div class="card">Loading...</div>';
  let words;
  try { words = await api("GET", "/api/words"); } catch (e) { toast(e.message, "bad"); return; }
  body.innerHTML =
    '<div class="card" style="margin-bottom:18px"><h3>Add a word</h3><div class="row"><div><input id="newWord" type="text" maxlength="10" placeholder="For example TIGER"></div>' +
    '<div style="flex:none;min-width:0"><button class="btn green" id="btnAddWord">Add word</button></div></div>' +
    '<div class="letter-chips" id="newChips" style="margin-top:8px"></div><p class="muted" style="margin:6px 0 0">After adding, upload a picture for the word in the table below.</p></div>' +
    '<div class="card"><table class="list"><tr><th>Picture</th><th>Word</th><th>Active</th><th>New picture</th><th></th></tr>' +
    words.map(function (w) {
      return '<tr data-id="' + w.id + '"><td><img class="thumb" src="' + esc(w.image_path) + '" alt=""></td>' +
        '<td><input type="text" class="w-word" maxlength="10" value="' + esc(w.word) + '"><div class="letter-chips">' + letterChips(w.word) + "</div></td>" +
        '<td><label style="margin:0"><input type="checkbox" class="w-active" ' + (w.is_active ? "checked" : "") + "> Active</label></td>" +
        '<td><input type="file" class="w-file" accept="image/*" style="max-width:190px"></td>' +
        '<td><button class="btn small" data-act="save">Save</button> <button class="btn small orange" data-act="delete">Delete</button></td></tr>';
    }).join("") + "</table></div>";

  $("newWord").oninput = function () { $("newChips").innerHTML = letterChips(this.value); };
  $("btnAddWord").onclick = async function () {
    try {
      await api("POST", "/api/words", {word: $("newWord").value});
      toast("Word added. Now upload a picture for it.", "good");
      Admin.drawWords();
    } catch (e) { toast(e.message, "bad", 5000); }
  };
  body.querySelectorAll("tr[data-id]").forEach(function (row) {
    const id = row.getAttribute("data-id");
    row.querySelector(".w-word").oninput = function () { row.querySelector(".letter-chips").innerHTML = letterChips(this.value); };
    row.querySelector('[data-act="save"]').onclick = async function () {
      try {
        await api("PUT", "/api/words/" + id, {word: row.querySelector(".w-word").value, is_active: row.querySelector(".w-active").checked});
        const file = row.querySelector(".w-file").files[0];
        if (file) {
          const form = new FormData();
          form.append("file", file);
          await api("POST", "/api/words/" + id + "/image", undefined, form);
        }
        toast("Saved.", "good");
        Admin.drawWords();
      } catch (e) { toast(e.message, "bad", 5000); }
    };
    row.querySelector('[data-act="delete"]').onclick = async function () {
      if (!confirm("Delete this word?")) return;
      try { await api("DELETE", "/api/words/" + id); toast("Deleted.", "good"); Admin.drawWords(); }
      catch (e) { toast(e.message, "bad"); }
    };
  });
};

Admin.drawLetters = async function () {
  const body = $("contentBody");
  body.innerHTML = '<div class="card">Loading...</div>';
  let data;
  try { data = await api("GET", "/api/content"); } catch (e) { toast(e.message, "bad"); return; }
  body.innerHTML = '<div class="card"><table class="list"><tr><th>Letter</th><th>Picture</th><th>Example word</th><th>Sentence</th><th></th></tr>' +
    data.letters.map(function (l) {
      return '<tr data-letter="' + l.letter + '"><td><span class="chip" style="background:' + letterColor(l.letter) + ';color:#fff;font-size:20px">' + l.letter + "</span></td>" +
        '<td><img class="thumb" src="' + esc(l.image_path) + '" alt=""><br><input type="file" class="l-file" accept="image/*" style="max-width:150px"></td>' +
        '<td><input type="text" class="l-word" value="' + esc(l.example_word) + '"></td>' +
        '<td><input type="text" class="l-sentence" value="' + esc(l.sentence) + '"></td>' +
        '<td><button class="btn small" data-act="save">Save</button></td></tr>';
    }).join("") + "</table></div>";
  body.querySelectorAll("tr[data-letter]").forEach(function (row) {
    const letter = row.getAttribute("data-letter");
    row.querySelector('[data-act="save"]').onclick = async function () {
      try {
        await api("PUT", "/api/letters/" + letter, {example_word: row.querySelector(".l-word").value, sentence: row.querySelector(".l-sentence").value});
        const file = row.querySelector(".l-file").files[0];
        if (file) {
          const form = new FormData();
          form.append("file", file);
          await api("POST", "/api/letters/" + letter + "/image", undefined, form);
        }
        toast("Saved letter " + letter + ".", "good");
        Admin.drawLetters();
      } catch (e) { toast(e.message, "bad", 5000); }
    };
  });
};

// =====================================================================
// Results: numbers for the evaluation, and the feedback from the tests
// =====================================================================
Admin.results = async function () {
  $("view").innerHTML = '<div class="page"><div class="card">Loading...</div></div>';
  AB.view = {name: "results"};
  let s, feedback, children;
  try {
    s = await api("GET", "/api/results/summary");
    feedback = await api("GET", "/api/feedback");
    children = await api("GET", "/api/children");
  } catch (e) { toast(e.message, "bad"); return; }
  const t = s.totals;
  const exportLinks = ["rounds", "answers", "moods", "gaze", "feedback", "events"].map(function (n) {
    return '<a class="btn small light" style="text-decoration:none" href="/api/results/export/' + n + ".csv?token=" + encodeURIComponent(AB.token) + '">' + n + ".csv</a>";
  }).join(" ");
  const moodTotal = s.moods.reduce(function (a, r) { return a + r.n; }, 0) || 1;
  const moodRows = s.moods.map(function (r) { return {name: r.mood, value: Math.round(100 * r.n / moodTotal)}; });
  $("view").innerHTML = '<div class="page">' + pageHead("Results", "Numbers collected by the system, for the evaluation write-up.", "") +
    '<div class="stat-grid">' +
    '<div class="stat"><div class="num">' + t.children + '</div><div class="lab">Children</div></div>' +
    '<div class="stat"><div class="num">' + t.sessions + '</div><div class="lab">Sessions</div></div>' +
    '<div class="stat"><div class="num">' + t.rounds + '</div><div class="lab">Rounds finished</div></div>' +
    '<div class="stat"><div class="num">' + Math.round(t.average_percent) + '%</div><div class="lab">Average grade</div></div>' +
    '<div class="stat"><div class="num">' + Number(t.average_seconds).toFixed(1) + 's</div><div class="lab">Time per correct word</div></div>' +
    '<div class="stat"><div class="num">' + Number(t.average_rating).toFixed(1) + '</div><div class="lab">Average rating (' + t.feedback_count + ")</div></div></div>" +
    '<div class="row" style="align-items:flex-start">' +
    '<div class="card"><h3>Gestures</h3>' + (s.gestures.length ? '<table class="list"><tr><th>Gesture</th><th>Recognized</th><th>Used</th></tr>' +
      s.gestures.map(function (g) { return "<tr><td>" + esc(g.name) + "</td><td>" + g.n + "</td><td>" + g.accepted + "</td></tr>"; }).join("") + "</table>" : '<p class="muted">No gestures yet.</p>') + "</div>" +
    '<div class="card"><h3>Mood (share of readings)</h3>' + hbars(moodRows, "%") + "</div>" +
    '<div class="card"><h3>Where children looked (hits)</h3>' + hbars(s.gaze.map(function (g) { return {name: ZONE_NAMES[g.zone] || g.zone, value: g.hits}; }), "") + "</div></div>" +
    '<div class="card" style="margin-top:18px"><h3>Each child</h3><table class="list"><tr><th>Child</th><th>Rounds</th><th>Average</th><th>Best</th></tr>' +
    s.per_child.map(function (c) { return "<tr><td>" + esc(c.full_name) + "</td><td>" + c.rounds + "</td><td>" + Math.round(c.average) + "%</td><td>" + Math.round(c.best) + "%</td></tr>"; }).join("") + "</table></div>" +
    '<div class="card" style="margin-top:18px"><h3>Download the data</h3><div class="pill-row">' + exportLinks + "</div></div>" +
    '<div class="card" style="margin-top:18px"><h3>Evaluation feedback</h3>' +
    '<div class="row"><div><label for="fbChild">Child</label><select id="fbChild"><option value="">(not a specific child)</option>' +
    children.map(function (c) { return '<option value="' + c.id + '">' + esc(c.full_name) + "</option>"; }).join("") + "</select></div>" +
    '<div><label for="fbName">Who gave the feedback</label><input id="fbName" type="text"></div>' +
    '<div><label for="fbRole">Role</label><select id="fbRole"><option value="child">Child</option><option value="teacher">Teacher</option><option value="parent">Parent</option><option value="other">Other</option></select></div></div>' +
    '<label>Rating</label><div class="stars-row" id="fbRating">' + [1, 2, 3, 4, 5].map(function (n) { return '<button class="rating-btn" data-n="' + n + '">' + n + "</button>"; }).join("") + "</div>" +
    '<label for="fbComment">What did they say?</label><textarea id="fbComment" rows="3"></textarea>' +
    '<div class="error" id="fbError"></div><button class="btn green" id="btnFb">Save feedback</button>' +
    '<table class="list" style="margin-top:14px"><tr><th>Date</th><th>Who</th><th>Child</th><th>Rating</th><th>Comment</th><th></th></tr>' +
    feedback.map(function (f) {
      return "<tr><td>" + esc(dateOnly(f.created_at)) + "</td><td>" + esc(f.tester_name) + " (" + esc(f.tester_role) + ")</td><td>" + esc(f.child_name || "-") +
             "</td><td>" + f.rating + "/5</td><td>" + esc(f.comment || "") + '</td><td><button class="btn small orange" data-del="' + f.id + '">Delete</button></td></tr>';
    }).join("") + "</table></div></div>";

  let rating = 0;
  document.querySelectorAll("#fbRating .rating-btn").forEach(function (b) {
    b.onclick = function () {
      rating = Number(b.getAttribute("data-n"));
      document.querySelectorAll("#fbRating .rating-btn").forEach(function (x) { x.classList.toggle("on", Number(x.getAttribute("data-n")) <= rating); });
    };
  });
  $("btnFb").onclick = async function () {
    try {
      await api("POST", "/api/feedback", {child_id: $("fbChild").value ? Number($("fbChild").value) : null, tester_name: $("fbName").value,
                                          tester_role: $("fbRole").value, rating: rating, comment: $("fbComment").value});
      toast("Feedback saved.", "good");
      Admin.results();
    } catch (e) { $("fbError").textContent = e.message; }
  };
  document.querySelectorAll("button[data-del]").forEach(function (b) {
    b.onclick = async function () {
      try { await api("DELETE", "/api/feedback/" + b.getAttribute("data-del")); Admin.results(); } catch (e) { toast(e.message, "bad"); }
    };
  });
};

// =====================================================================
// Settings: camera, rotation zero point, gaze calibration, my account
// =====================================================================
Admin.settings = async function () {
  let status, admins;
  try {
    status = await api("GET", "/api/calibration/status");
    admins = await api("GET", "/api/admins");
  } catch (e) { toast(e.message, "bad"); return; }
  const me = admins.filter(function (a) { return a.id === AB.user.id; })[0] || admins[0];
  $("view").innerHTML = '<div class="page">' + pageHead("Settings", "Calibrate the markers and the eyes, and manage your account.", "") +
    '<div class="row" style="align-items:flex-start">' +
    '<div class="card calibration-card"><h3>Marker rotation</h3>' +
    '<p class="muted">Put one letter on the table, standing upright. Then press the button so that this position is 0 degrees (the start of the first section).</p>' +
    '<div class="chip" id="angleLive">No letter on the table</div>' +
    '<p>Saved zero point: <b id="offsetValue">' + Number(status.rotation_offset).toFixed(1) + '</b> degrees</p>' +
    '<button class="btn purple" id="btnZero">Set zero at the left letter</button></div>' +
    '<div class="card calibration-card"><h3>Gaze calibration</h3>' +
    '<p class="muted">The child sits in front of the screen. Five dots appear, one after the other. Look at each yellow dot and keep your head still.</p>' +
    '<p>Status: <span class="chip ' + (status.gaze_calibrated ? "ok" : "warn") + '" id="gazeStatus">' + (status.gaze_calibrated ? "Calibrated" : "Not calibrated yet") + "</span></p>" +
    '<button class="btn" id="btnGaze">Start gaze calibration</button></div>' +
    '<div class="card calibration-card"><h3>My account</h3><div style="display:flex;gap:12px;align-items:center;margin-bottom:8px">' +
    '<img src="' + esc(me.photo_path || "images/avatars/admin.png") + '" alt="" style="width:64px;height:64px;border-radius:50%;object-fit:cover"><div><b>' + esc(me.full_name) +
    '</b><div class="muted">Face: ' + (me.has_face ? "saved" : "not saved yet") + "</div></div></div>" +
    '<label for="aPhoto">Profile picture</label><div class="pill-row"><input id="aPhoto" type="file" accept="image/*" style="flex:1"><button class="btn small" id="btnAPhoto">Upload</button></div>' +
    '<div class="pill-row" style="margin-top:10px"><button class="btn small" id="btnAFacePhoto">Enroll face from picture</button>' +
    '<button class="btn small purple" id="btnAFaceCam">Enroll with webcam</button></div>' +
    '<label for="aPin">New PIN (4 to 8 digits)</label><div class="pill-row"><input id="aPin" type="password" style="flex:1"><button class="btn small orange" id="btnAPin">Change PIN</button></div>' +
    "</div></div></div>";

  AB.showPreview(true);
  AB.view = {
    name: "settings",
    destroy: function () { AB.showPreview(false); },
    onMarkers: function (markers) {
      const live = $("angleLive");
      if (!live) return;
      live.textContent = markers.length ? markers.map(function (m) { return m.letter + ": " + Math.round(m.angle) + " deg (section " + (m.section + 1) + ")"; }).join("   ") : "No letter on the table";
    },
    onCalibrated: function () { Admin.settings(); },
    onEnroll: function (m) { if (m.status !== "scanning") Admin.settings(); }
  };
  AB.view.onMarkers(AB.markers);

  $("btnZero").onclick = async function () {
    try {
      const r = await api("POST", "/api/calibration/rotation-zero");
      $("offsetValue").textContent = r.offset.toFixed(1);
      toast("Zero point saved.", "good");
    } catch (e) { toast(e.message, "bad"); }
  };
  $("btnGaze").onclick = async function () {
    try { await api("POST", "/api/calibration/gaze"); } catch (e) { toast(e.message, "bad"); }
  };
  $("btnAPhoto").onclick = async function () {
    const file = $("aPhoto").files[0];
    if (!file) { toast("Choose a picture first.", "bad"); return; }
    const form = new FormData();
    form.append("file", file);
    try { await api("POST", "/api/admins/" + me.id + "/photo", undefined, form); toast("Picture saved.", "good"); Admin.settings(); }
    catch (e) { toast(e.message, "bad"); }
  };
  $("btnAFacePhoto").onclick = async function () {
    toast("Looking for the face in the picture...", "", 10000);
    try { const r = await api("POST", "/api/admins/" + me.id + "/enroll-face?source=photo"); toast("Face saved (" + r.samples + " samples).", "good"); Admin.settings(); }
    catch (e) { toast(e.message, "bad", 5000); }
  };
  $("btnAFaceCam").onclick = async function () {
    try { await api("POST", "/api/admins/" + me.id + "/enroll-face?source=webcam"); } catch (e) { toast(e.message, "bad"); }
  };
  $("btnAPin").onclick = async function () {
    try { await api("POST", "/api/admins/" + me.id + "/pin", {pin: $("aPin").value}); toast("PIN changed.", "good"); $("aPin").value = ""; }
    catch (e) { toast(e.message, "bad"); }
  };
};
