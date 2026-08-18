#!/bin/bash
# pm3shot.sh <cmdfile> <outpng> [wait_secs]
#
# Runs a pm3 command script in a REAL qterminal window on :0, screenshots that
# window, then closes it.
#
# SAFETY: snapshots the set of existing windows BEFORE launching, and will only
# ever screenshot or kill a window that did not exist beforehand. If no new
# window appears it aborts and touches nothing. An earlier version selected by
# `--class qterminal | tail -1`, which picked and then killed an unrelated
# terminal belonging to another session. Never select by class.
set -u
CMDFILE="$1"
OUT="$2"
WAIT="${3:-90}"
SCRATCH="$(dirname "$OUT")"
DONE="$SCRATCH/.pm3shot.done"
export DISPLAY=:0

rm -f "$DONE" "$OUT"

# --- snapshot pre-existing windows -----------------------------------------
BEFORE="$SCRATCH/.pm3shot.before"
xdotool search --onlyvisible "" 2>/dev/null | sort -u > "$BEFORE"
echo "pre-existing windows: $(wc -l < "$BEFORE")"

qterminal -e bash -c "cd /home/nemo/proxmark3 && ./client/proxmark3 /dev/ttyACM0 -s '$CMDFILE'; touch '$DONE'; sleep 900" &
LAUNCH=$!

# --- find ONLY a window that is new ----------------------------------------
WID=""
for i in $(seq 1 40); do
    WID=$(xdotool search --onlyvisible "" 2>/dev/null | sort -u \
          | comm -13 "$BEFORE" - \
          | while read -r w; do
                cls=$(xprop -id "$w" WM_CLASS 2>/dev/null)
                case "$cls" in *qterminal*|*QTerminal*) echo "$w" ;; esac
            done | tail -1)
    [ -n "$WID" ] && break
    sleep 0.5
done

if [ -z "$WID" ]; then
    echo "ABORT: no NEW qterminal window appeared. Touching nothing."
    kill "$LAUNCH" 2>/dev/null
    exit 1
fi

# paranoia: refuse to proceed if this window somehow existed before
if grep -qx "$WID" "$BEFORE"; then
    echo "ABORT: window $WID pre-existed. Refusing to touch it."
    kill "$LAUNCH" 2>/dev/null
    exit 1
fi

echo "new window: $WID"
xdotool windowsize "$WID" 1500 980 2>/dev/null
xdotool windowactivate "$WID" 2>/dev/null
sleep 1

for i in $(seq 1 "$WAIT"); do
    [ -f "$DONE" ] && break
    sleep 1
done
sleep 1.5

import -window "$WID" "$OUT" 2>/dev/null

xdotool windowkill "$WID" 2>/dev/null
kill "$LAUNCH" 2>/dev/null
wait "$LAUNCH" 2>/dev/null

if [ -s "$OUT" ]; then
    echo "captured: $OUT ($(stat -c%s "$OUT") bytes)"
else
    echo "ERROR: capture failed"
fi
