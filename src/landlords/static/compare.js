// Compare up to three landlords side by side, from the per-landlord JSON files `landlords build` writes. The choice is
// kept in the address (?l=slug,slug) so a comparison can be shared; ?l=slug&l=slug works too (docs/DECISIONS.md, 38). Everything is drawn from published figures and
// our bands; each landlord's bands are against its own group of similar landlords.
"use strict";
(function () {
  const box = document.getElementById("compare");
  if (!box) return;
  const root = box.dataset.root;
  const text = JSON.parse(document.getElementById("compare-text").textContent);
  const input = document.getElementById("add");
  const picks = document.getElementById("picks");
  const table = document.getElementById("table");
  const esc = WLS.esc;
  let chosen = [...new Set(new URLSearchParams(location.search).getAll("l").flatMap((x) => x.split(","))
    .map((x) => x.trim()).filter(Boolean))].slice(0, 3);
  const data = {};

  async function get(slug) {
    if (!data[slug]) data[slug] = await fetch(`${root}data/landlords/${slug}.json`).then((r) => r.ok ? r.json() : null);
    return data[slug];
  }
  function save() {
    const url = new URL(location.href);
    if (chosen.length) url.searchParams.set("l", chosen.join(",")); else url.searchParams.delete("l");
    history.replaceState(null, "", url);
  }
  const band = (b) => b ? text.bands[b - 1] : text.none;
  const pct = (v) => v == null ? "–" : `${v.toFixed(1)}%`;

  async function draw() {
    const rows = (await Promise.all(chosen.map(get))).filter(Boolean);
    picks.innerHTML = rows.map((l) => `<li>${esc(l.name)} <button class="wts-button wts-button--secondary" type="button" data-s="${esc(l.slug)}" aria-label="${esc(text.remove)} ${esc(l.name)}">${esc(text.remove)}</button></li>`).join("");
    if (!rows.length) { table.innerHTML = `<p>${esc(text.empty)}</p>`; return; }
    const line = (label, f) => `<tr><th scope="row">${esc(label)}</th>${rows.map((l) => `<td>${f(l)}</td>`).join("")}</tr>`;
    // the table scrolls sideways on a phone, so its box takes the keyboard focus and is named by the page's heading
    let html = `<div class="scroll wts-scroll" tabindex="0" role="region" aria-labelledby="compare-heading"><table class="cmp"><caption class="wts-visually-hidden">${esc(text.caption)}</caption><thead><tr><th scope="col"><span class="wts-visually-hidden">${esc(text.measure)}</span></th>${rows.map((l) => `<th scope="col"><a href="${root}landlords/${esc(l.slug)}/">${esc(l.name)}</a></th>`).join("")}</tr></thead><tbody>`;
    html += line(text.type, (l) => esc(l.type));
    html += line(text.homes, (l) => l.homes ? esc(l.homes.toLocaleString("en-GB")) : "–");
    html += line(text.grade, (l) => l.grade ? `${esc(l.grade)} <span class="hint">(${esc(l.grade_date)})</span>` : esc(text.not_graded));
    html += line(text.overall, (l) => `${pct(l.overall)}<br><span class="hint">${esc(band(l.overall_band))}</span>`);
    for (const [i, p] of rows[0].pillars.entries()) html += line(p.label, (l) => esc(band(l.pillars[i] && l.pillars[i].band)));
    html += line(text.peer, (l) => esc(l.peer_group || "–"));
    html += line(text.ombudsman, (l) => l.ombudsman ? `${esc(l.ombudsman.at_fault)} ${esc(text.at_fault)}<br><span class="hint">${esc(l.ombudsman.findings)} ${esc(text.findings)}, ${esc(l.ombudsman.period)}</span>` : esc(text.no_report));
    html += line(text.safety, (l) => esc(l.safety == null ? "–" : l.safety ? text.all_done : text.not_all_done));
    html += `</tbody></table></div><p class="hint">${esc(text.caveat)}</p>`;
    table.innerHTML = html;
  }

  // After a landlord is added or removed, the button pressed is gone, so the focus goes back to the box, not to the
  // top of the page.
  picks.addEventListener("click", async (ev) => {
    const s = ev.target.closest("button")?.dataset.s;
    if (s) { chosen = chosen.filter((x) => x !== s); save(); await draw(); input.focus(); }
  });
  const list = document.getElementById("suggest");
  input.addEventListener("input", async () => {
    const names = await WLS.load(root);
    const r = WLS.search(names, input.value).covered.slice(0, 6);
    list.innerHTML = r.map((e) => `<li><button type="button" data-s="${esc(e.s)}">${esc(e.n)}</button></li>`).join("");
  });
  async function add(s) {
    input.value = ""; list.innerHTML = "";
    if (!chosen.includes(s) && chosen.length < 3) { chosen.push(s); save(); await draw(); }
    input.focus();
  }
  list.addEventListener("click", async (ev) => {
    const s = ev.target.closest("button")?.dataset.s;
    if (s) await add(s);
  });
  // Escape closes the suggestions; Enter adds the first of them, the best match for what was typed
  input.addEventListener("keydown", async (ev) => {
    if (ev.key === "Escape") list.innerHTML = "";
    if (ev.key === "Enter" && input.value.trim()) {
      ev.preventDefault();
      const top = WLS.search(await WLS.load(root), input.value).covered[0];
      if (top) await add(top.s);
    }
  });
  draw();
})();
