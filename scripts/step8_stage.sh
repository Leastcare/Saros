#!/bin/bash
# Stage step 8 documentation updates (no commit, no git config change) and show the state.
cd ~/saros
git add -A
git status --short | grep -E 'step8_integration/RESULT|evidence/v0.1/INDEX|PROGRESS|step8_stage' || true
echo "staged: $(git diff --cached --name-only | wc -l); commits: $(git rev-list --all --count 2>/dev/null || echo 0)"
echo "git user.name: $(git config --get user.name || echo '(not set, unchanged)')"
