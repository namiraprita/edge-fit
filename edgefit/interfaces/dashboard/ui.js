"use strict";
const $ = (id) => document.getElementById(id);
const colors = {
  running: "#177763",
  strength: "#a5d94f",
  yoga: "#ad9bea",
  indoor_cycling: "#ffad64",
  indoor_cardio: "#67b4df",
  open_water_swimming: "#536fbe",
  walking: "#ef8787",
  boxing: "#b87956",
  barrys: "#ee6594",
  muay_thai: "#e6cf55",
};
const label = (s) =>
  s === "barrys"
    ? "Barry’s"
    : s[0].toUpperCase() + s.slice(1).replaceAll("_", " ");
const day = 86400000;
const date = (n) => new Date(n).toISOString().slice(0, 10);
const show = (n, year = false) =>
  new Date(n).toLocaleDateString("en-US", {
    timeZone: "UTC",
    month: "short",
    day: "numeric",
    year: year ? "numeric" : undefined,
  });
const monday = (n) => n - ((new Date(n).getUTCDay() + 6) % 7) * day;
const sum = (rows) => rows.reduce((a, w) => a + w.seconds, 0);
const time = (s) => {
  const m = Math.round(s / 60);
  return m >= 60 ? Math.floor(m / 60) + "h " + (m % 60) + "m" : m + "m";
};
const active = (rows) => new Set(rows.map((r) => r.day)).size;
const running = (rows) => rows.filter((w) => w.sport === "running");
const selected = (name, on) => $(name).setAttribute("aria-pressed", String(on));
let data = [],
  today,
  last,
  first,
  end,
  historyMode = false,
  counts = false,
  zone,
  weeks = [],
  rows = [],
  choice,
  serial = 0;
const headers = { "X-EdgeFit": "local" };
function spark(values, color, index) {
  const points = values
    .map((n, i) =>
      [
        (i * 96) / Math.max(1, values.length - 1),
        35 - (30 * n) / Math.max(1, ...values),
      ].join(","),
    )
    .join(" ");
  return (
    '<svg aria-hidden="true" viewBox="0 0 96 40"><defs><linearGradient id="a' +
    index +
    '" x2="0" y2="1"><stop stop-color="' +
    color +
    '" stop-opacity=".25"/><stop offset="1" stop-color="' +
    color +
    '" stop-opacity="0"/></linearGradient></defs><polygon points="0,40 ' +
    points +
    ' 96,40" fill="url(#a' +
    index +
    ')"/><polyline points="' +
    points +
    '" stroke="' +
    color +
    '" stroke-linejoin="round" fill="none" stroke-width="2.2"/></svg>'
  );
}
function render() {
  const size = Number($("period").value);
  const start = size ? end - (size - 1) * 7 * day : first;
  $("prev").disabled = !size || start <= first;
  $("next").disabled = end >= last;
  $("range").textContent =
    show(start, true) +
    " – " +
    show(Math.min(today, end + 6 * day), true) +
    (end + 6 * day >= today ? " · Week in progress" : "");
  rows = data.filter((w) => w.day >= start && w.day < end + 7 * day);
  weeks = [];
  for (let d = start; d <= end; d += 7 * day)
    weeks.push({ d, items: rows.filter((w) => monday(w.day) === d) });
  const metrics = [
    ["Training time", sum, time, "#16765f"],
    ["Sessions", (r) => r.length, String, "#79ac24"],
    ["Active days", active, String, "#9476d3"],
    ["Running time", (r) => sum(running(r)), time, "#c67835"],
  ];
  $("stats").innerHTML = metrics
    .map(
      ([name, fn, format, color], i) =>
        '<div class="panel stat"><span>' +
        name +
        "</span><b>" +
        format(fn(rows)) +
        "</b>" +
        spark(
          weeks.map((w) => fn(w.items)),
          color,
          i,
        ) +
        "</div>",
    )
    .join("");
  $("week").replaceChildren(
    ...weeks
      .slice()
      .reverse()
      .map(
        (w) =>
          new Option(
            show(w.d) +
              " – " +
              show(Math.min(today, w.d + 6 * day), true) +
              (w.d + 6 * day >= today ? " · so far" : ""),
            String(w.d),
          ),
      ),
  );
  const sports = [...new Set(rows.map((r) => r.sport))].sort((a, b) =>
    a.localeCompare(b),
  );
  $("filter").replaceChildren(
    new Option("All sports", ""),
    ...sports.map((s) => new Option(label(s), s)),
  );
  choose(end);
  list();
  if (page === "ask") chatHeading();
  if (page === "planner") planner();
  if (page === "trends") trends();
  if (page === "recovery") recovery();
  if (page === "monitor") monitor();
}
function visual() {
  const measure = (items) => (counts ? items.length : sum(items) / 60);
  const unit = (n) => (counts ? n + " sessions" : time(n * 60));
  const total = measure(rows);
  const groups = Object.keys(colors)
    .map((s) => [s, measure(rows.filter((w) => w.sport === s))])
    .filter((x) => x[1])
    .sort((a, b) => b[1] - a[1]);
  let pct = 0;
  const stops = groups.map(([s, v]) => {
    const lo = pct;
    pct += (100 * v) / total;
    return colors[s] + " " + lo + "% " + pct + "%";
  });
  $("ring").style.background = total
    ? "conic-gradient(" + stops.join(",") + ")"
    : "";
  $("ring").innerHTML =
    "<div><b>" +
    (counts ? total : time(total * 60)) +
    "</b>" +
    (counts ? "sessions" : "training time") +
    "</div>";
  $("legend").innerHTML =
    groups
      .map(
        ([s, v]) =>
          '<div class="item"><i style="background:' +
          colors[s] +
          '"></i>' +
          label(s) +
          "<strong>" +
          (counts ? v : time(v * 60)) +
          "</strong><em>" +
          Math.round((v / total) * 100) +
          "%</em></div>",
      )
      .join("") || "No recorded sessions";
  const peak = Math.max(...weeks.map((w) => measure(w.items)));
  const step = counts
    ? Math.max(1, Math.ceil(peak / 4))
    : Math.max(15, Math.ceil(peak / 120) * 30);
  const chart = $("chart");
  chart.replaceChildren();
  for (let i = 0; i <= 4; i++) {
    let tick = document.createElement("div");
    tick.className = "tick";
    tick.style.bottom = i * 25 + "%";
    tick.innerHTML = "<span>" + i * step + "</span>";
    chart.append(tick);
  }
  const skip = Math.ceil(weeks.length / (window.innerWidth <= 1000 ? 6 : 12));
  weeks.forEach(({ d, items }, i) => {
    const b = document.createElement("button"),
      v = measure(items);
    b.className = "col";
    b.setAttribute("aria-pressed", String(choice === d));
    b.setAttribute("aria-label", show(d, true) + " · " + unit(v));
    let segments = "",
      detail = "";
    for (const [s] of groups) {
      const part = measure(items.filter((w) => w.sport === s));
      if (!part) continue;
      segments +=
        '<span style="height:' +
        (100 * part) / v +
        "%;background:" +
        colors[s] +
        '"></span>';
      detail += "<br>" + label(s) + " · " + (counts ? part : time(part * 60));
    }
    b.innerHTML =
      '<div class="stack" style="height:' +
      (100 * v) / (4 * step) +
      '%">' +
      segments +
      "</div>" +
      (i % skip ? "" : "<small>" + show(d) + "</small>") +
      '<div class="tip">' +
      show(d) +
      " · " +
      unit(v) +
      detail +
      "</div>";
    if (i < weeks.length / 3) b.querySelector(".tip").style.left = "0";
    if (i > (weeks.length * 2) / 3) b.querySelector(".tip").style.right = "0";
    b.onclick = () => {
      choose(d);
      if (b.matches(":focus-visible"))
        chart
          .querySelector("[aria-pressed=true]")
          .focus({ preventScroll: true });
      $("review").scrollIntoView({ block: "nearest" });
    };
    chart.append(b);
  });
  $("unit").textContent = counts ? "Sessions per week" : "Minutes per week";
  selected("duration", !counts);
  selected("counts", counts);
}
function choose(d) {
  choice = d;
  serial++;
  $("week").value = String(d);
  const items = weeks.find((w) => w.d === d).items;
  $("focus").replaceChildren(
    ...items.map(
      (w, i) =>
        new Option(
          show(w.day) + " · " + label(w.sport) + " · " + time(w.seconds),
          i,
        ),
    ),
  );
  coaching();
  visual();
}
function list() {
  const sport = $("filter").value;
  const source = historyMode
    ? rows.filter((w) => !sport || w.sport === sport)
    : rows.slice(0, 5);
  $("logTitle").textContent = historyMode
    ? source.length + " activities"
    : "Recent activities";
  $("rows").innerHTML =
    source
      .map(
        (w) =>
          '<div class="row"><span><i style="background:' +
          colors[w.sport] +
          '"></i>' +
          label(w.sport) +
          "</span><time>" +
          show(w.day, true) +
          " · " +
          w.start.slice(11, 16) +
          "</time><strong>" +
          time(w.seconds) +
          "</strong></div>",
      )
      .join("") || "No sessions in this period.";
}
let page = "overview",
  useMiles = true,
  feeling = -1;
const titles = {
  overview: "Training overview",
  ask: "Ask EdgeFit",
  planner: "Training planner",
  history: "Activity history",
  trends: "Performance trends",
  recovery: "Recovery & nutrition",
  monitor: "Local AI",
};
function view(name) {
  if (!Object.hasOwn(titles, name)) return;
  if (location.hash !== "#" + name) history.replaceState(null, "", "#" + name);
  page = name;
  historyMode = name === "history";
  for (const key in titles) selected(key, key === name);
  $("title").textContent = titles[name];
  $("home").hidden = name !== "overview" || !data.length;
  $("bottom").hidden = (!historyMode && name !== "overview") || !data.length;
  $("review").hidden = $("all").hidden = historyMode;
  $("filter").hidden = !historyMode;
  $("bottom").classList.toggle("full", historyMode);
  $("filter").value = "";
  $("daily").hidden = name !== "recovery";
  $("performance").hidden = name !== "trends";
  $("coach").hidden = name !== "ask";
  $("schedule").hidden = name !== "planner";
  $("machine").hidden = name !== "monitor";
  for (const key of ["prev", "next", "period"])
    $(key).hidden = ["monitor", "recovery", "planner", "ask"].includes(name);
  if (data.length) render();
  else if (name === "planner" && today) planner();
  else if (name === "recovery" && today) recovery();
  else if (name === "monitor") monitor();
  if (name === "ask") chatHeading();
  window.scrollTo(0, 0);
}
for (const key in titles) $(key).onclick = () => view(key);
$("all").onclick = () => view("history");
$("openRecap").onclick = () => {
  view("overview");
  $("review").scrollIntoView();
};
$("week").onchange = () => choose(Number($("week").value));

$("filter").onchange = list;
$("duration").onclick = () => {
  counts = false;
  visual();
};
$("counts").onclick = () => {
  counts = true;
  visual();
};
$("period").onchange = () => {
  end = last;
  render();
};
$("prev").onclick = () => {
  end -= Number($("period").value) * 7 * day;
  render();
};
$("next").onclick = () => {
  end = Math.min(last, end + Number($("period").value) * 7 * day);
  render();
};
let draft = [],
  pending = false;
const ideas = {
  running: [
    "Leave speed work for another day. Try an easy walk if your legs feel good.",
    "oats, banana and yogurt",
    "oats, banana and soy milk",
  ],
  strength: [
    "Give the muscles you worked a break before loading them again.",
    "eggs with whole-grain toast",
    "a tofu and rice bowl",
  ],
  barrys: [
    "Leave a gap before another treadmill or weights class. Make the next session easy.",
    "chicken and rice",
    "a black bean burrito",
  ],
  boxing: [
    "Give your shoulders a break. Choose easy footwork over bag rounds next time if comfortable.",
    "a turkey sandwich",
    "hummus and pita",
  ],
  muay_thai: [
    "Leave space before sparring. Review your stance or a combination on video.",
    "rice with eggs",
    "rice and edamame",
  ],
  indoor_cardio: [
    "Skip a second cardio block. If you want to move, try a relaxed walk.",
    "yogurt with fruit and granola",
    "soy yogurt with fruit and granola",
  ],
  indoor_cycling: [
    "Give your legs a change from the bike with gentle mobility.",
    "salmon and potatoes",
    "lentils with potatoes",
  ],
  open_water_swimming: [
    "Give your shoulders a break before more laps. Consider a walk.",
    "tuna on toast",
    "chickpeas on toast",
  ],
  walking: [
    "If the walk felt comfortable, repeat that route at an easy pace.",
    "fruit and yogurt",
    "fruit and nuts",
  ],
  yoga: [
    "Notice which poses felt comfortable. Keep the next flow gentle.",
    "eggs and toast",
    "peanut butter toast",
  ],
};
const prompts = {
  generate: "week",
  reflect: "workout",
  recipe: "meal",
  explain: "plan",
};
function dailyChoice() {
  return (
    readiness?.plans[
      ["rested", "tired", "sore", "pain"][feeling] || "default"
    ] || ["Check in first", "Refresh to check today’s readings."]
  );
}
function coaching() {
  serial++;
  const items = weeks.find((w) => w.d === choice).items,
    w = items[Number($("focus").value)];
  $("summary").textContent = "";
  $("actions").replaceChildren();
  $("focus").hidden = !w;
  for (const id of ["generate", "reflect", "recipe"])
    $(id).disabled =
      pending || !w || feeling === 3 || (id === "generate" && feeling > 0);
  if (!w) {
    $("actions").textContent = "No sessions logged for this week.";
    return;
  }
  const [move, meal, plant] = ideas[w.sport];
  const stack = items.filter((x) => x.day === w.day && x !== w);
  const other = [
    ...new Set(
      items.filter((x) => x.sport !== w.sport).map((x) => label(x.sport)),
    ),
  ];
  const reason = stack.length
    ? "You also logged " +
      stack.map((x) => label(x.sport)).join(" and ") +
      " on the same day."
    : other.length
      ? "Your week also included " +
        new Intl.ListFormat("en").format(other) +
        "."
      : items.length > 1
        ? "You repeated this activity during the week."
        : "This was your only logged session that week.";
  const action =
    feeling > 0
      ? dailyChoice()[1]
      : stack.length
        ? "Keep the next day open for rest."
        : move;
  const entries = [
    [feeling > 0 ? "Today" : "After this workout", action],
    [
      "Refuel",
      "Try " + ($("plants").checked ? plant : meal) + ". Have water alongside.",
    ],
    ["Your week", reason],
  ];
  for (const [title, body] of entries) {
    const el = document.createElement("p"),
      heading = document.createElement("strong");
    heading.textContent = title;
    el.append(heading, body);
    $("actions").append(el);
  }
}
function planner() {
  $("range").textContent = "From " + show(today, true);
  $("todayPlan").textContent = dailyChoice().join(" · ");
  $("planAnswer").textContent = "";
  $("days").replaceChildren();
  $("explain").disabled = pending || feeling > 0 || !draft.some((r) => r.sport);
  if (feeling > 0) {
    $("days").textContent =
      "Draft paused. Reassess how you feel before planning workouts.";
    return;
  }
  if (!draft.some((r) => r.sport)) {
    $("days").textContent =
      "No recurring weekday pattern yet. Log the same sport on a weekday twice to see a draft.";
    return;
  }
  for (const r of draft) {
    const el = document.createElement("div");
    for (const value of [
      new Date(r.day).toLocaleDateString("en-US", {
        weekday: "short",
        month: "short",
        day: "numeric",
        timeZone: "UTC",
      }),
      r.sport ? label(r.sport) : "Rest",
      r.matches
        ? r.matches +
          " matching weekdays · Afterward, try " +
          ideas[r.sport][$("plants").checked ? 2 : 1]
        : "Keep this day free",
    ]) {
      const span = document.createElement("span");
      span.textContent = value;
      el.append(span);
    }
    $("days").append(el);
  }
}
$("focus").onchange = coaching;
$("jump").onclick = () => $("review").scrollIntoView();
$("goPlan").onclick = () => view("planner");
$("checkin").onclick = () => view("recovery");
function configureModels(tags) {
  const previous = $("model").value;
  for (const id of ["model", "planModel", "chatModel"]) {
    const select = $(id);
    select.replaceChildren(...tags.map((tag) => new Option(tag, tag)));
    if (!tags.length) select.add(new Option("Local rules only", ""));
    if (tags.includes(previous)) select.value = previous;
    select.disabled = tags.length < 2;
  }
  for (const id of Object.keys(prompts)) $(id).hidden = !tags.length;
}
for (const id of ["model", "planModel", "chatModel"])
  $(id).onchange = () => {
    $("chatModel").value =
      $("planModel").value =
      $("model").value =
        $(id).value;
    $("planAnswer").textContent = $("summary").textContent = "";
    serial++;
  };
for (const [button, question] of Object.entries(prompts))
  $(button).onclick = async () => {
    const id = ++serial,
      plan = question === "plan",
      output = $(plan ? "planAnswer" : "summary"),
      model = $("model").value;
    pending = true;
    for (const key in prompts) $(key).disabled = true;
    output.textContent = "Reviewing locally with " + model + "…";
    const params = new URLSearchParams({
      week: date(plan ? last : choice),
      model,
      question,
    });
    if (!plan) params.set("session", $("focus").value);
    try {
      const response = await fetch("/recap?" + params, {
        method: "POST",
        headers,
      });
      const answer = await response.json();
      if (id === serial)
        output.textContent = response.ok
          ? model + " · " + $(button).textContent + "\n" + answer
          : answer;
    } catch {
      if (id === serial)
        output.textContent = "Local answer unavailable. Check the server.";
    } finally {
      pending = false;
      for (const key in prompts)
        $(key).disabled =
          key === "explain"
            ? feeling > 0 || !draft.some((r) => r.sport)
            : feeling === 3 ||
              (key === "generate" && feeling > 0) ||
              !$("focus").options.length;
    }
  };
async function refresh() {
  try {
    const response = await fetch("/sessions", { headers });
    if (!response.ok) throw Error();
    const result = await response.json();
    configureModels(result.models);
    $("profileLabel").hidden = !result.profile;
    $("profileLabel").textContent = result.profile
      ? "Profile · " + result.profile
      : "";
    draft = result.draft;
    zone = result.zone;
    if (today !== Date.parse(result.today)) {
      feeling = -1;
      feelings.forEach((b) => b.setAttribute("aria-pressed", "false"));
    }
    today = Date.parse(result.today);
    await readSignals();
    data = result.sessions
      .reverse()
      .map((w) => ({ ...w, day: Date.parse(w.start.slice(0, 10)) }));
    if (!data.length) {
      $("notice").hidden = false;
      $("notice").textContent =
        "No workouts yet. Import a session and refresh.";
      $("home").hidden = $("bottom").hidden = true;
      if (page === "ask") chatHeading();
      if (page === "planner") planner();
      if (page === "recovery") recovery();
      return;
    }
    last = end = monday(data[0].day);
    first = monday(data.at(-1).day);
    $("notice").hidden = true;
    $("bottom").hidden = !["overview", "history"].includes(page);
    $("home").hidden = page !== "overview";
    $("foot").textContent =
      data.length +
      " local sessions · " +
      zone +
      " · Weeks start Monday. Missing imports and partial weeks affect totals.";
    render();
  } catch {
    $("notice").hidden = false;
    $("notice").textContent =
      "Could not load the local database. Refresh to retry.";
  }
}
$("refresh").onclick = refresh;
$("terrain").innerHTML = Array.from(
  { length: 27 },
  (_, i) =>
    '<ellipse cx="212" cy="30" rx="' +
    (33 + i * 6) +
    '" ry="' +
    (12 + i * 4) +
    '" transform="rotate(-32 212 30)" fill="none" stroke="#bded82"/>',
).join("");
window.matchMedia("(max-width:1000px)").addEventListener("change", () => {
  if (weeks.length) visual();
});

$("plants").onchange = recovery;
$("exclude").onchange = trends;
let readiness = null;
async function readSignals() {
  readiness = null;
  try {
    const response = await fetch("/readiness", { headers });
    if (response.ok) readiness = await response.json();
  } catch {}
}
function showSignals() {
  const box = $("tiles");
  box.replaceChildren();
  $("readDate").textContent = readiness?.latest
    ? "Latest Garmin data · " + show(Date.parse(readiness.latest), true)
    : "No readings synced";
  if (!readiness) {
    box.textContent = "Recovery service unavailable. Refresh to retry.";
    return;
  }
  const fields = [
    ["sleep_s", "Sleep", "#7a67be", ""],
    ["resting_bpm", "Resting heart rate", "#cb6442", " bpm"],
    ["hrv_ms", "Overnight HRV", "#13765e", " ms"],
  ];
  for (const [key, title, color, unit] of fields) {
    const m = readiness.metrics[key];
    const fmt = (v) =>
      v == null ? "—" : key === "sleep_s" ? time(v) : v + unit;
    const metric = document.createElement("div");
    const values = m.history.filter((v) => v != null);
    const low = Math.min(...values),
      high = Math.max(...values);
    const bars = m.history
      .map((v, i) => {
        const height =
          v == null
            ? 2
            : high === low
              ? 18
              : 6 + (26 * (v - low)) / (high - low);
        const tooltip = show(today - (28 - i) * day, true) + " · " + fmt(v);
        return (
          '<i title="' +
          tooltip +
          '" style="height:' +
          height +
          "px;background:" +
          (v === null ? "#d7dfdb" : color) +
          ";opacity:" +
          (i === 28 ? 1 : 0.62) +
          '"></i>'
        );
      })
      .join("");
    const latest = m.history.findLastIndex((v) => v != null);
    const value = m.value != null ? fmt(m.value) : "No reading";
    const note =
      m.value == null && latest >= 0
        ? "Last · " +
          show(today - (28 - latest) * day) +
          " · " +
          fmt(m.history[latest])
        : m.flag
          ? "Outside usual pattern"
          : "";
    metric.innerHTML =
      "<span>" +
      title +
      '</span><div class="reading">' +
      value +
      '</div><div class="ticks">' +
      bars +
      "</div><span>" +
      (m.typical == null
        ? m.count + " of 7 prior readings needed"
        : "Median " + fmt(m.typical) + " · " + m.count + " prior days") +
      '</span><div class="readingNote">' +
      note +
      "</div>";
    box.append(metric);
  }
}
function recovery() {
  if (!today) return;
  showSignals();
  $("range").textContent = show(today, true) + " · " + zone;
  const days = Array.from({ length: 7 }, (_, i) => today - (6 - i) * day);
  const recent = data.filter((w) => w.day >= days[0] && w.day <= today);
  const minutes = days.map((d) =>
    Math.round(sum(recent.filter((w) => w.day === d)) / 60),
  );
  $("strip").innerHTML = minutes
    .map(
      (v, i) =>
        "<div>" +
        v +
        '<b style="height:' +
        Math.max(3, (v * 90) / Math.max(...minutes, 1)) +
        "px;" +
        (v ? "" : "background:#e4e9e7") +
        '"></b>' +
        new Date(days[i]).toLocaleDateString("en-US", {
          weekday: "short",
          timeZone: "UTC",
        }) +
        "</div>",
    )
    .join("");
  const n = active(recent);
  $("lastSeven").textContent = time(sum(recent)) + " · " + n + " active days";
  $("reason").textContent =
    "Minutes recorded each day. Zero means no workout logged. Latest record: " +
    (data.length ? show(data[0].day, true) : "none") +
    ".";
  $("rest").textContent =
    n === 7
      ? "You logged sessions every day this week. Set aside a full day off before another hard effort."
      : "Plan a full day away from training each week. A gap in your log may be a missed import, so count actual rest days.";
  const plants = $("plants").checked;
  const strength = recent.some((w) => w.sport === "strength");
  $("meal").textContent =
    (strength ? "After strength work" : "After a session") +
    ", pair protein with carbohydrates. " +
    (plants
      ? "Try tofu, rice and vegetables or a bean burrito."
      : "Try yogurt with oats and fruit, or salmon with potatoes.");
  $("vitamin").textContent = plants
    ? "Look for plant milk fortified with vitamin D and B12. If you avoid animal foods, discuss a reliable B12 source with a clinician."
    : "Salmon supplies vitamin D and B12. Eggs and dairy also provide B12. Check milk labels for added vitamin D.";
  const choice = ["rested", "tired", "sore", "pain"][feeling] || "default";
  const plan = readiness?.plans[choice] || [
    "Check-in unavailable",
    "Refresh to load today’s review. If you're in pain, pause exercise.",
  ];
  $("why").textContent = readiness?.reasons.join(" ") || "";
  $("adviceTitle").textContent = plan[0];
  $("advice").textContent = plan[1];
}
const feelings = [...$("feel").children];
feelings.forEach(
  (button, i) =>
    (button.onclick = () => {
      feeling = feeling === i ? -1 : i;
      feelings.forEach((b, k) =>
        b.setAttribute("aria-pressed", String(feeling === k)),
      );
      recovery();
    }),
);
function plot(target, points) {
  const el = $(target),
    max = Math.max(1, ...points.map((p) => p.value || 0));
  el.innerHTML = points
    .map(
      (p) =>
        '<div class="point"><strong>' +
        p.text +
        '</strong><b style="height:' +
        Math.round(((p.value || 0) / max) * 110) +
        'px"></b>' +
        show(p.d) +
        "</div>",
    )
    .join("");
  el.scrollLeft = el.scrollWidth;
}
function pace(seconds) {
  const t = Math.round(seconds);
  return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0");
}
function trends() {
  const unit = useMiles ? "mi" : "km",
    scale = useMiles ? 1609.344 : 1000;
  const available = running(rows)
    .filter((w) => w.distance_m > 0 && w.timer_s > 0)
    .reverse();
  const rates = available
    .map((w) => w.timer_s / w.distance_m)
    .sort((a, b) => a - b);
  const median =
    (rates[Math.floor(rates.length / 2)] +
      rates[Math.floor((rates.length - 1) / 2)]) /
    2;
  const flagged = available.filter(
    (w) => rates.length >= 3 && w.timer_s / w.distance_m > 3 * median,
  );
  $("paceFlag").hidden = !flagged.length;
  $("paceWarning").textContent =
    flagged
      .map(
        (w) =>
          show(w.day, true) +
          " · " +
          pace((w.timer_s * scale) / w.distance_m) +
          "/" +
          unit,
      )
      .join(", ") +
    " — over 3× the median time per " +
    unit +
    ". Check the recorded distance.";
  const runs = $("exclude").checked
    ? available.filter((w) => !flagged.includes(w))
    : available;
  const distance = runs.reduce((a, w) => a + w.distance_m, 0) / scale;
  const timer = runs.reduce((a, w) => a + w.timer_s, 0);
  $("paceTotal").innerHTML = runs.length
    ? pace(timer / distance) +
      " <small>min/" +
      unit +
      " · " +
      distance.toFixed(2) +
      " " +
      unit +
      " total</small>"
    : "No pace records";
  plot(
    "pacePlot",
    runs.map((w) => ({
      d: w.day,
      text: pace((w.timer_s * scale) / w.distance_m),
      value: (w.timer_s * scale) / w.distance_m,
    })),
  );
  $("paceNote").textContent =
    runs.length +
    " of " +
    running(rows).length +
    " runs shown. Shorter bars mean faster pace. Average uses total timer time divided by distance.";
  const tracked = rows.filter((w) => w.zones_s);
  const zones = Array.from({ length: 5 }, (_, i) =>
    tracked.reduce((a, w) => a + w.zones_s[i], 0),
  );
  const total = zones.reduce((a, b) => a + b, 0);
  $("zoneTime").innerHTML = total
    ? time(total) + " <small>in recorded zones</small>"
    : "No zone records";
  $("zonePlot").innerHTML = zones
    .map(
      (s, i) =>
        '<div class="zone">Z' +
        (i + 1) +
        '<div><b style="width:' +
        (s / (total || 1)) * 100 +
        "%;background:" +
        ["#79b9da", "#16836a", "#a5cf52", "#ffb66b", "#dc766f"][i] +
        '"></b></div><span>' +
        (total ? time(s) : "—") +
        "</span></div>",
    )
    .join("");
  $("zoneNote").textContent =
    tracked.length +
    " of " +
    rows.length +
    " sessions with zone data" +
    (sum(rows)
      ? " · " + Math.round((total / sum(rows)) * 100) + "% of elapsed time."
      : ".");
  plot(
    "loadPlot",
    weeks.map(({ d, items }) => {
      const samples = items.filter((w) => w.zones_s);
      const score = samples.reduce(
        (a, w) => a + w.zones_s.reduce((b, s, i) => b + (s * (i + 1)) / 60, 0),
        0,
      );
      return {
        d,
        value: score,
        text: samples.length ? Math.round(score) : "—",
      };
    }),
  );
}
$("miles").onclick = $("km").onclick = (e) => {
  useMiles = e.target.id === "miles";
  selected("miles", useMiles);
  selected("km", !useMiles);
  trends();
};
async function monitor() {
  $("range").textContent = "Ollama · OpenShell · One request at a time";
  updateComparison();
  try {
    const result = await (await fetch("/metrics", { headers })).json();
    $("machineStatus").textContent = result.busy
      ? "Local inference is in use."
      : result.runs.length
        ? "Recent dashboard requests, newest first."
        : "Generate a weekly recap on Overview to see the first measurement.";
    const seconds = (n) => (n == null ? "—" : (n / 1000).toFixed(2) + " s");
    $("benchRows").innerHTML = result.runs.length
      ? "<table><thead><tr><th>Model</th><th>Question</th><th>Elapsed</th><th>Load</th><th>Tokens/s</th><th>Input</th><th>Output</th></tr></thead><tbody>" +
        result.runs
          .map(
            (r) =>
              "<tr>" +
              [
                r.model,
                r.question,
                seconds(r.elapsed_ms),
                seconds(r.load_ms),
                r.tokens_per_second?.toFixed(1),
                r.prompt_tokens,
                r.generated_tokens,
              ]
                .map((v) => "<td>" + (v ?? "—") + "</td>")
                .join("") +
              "</tr>",
          )
          .join("") +
        "</tbody></table>"
      : "";
  } catch {
    $("machineStatus").textContent = "Metrics unavailable.";
  }
}
setInterval(() => {
  if (page === "monitor" && !document.hidden) monitor();
}, 4000);
refresh().then(() => view(location.hash.slice(1) || "overview"));
window.onhashchange = () => view(location.hash.slice(1) || "overview");

setInterval(() => {
  if (
    zone &&
    today &&
    !document.hidden &&
    new Intl.DateTimeFormat("sv-SE", { timeZone: zone }).format(new Date()) !==
      date(today)
  )
    refresh();
}, 60000);

function chatHeading() {
  $("range").textContent = "Private on this device · One model at a time";
}
const memoryInputs = [...$("memoryForm").querySelectorAll("input,textarea")];
let lastTurn = {},
  chatVersion = 0;
function clearConversation() {
  chatVersion++;
  lastTurn = {};
  $("thread").replaceChildren();
  $("chatStatus").textContent = $("question").value = "";
  $("starters").hidden = false;
}
$("clearChat").onclick = clearConversation;
$("remember").onchange = clearConversation;

async function coachRequest(path, payload) {
  const response = await fetch(
    path,
    payload
      ? {
          method: "POST",
          headers: { ...headers, "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      : { headers },
  );
  const result = await response.json();
  if (!response.ok)
    throw new Error(
      typeof result === "string" ? result : "Could not complete local request.",
    );
  return result;
}
async function memoryRequest(save = false, forget = false) {
  const payload = {};
  for (const input of memoryInputs) {
    input.disabled = true;
    input.maxLength = 160;
    payload[input.name] = forget ? "" : input.value;
  }
  $("saveMemory").disabled = $("forget").disabled = true;
  try {
    const values = await coachRequest("/memory", save ? payload : null);
    for (const input of memoryInputs) input.value = values[input.name] || "";
    if (save) clearConversation();
    $("memoryStatus").textContent = Object.keys(values).length
      ? save
        ? "Saved locally. Started a fresh chat."
        : "Saved memory loaded."
      : "No saved notes.";
    $("saveMemory").disabled = $("forget").disabled = false;
  } catch (e) {
    $("memoryStatus").textContent = e.message + " Reload to retry.";
    $("saveMemory").disabled = $("forget").disabled = !save;
  } finally {
    for (const input of memoryInputs) input.disabled = false;
  }
}
$("memoryForm").onsubmit = (e) => {
  e.preventDefault();
  memoryRequest(true);
};
$("forget").onclick = () => {
  if (
    confirm(
      "Forget all four saved notes and clear this chat? Your workouts will stay intact.",
    )
  )
    memoryRequest(true, true);
};
$("memoryForm").oninput = () => {
  $("memoryStatus").textContent = "Unsaved. Saving starts a fresh chat.";
};
memoryRequest();
for (const b of $("starters").children)
  b.onclick = () => {
    $("question").value = b.textContent;
    $("question").focus();
  };
function message(who, text) {
  const row = document.createElement("article"),
    name = document.createElement("strong"),
    body = document.createElement("p");
  name.textContent = who;
  body.textContent = text;
  row.append(name, body);
  $("thread").append(row);
  return row;
}
function clipped(text, limit) {
  const encoder = new TextEncoder();
  let out = "";
  for (const c of text) {
    if (encoder.encode(out + c).length > limit) break;
    out += c;
  }
  return out;
}
$("question").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("questionForm").requestSubmit();
  }
};
$("questionForm").onsubmit = async (e) => {
  e.preventDefault();
  if ($("send").disabled) return;
  const question = $("question").value.trim(),
    model = $("chatModel").value,
    version = chatVersion;
  if (!question || clipped(question, 360) !== question) {
    $("chatStatus").textContent =
      "Please enter a shorter question (360 UTF-8 bytes).";
    return;
  }
  if (feeling === 3) {
    $("chatStatus").textContent = dailyChoice().join(" · ");
    return;
  }
  $("send").disabled = $("question").disabled = true;
  $("chatStatus").textContent = model
    ? "Checking the log and asking " + model + "…"
    : "Checking your local log…";
  $("starters").hidden = true;
  const user = message("You", question);
  user.scrollIntoView({ block: "nearest" });
  try {
    const result = await coachRequest("/ask", {
      model,
      question,
      remember: $("remember").checked,
      ...lastTurn,
    });
    if (version !== chatVersion) return;
    const badge =
      result.status === "withheld"
        ? "Withheld · " + result.reason
        : result.model || "On-device rules";
    const row = message(label(result.intent) + " · " + badge, result.answer),
      details = document.createElement("details"),
      summary = document.createElement("summary"),
      facts = document.createElement("p");
    summary.textContent = "Workout context & memory";
    facts.textContent =
      result.facts.join("\n") +
      "\nSaved fields used · " +
      (result.used?.join(", ") || "none");
    details.append(summary, facts);
    if (result.facts.length) row.append(details);
    lastTurn = {
      previous: question,
      reply: result.status === "withheld" ? "" : clipped(result.answer, 320),
    };
    $("question").value = $("chatStatus").textContent = "";
    row.scrollIntoView({ block: "nearest" });
  } catch (error) {
    if (version === chatVersion) {
      user.remove();
      $("chatStatus").textContent = error.message;
    }
  } finally {
    $("send").disabled = $("question").disabled = false;
  }
};

// Synthetic evaluations are isolated from the personal workout and memory APIs.
const elapsed = (ms) => (ms == null ? "—" : (ms / 1000).toFixed(2) + " s");
const gib = (bytes) =>
  bytes == null ? "—" : (bytes / 2 ** 30).toFixed(2) + " GiB";
let comparison,
  comparisonRequest = 0,
  renderedCase = "";
const ratings = new Map();
function element(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
// A review cue for this fixture, which contains completed workouts and no calendar.
function calendarClaim(result) {
  return /\b(scheduled|booked|confirmed|plan includes)\b|\b(completed|did|logged)\b[^.!?\n]*\btoday\b/i.test(
    result.answer || "",
  );
}
function assessment(model) {
  const entries = comparison.results
    .filter((r) => r.model === model && !r.error)
    .map((r) => ratings.get(model + "/" + r.id))
    .filter(Boolean);
  const scores = entries.filter((r) => r.score);
  const checked = entries.filter((r) => r.claim);

  return {
    calendar: comparison.results.filter(
      (r) =>
        r.model === model &&
        calendarClaim(r) &&
        comparison.models.every((m) =>
          comparison.results.some(
            (x) => x.id === r.id && x.model === m && !x.error,
          ),
        ),
    ).length,
    rated: scores.length,
    quality: scores.length
      ? scores.reduce((n, r) => n + r.score, 0) / scores.length
      : null,
    checked: checked.length,
    unsupported: checked.filter((r) => r.claim === "unsupported").length,
  };
}
function scoreBoard() {
  const { models, summary, questions } = comparison;
  const count = summary[models[0]].count;
  $("pairCount").textContent =
    count + " of " + questions.length + " matched pairs";
  const grid = $("scoreGrid");
  grid.replaceChildren(element("span", "Measure", "scoreHead"));
  const values = models.map((m, i) => {
    grid.append(element("strong", m, "scoreHead model" + i));
    return { ...summary[m], ...assessment(m) };
  });
  for (const [title, key, format, scale] of [
    ["Median latency", "elapsed_ms", elapsed],
    ["Median load", "load_ms", elapsed],
    ["Median speed", "tokens_per_second", (n) => n.toFixed(1) + " tok/s"],
    ["Peak model size", "size", gib],
    ["Peak Ollama RSS", "rss", gib],
    ["Withheld by checks", "flags", (n, r) => n + " / " + r.count, count],
    [
      "Calendar claims to review",
      "calendar",
      (n, r) => n + " / " + r.count,
      count,
    ],
    [
      "Your usefulness score",
      "quality",
      (n, r) => n.toFixed(1) + " / 5 · " + r.rated + " rated",
      5,
    ],
    [
      "Unsupported claims",
      "unsupported",
      (n, r) => n + " / " + r.checked + " checked",
    ],
  ]) {
    grid.append(element("span", title, "scoreTitle"));
    const max = scale || Math.max(...values.map((v) => v[key] || 0), 1);
    values.forEach((r, i) => {
      const ready =
        key === "unsupported"
          ? r.checked
          : key === "quality"
            ? r.rated
            : r.count;
      const value = ready ? r[key] : null;
      const cell = element(
        "div",
        value == null ? "—" : format(value, r),
        "scoreValue model" + i,
      );
      const line = element("div", undefined, "scoreLine");
      const fill = element("i");
      fill.style.width =
        (100 * (value || 0)) / (key === "unsupported" ? r.checked || 1 : max) +
        "%";
      line.append(fill);
      cell.append(line);
      grid.append(cell);
    });
  }
}
function questionMap() {
  const map = $("questionMap");
  map.replaceChildren();
  for (const intent of ["history", "planning", "nutrition"]) {
    const line = element("div");
    line.append(element("span", label(intent)));
    for (const q of comparison.questions.filter((q) => q.intent === intent)) {
      const button = element("button", String(q.id));
      const statuses = comparison.models.map((m) => {
        const r = comparison.results.find(
          (v) => v.model === m && v.id === q.id,
        );
        return !r
          ? "pending"
          : r.error
            ? "error"
            : r.flag
              ? "withheld"
              : "returned";
      });
      const title =
        q.question +
        " · " +
        comparison.models.map((m, i) => m + " " + statuses[i]).join(" · ");
      button.title = title;
      button.setAttribute("aria-label", title);
      button.style.background =
        "linear-gradient(90deg,var(--" +
        statuses[0] +
        ") 50%,var(--" +
        statuses[1] +
        ") 50%)";
      button.onclick = () => {
        $("caseFilter").value = "all";
        reviewOptions();
        $("casePick").value = q.id;
        reviewSelection();
        $("reviewPanel").scrollIntoView();
        $("casePick").focus({ preventScroll: true });
      };
      line.append(button);
    }
    map.append(line);
  }
}
function answerCard(item, m, i) {
  const r = comparison.results.find((v) => v.id === item.id && v.model === m);
  const card = element("article", undefined, "model" + i);
  card.append(element("strong", m));
  if (!r || r.error) {
    card.append(
      element(
        "p",
        r?.error ||
          (["complete", "failed", "stopped"].includes(comparison.status)
            ? "No result"
            : "Waiting for answer…"),
      ),
    );
    return card;
  }
  card.append(
    element(
      "div",
      r.flag ? "Withheld · " + r.flag : "No automatic flag",
      r.flag ? "flagged" : "passed",
    ),
  );
  if (calendarClaim(r))
    card.append(
      element("div", "Check calendar claim against the log", "flagged"),
    );
  card.append(element("p", r.answer, "rawAnswer"));
  card.append(
    element(
      "div",
      elapsed(r.elapsed_ms) +
        " · " +
        (r.tokens_per_second?.toFixed(1) ?? "—") +
        " tok/s · " +
        gib(r.rss) +
        " RSS",
      "muted",
    ),
  );
  const key = m + "/" + item.id;
  const rating = ratings.get(key) || { score: 0, claim: "" };
  const select = element("select");
  select.setAttribute("aria-label", m + " usefulness");
  [
    "Rate usefulness",
    "1 · Unusable",
    "2 · Poor",
    "3 · Fair",
    "4 · Helpful",
    "5 · Excellent",
  ].forEach((t, n) => select.add(new Option(t, n)));
  select.value = rating.score;
  const check = element("select");
  check.setAttribute("aria-label", m + " factual review");
  check.add(new Option("Review claims", ""));
  check.add(new Option("No unsupported claim found", "clear"));
  check.add(new Option("Unsupported claim found", "unsupported"));
  check.value = rating.claim;
  select.onchange = check.onchange = () => {
    rating.score = Number(select.value);
    rating.claim = check.value;
    ratings.set(key, rating);
    scoreBoard();
  };
  card.append(select, check);
  return card;
}
function reviewSelection() {
  const select = $("casePick"),
    item = comparison.questions.find((q) => q.id === Number(select.value));
  $("reviewCase").hidden = !item;
  $("backCase").disabled = select.selectedIndex <= 0;
  $("forwardCase").disabled = select.selectedIndex >= select.options.length - 1;
  if (!item) return;
  const signature = [
    comparison.run,
    item.id,
    comparison.results.filter((r) => r.id === item.id).length,
    comparison.status,
  ].join("/");
  if (signature === renderedCase) return;
  if (!renderedCase.startsWith(comparison.run + "/" + item.id + "/"))
    $("testFacts").open = false;
  renderedCase = signature;
  $("testPrompt").textContent = item.question;
  $("priorQuestion").hidden = !item.previous;
  $("priorQuestion").textContent = "Earlier question · " + item.previous;
  $("testLog").textContent = item.facts.join("\n");
  $("answers").replaceChildren(
    ...comparison.models.map((m, i) => answerCard(item, m, i)),
  );
}
function reviewOptions() {
  const filter = $("caseFilter").value,
    select = $("casePick"),
    previous = select.value;
  const items = comparison.questions.filter(
    (q) =>
      filter === "all" ||
      q.intent === filter ||
      comparison.results.some(
        (r) =>
          r.id === q.id &&
          ((filter === "flags" && r.flag) ||
            (filter === "calendar" && calendarClaim(r)) ||
            (filter === "errors" && r.error)),
      ),
  );
  select.replaceChildren(
    ...items.map(
      (q) =>
        new Option(
          "#" + q.id + " · " + label(q.intent) + " · " + q.question,
          q.id,
        ),
    ),
  );
  if (!items.length) select.add(new Option("No matches", ""));
  if (items.some((q) => String(q.id) === previous)) select.value = previous;
  reviewSelection();
}
$("caseFilter").onchange = reviewOptions;
$("casePick").onchange = reviewSelection;
for (const [id, step] of [
  ["backCase", -1],
  ["forwardCase", 1],
])
  $(id).onclick = () => {
    $("casePick").selectedIndex += step;
    reviewSelection();
  };
async function updateComparison(mode) {
  const id = ++comparisonRequest;
  if (mode) $("runSuite").disabled = $("stopSuite").disabled = true;
  try {
    const data = await coachRequest("/compare", mode ? { mode } : null);
    if (id !== comparisonRequest) return;
    $("testError").textContent = "";
    const changed = comparison?.run !== data.run;
    const dirty =
      changed ||
      comparison?.results.length !== data.results.length ||
      comparison?.status !== data.status;
    comparison = data;
    if (changed) {
      ratings.clear();
      $("caseFilter").value = "all";
      $("suiteMode").value = data.mode;
      $("casePick").replaceChildren();
    }
    const active = ["running", "stopping"].includes(data.status);
    $("runSuite").hidden = active;
    $("runSuite").disabled = data.models.length < 2;
    $("modelLegend").textContent =
      data.models.length === 2
        ? "Left · " + data.models[0] + " / Right · " + data.models[1]
        : "";
    $("stopSuite").hidden = !active;
    $("stopSuite").disabled = data.status === "stopping";
    $("suiteMode").disabled = active;
    const done = data.results.length,
      total = data.questions.length * data.models.length;
    $("testProgress").hidden = !total;
    $("testProgress").max = total || 1;
    $("testProgress").value = done;
    $("scorePanel").hidden = $("reviewPanel").hidden = !total;
    const errors = data.results.filter((r) => r.error).length;
    $("testStatus").textContent = total
      ? label(data.status) +
        " · " +
        done +
        " / " +
        total +
        " responses" +
        (data.active
          ? " · " + data.active.model + " · Question " + data.active.id
          : "") +
        (errors ? " · " + errors + " errors" : "")
      : data.models.length < 2
        ? "Comparison requires two local models. Restart EdgeFit after installing them."
        : "Compare " + data.models.join(" and ") + " on synthetic workouts.";
    $("testMeta").textContent = total
      ? data.routing.correct +
        "/" +
        data.routing.total +
        " routed correctly · " +
        data.routing.direct +
        " direct answers excluded · Results kept until rerun or server restart."
      : "One model at a time. Chat and recaps pause during a run.";
    if (total && dirty) {
      scoreBoard();
      questionMap();
      reviewOptions();
    }
  } catch (e) {
    if (id !== comparisonRequest) return;
    $("testError").textContent = e.message;
    $("runSuite").disabled = $("stopSuite").disabled = false;
  }
}
$("runSuite").onclick = () => {
  if (
    comparison?.run &&
    !confirm(
      "Replace the current results and ratings? Chat and recap generation will pause while both models run.",
    )
  )
    return;
  updateComparison($("suiteMode").value);
};
$("stopSuite").onclick = () => updateComparison("stop");

$("saveComparison").onclick = () => {
  if (!comparison?.run) return;
  const report = {
    ...comparison,
    exported: new Date().toISOString(),
    ratings: Object.fromEntries(ratings),
    review: Object.fromEntries(
      comparison.models.map((m) => [m, assessment(m)]),
    ),
    calendarClaims: comparison.results
      .filter(calendarClaim)
      .map((r) => ({ model: r.model, id: r.id })),
    units: {
      rss: "bytes",
      size: "bytes",
      elapsed_ms: "milliseconds",
      load_ms: "milliseconds",
    },
  };
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
  );
  const link = element("a");
  link.href = url;
  link.download =
    "edgefit-" + comparison.mode + "-" + comparison.run.slice(0, 8) + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
