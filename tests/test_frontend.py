"""Frontend sanity: no method defined twice in a component (a later one silently replaces the first)."""
import pathlib
import re

FRONT = pathlib.Path(__file__).parents[1] / "custom_components/hamlet_home/frontend"


def test_no_duplicate_methods():
    for js in FRONT.glob("*.js"):
        names = re.findall(r"^  (?:async )?(?:get |set )?(_[A-Za-z0-9]+)\(", js.read_text(), re.M)
        dups = sorted({n for n in names if names.count(n) > 1})
        assert not dups, f"{js.name}: {dups} defined twice"


async def test_frontend_files_served_under_the_version(enable_custom_integrations, hass, hass_client):
    """Every update gets new addresses, so a browser can't mix an old helper module with a new page."""
    from .test_integration import _water_entry
    from custom_components.hamlet_home.const import VERSION
    await _water_entry(hass)
    client = await hass_client()
    for name in ("hamlet-home-panel.js", "hamlet-home-weather.js", "hamlet-home-sky.js"):
        r = await client.get(f"/hamlet_home_static_v{VERSION}/{name}")
        assert r.status == 200, name
        r = await client.get(f"/hamlet_home_static/{name}")
        assert r.status == 200, name
    panel = hass.data["frontend_panels"]["hamlet-home"] if "hamlet-home" in hass.data.get("frontend_panels", {}) else next(
        p for p in hass.data["frontend_panels"].values() if p.config and "hamlet_home" in str(p.config))
    assert f"/hamlet_home_static_v{VERSION}/hamlet-home-panel.js" in str(panel.config)
