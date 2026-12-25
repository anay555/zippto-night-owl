// Keep the four core filters usable while the full Python app starts.
async function showTable() {
  const el = id => document.getElementById(id);
  const intro = el("intro");
  const response = await fetch("output/quick.json");
  if (!response.ok || !intro.isConnected) return;
  const rows = await response.json();
  if (!intro.isConnected) return;
  const city = el("city");
  const cities = Object.keys(rows["All/All/All"]).filter(k => k !== "All" && !k.includes("/"));
  cities.forEach(name => city.add(new Option(name, name)));
  for (let w = 1; w <= 8; w++) el("week").add(new Option("Week " + w, w));
  const number = (v, precision = 2) => v.toLocaleString("en-US", {
    minimumFractionDigits: precision, maximumFractionDigits: precision
  });
  const money = v => (v < 0 ? "−₹" : "₹") + number(Math.abs(v));

  function draw() {
    const key = ["band", "week", "arm"].map(id => el(id).value).join("/");
    const view = rows[key];
    const all = city.value === "All";
    const detail = all ? cities : Object.keys(view).filter(k => k.startsWith(city.value + "/"));
    el("place").textContent = all ? "City" : "Store";
    const body = el("results");
    body.replaceChildren();
    for (const place of [city.value, ...detail]) {
      const m = view[place];
      if (!m) continue;
      const row = body.insertRow();
      const label = row.insertCell();
      if (all && place !== "All") {
        const button = document.createElement("button");
        button.className = "market";
        button.textContent = place;
        button.onclick = () => { city.value = place; draw(); };
        label.append(button);
      } else {
        label.textContent = all ? "All cities" : place.split("/").pop();
      }
      row.insertCell().textContent = number(m.orders, 0);
      row.insertCell().textContent = money(m.gmv);
      row.insertCell().textContent = money(m.aov);
      const cm = row.insertCell();
      cm.textContent = money(m.cm);
      cm.className = m.cm < 0 ? "negative" : "positive";
      row.insertCell().textContent = number(m.repeat) + "%";
      row.insertCell().textContent = number(m.ontime) + "%";
    }
  }
  // Never replace the table while someone is using a menu or inspecting stores.
  for (const event of ["pointerdown", "focusin", "change"]) {
    el("quick").addEventListener(event, () => { intro.dataset.engaged = "true"; });
  }
  el("filters").onchange = draw;
  draw();
  el("quick").hidden = false;
}
showTable().catch(error => console.warn("Quick view unavailable", error));
