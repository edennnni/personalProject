(() => {
  const { api, esc, fmtDay, fmtMinutes, kg, bindForm, toast, isoDay } = FT;
  const charts = {};
  const ACCENT = "#c8ff3d", BLUE = "#5eb1ff", ORANGE = "#ff9f5a", PINK = "#ff6b9a";

  function draw(id, config) {
    charts[id]?.destroy();
    charts[id] = new Chart(document.getElementById(id), config);
  }

  const pct = (v, goal) => Math.min(100, goal ? Math.round((v / goal) * 100) : 0);

  function statCard(label, value, sub, progress) {
    return `<article class="card stat"><div class="label">${label}</div><div class="value num">${value}</div>
      <div class="sub">${sub}</div>${progress != null ? `<div class="bar"><i style="width:${progress}%"></i></div>` : ""}</article>`;
  }

  function renderStats(s) {
    const weightSub = s.goal_weight && s.current_weight ? `Goal ${kg(s.goal_weight)}` : "Log your weight";
    document.getElementById("stats").innerHTML = [
      statCard("Workouts this week", `${s.workouts_this_week}<small> / ${s.workout_goal}</small>`, fmtMinutes(s.minutes_this_week) + " trained", pct(s.workouts_this_week, s.workout_goal)),
      statCard("Streak", `${s.streak}<small> day${s.streak === 1 ? "" : "s"}</small>`, "Workouts, lifts or gym visits"),
      statCard("Volume this week", `${s.volume_this_week.toLocaleString()}<small> kg</small>`, `${s.prs_this_month} PR${s.prs_this_month === 1 ? "" : "s"} this month`),
      statCard("Gym visits", `${s.gym_visits_month}`, "This month"),
      statCard("Calories today", `${s.calories_today.toLocaleString()}<small> / ${s.calorie_goal.toLocaleString()}</small>`, `${Math.max(0, s.calorie_goal - s.calories_today).toLocaleString()} kcal left`, pct(s.calories_today, s.calorie_goal)),
      statCard("Body weight", s.current_weight ? `${s.current_weight}<small> kg</small>` : "—", weightSub),
    ].join("");
  }

  function renderLists(d) {
    document.getElementById("recent-prs").innerHTML = d.recent_prs.length
      ? d.recent_prs.map((p) => `<div class="list-item"><div><strong>${esc(p.exercise)}</strong><div class="meta">${fmtDay(p.achieved_on)}</div></div>
          <div style="text-align:right"><span class="badge pr">PR</span> <strong class="num">${p.weight_kg} kg × ${p.reps}</strong><div class="meta">est. 1RM ${p.est_1rm} kg</div></div></div>`).join("")
      : `<p class="empty">No records yet. Log a lift to set your first PR.</p>`;

    document.getElementById("recent-workouts").innerHTML = d.recent_workouts.length
      ? d.recent_workouts.map((w) => `<div class="list-item"><div><strong>${esc(w.name)}</strong><div class="meta">${fmtDay(w.performed_on)} · ${esc(w.workout_type)}</div></div>
          <div style="display:flex;align-items:center;gap:10px"><span class="muted num">${fmtMinutes(w.duration_min)}</span>
          <button class="btn btn-ghost btn-sm" data-del="${w.id}" aria-label="Delete workout ${esc(w.name)}">Delete</button></div></div>`).join("")
      : `<p class="empty">No workouts logged yet.</p>`;
  }

  const weekLabels = (labels) => labels.map((l) => fmtDay(l));
  const barOpts = (extra = {}) => ({ responsive: true, scales: { y: { beginAtZero: true, grid: { color: "#20242c" } }, x: { grid: { display: false } } }, ...extra });

  function renderCharts(d) {
    draw("volume-chart", {
      type: "bar",
      data: { labels: weekLabels(d.volume.labels), datasets: [{ data: d.volume.values, backgroundColor: ACCENT, borderRadius: 6, maxBarThickness: 40 }] },
      options: barOpts({ plugins: { tooltip: { callbacks: { label: (c) => `${c.parsed.y.toLocaleString()} kg` } } } }),
    });
    draw("attendance-chart", {
      type: "bar",
      data: { labels: weekLabels(d.attendance.labels), datasets: [{ data: d.attendance.visits, backgroundColor: BLUE, borderRadius: 6, maxBarThickness: 28 }] },
      options: barOpts({ scales: { y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#20242c" } }, x: { grid: { display: false } } }, plugins: { tooltip: { callbacks: { label: (c) => `${c.parsed.y} visits · ${fmtMinutes(d.attendance.minutes[c.dataIndex])}` } } } }),
    });
    draw("weight-chart", {
      type: "line",
      data: { labels: d.weight.labels.map((l) => fmtDay(l)), datasets: [{ data: d.weight.values, borderColor: ORANGE, backgroundColor: "rgba(255,159,90,.12)", fill: true, tension: 0.3, pointRadius: 2 }] },
      options: { scales: { y: { grace: "5%", grid: { color: "#20242c" } }, x: { grid: { display: false }, ticks: { maxTicksLimit: 6 } } } },
    });
    const goal = d.calories.goal;
    draw("calorie-chart", {
      type: "bar",
      data: {
        labels: d.calories.labels.map((l) => fmtDay(l, { weekday: "short" })),
        datasets: [
          { data: d.calories.values, backgroundColor: d.calories.values.map((v) => (v > goal * 1.1 ? PINK : ACCENT)), borderRadius: 6, maxBarThickness: 28, order: 2 },
          { type: "line", data: d.calories.labels.map(() => goal), borderColor: "#9097a5", borderDash: [5, 5], pointRadius: 0, borderWidth: 1.5, order: 1 },
        ],
      },
      options: barOpts(),
    });
    const m = d.macros;
    const hasMacros = m.protein + m.carbs + m.fat > 0;
    document.getElementById("macro-kcal").textContent = hasMacros ? `${d.stats.calories_today} kcal` : "";
    draw("macro-chart", {
      type: "doughnut",
      data: { labels: ["Protein", "Carbs", "Fat"], datasets: [{ data: hasMacros ? [m.protein, m.carbs, m.fat] : [1, 1, 1], backgroundColor: hasMacros ? [ACCENT, BLUE, ORANGE] : ["#272b34", "#272b34", "#272b34"], borderWidth: 0 }] },
      options: { cutout: "68%", plugins: { legend: { display: true, position: "bottom", labels: { usePointStyle: true, color: "#9097a5" } }, tooltip: { enabled: hasMacros, callbacks: { label: (c) => ` ${c.label}: ${c.parsed} g` } } } },
    });
  }

  async function load() {
    const d = await api("/api/dashboard");
    renderStats(d.stats);
    renderCharts(d);
    renderLists(d);
    const { workouts_this_week: n, workout_goal: goal } = d.stats;
    document.getElementById("subtitle").textContent =
      n >= goal ? "Weekly goal smashed. Nice work." : `${goal - n} more workout${goal - n === 1 ? "" : "s"} to hit this week's goal.`;
  }

  document.getElementById("recent-workouts").addEventListener("click", async (e) => {
    const id = e.target.closest("[data-del]")?.dataset.del;
    if (!id || !confirm("Delete this workout?")) return;
    await api(`/api/workouts/${id}`, { method: "DELETE" });
    toast("Workout deleted");
    load();
  });

  const today = isoDay();
  document.getElementById("w-date").value = today;
  document.getElementById("bw-date").value = today;

  bindForm(document.getElementById("workout-form"), async (data) => {
    await api("/api/workouts", { method: "POST", body: data });
    document.getElementById("workout-dialog").close();
    document.getElementById("workout-form").reset();
    document.getElementById("w-date").value = today;
    toast("Workout logged");
    load();
  });
  bindForm(document.getElementById("weight-form"), async (data) => {
    await api("/api/weights", { method: "POST", body: data });
    document.getElementById("weight-dialog").close();
    toast("Weight saved");
    load();
  });

  load().catch((e) => toast(e.message, "error"));
})();
