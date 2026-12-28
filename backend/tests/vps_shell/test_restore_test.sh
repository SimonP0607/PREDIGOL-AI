#!/usr/bin/env bash
# Tests of restore-test.sh (OPS-011, OPS-034) with the REAL lib.sh and a fake docker that plays the throwaway server: the key tables' counts are
# checked between the smaller and the larger of the two counts the backup recorded, and the test neither starts nor goes on without room on the disk.
# No network, no Docker, no production.
# usage: tests/vps_shell/test_restore_test.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../../deploy/vps/bin" && pwd)   # the script under test: backend/deploy/vps/bin
PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "ok   $*"; }
no() { FAIL=$((FAIL + 1)); echo "FAIL $*"; }
eq() { if [[ "$1" == "$2" ]]; then ok "$3"; else no "$3: got '$1', expected '$2'"; fi; }
has() { if grep -qF -- "$1" "$T/out"; then ok "$2"; else no "$2: '$1' is not in: $(tr '\n' '|' < "$T/out")"; fi; }
hasnt() { if grep -qF -- "$1" "$T/out"; then no "$2: '$1' is in: $(tr '\n' '|' < "$T/out")"; else ok "$2"; fi; }

T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/data/backups/db" "$T/etc"
echo 'PREDIGOL_DOMAIN=example.test' > "$T/etc/predigol.env"
cat > "$T/bin/docker" <<'FAKE'
#!/usr/bin/env bash
# The throwaway server: it starts, restores and answers the count of each table from $FAKE_DIR/counts ("table n" lines).
printf '%s\n' "$*" >> "$FAKE_DIR/argv"
all="$*"
case "$all" in
  *"pg_database_size"*) cat "$FAKE_DIR/size" 2> /dev/null || echo 1000 ;;
  "kill "*) : > "$FAKE_DIR/killed" ;;
  *"pg_restore "*)   # one that takes its time, while the disk fills: it ends when its server is stopped
    if [[ -e "$FAKE_DIR/fills" ]]; then
      mv "$FAKE_DIR/fills" "$FAKE_DIR/free"
      for _ in $(seq 1 200); do [[ ! -e "$FAKE_DIR/killed" ]] || exit 137; sleep 0.05; done
    fi ;;
  *"logs "*) echo "PostgreSQL init process complete; ready for start up." ;;
  *"SELECT version_num FROM public.alembic_version"*) echo 0168 ;;
  *"SELECT count(*) FROM "*) t="${all##*SELECT count(*) FROM }"; awk -v t="$t" '$1 == t {print $2}' "$FAKE_DIR/counts" ;;
esac
exit 0
FAKE
cat > "$T/bin/df" <<'FAKE'
#!/usr/bin/env bash
printf 'Filesystem 1024-blocks Used Available Capacity Mounted\n/dev/x 100000000 1 %s 1%% /\n' "$(cat "$FAKE_DIR/free" 2> /dev/null || echo 99999999)"
FAKE
cat > "$T/bin/openssl" <<'FAKE'
#!/usr/bin/env bash
echo 0123456789abcdef0123456789abcdef
FAKE
chmod +x "$T/bin/docker" "$T/bin/df" "$T/bin/openssl"
export RESTORE_TEST_LOOK=0.05 FAKE_DIR=$T PATH="$T/bin:$PATH" PREDIGOL_ENV_FILE=$T/etc/predigol.env PREDIGOL_APP_ENV_FILE=$T/etc/app.env PREDIGOL_DATA=$T/data
DUMPS=$T/data/backups/db
NAME=predigol-20261119T231300Z
echo "a dump" > "$DUMPS/$NAME.dump"
SHA=$(sha256sum "$DUMPS/$NAME.dump" | cut -d' ' -f1)
run() {  # run BEFORE AFTER RESTORED [BEFORE2 AFTER2 RESTORED2]: core.fixture_events (and core.fixtures) counted at the start and end of the dump
  jq -n --arg sha "$SHA" --argjson b "$1" --argjson a "$2" --argjson b2 "${4:-10}" --argjson a2 "${5:-10}" \
    '{sha256: $sha, alembic_revision: "0168", counts_before: {"core.fixture_events": $b, "core.fixtures": $b2},
      counts_after: {"core.fixture_events": $a, "core.fixtures": $a2}}' > "$DUMPS/$NAME.json"
  printf 'core.fixture_events %s\ncore.fixtures %s\n' "$3" "${6:-10}" > "$T/counts"
  rm -f "$T/argv" "$T/out" "$T/data/state/restore-test.json"
  "$SRC/restore-test.sh" "$NAME" > "$T/out" 2>&1; echo $?
}
passed() { jq -r .passed "$T/data/state/restore-test.json"; }

# 1. a table that grew while the dump ran: the restored count between the two
eq "$(run 100 105 103)" 0 "1 grew 100 -> 105, restored 103: exit 0"; eq "$(passed)" true "1 the result says passed"
has "core.fixture_events: 103 rows" "1 it logs the count"; has "restore-test PASSED" "1 it says PASSED"
eq "$(run 100 105 100)" 0 "1 restored at the lower bound: exit 0"
eq "$(run 100 105 105)" 0 "1 restored at the upper bound: exit 0"
eq "$(run 100 105 106)" 1 "1 one row more than the end of the dump: exit 1"; has "expected between 100 and 105" "1 it says the bounds"
eq "$(passed)" false "1 the result says failed"
eq "$(run 100 105 99)" 1 "1 one row fewer than the start: exit 1"

# 2. OPS-011: a table that LOST rows while the dump ran (19 Nov 2026, chain 20261119T2313Z-auto-5af94de)
eq "$(run 3279639 3279638 3279639)" 0 "2 lost one row, restored the count of the start: exit 0"
hasnt "expected between 3279639 and 3279638" "2 the inverted bounds no longer fail it"; eq "$(passed)" true "2 the result says passed"
eq "$(run 3279639 3279638 3279638)" 0 "2 restored the count of the end: exit 0"
eq "$(run 3279639 3279638 3279640)" 1 "2 above the larger of the two: exit 1"; has "expected between 3279638 and 3279639" "2 it says the bounds, smaller first"
eq "$(run 3279639 3279638 3279637)" 1 "2 below the smaller of the two: exit 1"
eq "$(run 50 40 45)" 0 "2 a bigger loss (50 -> 40), restored in between: exit 0"

# 3. the same count at both ends, and every table checked (one bad table among good ones fails the test)
eq "$(run 7 7 7)" 0 "3 unchanged and restored exactly: exit 0"
eq "$(run 7 7 8)" 1 "3 unchanged and one more restored: exit 1"
eq "$(run 100 105 103 10 10 11)" 1 "3 a second table out of bounds fails it too"; has "core.fixtures: 11 rows, expected between 10 and 10" "3 it names the second table"
eq "$(run 100 105 103 12 10 11)" 0 "3 the second table lost rows and is restored in between: exit 0"

# 4. what the fix does not change: the throwaway server only, never the live one, and it is removed
run 100 105 103 > /dev/null
if grep -q -- "--network none" "$T/argv"; then ok "4 the throwaway server has no network"; else no "4 no --network none"; fi
if grep -q -- "rm -f -v predigol-restore-test" "$T/argv"; then ok "4 the throwaway server is removed with its volume"; else no "4 not removed"; fi

# 5. the room (OPS-034): the database once more and 3 GiB. The live one is on the same disk
GIB=1048576   # in KiB, as df counts
echo $((56 * GIB * 1024)) > "$T/size"
echo $((59 * GIB)) > "$T/free"
eq "$(run 7 7 7)" 0 "5 a database of 56 GiB and 59 free: exit 0"; eq "$(passed)" true "5 it fits, and it is tested"
echo $((59 * GIB - 1)) > "$T/free"
eq "$(run 7 7 7)" 0 "5 one KiB less: exit 0"; eq "$(passed)" null "5 it is not tested"; has "SKIPPED: 58 GB free, 59 GB needed" "5 it says what is missing"
if grep -q -- "--network none" "$T/argv"; then no "5 it started a server"; else ok "5 nothing is started"; fi
echo "no answer" > "$T/size"
eq "$(run 7 7 7)" 1 "5 a database that does not say its size: exit 1"
if grep -q -- "--network none" "$T/argv"; then no "5 it started a server"; else ok "5 and nothing is started"; fi

# 6. the disk fills while it restores: the test gives up before the live database is left without room
echo 1000 > "$T/size"; echo $((60 * GIB)) > "$T/free"; echo $((5 * GIB)) > "$T/fills"; rm -f "$T/killed"
eq "$(run 7 7 7)" 1 "6 five GiB left: exit 1"; has "stopped with 5 GB left on the disk" "6 it says why"; eq "$(passed)" false "6 the result says failed"
if grep -q -- "kill predigol-restore-test" "$T/argv"; then ok "6 the throwaway server is stopped"; else no "6 it was not stopped"; fi
if tail -n 3 "$T/argv" | grep -q -- "rm -f -v predigol-restore-test"; then ok "6 and removed with its volume"; else no "6 it was not removed: $(tail -n 3 "$T/argv" | tr '\n' '|')"; fi
echo $((60 * GIB)) > "$T/free"; echo $((6 * GIB)) > "$T/fills"; rm -f "$T/killed"; (sleep 1; : > "$T/killed") &
eq "$(run 7 7 7)" 1 "6 six GiB left, and pg_restore fails by itself: exit 1"; has "pg_restore failed" "6 it does not blame the disk"
if grep -q -- "kill predigol-restore-test" "$T/argv"; then no "6 it was stopped with six"; else ok "6 nobody stops it with six"; fi
rm -f "$T/size" "$T/free" "$T/killed"
eq "$(run 7 7 7)" 0 "6 the next one is as always"; eq "$(passed)" true "6 the result says passed"
# (it may be in the middle of its look when the test ends: a busy machine took more than the second this used to give it)
for _ in $(seq 1 100); do pgrep -f "$SRC/restore-test.sh" > /dev/null || break; sleep 0.1; done
if pgrep -f "$SRC/restore-test.sh" > /dev/null; then no "6 somebody stays behind: $(pgrep -af "$SRC/restore-test.sh" | tr '\n' '|')"; else ok "6 nobody stays behind looking at the disk"; fi

# 7. OPS-036: it says which dump it proves, for a copy that ends meanwhile (backup.sh, testing_now); one that finds the lock taken does not touch that
ST=$T/data/state
now() { PREDIGOL_DATA=$T/data bash -c ". '$SRC/lib.sh'; testing_now"; }
run 7 7 7 > /dev/null
eq "$(cat "$ST/restore-test.now")" "$NAME" "7 the name is written"
eq "$(now)" "" "7 with the test over, the name counts for nothing"
echo predigol-20261119T190000Z-auto-other > "$ST/restore-test.now"
eq "$(flock "$ST/restore-test.lock" bash -c "$(declare -f now); SRC='$SRC' T='$T' now")" predigol-20261119T190000Z-auto-other "7 with the lock held, it is the one being proved"
eq "$(flock "$ST/restore-test.lock" "$SRC/restore-test.sh" "$NAME" > "$T/out" 2>&1; echo $?)" 1 "7 a second test at the same time: exit 1"
eq "$(cat "$ST/restore-test.now")" predigol-20261119T190000Z-auto-other "7 and it leaves the name of the first"


# 8. OPS-042: without a name, the newest one that passed within the day is not tested again, if it is still the same file
weekly() { rm -f "$T/argv" "$T/out"; "$SRC/restore-test.sh" > "$T/out" 2>&1; echo $?; }
tested() { if grep -q -- "--network none" "$T/argv" 2> /dev/null; then echo yes; else echo no; fi; }
run 7 7 7 > /dev/null; before="$(cat "$ST/restore-test.json")"
eq "$(weekly)" 0 "8 the newest has just passed: exit 0"; eq "$(tested)" no "8 it is not restored again"; has "nothing to prove again" "8 it says so"
eq "$(cat "$ST/restore-test.json")" "$before" "8 the result is the one of the real test"
eq "$(rm -f "$T/argv"; "$SRC/restore-test.sh" "$NAME" > "$T/out" 2>&1; echo $?) $(tested)" "0 yes" "8 by its name it is tested all the same"
again() { jq "$1" <<< "$before" > "$ST/restore-test.json"; weekly; }
eq "$(again '.tested_at = (now - 90000 | todate)') $(tested)" "0 yes" "8 it passed more than a day ago: tested"
eq "$(again '.passed = false') $(tested)" "0 yes" "8 it did not pass: tested"
eq "$(again '.passed = null') $(tested)" "0 yes" "8 it was skipped: tested"
eq "$(again '.dump = "predigol-20261118T041900Z"') $(tested)" "0 yes" "8 the one that passed is another: tested"
echo "$before" > "$ST/restore-test.json"; echo "a dump that rotted" > "$DUMPS/$NAME.dump"
eq "$(weekly)" 1 "8 the file has changed: exit 1"; has "sha256 differs" "8 and it says what is wrong with it"

echo "RESULT: $PASS ok, $FAIL failed"
[[ $FAIL -eq 0 ]]
