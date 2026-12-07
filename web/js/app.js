// Starts the page: login, top bar, switching between pages, live messages and keyboard keys.

AB.lettersMap = {};
AB.current = "login";

const VIEWS = {
  explore: function () { Child.explorer(); },
  words: function () { Child.words(); },
  stars: function () { Child.stars(); },
  children: function () { Admin.children(); },
  content: function () { Admin.content(); },
  results: function () { Admin.results(); },
  settings: function () { Admin.settings(); }
};

const NAV = {
  child: [["explore", "Letter Explorer"], ["words", "Word Builder"], ["stars", "My Stars"]],
  admin: [["children", "Children"], ["content", "Content"], ["results", "Results"], ["settings", "Settings"]]
};

// ---------------------------------------------------------------- showing pages
AB.go = function (name) {
  if (AB.view && AB.view.destroy) AB.view.destroy();
  AB.view = null;
  AB.current = name;
  document.querySelectorAll("#nav button").forEach(function (b) {
    b.classList.toggle("active", b.getAttribute("data-view") === name);
  });
  VIEWS[name]();
};

AB.showPreview = function (on) {
  const box = $("preview");
  const img = $("previewImg");
  AB.previewOn = on;
  if (on) {
    img.src = "/api/camera.mjpg?t=" + Date.now();
    box.classList.remove("hidden");
  } else {
    img.removeAttribute("src");
    box.classList.add("hidden");
  }
};

AB.loadContent = async function () {
  AB.content = await api("GET", "/api/content");
  AB.lettersMap = {};
  AB.content.letters.forEach(function (l) { AB.lettersMap[l.letter] = l; });
};

// ---------------------------------------------------------------- login page
AB.showLogin = function () {
  AB.user = null;
  AB.token = null;
  AB.view = null;
  AB.current = "login";
  $("topbar").classList.add("hidden");
  $("gazeDot").classList.add("hidden");
  applyTheme();
  AB.showPreview(false);

  const word = "ALPHABUILD".split("");
  $("view").innerHTML =
    '<div class="login-wrap"><div class="floaters" id="floaters"></div>' +
    '<div class="hero"><div class="logo">' +
    word.map(function (c) { return '<span style="background:' + letterColor(c) + '">' + c + "</span>"; }).join("") +
    "</div><p>Learn letters and words with your hands and your eyes!</p></div>" +
    '<div class="login-grid">' +
    '<div class="card center"><h2>Hello, friend!</h2>' +
    '<p class="muted">Look at the camera and press the button, or draw a square in the air with your hand.</p>' +
    '<div id="scan" class="scan-ring hidden"></div><div id="faceStatus" class="face-status"></div>' +
    '<button class="btn big" id="btnFace">Log in with my face</button>' +
    '<div class="square-hint"><svg class="shape-icon" viewBox="0 0 50 50"><rect x="8" y="8" width="34" height="34" rx="3" fill="none" stroke="#2563EB" stroke-width="5"/></svg>' +
    "<span>Draw a square in the air to log in</span></div></div>" +
    '<div class="card"><h2>Teacher login</h2><label for="adminUser">Username</label>' +
    '<input id="adminUser" type="text" value="admin" autocomplete="off"><label for="adminPin">PIN</label>' +
    '<input id="adminPin" type="password" autocomplete="off"><div class="error" id="adminError"></div>' +
    '<button class="btn purple" id="btnAdmin">Log in</button>' +
    '<p class="muted">The teacher can also log in with the face.</p></div></div>' +
    '<div class="statusbar" id="statusbar"></div></div>';

  // floating letters in the background
  const floaters = $("floaters");
  "ABCDEFGHIJKL".split("").forEach(function (c, i) {
    const tile = document.createElement("span");
    tile.textContent = c;
    tile.style.background = letterColor(c);
    tile.style.left = (i % 2 === 0 ? 2 + (i * 5) % 6 : 90 + (i * 3) % 6) + "%";      // only at the left and right edges
    tile.style.top = (5 + i * 7.5) % 88 + "%";
    tile.style.animationDelay = (i * 0.6) + "s";
    floaters.appendChild(tile);
  });

  $("btnFace").onclick = AB.startFaceLogin;
  $("btnAdmin").onclick = AB.adminLogin;
  $("adminPin").onkeydown = function (e) { if (e.key === "Enter") AB.adminLogin(); };

  AB.view = {
    name: "login",
    onLoginStatus: function (msg) {
      const box = $("faceStatus");
      if (!box) return;
      box.textContent = msg.message || "";
      box.className = "face-status " + msg.status;
      $("scan").classList.toggle("hidden", msg.status !== "scanning");
      $("btnFace").disabled = msg.status === "scanning";
    }
  };
  AB.refreshStatus();
};

AB.refreshStatus = async function () {
  try {
    const s = await api("GET", "/api/state");
    AB.camera = s.camera;
    const bar = $("statusbar");
    if (!bar) return;
    const chip = function (text, ok) { return '<span class="chip ' + (ok ? "ok" : "warn") + '">' + text + "</span>"; };
    bar.innerHTML = chip(s.camera ? "Webcam ready" : "Webcam not found (use the keyboard)", s.camera) +
                    chip(s.gestures_ready ? "Gestures ready" : "Gestures not recorded yet", s.gestures_ready) +
                    chip(s.face_models ? "Face models ready" : "Face models missing", s.face_models);
    if (AB.current === "login") AB.showPreview(s.camera);
  } catch (e) { /* the server is not ready yet */ }
};

AB.startFaceLogin = function () {
  AB.send({type: "request_login"});
  if (AB.view && AB.view.onLoginStatus) AB.view.onLoginStatus({status: "scanning", message: "Looking for your face..."});
};

AB.adminLogin = async function () {
  $("adminError").textContent = "";
  try {
    const r = await api("POST", "/api/admin/login", {username: $("adminUser").value, pin: $("adminPin").value});
    await AB.enterSession(r.user, r.token);
  } catch (e) {
    $("adminError").textContent = e.message;
  }
};

// ---------------------------------------------------------------- starting and ending a session
AB.enterSession = async function (user, token) {
  if (AB.token === token) return;                 // already logged in with this token
  AB.user = user;
  AB.token = token;
  AB.moods = [];
  AB.needsHelp = false;
  AB.gazeCounts = {};
  Child.round = null;
  applyTheme(user.role === "child" ? user.color : null);
  AB.showPreview(false);
  try { await AB.loadContent(); } catch (e) { toast(e.message, "bad"); }
  AB.buildTopbar();
  AB.go(user.role === "child" ? "explore" : "children");
  toast("Welcome, " + user.name + "!", "good");
  clearInterval(AB.flushTimer);
  AB.flushTimer = setInterval(AB.flushGaze, 5000);
};

AB.leaveSession = function () {
  AB.flushGaze();
  clearInterval(AB.flushTimer);
  if (AB.view && AB.view.destroy) AB.view.destroy();
  Child.round = null;
  AB.needsHelp = false;
  $("calibOverlay") && $("calibOverlay").remove();
  AB.showLogin();
};

AB.logoutNow = async function () {
  try { await api("POST", "/api/logout"); } catch (e) { /* the server may have logged us out already */ }
  AB.leaveSession();
};

AB.buildTopbar = function () {
  $("topbar").classList.remove("hidden");
  $("logo").innerHTML = '<span style="color:#F97316">A</span><span style="color:#22C55E">B</span>' +
                        '<div style="margin-left:8px;align-self:center;font-size:22px">AlphaBuild</div>';
  const role = AB.user.role;
  $("nav").innerHTML = NAV[role].map(function (item) {
    return '<button data-view="' + item[0] + '">' + item[1] + "</button>";
  }).join("");
  $("nav").querySelectorAll("button").forEach(function (b) {
    b.onclick = function () { AB.go(b.getAttribute("data-view")); };
  });

  let right = "";
  if (role === "child") {
    right += '<div class="mood neutral" id="moodBadge"><span class="face"></span><span id="moodText">Mood</span></div>' +
             '<label class="switch"><input type="checkbox" id="swGaze"> Show gaze</label>' +
             '<label class="switch"><input type="checkbox" id="swCam"> Camera</label>';
  }
  right += '<div class="userchip"><img src="' + esc(AB.user.photo || "images/avatars/boy.png") + '" alt=""><span>' + esc(AB.user.name) + "</span></div>" +
           '<button class="btn small orange" id="btnLogout" title="Or draw a triangle in the air">Log out</button>';
  $("topright").innerHTML = right;
  $("btnLogout").onclick = AB.logoutNow;
  if (role === "child") {
    $("swGaze").onchange = function () { AB.showGaze = this.checked; if (!this.checked) $("gazeDot").classList.add("hidden"); };
    $("swCam").onchange = function () { AB.showPreview(this.checked); };
  }
};

// ---------------------------------------------------------------- live messages from Python
AB.onMessage = function (msg) {
  const view = AB.view || {};
  if (msg.type === "hello") {
    AB.camera = msg.camera;
  } else if (msg.type === "login_status") {
    if (AB.user) return;                                  // somebody is logged in already
    if (view.onLoginStatus) view.onLoginStatus(msg);
    if (msg.status === "success") AB.enterSession(msg.user, msg.token);
  } else if (msg.type === "logout") {
    if (AB.user) AB.leaveSession();
  } else if (msg.type === "markers") {
    AB.markers = msg.markers;
    if (view.onMarkers) view.onMarkers(msg.markers);
  } else if (msg.type === "letters") {
    AB.letters = msg.letters;
    if (view.onLetters) view.onLetters();
  } else if (msg.type === "gesture") {
    showGestureBadge(msg);
    if (msg.accepted && AB.user && AB.user.role === "child" && view.onGesture) view.onGesture(msg.name);
  } else if (msg.type === "mood") {
    if (AB.user && AB.user.role === "child") handleMood(msg);
  } else if (msg.type === "gaze") {
    if (AB.user && AB.user.role === "child") AB.handleGaze(msg.x, msg.y);
  } else if (msg.type === "enroll_status") {
    toast(msg.message, msg.status === "done" ? "good" : (msg.status === "failed" ? "bad" : ""), 5000);
    if (view.onEnroll) view.onEnroll(msg);
  } else if (msg.type === "calibration") {
    handleCalibration(msg);
  }
};

let badgeTimer = null;
function showGestureBadge(msg) {
  const badge = $("gestureBadge");
  badge.textContent = "Gesture: " + msg.name + (msg.accepted ? "" : " (ignored)");
  badge.classList.remove("hidden");
  clearTimeout(badgeTimer);
  badgeTimer = setTimeout(function () { badge.classList.add("hidden"); }, 1800);
}

function handleMood(msg) {
  const badge = $("moodBadge");
  if (badge) {
    badge.className = "mood " + msg.mood;
    $("moodText").textContent = msg.mood.charAt(0).toUpperCase() + msg.mood.slice(1);
  }
  AB.moods.push(msg.mood);
  if (AB.moods.length > 6) AB.moods.shift();
  const view = AB.view || {};
  if (!AB.needsHelp && AB.moods.length >= 3 && AB.moods.slice(-3).every(function (m) { return m === "sad"; })) {
    // the child looks sad for a while: encourage and help
    AB.needsHelp = true;
    AB.send({type: "event", event_type: "encouragement", detail: {}});
    toast("It is okay, take your time! You can do it.", "", 5000);
    if (view.onHelp) view.onHelp();
  } else if (AB.needsHelp && AB.moods.slice(-2).every(function (m) { return m !== "sad"; })) {
    AB.needsHelp = false;
    if (view.onHelp) view.onHelp();
  }
}

function handleCalibration(msg) {
  let overlay = $("calibOverlay");
  if (msg.status === "point") {
    if (!overlay) {
      overlay = document.createElement("div");
      overlay.id = "calibOverlay";
      overlay.className = "calib";
      overlay.innerHTML = '<div class="target" id="calibTarget"></div><div class="msg" id="calibMsg"></div>';
      document.body.appendChild(overlay);
    }
    const target = $("calibTarget");
    target.style.left = (msg.x * 100) + "%";
    target.style.top = (msg.y * 100) + "%";
    $("calibMsg").textContent = "Look at the yellow dot and keep your head still (" + (msg.index + 1) + " of " + msg.total + ")";
  } else {
    if (overlay) overlay.remove();
    toast(msg.status === "done" ? "Gaze calibration finished." : (msg.message || "Calibration failed."),
          msg.status === "done" ? "good" : "bad", 5000);
    if (AB.view && AB.view.onCalibrated) AB.view.onCalibrated(msg);
  }
}

// ---------------------------------------------------------------- keyboard (a backup for the gestures)
document.addEventListener("keydown", function (e) {
  const tag = document.activeElement ? document.activeElement.tagName : "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (e.ctrlKey || e.altKey || e.metaKey) return;
  const key = e.key.toLowerCase();
  if (!AB.user) {
    if (key === "l") AB.startFaceLogin();
    return;
  }
  if (AB.user.role === "child" && AB.view && AB.view.onGesture) {
    const map = {enter: "submit", n: "next", m: "switch"};
    if (map[key]) AB.view.onGesture(map[key]);
  }
});

// ---------------------------------------------------------------- start
async function boot() {
  AB.connect(AB.onMessage);
  try {
    const state = await api("GET", "/api/state");
    AB.camera = state.camera;
    if (state.user && state.token) {
      await AB.enterSession(state.user, state.token);
      return;
    }
  } catch (e) { /* the server may still be starting */ }
  AB.showLogin();
}
boot();
