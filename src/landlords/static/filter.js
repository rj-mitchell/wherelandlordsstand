// The filters on the two long A to Z lists: the council areas by name (/areas/), and all landlords by type (the home
// page). Each list works without this script: its filter is in the page with the hidden attribute, and only this
// script shows it. Nothing is fetched and nothing leaves the browser.
"use strict";
(function () {
  // Names compared without accents, case, apostrophes or other punctuation: "kings lynn" finds "King’s Lynn"
  function norm(s) {
    return (s || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/['’]/g, "")
      .replace(/&/g, " and ").replace(/[^a-z0-9]+/g, " ").trim();
  }

  // Shows the items that match and hides the rest; a letter with none left loses its heading, its list and its link
  // in the row of letters above the list. Returns how many are shown, and how many there are.
  function apply(lists, keep) {
    let shown = 0, total = 0;
    for (const ul of lists) {
      let here = 0;
      for (const li of ul.children) {
        const ok = keep(li);
        li.hidden = !ok;
        here += ok ? 1 : 0;
      }
      shown += here;
      total += ul.children.length;
      ul.hidden = !here;
      const head = ul.previousElementSibling;
      if (head && /^H[23]$/.test(head.tagName)) {
        head.hidden = !here;
        const link = head.id && document.querySelector('nav.letters a[href="#' + head.id + '"]');
        if (link) link.parentElement.hidden = !here;
      }
    }
    return [shown, total];
  }

  for (const form of document.querySelectorAll("form.filter[hidden]")) {
    const lists = [...document.querySelectorAll("main ul.az")];
    const status = document.getElementById(form.dataset.status);
    const words = (n, all) => (n ? form.dataset.shown.replace("{count}", n).replace("{total}", all) : form.dataset.none);
    // The status line is a polite live region: screen readers hear the count, not the list
    const say = (text) => { if (status.textContent !== text) status.textContent = text; };
    let timer = 0;
    form.addEventListener("submit", (e) => e.preventDefault());

    const box = form.querySelector('input[type="search"]');
    if (box) {
      const keys = new Map([...document.querySelectorAll("main ul.az li")]
        .map((li) => [li, norm(li.querySelector("a").textContent)]));
      // The list changes as each letter is typed; the count is said half a second after typing stops (or at once
      // on Enter), so it is not read out with every letter
      const run = (now) => {
        const q = norm(box.value).split(" ").filter(Boolean);
        const [n, all] = apply(lists, (li) => q.every((w) => keys.get(li).includes(w)));
        clearTimeout(timer);
        timer = setTimeout(() => say(q.length ? words(n, all) : ""), now ? 0 : 500);
      };
      box.addEventListener("input", () => run(false));
      form.addEventListener("submit", () => run(true));
      if (box.value) run(true);                  // a browser that kept what was typed, on going back to the page
    }

    for (const radio of form.querySelectorAll('input[type="radio"]')) {
      radio.addEventListener("change", () => {
        const [n, all] = apply(lists, (li) => !radio.value || li.dataset.type === radio.value);
        say(words(n, all));
      });
      if (radio.checked && radio.value) radio.dispatchEvent(new Event("change"));
    }
    form.hidden = false;
  }
})();
