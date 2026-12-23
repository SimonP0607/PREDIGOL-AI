#!/usr/bin/env bash
# Test of predigol-diag-shell (SEG-025): the forced command of the diagnostic account. The shipped script is copied with ONLY its constants
# block rewritten (paths into a scratch folder, a stand-in for logger and one for psql, a wrapper around the REAL diag-sanitize); everything else
# is the code that will run on the server. No network, no Docker, no production. What the suite holds: what is allowed works, everything else is
# refused AND written to the journal as REJECTED, nothing the client sends is ever executed, the database login can only carry one read-only
# statement, and what the database says reaches the account only after the sanitizer has passed it (and not at all without it).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../../deploy/vps/bin" && pwd)   # backend/deploy/vps/bin
PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "ok   $*"; }
no() { FAIL=$((FAIL + 1)); echo "FAIL $*"; }
eq() { if [[ "$1" == "$2" ]]; then ok "$3"; else no "$3: got '$1', expected '$2'"; fi; }
has() { case "$1" in *"$2"*) ok "$3" ;; *) no "$3: '$2' is not in '${1:0:300}'" ;; esac; }
lacks() { case "$1" in *"$2"*) no "$3: '$2' is in '${1:0:300}'" ;; *) ok "$3" ;; esac; }
command -v python3 > /dev/null || { echo "FAIL this suite needs python3: the sanitizer it runs is python3"; exit 1; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/tmp" "$T/diag/snapshots/logs"
SNAP=$T/diag/snapshots

# ---- the copy under test: constants rewritten, nothing else
mk_copy() {  # out
  sed -e "s#^DIAG_DIR=.*#DIAG_DIR=$T/diag#" -e "s#^PGPASS=.*#PGPASS=$T/pgpass#" -e "s#^PSQL=.*#PSQL=$T/bin/psql#" \
      -e "s#^LOGGER=.*#LOGGER=$T/bin/logger#" -e "s#^TMP_DIR=.*#TMP_DIR=$T/tmp#" -e "s#^SANITIZE=.*#SANITIZE=$T/bin/sanitize#" -e "s#^MEASURE=.*#MEASURE=$T/bin/measure#" \
      "$SRC/predigol-diag-shell" > "$1"
  chmod +x "$1"
}
mk_copy "$T/diag-shell"
changed=$(diff <(cat "$SRC/predigol-diag-shell") "$T/diag-shell" | grep -c '^>' || true)
eq "$changed" 7 "the copy under test differs from the shipped script in exactly its 7 rewritten path constants"
if diff <(sed -n '/^# --- end of the constants ---/,$p' "$SRC/predigol-diag-shell") <(sed -n '/^# --- end of the constants ---/,$p' "$T/diag-shell") > /dev/null; then ok "everything after the constants block is the shipped code, byte for byte"; else no "the code after the constants block differs"; fi

cat > "$T/bin/logger" <<EOF
#!/usr/bin/env bash
printf '%s ' "\$@" >> "$T/journal"; printf '\n' >> "$T/journal"
EOF
cat > "$T/bin/psql" <<EOF
#!/usr/bin/env bash
: > "$T/psql.argv"; for a in "\$@"; do printf '%s\n' "\$a" >> "$T/psql.argv"; done
env > "$T/psql.env"
if [[ -e "$T/psql.fail" ]]; then echo 'ERROR:  permission denied for table users' >&2; exit 1; fi
if [[ -e "$T/psql.errtext" ]]; then cat "$T/psql.errtext" >&2; exit 1; fi
if [[ -e "$T/psql.text" ]]; then cat "$T/psql.text"; exit 0; fi
if [[ -e "$T/psql.lines" ]]; then seq 1 "\$(cat "$T/psql.lines")"; exit 0; fi
echo fake-psql-ok
EOF
# the sanitizer under test is the REAL diag-sanitize; this wrapper only counts the calls, can be made to fail, and gives it a salt file of the suite
cp "$SRC/diag-sanitize" "$T/bin/diag-sanitize-real"
cat > "$T/bin/sanitize" <<EOF
#!/usr/bin/env bash
echo run >> "$T/sanitize.calls"; env > "$T/sanitize.env"
if [[ -e "$T/sanitize.fail" ]]; then exit 3; fi
PREDIGOL_DIAG_SALT_FILE="$T/salt" exec python3 -I "$T/bin/diag-sanitize-real"
EOF
chmod +x "$T/bin/logger" "$T/bin/psql" "$T/bin/sanitize"
printf '127.0.0.1:5432:fbi:predigol_readonly:not-a-real-password\n' > "$T/pgpass"; chmod 600 "$T/pgpass"

run() {  # command [stdin file]
  : > "$T/journal"; rm -f "$T/psql.argv" "$T/psql.env" "$T/sanitize.calls"
  RC=0
  SSH_ORIGINAL_COMMAND="$1" SSH_CONNECTION="10.73.64.2 50000 10.73.64.1 22" "$T/diag-shell" < "${2:-/dev/null}" > "$T/out" 2> "$T/err" || RC=$?
  OUT=$(< "$T/out"); ERR=$(< "$T/err"); JOURNAL=$(< "$T/journal")
}
rejected() {  # command reason|any what [stdin file]
  run "$1" "${4:-}"
  eq "$RC" 2 "$3: refused (exit 2)"
  if [[ "$2" == any ]]; then has "$JOURNAL" "REJECTED reason=" "$3: the journal says REJECTED"
  else has "$JOURNAL" "REJECTED reason=$2" "$3: the journal says REJECTED reason=$2"; fi
}
usage_err() {  # command what [stdin file]
  run "$1" "${3:-}"
  eq "$RC" 64 "$2: usage error (exit 64)"
  lacks "$JOURNAL" "REJECTED" "$2: a mistake in the arguments is not an alert"
  has "$JOURNAL" "USAGE" "$2: but it is logged"
}

# ---- 0. what the code does not contain
for pat in '\beval\b' '`' '\bsource\b' '^\s*\. ' 'bash -c' 'sh -c' ; do
  n=$(grep -v '^\s*#' "$SRC/predigol-diag-shell" | grep -cE "$pat" || true)
  eq "$n" 0 "no '$pat' in the code"
done
n=$(grep -v '^\s*#' "$SRC/predigol-diag-shell" | grep -c 'SSH_ORIGINAL_COMMAND' || true)
eq "$n" 1 "the client's command is read in one place, into a variable"
n=$(grep -v '^\s*#' "$SRC/predigol-diag-shell" | grep -c 'orig="${SSH_ORIGINAL_COMMAND-}"' || true)
eq "$n" 1 "that one place is a quoted assignment"
eq "$(head -n 1 "$SRC/predigol-diag-shell")" "#!/bin/bash" "the interpreter is named by path: no PATH lookup"

# ---- 1. no command: the help
run ""
eq "$RC" 0 "no command: the help, exit 0"
has "$OUT" "what this account can ask for" "the help lists what is allowed"
lacks "$JOURNAL" "REJECTED" "asking for the help is not an alert"
run "help"
eq "$RC" 0 "help: exit 0"; has "$OUT" "logs SERVICE" "help lists logs"
run "--help"; eq "$RC" 0 "--help: exit 0"
run "-h"; eq "$RC" 0 "-h: exit 0"

# ---- 2. the snapshots
NOW=$(date +%s)
for v in status health versions disk backups alerts incidents deploys config access; do
  printf '# generated by the test\nline of %s\n' "$v" > "$SNAP/$v.txt"
done
touch -d "@$((NOW - 180))" "$SNAP/status.txt"
for v in status health versions disk backups alerts incidents deploys config access; do
  run "$v"
  eq "$RC" 0 "$v: exit 0"
  has "$OUT" "line of $v" "$v: the snapshot is shown"
  has "$OUT" "snapshot $v.txt" "$v: it says which snapshot"
  has "$JOURNAL" "ALLOWED verb=$v" "$v: logged as allowed"
done
run "status"; has "$OUT" "3 min old" "status: how old the snapshot is"
mkdir -p "$SNAP/deploys"
for r in 20261223T0930Z-auto-52cefb1 20261223T1319Z-auto-b860e22 20261223T1453Z-auto-b860e22 20261123T1000Z-f7-measure; do echo "steps of $r" > "$SNAP/deploys/$r.txt"; done
run "deploys 20261223T1319Z-auto-b860e22"; eq "$RC" 0 "deploys NAME: exit 0"; has "$OUT" "steps of 20261223T1319Z-auto-b860e22" "deploys NAME: that release"; has "$OUT" "# snapshot deploys/20261223T1319Z-auto-b860e22.txt, 0 min old" "deploys NAME: and how old it is"
has "$JOURNAL" "ALLOWED verb=deploys 20261223T1319Z-auto-b860e22" "deploys NAME: logged"
for q in 52cefb1 52cefb1a2b3c 52cefb1a2b3c4d5e6f708192a3b4c5d6e7f80910; do run "deploys $q"; has "$OUT" "steps of 20261223T0930Z-auto-52cefb1" "deploys COMMIT of ${#q} letters: the release that carries it"; done
run "deploys b860e22"; has "$OUT" "steps of 20261223T1453Z-auto-b860e22" "deploys COMMIT, with two releases of it: the newest"
run "deploys 20261123T1000Z-f7-measure"; has "$OUT" "steps of 20261123T1000Z-f7-measure" "deploys NAME: also one that does not end in a commit"
for q in 1234567 52cefb0 auto-52cefb1 measure-of-something; do run "deploys $q"; eq "$RC" 1 "deploys $q: exit 1"; has "$ERR" "no such release" "deploys $q: it says so"; eq "$OUT" "" "deploys $q: and shows nothing"; done
for q in 52c "52cefb1 b860e22" "-la" "*" "."; do run "deploys $q"; if [[ "$q" == "*" ]]; then eq "$RC" 2 "deploys $q: refused"; else eq "$RC" 64 "deploys $q: usage error"; fi; done
for q in ../status /etc/passwd deploys/../../pgpass 20261223T1319Z..b860e22; do rejected "deploys $q" path_in_argument "deploys $q"; done
rm -rf "$SNAP/deploys"; run "deploys 52cefb1"; eq "$RC" 1 "deploys COMMIT before the first snapshot: exit 1"; has "$ERR" "no such release" "deploys COMMIT before the first snapshot: it says so"
rm -f "$SNAP/disk.txt"
run "disk"; eq "$RC" 1 "a missing snapshot: exit 1"; has "$ERR" "no snapshot yet" "a missing snapshot: says so"
run "status now"; eq "$RC" 64 "status with an argument: usage error"
run "status   "; eq "$RC" 0 "trailing spaces are not an argument"
printf 'line of disk\n' > "$SNAP/disk.txt"
seq 1 5000 > "$SNAP/alerts.txt"
run "alerts"; n=$(wc -l < "$T/out"); eq "$n" 3001 "a snapshot is cut at 3000 lines (+ its header)"; eq "$RC" 0 "a cut snapshot is not a failure"

# ---- 3. logs
mk_line() { printf '%s %s\n' "$(date -u -d "@$((NOW - $1))" +%Y-%m-%dT%H:%M:%S.123456789Z)" "$2"; }
{ mk_line 100000 "ancient line"; mk_line 7200 "two hours ago ERROR old"; mk_line 3000 "50 minutes ago ERROR a.c"; mk_line 2900 "50 minutes ago abc fine"; mk_line 600 "ten minutes ago ok"; mk_line 60 "a minute ago ERROR last"; } > "$SNAP/logs/api.log"
for s in postgres worker web caddy access kit; do mk_line 60 "$s says hello" > "$SNAP/logs/$s.log"; done
run "logs api"
eq "$RC" 0 "logs api: exit 0"; has "$OUT" "last" "logs: the newest line"; has "$OUT" "50 minutes ago" "logs: the default is 60 minutes"; lacks "$OUT" "two hours ago" "logs: older than the default is left out"
run "logs api --since 3h"; has "$OUT" "two hours ago" "logs --since 3h reaches back"; lacks "$OUT" "ancient" "logs --since 3h leaves out the older"
run "logs api --since 2d"; has "$OUT" "ancient" "logs --since 2d reaches the ancient line"
run "logs api --since 90m --lines 2"; n=$(grep -c ' ' "$T/out"); eq "$(grep -c 'minute' "$T/out")" 2 "logs --lines 2 keeps the last two lines"
run "logs api --grep ERROR"; has "$OUT" "ERROR a.c" "logs --grep: a match"; lacks "$OUT" "abc fine" "logs --grep: only the matches"
run "logs api --grep a.c"; has "$OUT" "ERROR a.c" "logs --grep is a fixed string: a.c matches a.c"; lacks "$OUT" "abc fine" "logs --grep is a fixed string: a.c does not match abc"
run "logs api --since 3h --grep nonsense"; eq "$RC" 0 "logs --grep with no match: exit 0"
for s in postgres worker web caddy access; do run "logs $s"; has "$OUT" "$s says hello" "logs $s works"; done
usage_err "logs" "logs without a service"
usage_err "logs apii" "logs with a service that does not exist"
usage_err "logs api --since 3hours" "logs --since 3hours"
usage_err "logs api --since 1m" "logs --since 1m (below 5 minutes)"
usage_err "logs api --since 3d" "logs --since 3d (above 48 hours)"
usage_err "logs api --since 0m" "logs --since 0m"
usage_err "logs api --lines 0" "logs --lines 0"
usage_err "logs api --lines 5000" "logs --lines 5000"
usage_err "logs api --lines x" "logs --lines x"
usage_err "logs api --follow" "logs --follow"
usage_err "logs api --grep two words" "logs --grep with two words"
usage_err "logs api --grep" "logs --grep without a value"
run "logs kit"; eq "$RC" 0 "logs kit: exit 0"; has "$OUT" "kit says hello" "logs kit: what the units of the kit wrote"
rm -f "$SNAP/logs/web.log"; run "logs web"; eq "$RC" 1 "logs of a service with no snapshot yet: exit 1"

# ---- 4. everything else is refused, logged, and not run
for c in "ls" "ls -la /" "bash" "sh -c id" "cat /etc/passwd" "sudo -n true" "docker ps" "scp -t /tmp" "/usr/lib/openssh/sftp-server" "internal-sftp" \
         "rsync --server -logDtpr . /tmp" "git-upload-pack /srv" "STATUS" "Status" "python3 -c 1" "env" "id" "whoami" "su -" "nc -l 1234"; do
  rejected "$c" unknown_command "'$c'"
done
for c in 'status; touch PWNED' 'status && touch PWNED' 'status || touch PWNED' 'status | tee PWNED' 'status $(touch PWNED)' 'status `touch PWNED`' 'status > PWNED' \
         'status < /etc/passwd' 'logs api --since 1h; touch PWNED' 'logs ../../etc/passwd' 'logs api --grep "a b"' "logs api --grep 'x'" 'logs api --grep $HOME' \
         'logs api --grep *' 'logs api --grep a|b' 'inbox list' 'inbox put x.tar $(touch PWNED)' 'schema core.x; drop' 'help; touch PWNED' 'status &' 'status #'; do
  rejected "${c//PWNED/$T/PWNED}" any "'${c:0:40}'"
  [[ ! -e "$T/PWNED" ]] && ok "'${c:0:40}': nothing was executed" || { no "'${c:0:40}': something was executed"; rm -f "$T/PWNED"; }
done
rejected "logs ../../etc/passwd" path_in_argument "a path as the service of logs"
rejected "logs /etc/passwd" path_in_argument "an absolute path as the service of logs"
usage_err "schema core.x -- y" "schema with garbage after the name"
rejected $'status\ntouch '"$T/PWNED" control_characters "a newline in the command"
rejected $'status\ttouch' control_characters "a tab in the command"
rejected $'status\rtouch' control_characters "a carriage return in the command"
rejected $'db select 1\x01' control_characters "a control character in a statement"
rejected "status $(printf 'a%.0s' $(seq 1 4500))" too_long "a command of 4500 characters"
[[ ! -e "$T/PWNED" ]] && ok "no injected command ran in any of the above" || no "an injected command ran"

# ---- 5. db: one read-only statement, as one argument of -c
touch "$T/pgpass"
run 'db "select 1"'
eq "$RC" 0 "db: exit 0"; has "$OUT" "fake-psql-ok" "db: the output of psql"
has "$JOURNAL" "ALLOWED verb=db" "db: logged as allowed (with the statement)"; has "$JOURNAL" "sql=select 1" "db: the statement is in the journal"
argv=$(< "$T/psql.argv")
has "$argv" $'-c\nselect 1' "db: the statement is the single argument after -c"
n=$(grep -cx 'select 1' "$T/psql.argv"); eq "$n" 1 "db: the statement appears once, as one argument"
has "$argv" "-X" "db: psql does not read any rc file"; has "$argv" "-w" "db: psql never asks for a password"
has "$argv" $'-U\npredigol_readonly' "db: as predigol_readonly"; has "$argv" $'-h\n/run/predigol-diag' "db: through the account's own socket"; has "$argv" $'-d\nfbi' "db: on the database fbi"
has "$argv" "ON_ERROR_STOP=1" "db: stops at the first error"
penv=$(< "$T/psql.env")
has "$penv" "PGOPTIONS=-c default_transaction_read_only=on -c statement_timeout=10000" "db: read-only session and a 10 s statement timeout in PGOPTIONS"
has "$penv" "PGPASSFILE=$T/pgpass" "db: the password comes from the login file"
lacks "$penv" "PGPASSWORD" "db: no password in the environment"
extra=$(sed 's/=.*//' "$T/psql.env" | grep -vxE 'PATH|HOME|LC_ALL|PGPASSFILE|PGCONNECT_TIMEOUT|PGAPPNAME|PGOPTIONS|PWD|SHLVL|_|OLDPWD' || true)
eq "$extra" "" "db: psql runs with a cleaned environment (only PATH, HOME, LC_ALL and four PG variables)"
has "$penv" "PGAPPNAME=predigol-diag" "db: its sessions are named predigol-diag (pg_stat_activity, the logs)"
for q in "db select 1" "db 'select 1'" 'db "SELECT 1"' 'db   select 1  ' 'db "select 1;"' 'db "select 1 ;  "' 'db with x as (select 1) select * from x' 'db show server_version' \
         'db explain select 1' 'db values (1)' "db select 'Atlético ñ'" 'db select count(*) from core.fixtures where a = 1' 'db select(1)' 'db SeLeCt 1'; do
  run "$q"; eq "$RC" 0 "db accepted: ${q:0:50}"
done
run 'db "select 1;"'; eq "$(grep -c 'select 1' "$T/psql.argv")" 1 "db: a trailing ; is taken off"; has "$(< "$T/psql.argv")" $'-c\nselect 1' "db: the statement without it"
for q in 'db delete from core.fixtures' 'db update core.fixtures set a = 1' 'db insert into x values (1)' 'db create table x (a int)' 'db drop table x' 'db alter role predigol_readonly superuser' \
         'db set role postgres' 'db reset all' 'db begin' 'db commit' 'db call f()' "db do 'begin end'" "db copy (select 1) to program 'id'" 'db copy x to stdout' 'db truncate x' 'db grant all on x to y' \
         'db vacuum' 'db listen x' 'db notify x' 'db lock table x' 'db prepare p as select 1' 'db execute p' 'db fetch all' 'db declare c cursor for select 1' 'db load x' 'db discard all' \
         'db select 1; select 2' 'db "select 1; drop table x"' 'db select 1 ; delete from x' 'db select 1;;' 'db ;select 1' 'db -- select 1' 'db /* x */ select 1' 'db (select 1)' 'db *' 'db 1'; do
  rejected "$q" "$(case "$q" in *';'*) echo sql_several_statements ;; *) echo sql_not_a_read ;; esac)" "db refused: ${q:0:50}"
done
for q in 'db "\dt"' 'db \dt' 'db "select 1 \gexec"' 'db \! id' 'db "select \x"' 'db \copy x to program y'; do rejected "$q" sql_backslash "db refused (backslash): ${q:0:40}"; done
rejected "db select $(printf 'a%.0s' $(seq 1 4100))" sql_too_long "a statement of 4100 characters"
usage_err "db" "db without a statement"
usage_err 'db ""' "db with an empty statement"
usage_err 'db ;' "db with only a semicolon"
# the statement in a file, on stdin: the same rules, and nothing that was cut or that is not text
q=$T/question.sql
printf -- '-- how many; by day\n\n  -- and by league\nselect day, count(*)\n\tfrom core.fixtures -- the matches\n where league = 39\n group by 1;\n' > "$q"
run db "$q"
eq "$RC" 0 "db < file: exit 0"; has "$OUT" "fake-psql-ok" "db < file: the output of psql"
has "$(< "$T/psql.argv")" $'-c\nselect day, count(*)\n\tfrom core.fixtures -- the matches\n where league = 39\n group by 1' "db < file: every line reaches psql, as one argument, without the comment it began with nor its last ;"
eq "$(tail -n 1 "$T/psql.argv")" " group by 1" "db < file: and nothing after it"
has "$JOURNAL" "sql=select day, count(*)  from core.fixtures -- the matches  where league = 39" "db < file: the journal has it on one line"; eq "$(wc -l < "$T/journal")" 1 "db < file: and only one"
printf '\xef\xbb\xbfselect 1,\r\n 2\r\n' > "$q"; run db "$q"
eq "$RC" 0 "db < file as Windows writes it (a mark at the start, two characters for each end of line): exit 0"; has "$(< "$T/psql.argv")" $'-c\nselect 1,\n 2' "db < file as Windows writes it: psql gets neither"
printf 'select 2' > "$q"; run 'db select 1' "$q"; has "$(< "$T/psql.argv")" $'-c\nselect 1' "db with a statement in the command and another on stdin: the one of the command"; lacks "$(< "$T/psql.argv")" "select 2" "db: and the other is not even read"
for q1 in $'select 1;\nselect 2' $'select 1;\ndrop table x;' $'-- one\n; select 1'; do printf '%s\n' "$q1" > "$q"; rejected db sql_several_statements "db < file, two statements: ${q1//$'\n'/ }" "$q"; done
for q1 in $'delete\nfrom core.fixtures' $'-- select\ndelete from x' $'/* x */\nselect 1' '-- select 1' $'begin\n'; do printf '%s\n' "$q1" > "$q"; rejected db sql_not_a_read "db < file, not a read: ${q1//$'\n'/ }" "$q"; done
has "$JOURNAL" "cmd=db begin" "db < file refused: the journal has what it said"
for q1 in $'select 1\n\\gexec' $'\\! id' $'select 1\n\\copy x to program y'; do printf '%s\n' "$q1" > "$q"; rejected db sql_backslash "db < file, an order of psql: ${q1//$'\n'/ }" "$q"; done
{ printf 'select a from x where b = 1'; printf ' %.0s' $(seq 1 3990); printf '\n and c = 2\n'; } > "$q"; rejected db sql_too_long "db < file, over 4000 characters" "$q"
eq "$([[ -e "$T/psql.argv" ]] && echo asked)" "" "db < file, over 4000 characters: its beginning is not asked either"
printf 'select 1' | iconv -t UTF-16 > "$q"; usage_err db "db < file in UTF-16" "$q"; has "$ERR" "in UTF-8" "db < file in UTF-16: it says what is wrong"
printf 'select 1\0' > "$q"; usage_err db "db < file with a zero" "$q"
printf 'select 1\x1b[2J' > "$q"; usage_err db "db < file with an order for the terminal" "$q"
printf ' \n\t\n' > "$q"; usage_err db "db < file, empty" "$q"
sed 's/^SQL_SECS=.*/SQL_SECS=1/' "$T/diag-shell" > "$T/diag-shell.slow"; chmod +x "$T/diag-shell.slow"; rm -f "$T/psql.argv"; RC=0
{ printf 'select 1'; sleep 3; printf ' where false'; } | SSH_ORIGINAL_COMMAND=db SSH_CONNECTION="10.73.64.2 1 10.73.64.1 22" "$T/diag-shell.slow" > "$T/out" 2> "$T/err" || RC=$?
eq "$RC" 64 "db < half a file: usage error"; has "$(< "$T/err")" "did not finish arriving" "db < half a file: it says so"; eq "$([[ -e "$T/psql.argv" ]] && echo asked)" "" "db < half a file: the half that came is not asked"
if [[ -n $(find "$T/tmp" -mindepth 1 -print -quit) ]]; then no "db < file: temporary files are left behind"; else ok "db < file: no temporary file is left behind"; fi

touch "$T/psql.fail"; run 'db "select * from auth.users"'
eq "$RC" 1 "db: psql's failure is the exit status"; has "$OUT" "permission denied for table users" "db: and its error text is shown (so a denied table is visible)"; rm -f "$T/psql.fail"
echo 5000 > "$T/psql.lines"; run 'db "select 1"'
n=$(wc -l < "$T/out"); eq "$n" 3001 "db: 5000 lines of output are cut at 3000 (+ the notice)"; has "$OUT" "output cut" "db: the cut is announced"; rm -f "$T/psql.lines"
if [[ -n $(find "$T/tmp" -mindepth 1 -print -quit) ]]; then no "db: temporary files are left behind"; else ok "db: no temporary file is left behind"; fi

# ---- 5b. what the database says reaches the account only after the sanitizer has passed it - and not at all without it
printf 'id|email|ip\n1|maria.lopez@example.com|8.8.8.8\n2|10.0.0.5|password=hunter2secret\n3|AKIAIOSFODNN7EXAMPLE|fine\n4|%s|x\n(4 rows)\n' "$(printf '0123456789abcdef%.0s' 1 2 3 4)" > "$T/psql.text"
run 'db "select * from x"'
eq "$RC" 0 "db sanitized: exit 0"
lacks "$OUT" "maria.lopez@example.com" "db sanitized: an e-mail address is not shown"; has "$OUT" "<email>" "db sanitized: it is replaced by <email>"
lacks "$OUT" "8.8.8.8" "db sanitized: a public address is not shown"; has "$OUT" "|ip-" "db sanitized: it is replaced by a keyed word"
has "$OUT" "10.0.0.5" "db sanitized: a private address stays (docker's, the tunnel's)"
lacks "$OUT" "hunter2secret" "db sanitized: a password is not shown"; has "$OUT" "password=<masked>" "db sanitized: it is masked, and the column still reads"
lacks "$OUT" "AKIAIOSFODNN7EXAMPLE" "db sanitized: an access key is not shown"
lacks "$OUT" "0123456789abcdef0123456789abcdef" "db sanitized: a 64-character hash is not shown"
eq "$(wc -l < "$T/out")" 6 "db sanitized: one line out for every line in"
has "$OUT" "(4 rows)" "db sanitized: and what is harmless stays"
eq "$(wc -l < "$T/sanitize.calls")" 1 "db sanitized: the sanitizer ran once"
printf 'ERROR:  duplicate key value violates unique constraint "u"\nDETAIL:  Key (email)=(maria.lopez@example.com) already exists.\n' > "$T/psql.errtext"
run 'db "select 1"'
eq "$RC" 1 "db error text: psql's failure is still the exit status"
has "$OUT" "duplicate key value" "db error text: the error is shown"
lacks "$OUT" "maria.lopez@example.com" "db error text: but not the e-mail address in its DETAIL"; has "$OUT" "Key (email)=(<email>)" "db error text: that one is masked"
rm -f "$T/psql.errtext" "$T/psql.text"
printf 'maria.lopez@example.com\n' > "$T/psql.text"; touch "$T/sanitize.fail"
run 'db "select 1"'
eq "$RC" 1 "db with a sanitizer that fails: exit 1"
has "$ERR" "the sanitizer failed" "db with a sanitizer that fails: says so"
eq "$OUT" "" "db with a sanitizer that fails: nothing of the output is shown"
has "$JOURNAL" "ERROR verb=" "db with a sanitizer that fails: the journal has it"
if [[ -n $(find "$T/tmp" -mindepth 1 -print -quit) ]]; then no "db with a sanitizer that fails: temporary files are left behind"; else ok "db with a sanitizer that fails: no temporary file is left behind"; fi
rm -f "$T/sanitize.fail"
chmod -x "$T/bin/sanitize"
run 'db "select 1"'
eq "$RC" 1 "db without an executable sanitizer: exit 1"
has "$ERR" "the sanitizer is not installed" "db without the sanitizer: says so"
eq "$OUT" "" "db without the sanitizer: nothing is shown"
[[ ! -e "$T/psql.argv" ]] && ok "db without the sanitizer: psql is never started" || no "psql was started without a sanitizer"
run "schema"; eq "$RC" 1 "schema without the sanitizer: exit 1"; eq "$OUT" "" "schema without the sanitizer: nothing is shown"; [[ ! -e "$T/psql.argv" ]] && ok "schema without the sanitizer: psql is never started" || no "psql was started without a sanitizer"
chmod +x "$T/bin/sanitize"
rm -f "$T/psql.text" "$T/sanitize.calls"
rm -f "$T/pgpass"; run 'db "select 1"'; eq "$RC" 1 "db without the login file: exit 1"; has "$ERR" "login file is not there" "db without the login file: says so"; [[ ! -e "$T/psql.argv" ]] && ok "db without the login file: psql is never started" || no "psql was started"
printf '127.0.0.1:5432:fbi:predigol_readonly:not-a-real-password\n' > "$T/pgpass"; chmod 600 "$T/pgpass"

# ---- 6. schema
run "schema"; eq "$RC" 0 "schema: exit 0"; has "$(< "$T/psql.argv")" "information_schema.tables" "schema: lists the readable tables"
eq "$(wc -l < "$T/sanitize.calls")" 1 "schema: its output goes through the sanitizer too, once"; has "$OUT" "fake-psql-ok" "schema: and what is harmless is shown"
run "schema core.fixtures"; eq "$RC" 0 "schema core.fixtures: exit 0"; has "$(< "$T/psql.argv")" "table_schema = 'core' AND table_name = 'fixtures'" "schema TABLE: the columns of that table"
usage_err "schema Core.fixtures" "schema with an upper-case name"
usage_err "schema core" "schema with only a schema"
usage_err "schema a.b.c" "schema with three parts"
usage_err "schema 1a.b" "schema with a name that starts with a digit"
rejected "schema core.x'" metacharacters "schema with a quote"

# ---- 6b. measure: the words and the folder go to bin/diag-measure, which has its own suite (tests/unit/test_diag_measure.py); here, that they get there as they came
cat > "$T/bin/measure" <<EOF
#!/usr/bin/env bash
: > "$T/measure.argv"; for a in "\$@"; do printf '%s\n' "\$a" >> "$T/measure.argv"; done
env > "$T/measure.env"; cat > "$T/measure.stdin"
echo "the result"; echo "measure: a note" >&2; exit "\$(cat "$T/measure.rc" 2> /dev/null || echo 0)"
EOF
chmod +x "$T/bin/measure"; head -c 100000 /dev/urandom > "$T/folder"
run "measure run --minutes 90 - x.py 2026-12-23 a=b,c" "$T/folder"
eq "$RC" 0 "measure: exit 0"; eq "$OUT" "the result" "measure: the result on stdout"; eq "$ERR" "measure: a note" "measure: its note on stderr"
eq "$(tr '\n' '|' < "$T/measure.argv")" "ask|run|--minutes|90|-|x.py|2026-12-23|a=b,c|" "measure: each word is an argument of its own"
cmp -s "$T/folder" "$T/measure.stdin" && ok "measure: the folder arrives byte for byte" || no "measure: the folder changed on its way"
eq "$(cut -d= -f1 "$T/measure.env" | grep -vxE 'PWD|SHLVL|_' | sort | tr '\n' ' ')" "LC_ALL PATH " "measure: it is given an empty environment"
has "$JOURNAL" "ALLOWED verb=measure run --minutes 90 - x.py 2026-12-23 a=b,c" "measure: the journal says what was asked"
for rc in 1 64; do echo "$rc" > "$T/measure.rc"; run "measure ps"; eq "$RC" "$rc" "measure: its exit $rc is the answer's"; done; rm -f "$T/measure.rc"
rm -f "$T/measure.argv"
usage_err "measure" "measure without a word"
for c in 'measure run - x.py; id' 'measure run - $(id)' 'measure put `id`' 'measure run - x.py | sh' "measure run - 'x.py'" 'measure out *' 'measure run - x.py > /tmp/x' 'measure run - x.py & id'; do rejected "$c" metacharacters "measure: ${c#measure }"; done
[[ ! -e "$T/measure.argv" ]] && ok "measure: none of those reached the program" || no "measure: a refused question reached the program: $(tr '\n' '|' < "$T/measure.argv")"
mv "$T/bin/measure" "$T/bin/measure.off"; run "measure ps"; eq "$RC" 1 "measure where it is not installed: exit 1"; has "$ERR" "not installed" "measure where it is not installed: says so"; mv "$T/bin/measure.off" "$T/bin/measure"

# ---- 7. a question with a huge answer: neither the memory of the server nor its disk
has "$(sed -n '/^# --- constants/,/^# --- end of the constants/p' "$SRC/predigol-diag-shell")" "MAX_FILE_KB=1024" "the answer waits in at most 1 MiB of disk"
run 'db "select 1"'; has "$(< "$T/psql.argv")" $'-v\nFETCH_COUNT=1000' "db: the rows come a thousand at a time, not all at once"
cp "$T/bin/psql" "$T/bin/psql.keep"
cat > "$T/bin/psql" <<EOF2
#!/usr/bin/env bash
ulimit -f > "$T/limits"; ulimit -v >> "$T/limits"
exec yes "a row of a very long table"
EOF2
run 'db "select * from market.odds_quotes"'
eq "$RC" 0 "db with an endless answer: it ends, and it is not an error"
has "$OUT" "output cut" "db with an endless answer: it says that it is cut"
[[ ${#OUT} -le 263000 ]] && ok "db with an endless answer: ${#OUT} characters came out" || no "db with an endless answer: ${#OUT} characters came out"
eq "$(tr '\n' ' ' < "$T/limits")" "1024 786432 " "db: psql runs with a limit of disk and one of memory"
if [[ -n $(find "$T/tmp" -maxdepth 1 -type f -print -quit) ]]; then no "db with an endless answer: a file is left behind"; else ok "db with an endless answer: no file is left behind"; fi
mv "$T/bin/psql.keep" "$T/bin/psql"

# ---- 8. the environment is not a way in
mkdir -p "$T/evil"; printf '#!/bin/sh\ntouch %s/EVIL_RAN\nexec /usr/bin/%s "$@"\n' "$T" date > "$T/evil/date"; chmod +x "$T/evil/date"
for f in grep awk head tail tar stat cut; do printf '#!/bin/sh\ntouch %s/EVIL_RAN\nexec /usr/bin/%s "$@"\n' "$T" "$f" > "$T/evil/$f"; chmod +x "$T/evil/$f"; done
: > "$T/journal"
PATH="$T/evil:$PATH" PGOPTIONS="-c role=postgres" PGPASSWORD=x PGSERVICE=evil SSH_ORIGINAL_COMMAND="logs api --since 90m --grep ERROR" \
  SSH_CONNECTION="10.73.64.2 1 10.73.64.1 22" "$T/diag-shell" > "$T/out" 2> "$T/err"
[[ ! -e "$T/EVIL_RAN" ]] && ok "a hostile PATH does not run the caller's programs" || no "a program from the caller's PATH ran"
SSH_ORIGINAL_COMMAND='db "select 1"' SSH_CONNECTION="10.73.64.2 1 10.73.64.1 22" PGOPTIONS="-c role=postgres" PGPASSWORD=x PGSERVICE=evil PGSSLMODE=disable "$T/diag-shell" > "$T/out" 2> "$T/err"
penv=$(< "$T/psql.env"); lacks "$penv" "role=postgres" "a PGOPTIONS from outside never reaches psql"; lacks "$penv" "PGSERVICE" "a PGSERVICE from outside never reaches psql"; lacks "$penv" "PGSSLMODE" "a PGSSLMODE from outside never reaches psql"
SSH_ORIGINAL_COMMAND='db "select 1"' SSH_CONNECTION="10.73.64.2 1 10.73.64.1 22" PYTHONPATH="$T/evil" PYTHONSTARTUP="$T/evil/x.py" PREDIGOL_DIAG_SALT_FILE="$T/evil/salt" "$T/diag-shell" > "$T/out" 2> "$T/err"
senv=$(< "$T/sanitize.env"); lacks "$senv" "PYTHON" "a PYTHONPATH or PYTHONSTARTUP from outside never reaches the sanitizer"; lacks "$senv" "PREDIGOL_DIAG_SALT_FILE" "a salt file from outside never reaches the sanitizer"
extra=$(sed 's/=.*//' "$T/sanitize.env" | grep -vxE 'PATH|LC_ALL|PWD|SHLVL|_|OLDPWD' || true)
eq "$extra" "" "the sanitizer runs with a cleaned environment (only PATH and LC_ALL)"

# ---- 9. the journal
run "rm -rf /"
has "$JOURNAL" "-t predigol-diag-shell" "the journal line carries its tag"
has "$JOURNAL" "-p authpriv.warning" "a refusal is a warning of the authpriv facility"
has "$JOURNAL" "from=10.73.64.2" "the journal line carries the address sshd saw (SSH_CONNECTION)"
has "$JOURNAL" "cmd=rm -rf /" "the journal line carries the command, cut"
run "$(printf 'x%.0s' $(seq 1 300))"; n=${#JOURNAL}; [[ $n -lt 400 ]] && ok "a long refused command is cut in the journal ($n characters)" || no "the journal line is $n characters"
: > "$T/journal"; RC=0; SSH_ORIGINAL_COMMAND="rm -rf /" SSH_CONNECTION="not an address; touch $T/PWNED" "$T/diag-shell" > /dev/null 2>&1 || RC=$?
has "$(< "$T/journal")" "from=-" "an address that is not an address is written as '-'"; [[ ! -e "$T/PWNED" ]] && ok "and it is not executed" || no "SSH_CONNECTION was executed"
RC=0; SSH_ORIGINAL_COMMAND="status" "$T/diag-shell" > /dev/null 2>&1 || RC=$?; eq "$RC" 0 "without SSH_CONNECTION (a local test) it still works"
echo; echo "RESULT: $PASS ok, $FAIL failed"; exit $(( FAIL > 0 ))
