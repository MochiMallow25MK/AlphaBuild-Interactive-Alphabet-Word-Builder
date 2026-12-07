// AlphaBuild web page - core helpers shared by all pages.

// One object keeps everything the pages need to remember.
const AB = {
  token: null,          // login token from the server
  user: null,           // who is logged in: {role, id, name, photo, color ...}
  content: null,        // letters and words from the database
  letters: "",          // letters on the table, left to right (for example "CAT")
  markers: [],          // live markers: letter, x, y, angle, section
  view: null,           // the page that is open now (it can react to live messages)
  ws: null,
  wsOpen: false,
  camera: false,
  moods: [],
  needsHelp: false,
  gazeCounts: {},
  showGaze: false
};

// Makes text safe to put into HTML (names typed by people could contain < or >).
function esc(text) {
  return String(text == null ? "" : text).replace(/[&<>"']/g, function (c) {
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
  });
}

function $(id) { return document.getElementById(id); }

// Talks to the server. Throws an Error with a readable message when something goes wrong.
async function api(method, url, body, form) {
  const headers = {};
  if (AB.token) headers["Authorization"] = "Bearer " + AB.token;
  const options = {method: method, headers: headers};
  if (form) {
    options.body = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(url, options);
  let data = null;
  try { data = await response.json(); } catch (e) { data = null; }
  if (!response.ok) {
    let message = "Something went wrong.";
    if (data && typeof data.detail === "string") message = data.detail;
    else if (data && Array.isArray(data.detail)) message = data.detail.map(function (d) { return d.msg; }).join(", ");
    throw new Error(message);
  }
  return data;
}

let toastTimer = null;
function toast(message, kind, ms) {
  const box = $("toast");
  box.textContent = message;
  box.className = "toast " + (kind || "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function () { box.classList.add("hidden"); }, ms || 3200);
}

// ---------- colors
function letterColor(letter) {
  const hue = ((letter.toUpperCase().charCodeAt(0) - 65) * 47) % 360;
  return "hsl(" + hue + ", 78%, 48%)";
}

function mixColor(hex, other, amount) {
  const a = [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16); });
  const b = [1, 3, 5].map(function (i) { return parseInt(other.substr(i, 2), 16); });
  const m = a.map(function (v, i) { return Math.round(v + (b[i] - v) * amount); });
  return "#" + m.map(function (v) { return v.toString(16).padStart(2, "0"); }).join("");
}

// The child's favorite color becomes the color of the whole page.
function applyTheme(hex) {
  const color = /^#[0-9a-fA-F]{6}$/.test(hex || "") ? hex : "#3B82F6";
  const root = document.documentElement.style;
  root.setProperty("--theme", color);
  root.setProperty("--theme-dark", mixColor(color, "#000000", 0.25));
  root.setProperty("--theme-soft", mixColor(color, "#FFFFFF", 0.82));
}

function ageOf(dateText) {
  const born = new Date(dateText);
  if (isNaN(born)) return "";
  const now = new Date();
  let years = now.getFullYear() - born.getFullYear();
  const m = now.getMonth() - born.getMonth();
  if (m < 0 || (m === 0 && now.getDate() < born.getDate())) years--;
  return years;
}

function dateOnly(value) {
  return value ? String(value).substring(0, 10) : "";
}

function shortDate(value) {
  const d = new Date(value);
  return isNaN(d) ? "" : (d.getDate() + "/" + (d.getMonth() + 1));
}

function starSvg(on, extra) {
  return '<svg class="star ' + (on ? "on " : "") + (extra || "") + '" viewBox="0 0 100 100"><polygon points="50,6 62,38 96,38 68,58 79,92 50,71 21,92 32,58 4,38 38,38"/></svg>';
}

function confetti() {
  const box = document.createElement("div");
  box.className = "confetti";
  const colors = ["#F97316", "#22C55E", "#3B82F6", "#EC4899", "#FACC15", "#8B5CF6"];
  for (let i = 0; i < 46; i++) {
    const piece = document.createElement("i");
    piece.style.left = Math.random() * 100 + "%";
    piece.style.background = colors[i % colors.length];
    piece.style.animationDelay = Math.random() * 0.6 + "s";
    piece.style.animationDuration = 1.6 + Math.random() * 1.4 + "s";
    box.appendChild(piece);
  }
  document.body.appendChild(box);
  setTimeout(function () { box.remove(); }, 3500);
}

// A pop-up window. Returns the element; call close() to remove it.
function openModal(html) {
  const overlay = document.createElement("div");
  overlay.className = "overlay";
  overlay.innerHTML = '<div class="modal">' + html + "</div>";
  document.body.appendChild(overlay);
  const close = function () { overlay.remove(); };
  overlay.addEventListener("mousedown", function (e) { if (e.target === overlay) close(); });
  return {root: overlay, box: overlay.firstChild, close: close};
}

// ---------- live connection (WebSocket)
AB.send = function (message) {
  if (AB.ws && AB.wsOpen) AB.ws.send(JSON.stringify(message));
};

AB.connect = function (onMessage) {
  const protocol = location.protocol === "https:" ? "wss://" : "ws://";
  AB.ws = new WebSocket(protocol + location.host + "/ws");
  AB.ws.onopen = function () { AB.wsOpen = true; };
  AB.ws.onmessage = function (event) {
    try { onMessage(JSON.parse(event.data)); } catch (e) { console.error(e); }
  };
  AB.ws.onclose = function () {
    AB.wsOpen = false;
    setTimeout(function () { AB.connect(onMessage); }, 2000);   // try again
  };
};

// ---------- gaze: which part of the page does the child look at?
AB.handleGaze = function (x, y) {
  const px = x * window.innerWidth;
  const py = y * window.innerHeight;
  const dot = $("gazeDot");
  if (AB.showGaze) {
    dot.classList.remove("hidden");
    dot.style.left = px + "px";
    dot.style.top = py + "px";
  } else {
    dot.classList.add("hidden");
  }
  const element = document.elementFromPoint(px, py);
  const zoneElement = element ? element.closest("[data-zone]") : null;
  const zone = zoneElement ? zoneElement.getAttribute("data-zone") : "other";
  AB.gazeCounts[zone] = (AB.gazeCounts[zone] || 0) + 1;
};

AB.flushGaze = function () {
  if (Object.keys(AB.gazeCounts).length > 0) {
    AB.send({type: "gaze_hits", zones: AB.gazeCounts});
    AB.gazeCounts = {};
  }
};
