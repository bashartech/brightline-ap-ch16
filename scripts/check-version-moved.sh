#!/usr/bin/env bash
# check-version-moved.sh <base_branch>
# Fails when plugin/ changed since that branch and plugin.json's version did not.
# Passes when the plugin is new on the branch (only version change).
# Exits 2 if it cannot find the base branch.

set -euo pipefail

BASE_BRANCH="${1:-}"

if [ -z "$BASE_BRANCH" ]; then
    echo "Usage: $0 <base_branch>" >&2
    exit 2
fi

# Check if the base branch exists locally
if ! git show-ref --verify --quiet "refs/heads/$BASE_BRANCH" > /dev/null; then
    echo "Error: Branch '$BASE_BRANCH' not found locally." >&2
    exit 2
fi

# Check if plugin/ directory exists
if [ ! -d "plugin" ]; then
    echo "Error: plugin/ directory not found." >&2
    exit 2
fi

# Get the list of files changed relative to the base branch
CHANGED_FILES=$(git diff --name-only "$BASE_BRANCH"...HEAD | grep "^plugin/" || true)

# If there are no changes in plugin/, the plugin is "new" on the branch (only version change or no changes)
if [ -z "$CHANGED_FILES" ]; then
    echo "No changes in plugin/ since $BASE_BRANCH. Plugin is new on the branch (version-only change accepted)."
    exit 0
fi

# If there are changes, check if plugin.json version also changed
# Get the version from plugin.json on the base branch and HEAD
BASE_VERSION=$(git show "$BASE_BRANCH:plugin/plugin.json" 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('version',''))" 2>/dev/null || echo "")
HEAD_VERSION=$(git show HEAD:plugin/plugin.json 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('version',''))" 2>/dev/null || echo "")

# Compare versions
if [ "$BASE_VERSION" = "$HEAD_VERSION" ]; then
    echo "Error: plugin/ changed since $BASE_BRANCH, but plugin.json version ($HEAD_VERSION) did not change." >&2
    exit 2
else
    echo "plugin/ changed and version updated from $BASE_VERSION to $HEAD_VERSION. Accepted."
    exit 0
fi
