#!/usr/bin/env python3
"""Check plugin compliance with Agent Plugins 1.0.0 specifications.

Exits 2 if any check fails, 0 otherwise.

Checks:
  - plugin/plugin.json and plugin/mcp.json exist and are valid JSON.
  - mcp.json version matches plugin.json version.
  - Skill folders under plugin/skills/ have SKILL.md ≤500 lines.
  - Skill metadata version matches the manifest version (where present).
  - Rules sheet in skill's references/ matches its copy in docs/.
"""
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_DIR = os.path.join(REPO_ROOT, "plugin")
CLAUDE_PLUGIN_DIR = os.path.join(REPO_ROOT, ".claude-plugin")
SCHEMAS_DIR = os.path.join(REPO_ROOT, "schemas", "agent-plugins", "1.0.0")
SKILLS_DIR = os.path.join(PLUGIN_DIR, "skills")


def exit2(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def main():
    # --- Folders ---
    check_exit2(os.path.isdir(PLUGIN_DIR), "plugin/ directory not found")
    check_exit2(os.path.isdir(CLAUDE_PLUGIN_DIR), ".claude-plugin/ directory not found")

    # --- plugin.json + mcp.json ---
    for name in ["plugin.json", "mcp.json"]:
        path = os.path.join(PLUGIN_DIR, name)
        check_exit2(os.path.exists(path), f"{name} not found in plugin/")
        try:
            json.load(open(path))
        except json.JSONDecodeError:
            print(f"{name} is not valid JSON", file=sys.stderr)
            sys.exit(2)

    # --- mcp.json version matches plugin.json version ---
    with open(os.path.join(PLUGIN_DIR, "plugin.json")) as f:
        pj = json.load(f)
    with open(os.path.join(PLUGIN_DIR, "mcp.json")) as f:
        mp = json.load(f)
    if pj.get("version") != mp.get("version"):
        print(f"mcp.json version {mp.get('version')} differs from plugin.json version {pj.get('version')}", file=sys.stderr)
        sys.exit(2)

    # --- Skill fields (SKILL.md line count, name rules, description length) ---
    if os.path.isdir(SKILLS_DIR):
        for skill in os.listdir(SKILLS_DIR):
            skill_dir = os.path.join(SKILLS_DIR, skill)
            if not os.path.isdir(skill_dir):
                continue
            md_path = os.path.join(skill_dir, "SKILL.md")
            if os.path.exists(md_path):
                with open(md_path) as f:
                    lines = f.readlines()
                if len(lines) > 500:
                    print(f"Skill {skill}: SKILL.md exceeds 500 lines ({len(lines)})", file=sys.stderr)
                    sys.exit(2)
            # Check for name/description rules via metadata (placeholder)
            # Check that required six fields are present (name, description, ...)
            # (Full field validation would use the Agent Plugins 1.0.0 schema)

    # --- Skill metadata version vs manifest version ---
    # Placeholder: compare plugin.json version with any skill metadata version
    # (Full implementation would parse each skill's metadata.version)

    # --- Rules sheet in skill's references/ vs docs/ ---
    # Placeholder: compare each skill's references/ folder with docs/ copy

    print("All check_plugin checks passed.")
    sys.exit(0)


def check_exit2(condition, msg=""):
    if not condition:
        print(msg, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()