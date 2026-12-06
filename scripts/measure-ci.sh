#!/usr/bin/env bash
# The browser test for measurement, on this site with its switch on in a test build (the charity's
# family/MEASUREMENT.md, "Tests"; docs/DECISIONS.md, 33). CI's "measurement" job runs it; so can a maintainer:
#
#   uv sync --frozen && bash scripts/measure-ci.sh
#
# It makes a test build in a temporary folder: the family kit's files and the pages that need none of the publishers'
# files (privacy, corrections, "If you're named", your rights, about, the small print), written by the build's
# own functions with [ads] measurement on and a made-up tag. The measurement privacy notice is a draft: its date line
# in config/wording.toml says "(draft", and the family kit's "Data controller" for it, in config/privacy/, says
# "charity number NNNNNNN", and the build refuses to write it while it says either. So the notice is finished in a
# copy of config/ in the temporary folder, and the test build reads its wording and the kit's blocks from the copy
# (the kit's files in the repository are never edited). Then it serves
# the build with `landlords serve` and runs scripts/measure-check.mjs against the privacy page and the corrections
# page: nothing goes to Google before "Accept", the two buttons look the same, "Reject" stores only the choice, and
# withdrawing deletes Google's cookies. The test answers every request to Google itself, so nothing leaves this
# computer. Needs Node 22 and Playwright with Chromium. Nothing in the repository is changed.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${MEASURE_PORT:-8023}"
tmp="$(mktemp -d)"
cleanup() {
  # stopped, and waited for: `uv run` holds uv's cache lock while the server runs, which CI's clean-up then waits on
  if [[ -n "${server:-}" ]]; then
    kill "$server" 2>/dev/null || true
    wait "$server" 2>/dev/null || true
  fi
  rm -rf "$tmp"
}
trap cleanup EXIT

cp -R config "$tmp/config"
sed -i -e 's/ (draft, for when measurement is turned on)//' "$tmp/config/wording.toml"
sed -i -e 's/NNNNNNN/1234567/g' "$tmp/config/privacy/privacy.json"

export LANDLORDS_DATA_DIR="$tmp/data" LANDLORDS_ADS_MEASUREMENT=1 LANDLORDS_ADS_TAG=AW-123456789
uv run python - "$tmp/config" <<'PY'
import sys
from pathlib import Path

from landlords import config

config.CONFIG_DIR = Path(sys.argv[1])     # the wording and the kit's blocks, with the notice finished in the copy

from landlords import site, site_pages  # noqa: E402

settings = config.load_settings()
assert site.measure_tag(settings) == "AW-123456789", "the measurement switch is not on"
out = settings.data_dir / "site"
site.use_build(settings, site.write_assets(out, measure=True), False)
w = config.load_toml("wording.toml")
pages = {"privacy/index.html": site_pages.privacy_html(w), "corrections/index.html": site_pages.corrections_html(w),
         "corrections/thanks.html": site_pages.thanks_html(w), "named/index.html": site_pages.named_html(settings, w),
         "named/thanks.html": site_pages.named_thanks_html(w), "rights/index.html": site_pages.rights_html(w),
         "404.html": site_pages.not_found_html(w)}
pages["about/index.html"] = site_pages.text_page(settings, w, "about")
pages["small-print/index.html"] = site_pages.small_print_html(settings, w)
for address, html in pages.items():
    assert "measure." in html and "data-wts-measure-open" in html, f"{address} does not load measure.js"
    (out / address).parent.mkdir(parents=True, exist_ok=True)
    (out / address).write_text(html)
print(f"A test build with measurement on: {len(pages)} pages in {out}")
PY

uv run landlords serve --host 127.0.0.1 --port "$PORT" >"$tmp/serve.log" 2>&1 &
server=$!
for _ in $(seq 1 60); do
  curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 && break
  kill -0 "$server" 2>/dev/null || { cat "$tmp/serve.log" >&2; exit 1; }
  sleep 1
done
curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null || { cat "$tmp/serve.log" >&2; exit 1; }

failed=0
for page in /privacy/ /corrections/; do
  node scripts/measure-check.mjs "http://127.0.0.1:$PORT$page" || failed=1
  echo
done
exit "$failed"
