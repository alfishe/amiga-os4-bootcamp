#!/bin/sh
# Run gates 1-4 in parallel.  usage: tools/check.sh [FILE|DIR ...]
# Exit status: 0 all passed, 1 a gate failed, 2 a gate was skipped (missing tool or SDK).
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$here/../scratch/tmp" || exit 1
TMPDIR=$(cd "$here/../scratch/tmp" && pwd)
export TMPDIR
tmp=$(mktemp -d "$TMPDIR/check.XXXXXX") || exit 1
trap 'rm -rf "$tmp"' EXIT
trap 'exit 130' INT TERM
for g in lint symbols mermaid svg compile; do
    ( python3 "$here/kb_$g.py" "$@" >"$tmp/$g.out" 2>&1; echo $? >"$tmp/$g.rc" ) &
done
wait
status=0
for g in lint symbols mermaid svg compile; do
    cat "$tmp/$g.out"
    rc=$(cat "$tmp/$g.rc")
    case $rc in
    0) ;;
    2) [ $status = 0 ] && status=2 ;;
    *) status=1 ;;
    esac
done
exit $status
