#!/bin/sh
# Claude Code SessionStart hook. Keeps this checkout at origin, so each machine runs the pushed skills.
# One machine ran three commits behind for weeks, without models.json, and its launch guard allowed every model.
# A start prints the last failed pull, which the session reads, then pulls in the background so the session does not wait.
repo=$(cd "$(dirname "$0")/.." && pwd)
state="$(git -C "$repo" rev-parse --absolute-git-dir 2>/dev/null)/skills-pull"
if [ "$1" = --pull ]; then
    if out=$(GIT_TERMINAL_PROMPT=0 git -C "$repo" pull --ff-only --quiet 2>&1); then
        rm -f "$state.failed"
    else
        printf '%s\n' "$out" | tail -3 > "$state.failed"
    fi
    exit 0
fi
if [ -s "$state.failed" ]; then
    printf 'Skills repository %s: the last background pull failed. Tell the user, and pull by hand after the cause is fixed.\n' "$repo"
    cat "$state.failed"
fi
# One pull per 10 minutes: sessions that start together would contend for the git lock.
if [ -z "$(find "$state.stamp" -mmin -10 2>/dev/null)" ]; then
    touch "$state.stamp"
    nohup sh "$0" --pull >/dev/null 2>&1 </dev/null &
fi
exit 0
