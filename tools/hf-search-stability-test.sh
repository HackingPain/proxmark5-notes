#!/usr/bin/env bash
# hf-search-stability-test.sh
#
# Settle the "does hf search wedge the PM5 firmware?" question with something
# better than n=1.
#
# BACKGROUND. On 2026-08-16 the device wedged once. The runbook blamed
# `hf search`. Re-reading the log on 2026-08-17 showed `hf search` actually
# COMPLETED and the wedge began during the FOLLOWING `hf 14a info`, right after
# the magic-capability wakeup probes had run for the second time in a few
# seconds. So the original attribution was wrong and the real cause is unknown.
#
# WHAT THIS DOES. Runs four command patterns many times each, interleaved, and
# records for every trial: exit status, wall-clock duration, whether the device
# still answers `hw ping`, and whether the button recovers it if it does not.
# Interleaving matters: if you run 30 of one pattern and then 30 of another, a
# cumulative-state effect looks like a per-command effect.
#
# WHAT IT CANNOT DO. Prove a negative. A clean run of 200 trials does not make
# `hf search` "safe", it puts an upper bound on how often it wedges. That is the
# honest ceiling on this kind of testing, and it is still far better than n=1.
#
# SAFETY. Read-only. No writes, no flashing, no firmware images touched. The
# worst case is the wedge this script is looking for, whose recovery is a button
# press or a replug.
#
# USAGE
#   ./hf-search-stability-test.sh [TRIALS_PER_ARM] [PORT]
#   ./hf-search-stability-test.sh 25 /dev/ttyACM0
#
# Put a Gen1a magic card on the HF antenna and leave it there for the whole run.
# A card must be present: the original incident happened with one present, and
# the magic probes only fire when a card answers.

set -uo pipefail

TRIALS="${1:-25}"
PORT="${2:-/dev/ttyACM0}"
PM3_DIR="${PM3_DIR:-$HOME/proxmark3}"
CLIENT="$PM3_DIR/client/proxmark3"

STAMP="$(date +%Y%m%d-%H%M%S)"
OUTDIR="${OUTDIR:-$HOME/pm3-stability-$STAMP}"
CSV="$OUTDIR/results.csv"
LOG="$OUTDIR/run.log"

mkdir -p "$OUTDIR"

if [[ ! -x "$CLIENT" ]]; then
    echo "ERROR: client not found at $CLIENT" >&2
    echo "Set PM3_DIR, or build it: cd ~/proxmark3 && make client -j\$(nproc)" >&2
    exit 1
fi

echo "trial,arm,iteration,exit_code,seconds,ping_after,recovered_by" > "$CSV"

# Run a command script in one client session, bounded so a wedge cannot hang
# the harness forever. NOTE: the timeout here is on a NON-interactive, machine
# paced step, which is exactly where a timer is safe. Never put one on a step a
# human is pacing.
run_pm3() {
    local cmds="$1" secs_var="$2"
    local f start end rc
    f="$(mktemp)"
    printf '%s\n' "$cmds" > "$f"
    start=$(date +%s.%N)
    timeout 120 "$CLIENT" "$PORT" -s "$f" >> "$LOG" 2>&1
    rc=$?
    end=$(date +%s.%N)
    printf -v "$secs_var" '%.1f' "$(echo "$end - $start" | bc)"
    rm -f "$f"
    return $rc
}

ping_ok() {
    local f rc
    f="$(mktemp)"
    echo "hw ping" > "$f"
    timeout 20 "$CLIENT" "$PORT" -s "$f" 2>&1 | grep -q "Ping response received"
    rc=$?
    rm -f "$f"
    return $rc
}

# Four arms, isolating the variables the log points at.
arm_cmds() {
    case "$1" in
        search_only)   echo "hf search" ;;
        info_only)     echo "hf 14a info" ;;
        # The exact failing sequence from 2026-08-16.
        search_info)   printf 'hf search\nhf 14a info' ;;
        # Magic probes twice in a row WITHOUT the protocol sweep. If this wedges
        # and search_only does not, the sweep is exonerated and the magic
        # wakeups are the suspect.
        info_info)     printf 'hf 14a info\nhf 14a info' ;;
    esac
}

ARMS=(search_only info_only search_info info_info)

echo "=== PM5 hf search stability test ==="
echo "trials per arm : $TRIALS   (total $(( TRIALS * ${#ARMS[@]} )) runs)"
echo "port           : $PORT"
echo "client         : $CLIENT"
echo "output         : $OUTDIR"
echo
echo "Put a Gen1a magic card on the HF antenna now and leave it there."
read -r -p "Press Enter when the card is in place... " _

trial=0
declare -A WEDGES
for a in "${ARMS[@]}"; do WEDGES[$a]=0; done

for (( i=1; i<=TRIALS; i++ )); do
    for arm in "${ARMS[@]}"; do
        trial=$(( trial + 1 ))
        secs=0
        printf '[%3d] %-12s iter %-3d ... ' "$trial" "$arm" "$i"
        echo "===== trial $trial arm=$arm iter=$i =====" >> "$LOG"

        run_pm3 "$(arm_cmds "$arm")" secs
        rc=$?

        if ping_ok; then
            printf 'ok   rc=%s %ss\n' "$rc" "$secs"
            echo "$trial,$arm,$i,$rc,$secs,alive," >> "$CSV"
            continue
        fi

        # No ping. This is the event we are hunting. Distinguish hung from busy
        # the way we should have the first time: button FIRST, cable last.
        WEDGES[$arm]=$(( WEDGES[$arm] + 1 ))
        printf '\n'
        echo "  !! NO PING after $arm (rc=$rc, ${secs}s)"
        echo "  !! PRESS THE BUTTON ON THE DEVICE NOW. Do not unplug yet."
        read -r -p "  Pressed? Enter to re-test... " _

        if ping_ok; then
            echo "  -> recovered by BUTTON. It was BUSY, not hung."
            echo "$trial,$arm,$i,$rc,$secs,dead,button" >> "$CSV"
            continue
        fi

        echo "  !! Still no ping. Waiting 30s in case it is slow..."
        sleep 30
        if ping_ok; then
            echo "  -> recovered by WAITING. It was slow, not hung."
            echo "$trial,$arm,$i,$rc,$secs,dead,wait" >> "$CSV"
            continue
        fi

        echo "  !! Genuine wedge. Unplug and replug the device."
        read -r -p "  Replugged? Enter to continue... " _
        if ping_ok; then
            echo "  -> recovered by REPLUG. Confirmed firmware wedge on arm=$arm."
            echo "$trial,$arm,$i,$rc,$secs,dead,replug" >> "$CSV"
        else
            echo "  -> STILL DEAD after replug. Stop and investigate."
            echo "$trial,$arm,$i,$rc,$secs,dead,none" >> "$CSV"
            exit 2
        fi
    done
done

echo
echo "=== done: $trial trials ==="
printf '%-14s %s\n' "ARM" "WEDGES / $TRIALS"
for a in "${ARMS[@]}"; do printf '%-14s %s\n' "$a" "${WEDGES[$a]}"; done
echo
echo "CSV: $CSV"
echo "Client output: $LOG"
echo "The client's own session logs are in ~/.proxmark3/logs/ and survive a killed window."
echo
echo "READING THE RESULT"
echo "  All arms 0 wedges      -> no reproduction. With $TRIALS trials/arm the"
echo "                            per-run wedge rate is likely under ~$(echo "scale=1; 300/$TRIALS" | bc)%."
echo "                            That is an upper bound, NOT proof of safety."
echo "  search_* wedge only    -> the protocol sweep is implicated after all."
echo "  info_info wedges too   -> the magic-capability probes are the suspect,"
echo "                            and hf search was never the problem."
echo "  Recovered by button    -> it was BUSY. There may be no bug at all, just"
echo "                            a slow command and an impatient client."
