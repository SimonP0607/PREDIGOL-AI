#!/usr/bin/env bash
# The diagnostic account of the server, predigol-diag (SEG-025; S4, pieces P4 and P5): it looks, and can change nothing. Run as root, on the server.
#
#   predigolctl diag on [KEY.pub]    make it, or put it back as it must be; with a file, that public key becomes the one that opens it. Safe to run again: after a
#                                    release that changes a program of the account (predigol-diag-shell, diag-sanitize, diag-measure), this is what puts the new copies in place
#   predigolctl diag off             close it now: its key, its database login, its open sessions and its measurements. Nothing else is deleted, `on` opens it again
#   predigolctl diag rotate          a new password for its database login (nobody ever types it: only the account's own file has it)
#   predigolctl diag status          what there is; changes nothing
#   predigolctl diag verify          PASS / FAIL, one line per promise, tried as the account itself; never prints a row of data
#
# WHAT IT IS. A user without sudo, without the docker group and without a password, whose only key can run one program, bin/predigol-diag-shell: the sanitized
# snapshots that root writes every minute (bin/diag-snapshot.sh), the sanitized logs, and one read-only query at a time as the database role predigol_readonly, which
# db/grants.sql keeps away from the accounts and the readers' data. The database publishes no port: predigol-diag-pg.socket carries the query from a socket that only
# this account may open to the container. A script of its own runs in a container made for it, with that same role and no network (bin/diag-measure).
#
# WHAT IT DOES NOT TOUCH. Root signs in as before, and so do the keys of GitHub: `on` compares what sshd does with root before and after, and takes its own file away
# if there is any difference. The programs the account runs are COPIES in /usr/local/bin that belong to root: neither the account nor a deploy can change them.
# Exit 0 done, 1 failed (what was half made is said), 2 usage.
set -Eeuo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"
umask 077

WHO=predigol-diag
ROLE=predigol_readonly
DB=fbi
R="${DIAG_ROOT:-}"                      # tests: a folder in the place of /
HOME_DIR=/var/lib/predigol-diag
PGPASS="$HOME_DIR/pgpass"
SOCKET_DIR=/run/predigol-diag
KEYS=/etc/ssh/predigol-diag.keys
DROPIN=/etc/ssh/sshd_config.d/60-predigol-diag.conf
PROGRAMS=(predigol-diag-shell:predigol-diag-shell diag-sanitize:predigol-diag-sanitize diag-pg-proxy.sh:predigol-diag-pg-proxy diag-measure:predigol-diag-measure)
# in systemd/diag, not with the rest: bin/install.sh puts and starts every unit of systemd/, and these are only for a server that opens the account
UNITS=(predigol-diag-pg.socket predigol-diag-pg.service predigol-diag-snapshot.service predigol-diag-snapshot.timer predigol-diag-measure.socket predigol-diag-measure@.service)
STARTED=(predigol-diag-pg.socket predigol-diag-measure.socket predigol-diag-snapshot.timer)

usage() { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
die() { log "diag: $*"; exit 1; }
root_only() { [[ $EUID -eq 0 || -n "$R" ]] || { echo "run as root" >&2; exit 2; }; }
admin() { docker exec -i predigol-postgres psql -U postgres -d "${ADMIN_DB:-postgres}" -X -q -v ON_ERROR_STOP=1 "$@"; }   # the superuser, inside the container
role_exists() { [[ "$(admin -At -c "SELECT 1 FROM pg_roles WHERE rolname = '$ROLE'" < /dev/null)" == 1 ]]; }
measurements() { docker ps --quiet --filter label=predigol.measure "$@" < /dev/null; }   # their containers (bin/diag-measure)
sshd_of() { sshd -T -C "user=$1,host=localhost,addr=192.0.2.1" 2> /dev/null | sort; }   # what sshd does with that user

# --- its key ------------------------------------------------------------------------------------------------------------------------------------------------
KEY_LINE="" KEY_PRINT=""
read_key() {  # KEY.pub: looked at before anything is made
  local line print mine
  [[ -r "$1" ]] || die "$1 cannot be read"
  [[ "$(grep -cvE '^[[:space:]]*(#|$)' "$1")" == 1 ]] || die "$1 must hold exactly one public key"
  line="$(grep -vE '^[[:space:]]*(#|$)' "$1" | tr -d '\r')"
  [[ "$line" =~ ^(ssh-ed25519|sk-ssh-ed25519@openssh.com)[[:space:]]+[A-Za-z0-9+/=]+([[:space:]]+[A-Za-z0-9@._-]+)?$ ]] \
    || die "$1 is not an ed25519 PUBLIC key on one line without options (the private one never leaves the computer that made it)"
  print="$(ssh-keygen -lf /dev/stdin <<< "$line" 2> /dev/null | awk '{ print $2 }')"
  [[ -n "$print" ]] || die "ssh-keygen does not read $1"
  while IFS= read -r mine; do
    [[ "$(ssh-keygen -lf /dev/stdin <<< "$mine" 2> /dev/null | awk '{ print $2 }')" != "$print" ]] || die "that key already opens root: this account needs one of its own"
  done < <(grep -hvE '^[[:space:]]*(#|$)' "$R/root/.ssh/authorized_keys" 2> /dev/null || true)
  KEY_LINE="$line" KEY_PRINT="$print"
}
put_key() {
  printf 'restrict,command="/usr/local/bin/predigol-diag-shell" %s\n' "$KEY_LINE" > "$R$KEYS.new"
  chmod 0644 "$R$KEYS.new"; mv -f "$R$KEYS.new" "$R$KEYS"
  log "diag: the key $KEY_PRINT opens it, and only to run predigol-diag-shell"
}

# --- its way in ---------------------------------------------------------------------------------------------------------------------------------------------
put_door() {
  local before after
  before="$(sshd_of root)"
  [[ -n "$before" ]] || die "sshd -T does not answer: nothing about ssh was touched"
  cat > "$R$DROPIN.new" <<'CONF'
# The diagnostic account (SEG-025), written by `predigolctl diag on`. It says nothing about anybody else.
Match User predigol-diag
    AuthorizedKeysFile /etc/ssh/predigol-diag.keys
    AuthenticationMethods publickey
    ForceCommand /usr/local/bin/predigol-diag-shell
    PermitTTY no
    DisableForwarding yes
    PermitUserRC no
Match all
CONF
  chmod 0644 "$R$DROPIN.new"
  if cmp -s "$R$DROPIN.new" "$R$DROPIN"; then rm -f "$R$DROPIN.new"; return 0; fi
  mv -f "$R$DROPIN.new" "$R$DROPIN"
  after="$(sshd_of root)"
  if ! sshd -t 2> /dev/null || [[ "$after" != "$before" ]]; then
    rm -f "$R$DROPIN"
    die "sshd does not take the new file, or it would treat root differently: the file is gone and nothing changed"
  fi
  systemctl reload ssh
  log "diag: sshd knows the account; what it does with root is what it did"
  "$HERE/config-baseline.sh" || log "diag: the configuration baseline was not taken: predigolctl config-baseline"   # this change is not a surprise
}

# --- its database login -------------------------------------------------------------------------------------------------------------------------------------
# The SCRAM-SHA-256 verifier of the password on stdin, as PostgreSQL stores it (RFC 5802/7677): the clear text never reaches the server, nor its log.
scram_verifier() {
  python3 -I -c '
import base64, hashlib, hmac, os, sys
password = sys.stdin.read().encode()
salt, rounds = os.urandom(16), 4096
salted = hashlib.pbkdf2_hmac("sha256", password, salt, rounds)
client = hmac.new(salted, b"Client Key", "sha256").digest()
server = hmac.new(salted, b"Server Key", "sha256").digest()
b64 = lambda raw: base64.b64encode(raw).decode()
print("SCRAM-SHA-256$%d:%s$%s:%s" % (rounds, b64(salt), b64(hashlib.sha256(client).digest()), b64(server)))'
}
role_sql() {  # create(true|false) rotate(true|false) [verifier]: db/readonly-role.sql. The verifier travels in the stream, never in an argument
  {
    printf '\\set db %s\n\\set create %s\n\\set rotate %s\n' "$DB" "$1" "$2"
    [[ -z "${3:-}" ]] || printf "\\\\set pw '%s'\n" "$3"
    cat "$KIT/db/readonly-role.sql"
  } | admin 2>&1 | sed -E 's/SCRAM-SHA-256[$][^ ]*/<verifier>/g' >&2
}
put_login() {  # [rotate]
  local pw verifier create=false
  command -v psql > /dev/null || die "psql is not on the server: apt-get install postgresql-client-16"
  role_exists || create=true
  if [[ "$create" == false && -s "$R$PGPASS" && "${1:-}" != rotate ]]; then
    role_sql false false || die "PostgreSQL did not take the role's attributes"
  else
    pw="$(openssl rand -hex 24)"
    [[ "$pw" =~ ^[0-9a-f]{48}$ ]] || die "openssl did not make a password"
    verifier="$(printf '%s' "$pw" | scram_verifier)"
    if [[ "$create" == true ]]; then role_sql true false "$verifier"; else role_sql false true "$verifier"; fi || die "PostgreSQL did not take the role"
    printf '%s:5432:%s:%s:%s\n' "$SOCKET_DIR" "$DB" "$ROLE" "$pw" > "$R$PGPASS.new"
    chown "$WHO:$WHO" "$R$PGPASS.new"; chmod 0600 "$R$PGPASS.new"; mv -f "$R$PGPASS.new" "$R$PGPASS"
    log "diag: the database login $ROLE has a new password, in the account's own file"
  fi
  apply_grants || die "db/grants.sql was not applied"
}

# --- the orders ---------------------------------------------------------------------------------------------------------------------------------------------
cmd_on() {
  local pair unit
  if [[ -n "${1:-}" ]]; then read_key "$1"; elif [[ ! -s "$R$KEYS" ]]; then die "it has no key yet: predigolctl diag on KEY.pub"; fi
  for pair in "${PROGRAMS[@]}"; do install -m 0755 "$HERE/${pair%%:*}" "$R/usr/local/bin/${pair##*:}"; done
  if ! id "$WHO" > /dev/null 2>&1; then
    # /bin/sh and not nologin: sshd runs the forced command THROUGH the shell of the account
    useradd --system --user-group --no-create-home --home-dir "$HOME_DIR" --shell /bin/sh --comment "PrediGol, looks and changes nothing" "$WHO" || die "useradd failed"
    log "diag: user $WHO made"
  fi
  usermod -p '*' "$WHO"                                      # no password can ever match; a '!' would also close the key where PAM looks at it
  usermod -G '' "$WHO"                                       # and no group but its own
  install -d -m 0750 -o root -g "$WHO" "$R$HOME_DIR"
  for unit in "${UNITS[@]}"; do sed "s|/opt/predigol/backend/deploy/vps|$KIT|g" "$KIT/systemd/diag/$unit" > "$R/etc/systemd/system/$unit"; chmod 0644 "$R/etc/systemd/system/$unit"; done
  systemctl daemon-reload
  put_login
  systemctl enable --now "${STARTED[@]}" > /dev/null 2>&1 || die "a socket or the timer did not start (systemctl status ${STARTED[*]})"
  PREDIGOL_DIAG_DIR="$R$HOME_DIR" "$HERE/diag-snapshot.sh" --full > /dev/null 2>&1 || log "diag: the first snapshots were not written (the timer tries again in a minute)"
  [[ -z "$KEY_LINE" ]] || put_key
  put_door
  log "diag: open. Next: predigolctl diag verify"
}

cmd_off() {
  if [[ -s "$R$KEYS" ]]; then mv -f "$R$KEYS" "$R$KEYS.off"; log "diag: its key opens nothing now (kept in $KEYS.off)"; fi
  role_exists && admin -c "ALTER ROLE $ROLE NOLOGIN" < /dev/null && ADMIN_DB="$DB" admin -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = '$ROLE'" < /dev/null > /dev/null
  systemctl disable --now "${STARTED[@]}" > /dev/null 2>&1 || true
  systemctl stop predigol-diag-pg.service 'predigol-diag-measure@*.service' > /dev/null 2>&1 || true
  measurements --all | xargs -r docker rm --force > /dev/null 2>&1 || true
  pkill -KILL -u "$WHO" 2> /dev/null || true
  log "diag: closed. predigolctl diag on KEY.pub opens it again"
}

cmd_status() {
  if id "$WHO" > /dev/null 2>&1; then log "user: $(id "$WHO")"; else log "user: does not exist"; fi
  if [[ -s "$R$KEYS" ]]; then log "key: $(ssh-keygen -lf "$R$KEYS" 2> /dev/null | awk '{ print $2, $3 }')"; else log "key: none, nobody can come in"; fi
  if role_exists; then log "database login: $(admin -At -c "SELECT CASE WHEN rolcanlogin THEN 'open' ELSE 'closed' END FROM pg_roles WHERE rolname = '$ROLE'" < /dev/null)"; else log "database login: does not exist"; fi
  local last
  last="$(stat -c %Y "$R$HOME_DIR/snapshots/status.txt" 2> /dev/null || true)"
  if [[ -n "$last" ]]; then last="the last one $(( ($(date +%s) - last) / 60 )) min ago"; else last="none yet"; fi
  log "socket: $(systemctl is-active predigol-diag-pg.socket 2> /dev/null || true); snapshots: $(systemctl is-active predigol-diag-snapshot.timer 2> /dev/null || true), $last"
  log "measurements: $(systemctl is-active predigol-diag-measure.socket 2> /dev/null || true), $(measurements | wc -l) running"
}

# What a script of the account finds where it runs: one line for each thing that is as it must be, and nothing for what is not.
PROBE='
import os, socket
import psycopg
from fbi.core.config import settings

def refused(do):
    try:
        do()
    except (OSError, psycopg.errors.InsufficientPrivilege):
        return True
    return False

def sql(text):
    with psycopg.connect(settings.database.psycopg_url, autocommit=True) as db:
        db.execute("SET default_transaction_read_only = off")
        return db.execute(text).fetchone()

status = dict(line.split(":", 1) for line in open("/proc/self/status").read().splitlines())
secret = {k: v for k, v in os.environ.items() if k.startswith(("FBI_", "EXA_", "POSTGRES", "PREDIGOL")) and any(w in k for w in ("KEY", "TOKEN", "SECRET", "PASS"))}
found = {
    "it reads the database": sql("SELECT count(*) FROM core.teams") is not None,
    "it has no network": os.listdir("/sys/class/net") == ["lo"] and refused(lambda: socket.create_connection(("1.1.1.1", 443), 3)),
    "it cannot read the accounts": refused(lambda: sql("SELECT count(*) FROM auth.users")),
    "it cannot write in the database": refused(lambda: sql("UPDATE core.teams SET name = name WHERE false RETURNING 1")),
    "it writes on no disk": all(refused(lambda p=p: open(p, "w")) for p in ("/app/x", "/prev/x", "/run/x")) and refused(lambda: open("/folder.tgz", "ab")),
    "it holds no privilege": os.getuid() != 0 and int(status["CapEff"], 16) == 0 and int(status["NoNewPrivs"]) == 1,
    "it sees no key of the server": bool(secret) and set(secret.values()) == {"not-here"},
    "it cannot reach Docker": not os.path.exists("/var/run/docker.sock"),
}
for what, good in found.items():
    if good:
        print(what)
'

# Every promise, tried as the account: what it may do works, what it may not is refused. The database is asked through the account's own socket and file.
cmd_verify() {
  local fails=0 out pair unit folder promise
  pass() { printf 'PASS  %s\n' "$1"; }
  fail() { printf 'FAIL  %s\n' "$1"; fails=$((fails + 1)); }
  check() { if eval "$2"; then pass "$1"; else fail "$1"; fi; }
  shell_says() { runuser -u "$WHO" -- env -i SSH_ORIGINAL_COMMAND="$1" SSH_CONNECTION="192.0.2.1 1 192.0.2.2 22" /usr/local/bin/predigol-diag-shell 2>&1; }
  allowed() { out="$(shell_says "$2")" && pass "$1" || fail "$1 (${out:0:120})"; }
  refused() { local rc=0; out="$(shell_says "$2")" || rc=$?; if [[ $rc == 2 ]]; then pass "$1"; else fail "$1 (exit $rc)"; fi; }
  direct() { runuser -u "$WHO" -- env -i PATH=/usr/bin:/bin PGPASSFILE="$PGPASS" PGCONNECT_TIMEOUT=5 psql -X -q -At -h "$SOCKET_DIR" -U "$ROLE" -d "$DB" -w "$@" < /dev/null 2>&1; }
  denied() {  # for lack of a PRIVILEGE: the read-only default of its sessions is turned off first, so that it is not what refuses
    out="$(direct -c "SET default_transaction_read_only = off" -c "$2" || true)"
    if [[ "$out" == *"permission denied"* ]]; then pass "$1"; else fail "$1 (${out:0:120})"; fi
  }
  check "it belongs to no group but its own" '[[ "$(id -nG "$WHO" 2> /dev/null)" == "$WHO" ]]'
  check "it has no sudo" '! sudo -n -l -U "$WHO" 2> /dev/null | grep -q "may run"'
  check "it cannot read the settings of the server" '! runuser -u "$WHO" -- cat /etc/predigol/predigol.env > /dev/null 2>&1'
  check "it cannot reach Docker" '! runuser -u "$WHO" -- test -w /var/run/docker.sock'
  check "it cannot change the programs it runs, nor its key, nor its folder" '! runuser -u "$WHO" -- sh -c "test -w /usr/local/bin/predigol-diag-shell -o -w /usr/local/bin/predigol-diag-sanitize -o -w $KEYS -o -w $HOME_DIR -o -w $HOME_DIR/snapshots"'
  for pair in "${PROGRAMS[@]}"; do check "/usr/local/bin/${pair##*:} is the one of this release" 'cmp -s "$HERE/${pair%%:*}" "/usr/local/bin/${pair##*:}"'; done
  for unit in "${STARTED[@]}"; do check "$unit is running" 'systemctl is-active --quiet "$unit"'; done
  check "what it reads of the server is from the last five minutes" '(( $(date +%s) - $(stat -c %Y "$R$HOME_DIR/snapshots/status.txt" 2> /dev/null || echo 0) < 300 ))'
  out="$(sshd_of "$WHO")"
  check "sshd runs one program for it" 'grep -qxF "forcecommand /usr/local/bin/predigol-diag-shell" <<< "$out"'
  check "sshd gives it no terminal and forwards nothing" 'grep -qx "permittty no" <<< "$out" && grep -qx "disableforwarding yes" <<< "$out"'
  check "sshd forces nothing on root" 'grep -qx "forcecommand none" <<< "$(sshd_of root)"'
  allowed "it says how the server is" status
  allowed "it shows a log" "logs api --lines 5"
  allowed "it asks the database" 'db "SELECT count(*) FROM core.teams"'
  allowed "it lists what it can read" schema
  refused "no shell" bash
  refused "no order it does not know" "cat /etc/passwd"
  refused "no second statement" 'db "SELECT 1; SELECT 2"'
  refused "no write" 'db "DELETE FROM core.teams"'
  refused "no order of psql" 'db "\\! id"'
  denied "it cannot read the accounts" "SELECT count(*) FROM auth.users"
  denied "it cannot read the sessions" "SELECT count(*) FROM auth.sessions"
  denied "it cannot read a reader's messages" "SELECT count(*) FROM customer.ticket_messages"
  denied "it cannot read a reader's picks" "SELECT count(*) FROM picks.user_picks"
  denied "it cannot read the notices" "SELECT count(*) FROM audit.notifications"
  denied "it cannot write" "UPDATE core.teams SET name = name WHERE false"
  denied "it cannot make a table" "CREATE TABLE public.zz_diag_probe (x int)"
  denied "it cannot make a temporary table" "CREATE TEMP TABLE zz_diag_probe (x int)"
  denied "it cannot become the owner" "SET ROLE fbi"
  denied "it cannot read a file of the server" "SELECT pg_read_file('/etc/passwd')"
  denied "it cannot run a program of the server" "COPY (SELECT 1) TO PROGRAM 'id'"
  folder="$(mktemp -d)"; printf '%s\n' "$PROBE" > "$folder/probe.py"
  out="$(tar -C "$folder" -cz probe.py | shell_says "measure run - probe.py" || true)"; rm -rf "$folder"
  while IFS= read -r promise; do check "a script of its own: $promise" 'grep -qxF "$promise" <<< "$out"'; done < <(sed -n 's/^    "\(it [^"]*\)": .*/\1/p' <<< "$PROBE")
  check "nothing it can read holds a secret of the server" '"$HERE/diag-sanitize" --find "$R$HOME_DIR/snapshots" > /dev/null && "$HERE/diag-sanitize" --find "$R/var/lib/predigol-diag-measure/results" > /dev/null'
  if (( fails == 0 )); then echo "RESULT: all passed"; return 0; fi
  echo "RESULT: $fails FAILED"; return 1
}

root_only
case "${1:-}" in
  on) (( $# <= 2 )) || usage; exclusive diag 8; cmd_on "${2:-}" ;;
  off) (( $# == 1 )) || usage; exclusive diag 8; cmd_off ;;
  rotate) (( $# == 1 )) || usage; exclusive diag 8; put_login rotate ;;
  status) cmd_status ;;
  verify) cmd_verify ;;
  *) usage ;;
esac
