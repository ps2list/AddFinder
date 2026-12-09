
const API = (window.ADDFINDER_API_BASE || "").replace(/\/$/, "");
let config = { searches: [] };

const $ = id => document.getElementById(id);

async function api(path, options = {}) {
  if (!API || API.includes("REPLACE-WITH")) {
    throw Error("Stel eerst de Cloudflare Worker URL in docs/config.js in.");
  }

  const r = await fetch(API + path, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {})
    }
  });

  const data = await r.json().catch(() => ({}));

  if (!r.ok) {
    throw Error(data.error || `HTTP ${r.status}`);
  }

  return data;
}

function lines(v) {
  return v.split(/\r?\n/).map(x => x.trim()).filter(Boolean);
}

async function boot() {
  try {
    await api("/api/session");
    $("login").hidden = true;
    $("app").hidden = false;
    await refresh();
  } catch (e) {
    $("login").hidden = false;
    $("app").hidden = true;
  }
}

async function refresh() {
  const [c, r] = await Promise.all([
    api("/api/searches"),
    api("/api/results")
  ]);

  config = c;
  renderProfiles();
  renderResults(r.items || []);

  $("status").textContent =
    "Laatste vernieuwing: " + new Date().toLocaleTimeString();
}

function renderProfiles() {
  $("profiles").innerHTML = "";

  for (const p of config.searches) {
    const el = document.createElement("article");
    el.className = "profile";

    const terms = (p.terms || []).slice(0, 4).join(" · ");

    el.innerHTML = `
      <div class="toolbar">
        <h3></h3>
        <span class="pill ${p.enabled ? "" : "off"}">
          ${p.enabled ? "Actief" : "Gepauzeerd"}
        </span>
      </div>
      <div class="meta"></div>
      <div class="actions">
        <button class="edit">Bewerken</button>
        <button class="toggle secondary">
          ${p.enabled ? "Pauzeren" : "Activeren"}
        </button>
      </div>
    `;

    el.querySelector("h3").textContent = p.name;
    el.querySelector(".meta").textContent = terms;

    el.querySelector(".edit").onclick = () => edit(p);

    el.querySelector(".toggle").onclick = () => {
      p.enabled = !p.enabled;
      save();
    };

    $("profiles").append(el);
  }
}

function renderResults(items) {
  $("results").innerHTML = "";

  if (!items.length) {
    $("results").textContent =
      "Nog geen resultaten. Na de eerste geslaagde zoekronde verschijnen hier advertenties.";
    return;
  }

  for (const x of items.slice(0, 60)) {
    const row = document.createElement("div");
    row.className = "result";

    const a = document.createElement("a");
    a.href = x.url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = x.title;

    const s = document.createElement("small");
    s.textContent =
      `${x.profile_name || x.profile_id || ""}` +
      `${x.price != null ? " · €" + x.price : ""}` +
      ` · ${x.found_at ? new Date(x.found_at).toLocaleString() : ""}`;

    row.append(a, s);
    $("results").append(row);
  }
}

function edit(p) {
  $("editor-title").textContent =
    p ? "Zoekactie bewerken" : "Nieuwe zoekactie";

  $("profile-id").value = p?.id || "";
  $("name").value = p?.name || "";
  $("terms").value = (p?.terms || []).join("\n");
  $("exclude").value = (p?.exclude || []).join("\n");
  $("min-price").value = p?.min_price ?? "";
  $("max-price").value = p?.max_price ?? "";
  $("postcode").value = p?.postcode || "";
  $("radius").value = p?.radius_km ?? "";
  $("enabled").checked = p?.enabled ?? true;
  $("telegram").checked = p?.telegram ?? true;

  $("editor").showModal();
}

async function save() {
  try {
    await api("/api/searches", {
      method: "PUT",
      body: JSON.stringify(config)
    });

    $("editor").close();
    await refresh();
  } catch (e) {
    alert(e.message);
  }
}

$("login-form").onsubmit = async e => {
  e.preventDefault();
  $("login-error").textContent = "";

  try {
    await api("/api/login", {
      method: "POST",
      body: JSON.stringify({
        password: $("password").value
      })
    });

    $("password").value = "";
    await boot();
  } catch (err) {
    $("login-error").textContent = err.message;
  }
};

$("logout").onclick = async () => {
  await api("/api/logout", {
    method: "POST",
    body: "{}"
  });

  boot();
};

$("refresh").onclick = () => {
  refresh().catch(e => alert(e.message));
};

$("run").onclick = async () => {
  try {
    await api("/api/run", {
      method: "POST",
      body: "{}"
    });

    alert("Zoekworkflow gestart in GitHub Actions.");
  } catch (e) {
    alert(e.message);
  }
};

$("add").onclick = () => edit(null);
$("cancel").onclick = () => $("editor").close();

$("edit-form").onsubmit = e => {
  e.preventDefault();

  const id = $("profile-id").value ||
    $("name").value.toLowerCase().trim()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");

  const i = config.searches.findIndex(x => x.id === id);
  const previous = i >= 0 ? config.searches[i] : {};

  const p = {
    ...previous,
    id,
    name: $("name").value.trim(),
    enabled: $("enabled").checked,
    terms: lines($("terms").value),
    exclude: lines($("exclude").value),
    min_price: $("min-price").value === ""
      ? null : Number($("min-price").value),
    max_price: $("max-price").value === ""
      ? null : Number($("max-price").value),
    postcode: $("postcode").value.trim() || null,
    radius_km: $("radius").value === ""
      ? null : Number($("radius").value),
    telegram: $("telegram").checked
  };

  if (i >= 0) {
    config.searches[i] = p;
  } else {
    config.searches.push(p);
  }

  save();
};

boot();
