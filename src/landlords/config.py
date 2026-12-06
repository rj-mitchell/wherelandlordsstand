"""The site's settings: config/settings.toml, read by the Where They Stand sites' shared loader (wts-core,
``wts_core.settings``), and the facts about this site that are fixed in its code.

The loader reads config/settings.toml (or the file named by ``LANDLORDS_CONFIG``), then ``settings.local.toml`` in
the data folder if there is one, then the settings the server keeps in deploy/.env: ``LANDLORDS_SITE_URL``, ``LANDLORDS_LAUNCHED``, and the measurement
switch, ``LANDLORDS_ADS_MEASUREMENT`` and ``LANDLORDS_ADS_TAG`` (docs/DEPLOY.md). The data folder is ``LANDLORDS_DATA_DIR``, else ``[paths] data_dir``.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping
from importlib import metadata
from pathlib import Path
from typing import Any

from wts_core import settings as core

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"
STATIC_DIR = REPO_ROOT / "data_static"


def _version() -> str:
    try:
        return metadata.version("landlords")
    except metadata.PackageNotFoundError:      # run from the source without being installed
        return "0"


SITE = core.Site(
    name="Where Landlords Stand",
    package="landlords",
    env_prefix="LANDLORDS",           # LANDLORDS_DATA_DIR, LANDLORDS_CONFIG, LANDLORDS_B2_BUCKET, LANDLORDS_CHECK_TOKEN…
    root=REPO_ROOT,
    hosts=("wherelandlordsstand.com", "www.wherelandlordsstand.com"),
    state_file="state.db",
    version=_version(),
    # On the server the site's settings live in deploy/.env (never in git), so the address and the launch switch can
    # be set there without changing the repository: LANDLORDS_SITE_URL sets [site] url, and LANDLORDS_LAUNCHED
    # ("1", "true" or "yes") sets [site] launched. The same for the measurement switch (docs/DECISIONS.md, 20):
    # LANDLORDS_ADS_MEASUREMENT sets [ads] measurement, and LANDLORDS_ADS_TAG [ads] tag.
    env_settings=(
        core.EnvSetting("SITE_URL", "site", "url"),
        core.EnvSetting("LAUNCHED", "site", "launched", "flag"),
        core.EnvSetting("ADS_MEASUREMENT", "ads", "measurement", "flag"),
        core.EnvSetting("ADS_TAG", "ads", "tag"),
    ),
)


class Settings(core.Settings):
    """The shared package's settings, with this site's own accessors."""

    @property
    def fetch(self) -> dict[str, Any]:
        return self.section("fetch")

    # Data layout
    @property
    def raw_dir(self) -> Path:
        """Every downloaded file, by source and content hash. Nothing here is ever overwritten."""
        return self.data_dir / "raw"

    @property
    def staging_dir(self) -> Path:
        """Tidy tables built from the raw files, and the checks on them. Never served directly."""
        return self.data_dir / "staging"


def load_settings(config_path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Settings:
    return core.load_settings(Settings, SITE, config_path, env)


def load_toml(name: str) -> dict[str, Any]:
    """A file in config/, such as sources.toml."""
    with open(CONFIG_DIR / name, "rb") as fh:
        return tomllib.load(fh)


def load_kit_privacy() -> dict[str, Any]:
    """The blocks every Where They Stand privacy notice shares, as the family kit worded them for this site:
    config/privacy/privacy.json, written by the kit's sync script and never edited here (docs/DECISIONS.md, 35).
    ``plain`` is for the notice as it is today and ``measurement`` for the one used while measurement is on; a block
    is its ``heading`` (the paragraph about Cloudflare has none), an ``id`` for the heading where it has one, and
    its ``paragraphs``, with links written [words](address) as in config/wording.toml. The folder is beside the
    wording, not among the files the build copies: nothing in it is ever at a public address."""
    kit = json.loads((CONFIG_DIR / "privacy" / "privacy.json").read_text(encoding="utf-8"))
    if kit.get("site") != "landlords":
        raise RuntimeError(f"config/privacy/privacy.json was synced for {kit.get('site')!r}, not for landlords")
    return kit
