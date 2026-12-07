// Sorting an area's tables of landlords by the number of homes they own there (most first, as the page is built) or
// by name, A to Z (docs/DECISIONS.md, 28.3 and 38). Never by grade or satisfaction: there is no league table (2). The
// tables work without this script: the choice is in the page with the hidden attribute, and only this script shows
// it. Nothing is fetched and nothing leaves the browser.
"use strict";
(function () {
  const form = document.querySelector("form.sort[hidden]");
  if (!form) return;
  const tables = [...document.querySelectorAll("main table.stack")];
  const byName = new Intl.Collator("en-GB", { sensitivity: "base", ignorePunctuation: true });
  function sort(how) {
    for (const table of tables) {
      const body = table.tBodies[0];
      const rows = [...body.rows];
      rows.sort(how === "name"
        ? (a, b) => byName.compare(a.dataset.name, b.dataset.name)
        : (a, b) => Number(b.dataset.homes) - Number(a.dataset.homes) || byName.compare(a.dataset.name, b.dataset.name));
      body.append(...rows);
      // the column it is sorted by says so to screen readers
      const heads = table.tHead.rows[0].cells;
      for (const th of heads) th.removeAttribute("aria-sort");
      heads[how === "name" ? 0 : 1].setAttribute("aria-sort", how === "name" ? "ascending" : "descending");
    }
  }
  form.addEventListener("submit", (e) => e.preventDefault());
  for (const radio of form.querySelectorAll('input[type="radio"]')) {
    radio.addEventListener("change", () => sort(radio.value));
    if (radio.checked && radio.value !== "homes") sort(radio.value);  // a choice the browser kept on going back
  }
  form.hidden = false;
})();
