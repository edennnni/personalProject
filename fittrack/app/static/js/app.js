(() => {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  let csrf = csrfMeta ? csrfMeta.content : "";

  async function api(path, { method = "GET", body } = {}) {
    const res = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(method !== "GET" ? { "X-CSRF-Token": csrf } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    let data = {};
    try { data = await res.json(); } catch { /* empty body */ }
    if (res.status === 401 && !path.startsWith("/api/auth/login")) {
      location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search);
      throw new Error("Signed out");
    }
    if (!res.ok) {
      const err = new Error(data.error || "Something went wrong. Please try again.");
      err.status = res.status;
      throw err;
    }
    if (data.csrf) csrf = data.csrf;
    return data;
  }

  function toast(message, type = "ok") {
    let box = document.getElementById("toasts");
    if (!box) {
      box = document.createElement("div");
      box.id = "toasts";
      box.setAttribute("role", "status");
      document.body.append(box);
    }
    const t = document.createElement("div");
    t.className = "toast" + (type === "error" ? " error" : "");
    t.textContent = message;
    box.append(t);
    setTimeout(() => t.remove(), 4200);
  }

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isoDay = (d = new Date()) => {
    const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
    return z.toISOString().slice(0, 10);
  };
  const parseDay = (s) => new Date(s + "T00:00:00");
  const fmtDay = (s, opts = { month: "short", day: "numeric" }) => parseDay(String(s).slice(0, 10)).toLocaleDateString(undefined, opts);
  const fmtTime = (iso) => new Date(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  const fmtDateTime = (iso) => new Date(iso).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  const fmtMinutes = (m) => (m >= 60 ? `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m` : `${m}m`);
  const kg = (n) => `${Number(n).toLocaleString(undefined, { maximumFractionDigits: 1 })} kg`;

  function setBusy(btn, busy) {
    btn.disabled = busy;
    if (busy) { btn.dataset.label = btn.textContent; btn.textContent = "Working..."; }
    else if (btn.dataset.label) btn.textContent = btn.dataset.label;
  }

  // Wire <form data-api> to submit JSON, show inline errors and call onSuccess.
  function bindForm(form, handler) {
    const errorEl = form.querySelector(".error-text");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (errorEl) errorEl.textContent = "";
      const btn = form.querySelector('button[type="submit"]');
      const data = Object.fromEntries(new FormData(form).entries());
      setBusy(btn, true);
      try {
        await handler(data);
      } catch (err) {
        if (errorEl) errorEl.textContent = err.message; else toast(err.message, "error");
      } finally {
        setBusy(btn, false);
      }
    });
  }

  document.addEventListener("click", (e) => {
    const open = e.target.closest("[data-open]");
    if (open) document.getElementById(open.dataset.open)?.showModal();
    const close = e.target.closest("[data-close]");
    if (close) close.closest("dialog")?.close();
    if (e.target instanceof HTMLDialogElement) e.target.close();
  });

  document.getElementById("logout")?.addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST" });
    location.href = "/login";
  });

  // Chart.js defaults matching the theme
  window.addEventListener("DOMContentLoaded", () => {
    if (!window.Chart) return;
    Chart.defaults.color = "#9097a5";
    Chart.defaults.font.family = '"Inter", system-ui, sans-serif';
    Chart.defaults.borderColor = "#272b34";
    Chart.defaults.plugins.legend.display = false;
    Chart.defaults.maintainAspectRatio = false;
  });

  window.FT = { api, toast, esc, isoDay, fmtDay, fmtTime, fmtDateTime, fmtMinutes, kg, bindForm, setBusy, setCsrf: (t) => (csrf = t) };
})();
