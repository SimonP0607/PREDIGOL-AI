#!/usr/bin/env bash
# The server's own door, for security-alerts.sh (alert 30, ssh.login; SEG-016). Sourced after lib.sh and alerts_lib.sh.
#
# WHY. One key opens a root shell from anywhere. It has no passphrase and every session shares it until S4 replaces it: whoever copied it would come in with it from a
# network nobody had used before, and nothing told the owner. This does. It only watches: a sign-in works exactly as it did.
#
# WHAT IT TELLS. A sign-in from a network not seen before, one without a key, one with a user that is not root; and a change in the list of keys that may come in. A
# sign-in with a key whose line carries command= (the deploys and the audits of GitHub) is not looked at: it opens no shell, and GitHub's addresses change with every run.
#
# A NETWORK is the first two numbers of an IPv4 address or the first two groups of an IPv6 one: a house changes its address every few days and seldom its provider. The
# message and the state name the network, never the whole address.
#
# STATE. state/ssh-logins, one line per thing seen: "<name> <epoch it happened> <epoch until which it is told, 0 = known>". The names: a network, "llaves:<hash of the
# list>", "sin-llave" and "usuario:<name>" (these two are told every time, the others once). state/ssh-logins.at: up to when the journal has been read. The first run
# writes down what the journal has as known, and tells nothing.
SSH_KEYS="${SSH_KEYS:-/root/.ssh/authorized_keys}"
SSH_DIAG_KEYS="${SSH_DIAG_KEYS:-/etc/ssh/predigol-diag.keys}"   # the diagnostic account's (SEG-025), when there is one: it runs one program and changes nothing
SSH_TELL_SECS=3600   # how long it stays open, from the run that saw it: a sign-in that happened while the timer was stopped is told too

# The fingerprints of the keys that carry an order of their own, one per line, as sshd writes them. 1 = the file, or one of those keys, could not be read.
ssh_ordered_keys() {
  local line print
  [[ -r "$SSH_KEYS" ]] || return 1
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ "$line" != \#* && "$line" == *command=* ]] || continue
    [[ "$line" =~ (ssh-ed25519|ssh-rsa|ecdsa-sha2-[a-z0-9-]+|sk-[a-z0-9@.-]+)[[:space:]]+([A-Za-z0-9+/=]+) ]] || return 1
    print="$(base64 -d <<< "${BASH_REMATCH[2]}" 2> /dev/null | openssl dgst -sha256 -binary 2> /dev/null | base64 | tr -d '=')"
    [[ ${#print} == 43 ]] || return 1
    printf 'SHA256:%s\n' "$print"
  done < <(cat "$SSH_KEYS"; cat "$SSH_DIAG_KEYS" 2> /dev/null || true)
}

# "<epoch> <method> <user> <network> <fingerprint, or ->": one line per sign-in that sshd accepted since that moment. 1 = the journal could not be read.
# The words are looked for in their place from the start of the line: what a stranger types as a user name comes after them and cannot pass for one.
#   1797956946.450612 host sshd[123]: Accepted publickey for root from 192.0.2.7 port 50581 ssh2: ED25519 SHA256:...
ssh_accepted() {
  local out
  out="$(journalctl -u ssh -S "@$1" -o short-unix --no-pager 2> /dev/null)" || return 1
  awk '$3 ~ /^sshd(-session)?\[[0-9]+\]:$/ && $4 == "Accepted" && $6 == "for" && $8 == "from" {
         sep = index($9, ":") ? ":" : "."; split($9, part, sep)
         print int($1), $5, $7, part[1] sep part[2], ($NF ~ /^SHA256:/ ? $NF : "-") }' <<< "$out"
}

ssh_words() {  # <name> <epoch>: what the message says of it
  case "$1" in
    llaves:*) printf 'cambió la lista de llaves que pueden entrar al servidor' ;;
    sin-llave) printf 'entraron al servidor sin llave' ;;
    usuario:*) printf 'entraron al servidor con el usuario %s' "${1#usuario:}" ;;
    *:*) printf 'entraron al servidor desde una red nueva (%s::)' "$1" ;;
    *) printf 'entraron al servidor desde una red nueva (%s.x.x)' "$1" ;;
  esac
  printf ' a %s' "$(hour_co "@$2")"
}

ssh_login_check() {
  local now at since=0 seed=1 ordered rows name when method user network print until latest=0 what="" you file="$STATE/ssh-logins"
  local -A happened=() open=() order=()
  local -a names=()
  now=${ALERTS_NOW:-$(date +%s)}
  at="$(cat "$file.at" 2> /dev/null || true)"
  if [[ "$at" =~ ^[0-9]+$ && -r "$file" ]]; then seed=0; since=$(( at - 60 )); fi   # a minute of overlap: a line may reach the journal while it is being read
  if ! ordered="$(ssh_ordered_keys)" || ! rows="$(ssh_accepted "$since")"; then alerts_hold ssh.login; return 0; fi
  while read -r print; do [[ -z "$print" ]] || order[$print]=1; done <<< "$ordered"
  while read -r name when until; do
    [[ "$when" =~ ^[0-9]+$ && "$until" =~ ^[0-9]+$ ]] || continue
    happened[$name]=$when open[$name]=$until
  done < <(cat "$file" 2> /dev/null || true)
  # the list of keys goes through the same door as the sign-ins: one more line, never seen when the list changed
  rows+=$'\n'"$now - - llaves:$(cat "$SSH_KEYS" "${SSH_KEYS}2" "$SSH_DIAG_KEYS" 2> /dev/null | sha256sum | cut -c1-16) -"
  while read -r when method user network print; do
    [[ -n "$when" && -z "${order[$print]:-}" ]] || continue
    if [[ "$method" != publickey && "$method" != - ]]; then name=sin-llave
    elif [[ "$user" != root && "$user" != - ]]; then name="usuario:$user"
    else name=$network; fi
    if [[ -n "${happened[$name]:-}" ]]; then
      [[ "$name" == sin-llave || "$name" == usuario:* ]] || continue   # known
      (( when > ${happened[$name]} )) || continue                      # the same one, read twice
    fi
    happened[$name]=$when open[$name]=$(( seed ? 0 : now + SSH_TELL_SECS ))
  done <<< "$rows"
  # what one run saw is one message: the text only changes when a later run sees something else, and only then is it told again
  mapfile -t names < <(printf '%s\n' "${!happened[@]}" | LC_ALL=C sort)
  for name in "${names[@]}"; do
    (( ${open[$name]} > now )) || { open[$name]=0; continue; }
    (( ${open[$name]} >= latest )) || continue
    (( ${open[$name]} == latest )) || { latest=${open[$name]}; what=""; }
    what+="${what:+; }$(ssh_words "$name" "${happened[$name]}")"
  done
  if [[ "${ALERTS_DRY_RUN:-0}" != 1 ]]; then
    for name in "${names[@]}"; do printf '%s %s %s\n' "$name" "${happened[$name]}" "${open[$name]}"; done > "$file.tmp" && mv -f "$file.tmp" "$file"
    printf '%s\n' "$now" > "$file.at.tmp" && mv -f "$file.at.tmp" "$file.at"
  fi
  (( ! seed )) || log "security-alerts: ssh.login: first look at the journal, ${#names[@]} things written down as known"
  if [[ -n "$what" ]]; then
    # On 27-dec-2026 it was the owner's own computer, that had turned its VPN on: he is told that first, and nobody has to look for a thief who is not there.
    if [[ "$what" == *"red nueva"* ]]; then you="Si acabas de encender una VPN o cambiaste de internet, eres tú. Si no, Guía 5."; else you="Si no fuiste tú, Guía 5."; fi
    alert_set ssh.login SEV1 "${what%.}. $you" tell
  fi
}
