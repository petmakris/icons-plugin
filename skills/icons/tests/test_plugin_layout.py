"""The repo is one plugin: its marketplace and manifest agree, and the skill is where the marketplace says."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def load(name):
    with open(os.path.join(ROOT, ".claude-plugin", name)) as f:
        return json.load(f)


def test_the_marketplace_has_one_plugin_at_the_root_and_a_description():
    m = load("marketplace.json")
    assert m["name"] == "icons" and m["metadata"]["description"]
    assert [(p["name"], p["source"]) for p in m["plugins"]] == [("icons", "./")]
    assert "version" not in m["plugins"][0]


def test_the_manifest_names_the_plugin_and_the_skill_is_found():
    assert load("plugin.json")["name"] == "icons"
    assert os.path.isfile(os.path.join(ROOT, "skills", "icons", "SKILL.md"))
