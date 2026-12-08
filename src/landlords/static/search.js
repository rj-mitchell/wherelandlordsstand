// Search for a landlord by any name it goes by. Reads names.json (built by `landlords build`); nothing leaves the
// browser except, when a search finds no landlord with a page, the words searched (no address or identifier) so we can
// add names, and never words shaped like a postcode or a home's address (personal, below).
"use strict";
(function () {
  const DROP = /\b(limited|ltd|plc|cic|the|group|housing association)\b/g;
  // The same as normalise() in src/landlords/register.py.
  function norm(s) {
    return (s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase()
      .replace(/&/g, " and ").replace(/’/g, "'").replace(/\(the\)/g, " ")
      .replace(/[^a-z0-9 ]+/g, " ").replace(DROP, " ").replace(/\s+/g, " ").trim();
  }
  // How well a name (as norm() leaves it) matches what was typed. Never in the middle of a word, and a word of one or
  // two letters only as a whole word: "pa" is not the start of "Paragon", nor "one" the end of "Cornerstone"
  // (docs/DECISIONS.md, 40).
  function score(key, q, words) {
    if (key === q) return 100;
    if (key.startsWith(q + " ") || (q.length >= 3 && key.startsWith(q))) return 80;
    if (key.endsWith(" " + q) || key.includes(" " + q + " ") || (q.length >= 3 && key.includes(" " + q))) return 60;
    const kw = key.split(" ");
    if (words.every((w) => kw.some((k) => (w.length < 3 ? k === w : k.startsWith(w))))) return 30;
    return 0;
  }
  function run(names, q) {
    const words = q.split(" ");
    const hits = [];
    for (const e of names) {
      let best = 0;
      for (const k of e.k) best = Math.max(best, score(k, q, words));
      if (best) hits.push([best, e]);
    }
    return hits.sort((a, b) => b[0] - a[0] || a[1].n.localeCompare(b[1].n));
  }
  // The words most names share, left out to look for similar names when nothing with a page matches every word
  const SOFT = /\b(housing|homes|trust|council)\b/g;
  // How many letters must change to turn one name into another (a letter added, taken away or changed, or two next to
  // each other swapped), counting no further than most + 1
  function distance(a, b, most) {
    if (Math.abs(a.length - b.length) > most) return most + 1;
    let before = [];
    let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const row = [i];
      for (let j = 1; j <= b.length; j++) {
        row[j] = Math.min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], before[j - 2] + 1);
      }
      before = prev;
      prev = row;
    }
    return prev[b.length];
  }
  // Landlords with a page whose name, or the start of it, is spelt nearly as typed ("Sanctury": Sanctuary). A guess,
  // so it is only ever offered as "Did you mean …?", never as a match (docs/DECISIONS.md, 40).
  function suggest(names, q) {
    if (q.length < 5) return [];
    const most = q.length >= 8 ? 2 : 1;
    const n = q.split(" ").length;
    const near = [];
    for (const e of names) {
      if (!e.s || e.g) continue;
      let best = most + 1;
      for (const k of e.k) {
        for (const c of new Set([k, k.split(" ").slice(0, n).join(" ")])) best = Math.min(best, distance(q, c, most));
      }
      if (best <= most) near.push([best, e]);
    }
    return near.sort((a, b) => a[0] - b[0] || a[1].n.localeCompare(b[1].n)).map((x) => x[1]).slice(0, 3);
  }
  // Best matches first. covered: landlords with a page; part: companies in the group of one (they link to its page);
  // small: landlords the regulator's figures show to have fewer than 1,000 homes; unlisted: any other registered
  // landlord, about whose size nothing is said. Only when nothing with a page matches: similar, names with a page that
  // match once "housing", "homes", "trust" and "council" are left out; and suggest, landlords with a page whose name is
  // spelt nearly the same. Neither is ever shown as a match.
  function search(names, text) {
    const q = norm(text);
    const out = { covered: [], part: [], small: [], unlisted: [], similar: [], suggest: [], partFirst: false };
    if (q.length < 2) return out;
    let hits = run(names, q);
    const paged = (hs) => hs.some((h) => h[1].s);
    // a trailing "s", as in "Peabodys" or "Peabody's" (which norm() leaves as "peabody s")
    if (!paged(hits) && q.length >= 5 && q.endsWith("s")) {
      const plain = q.replace(/ ?s$/, "");
      if (plain.length >= 3) hits = [...run(names, plain).filter((h) => h[1].s), ...hits];
    }
    const pick = (hs, keep, n) => hs.filter((h) => keep(h[1])).map((h) => h[1]).slice(0, n);
    Object.assign(out, { covered: pick(hits, (e) => e.s && !e.g, 8), part: pick(hits, (e) => e.s && e.g, 3),
                         small: pick(hits, (e) => !e.s && e.z, 3), unlisted: pick(hits, (e) => !e.s && !e.z, 3) });
    // A company in a group matches better than any landlord with a page, and links to another landlord's page ("One
    // Housing": One Housing Group, now part of Riverside, before One Vision Housing): it is listed first
    const part = hits.find((h) => h[1].s && h[1].g);
    const own = hits.find((h) => h[1].s && !h[1].g);
    out.partFirst = Boolean(part && (!own || part[0] > own[0]) && !out.covered.some((e) => e.s === part[1].s));
    if (paged(hits)) return out;
    const fewer = q.replace(SOFT, " ").replace(/\s+/g, " ").trim();
    if (fewer.length >= 3 && fewer !== q) out.similar = pick(run(names, fewer), (e) => e.s, 5);
    const seen = new Set(out.similar.map((e) => e.s));
    out.suggest = suggest(names, q).filter((e) => !seen.has(e.s));
    return out;
  }
  // A topic rather than a name ("repairs", "damp", "service charge"), from the fixed list in config/wording.toml
  // ([[search_topics.topic]]), matched only word for word (docs/DECISIONS.md, 40)
  function topic(topics, text) {
    const q = norm(text);
    return (topics || []).find((t) => t.words.includes(q)) || null;
  }
  // Words shaped like where someone lives, which are never sent (docs/DECISIONS.md, 36): a UK postcode, whole or
  // anywhere in the words, or its first half alone (or with the start of the second, as it's typed); a house number
  // and a street; a flat or unit number. The same rules as looks_like_an_address in src/landlords/state.py, on the
  // words as norm() leaves them; the server checks again.
  const STREETS = "street st road rd avenue ave lane ln close cl drive dr way court ct place pl crescent cres grove " +
    "gardens gdns terrace walk row mews rise square sq hill park parade green view gate vale wharf yard fields meadow " +
    "meadows estate villas cottages";
  const POSTCODE = /\b[a-z]{1,2}\d[a-z\d]? ?\d[a-z]{2}\b/;
  const OUTWARD = /^[a-z]{1,2}\d[a-z\d]?(?: ?\d[a-z]?)?$/;
  const STREET = new RegExp(`\\b\\d{1,4}[a-z]?(?: [a-z]+){0,4} (?:${STREETS.split(" ").join("|")})\\b`);
  const FLAT = /\b(?:flat|apartment|apt|unit|room)(?: no)? ?\d/;
  const postcode = (q) => POSTCODE.test(q) || OUTWARD.test(q);
  const personal = (q) => postcode(q) || STREET.test(q) || FLAT.test(q);
  let cache = null;
  function load(root) {
    if (!cache) cache = fetch(root + "names.json").then((r) => r.json());
    return cache;
  }
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  window.WLS = { norm, search, topic, load, esc, postcode, personal };

  // The search box on the home page (the script is deferred, so the page is already parsed).
  const form = document.getElementById("search");
  if (form) {
    const root = form.dataset.root || "";
    const input = form.querySelector("input");
    const out = document.getElementById("results");
    const status = document.getElementById("results-status");
    const text = JSON.parse(document.getElementById("search-text").textContent);
    function li(html) { const el = document.createElement("li"); el.innerHTML = html; return el; }
    // "Clear": empties the box and puts the cursor back in it, which empties the list too
    function clear() {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "clear";
      b.textContent = text.clear;
      b.addEventListener("click", () => { input.value = ""; show(false); input.focus(); });
      return b;
    }
    // Screen readers hear how many were found, half a second after typing stops (or at once on Enter), not the list,
    // which is rebuilt with every letter typed. The same words are not read twice.
    let timer = 0;
    function tell(r, now) {
      clearTimeout(timer);
      // landlords with a page, each counted once, whether found by its own name or a company's in its group
      const n = new Set([...r.covered, ...r.part].map((e) => e.s)).size;
      const words = !WLS.norm(input.value) ? ""
        : n === 1 ? text.found_one : n ? text.found.replace("{count}", n) : r.topic ? text.found_topic
        : r.unlisted.length ? text.found_unlisted : r.small.length ? text.found_small
        : r.suggest.length ? text.found_suggest : r.similar.length ? text.found_similar : text.found_none;
      timer = setTimeout(() => { if (status.textContent !== words) status.textContent = words; }, now ? 0 : 500);
    }
    async function show(submitted) {
      const names = await load(root);
      const r = { ...search(names, input.value), topic: topic(text.topics, input.value) };
      out.innerHTML = "";
      tell(r, submitted);
      if (!WLS.norm(input.value)) return;
      const page = (e) => `<a href="${root}landlords/${e.s}/">${esc(e.n)}</a>`;
      // a company with no page, in a sentence that links to the landlord we cover: part of it, in its group, or now
      // part of it
      const part = (e) => esc(e.r === "group" ? text.group : e.r === "now" ? text.now : text.part)
        .replace("{name}", () => esc(e.n)).replace("{group}", () => `<a href="${root}landlords/${e.s}/">${esc(e.g)}</a>`);
      // A topic, such as "repairs": where it is on a landlord's page and on the rights page, with the box still ready
      // for a name (docs/DECISIONS.md, 40)
      if (r.topic) {
        const rights = r.topic.rights.map(([id, heading]) => `<a href="${root}rights/#${esc(id)}">${esc(heading)}</a>`);
        const el = li(esc(r.topic.text) + (rights.length ? " " + esc(text.topic_rights).replace("{rights}", () => rights.join(esc(text.topic_and))) : "")
          + " " + esc(text.topic_name));
        if (!r.covered.length && !r.part.length) { el.append(" "); el.append(clear()); }
        out.append(el);
      }
      const covered = () => {
        for (const e of r.covered) {
          const also = e.a.length ? ` <span class="hint">(${esc(e.a.slice(0, 3).join(", "))})</span>` : "";
          out.append(li(`${page(e)} <span class="hint">${esc(e.t)}</span>${also}`));
        }
      };
      if (!r.partFirst) covered();
      for (const e of r.part) out.append(li(part(e)));
      if (r.partFirst) covered();
      if (!r.covered.length && !r.part.length) {
        // Guesses, never matches: "Did you mean …?" for a name spelt nearly the same, and similar names once the words
        // most names share are left out. Neither ever says a landlord is small (docs/DECISIONS.md, 40).
        if (r.suggest.length) {
          out.append(li(esc(text.suggest).replace("{names}", () => r.suggest.map(page).join(esc(text.suggest_or)))));
        }
        if (r.similar.length) {
          out.append(li(esc(text.similar)));
          for (const e of r.similar) out.append(li(e.g ? part(e) : page(e)));
        }
        if (r.topic) return;
        for (const e of r.small) out.append(li(esc(text.small.replace("{name}", () => e.n))));
        for (const e of r.unlisted) out.append(li(esc(text.unlisted.replace("{name}", () => e.n))));
        const some = r.small.length || r.unlisted.length;
        const words = WLS.norm(input.value);
        // A postcode is never sent: the reader is pointed to the council areas and the hub's postcode finder instead
        const end = li(!some && postcode(words)
          ? esc(text.postcode).replace("{areas}", () => `<a href="${root}areas/">${esc(text.postcode_areas)}</a>`)
            .replace("{finder}", () => `<a href="${esc(text.finder_url)}">${esc(text.postcode_finder)}</a>`)
          : esc(some ? text.unlisted_areas : text.none) + `<span class="noted"></span> <a href="${root}areas/">${esc(text.areas)}</a>`);
        // a button that empties the box, to start again (WLS-05)
        end.append(" ");
        end.append(clear());
        out.append(end);
        if (submitted && !personal(words)) {
          // Count the miss, even when it named a landlord we have no page for, so the name can be looked at. Fails
          // quietly where there is no server (the pages opened from disk). Only once the server says it kept the
          // name, and while the same search is shown, does the page say so (a name that is nobody's, at least).
          const asked = input.value;
          fetch(root + "api/missed", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ q: asked.slice(0, 80) }) })
            .then((resp) => (resp.ok ? resp.json() : {}))
            .then((d) => {
              if (d.noted && !some && input.value === asked && end.isConnected) {
                end.querySelector(".noted").textContent = " " + text.noted;
              }
            }).catch(() => {});
        }
      }
    }
    input.addEventListener("input", () => show(false));
    form.addEventListener("submit", (ev) => { ev.preventDefault(); show(true); });
    const q = new URLSearchParams(location.search).get("q");
    if (q) { input.value = q; show(true); }
  }
})();
