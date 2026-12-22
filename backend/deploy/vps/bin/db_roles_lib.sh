#!/usr/bin/env bash
# What bin/rotate-db-passwords.sh and bin/db-roles.sh share: the roles that sign in with a password, how the operator reaches the database, what PostgreSQL keeps of a
# password and how to try one. Sourced after lib.sh, never run. No function here prints a password or puts one on a command line.

# Every role that signs in with a password, and its line in predigol.env (what each one may do: db/grants.sql).
# shellcheck disable=SC2034  # read by the scripts that source this file
DB_ROLES=(postgres fbi predigol_worker predigol_api predigol_messenger)
# shellcheck disable=SC2034
declare -A DB_ROLE_LINE=([postgres]=POSTGRES_ADMIN_PASSWORD [fbi]=POSTGRES_PASSWORD [predigol_worker]=POSTGRES_WORKER_PASSWORD
  [predigol_api]=POSTGRES_API_PASSWORD [predigol_messenger]=POSTGRES_MESSENGER_PASSWORD)

# The operator's way in: the socket inside the container. SQL travels on stdin, never on a command line.
super() { docker exec -i predigol-postgres psql -U postgres -d postgres -v ON_ERROR_STOP=1 -qAtX -F '|' -f -; }

# Can this role come in over the network with this password, as the application does? (Through its own name in the stack: the loopback inside the container asks nothing.)
signs_in() {  # <role> <password>
  # shellcheck disable=SC2016  # the inner shell expands them
  [[ "$(docker exec -i predigol-postgres sh -c 'IFS= read -r PGPASSWORD; export PGPASSWORD; exec psql -h postgres -U "$1" -d fbi -w -qAtX -c "SELECT 1"' _ "$1" \
    <<< "$2" 2> /dev/null)" == 1 ]]
}

# What PostgreSQL keeps of a password: its SCRAM-SHA-256 verifier (RFC 5802 and 7677). The password comes in on stdin.
verifier() {
  # shellcheck disable=SC2016  # that is Python, not the shell's $
  python3 -c '
import base64, hashlib, hmac, os, sys
password, salt, rounds = sys.stdin.readline().rstrip("\n").encode(), os.urandom(16), 4096
salted = hashlib.pbkdf2_hmac("sha256", password, salt, rounds)
client, server = (hmac.new(salted, name, hashlib.sha256).digest() for name in (b"Client Key", b"Server Key"))
b64 = lambda raw: base64.b64encode(raw).decode()
print(f"SCRAM-SHA-256${rounds}:{b64(salt)}${b64(hashlib.sha256(client).digest())}:{b64(server)}")'
}

new_password() { openssl rand -hex 24; }   # letters and digits: it goes in a URL
