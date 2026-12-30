#!/usr/bin/env bash
# Whose PrediGol's bots in Telegram are, and who runs the readers' group, for security-alerts.sh (bot.readers, bot.owner and bot.deaf, SEG-045; group.admin and
# group.bot, SEG-047). Sourced after lib.sh and alerts_lib.sh.
#
# WHY. Whoever has the key of a bot IS the bot: he points it at a server of his own and reads what readers write to it, or writes to the owner in PrediGol's name. Telegram
# tells nobody and the page would only be quiet. What gives him away is where Telegram takes what a bot hears (getWebhookInfo): that of the readers, always to our page; the
# ones that only write to the owner, nowhere.
#
# WHAT IT TELLS. bot.readers and bot.owner, SEV1: somebody else has the key. It stays open until the key is another one, even if everything looks as it did: he may put it back
# and keep it. bot.deaf, SEV2: what readers write does not arrive, two looks in a row (a deploy is over in one), or the key is no longer good.
# The readers' bot that takes what it hears nowhere: if the messenger had registered it, somebody took that away (it is how one reads a bot by asking, getUpdates), and it is
# bot.readers; if it never did, Telegram did not take the registration, and it is bot.deaf. On the second look: so it is for a minute when its key has just been written.
#
# THE GROUP is run by the owner and the bot. Whoever else runs it can put readers out, take out what they write and speak to them as PrediGol, and Telegram tells the owner
# nothing. group.admin, SEV2 and at any hour: somebody new runs it. Each is told once: he may have named them himself. group.bot, SEV3, while it lasts: the bot may name
# others and has no use for it; with its key, a thief would leave somebody of his in the group who is still there when the key is changed.
#
# It asks and changes nothing. A key travels in curl's config, on stdin: it is in no message, log or state file.
#
# STATE. state/bots.last, one line per thing: "readers nowhere" and "readers deaf" (what the last look saw, told if the next one sees it too) and "taken <print>": a key that
# somebody else had, by the first 16 letters of its SHA-256. state/group.admins, one line per person who runs the group and is neither the owner nor the bot: who, in the
# same way, and until when it is told.
BOT_SLOW_SECS=900   # an error of Telegram's from before this does not count: what was waiting has arrived since, or will
GROUP_TELL_SECS=3600   # how long group.admin stays open, from the run that saw them: a message that did not go out is tried again meanwhile
SQL_GROUP="SELECT g.chat_id || '|' || COALESCE((SELECT l.chat_id::text FROM customer.telegram_links l JOIN auth.users u ON u.id = l.user_id
  WHERE u.role = 'SUPER_ADMIN' AND u.status = 'active' AND l.chat_id IS NOT NULL ORDER BY u.id LIMIT 1), '') FROM customer.telegram_group g"

# What Telegram answers to the bot of that key: bot_ask <key> <method and what it is asked>. "gone" when the key is not good any more. 1 = there was no answer to read.
bot_ask() {
  local said code
  said="$(printf 'url = "https://api.telegram.org/bot%s/%s"\n' "$1" "$2" | curl -sS -m 10 -w '\n%{http_code}' -K - 2> /dev/null)" || return 1
  code="${said##*$'\n'}"; said="${said%$'\n'*}"
  if [[ "$code" == 401 || "$code" == 404 ]]; then echo gone; return 0; fi
  [[ "$code" == 200 ]] || return 1
  jq -ce 'select(.ok == true) | .result' <<< "$said" 2> /dev/null
}

# Where Telegram takes what the bot of that key hears: "<url, or ->\t<messages waiting>\t<epoch of the last one it could not bring, or 0>", or "gone".
bot_door() {
  local said
  said="$(bot_ask "$1" getWebhookInfo)" || return 1
  if [[ "$said" == gone ]]; then echo gone; return 0; fi
  jq -er '[(.url | if . == "" then "-" else . end), (.pending_update_count // 0), (.last_error_date // 0)] | @tsv' <<< "$said" 2> /dev/null
}

bots_check() {
  local who key alert ours door url waiting failed print taken known now before seen="" last="$STATE/bots.last"
  now=${ALERTS_NOW:-$(date +%s)}
  before="$(cat "$last" 2> /dev/null || true)"
  for who in readers owner server; do
    case "$who" in
      readers) key="${FBI_TELEGRAM_READERS_TOKEN:-}" alert=bot.readers ours="https://${PREDIGOL_DOMAIN:-}/api/v1/telegram/readers" ;;
      owner) key="${FBI_TELEGRAM_BOT_TOKEN:-}" alert=bot.owner ours=- ;;
      server) key="${PREDIGOL_ALERT_BOT_TOKEN:-}" alert=bot.owner ours=- ;;
    esac
    [[ -n "$key" ]] || continue
    print="$(printf '%s' "$key" | sha256sum | cut -c1-16)" taken=0
    ! grep -qxF "taken $print" <<< "$before" || taken=1
    if ! door="$(bot_door "$key")"; then
      alerts_hold "$alert"; [[ "$who" != readers ]] || alerts_hold bot.deaf
    elif [[ "$door" == gone ]]; then
      taken=0   # nobody can use it any more
      [[ "$who" != readers ]] || alert_set bot.deaf SEV2 "la clave del bot de los lectores ya no vale, y nadie puede escribirle"
    else
      IFS=$'\t' read -r url waiting failed <<< "$door"
      if [[ "$url" == "$ours" ]]; then
        if [[ "$who" == readers ]] && (( waiting > 0 && now - failed < BOT_SLOW_SECS )); then
          seen+=$'readers deaf\n'
          ! grep -qx 'readers deaf' <<< "$before" \
            || alert_set bot.deaf SEV2 "lo que los lectores escriben al bot no llega a la página ($waiting sin entregar)"
        fi
      elif [[ "$url" != - ]]; then
        taken=1
        log "security-alerts: $alert: the bot of the $who takes what it hears to $(sed -E 's#^https?://([^/?]*).*#\1#' <<< "$url")"
      else
        seen+=$'readers nowhere\n'
        if grep -qx 'readers nowhere' <<< "$before"; then
          known="$(psql_q "SELECT count(*) FROM customer.telegram_bot" 2> /dev/null || echo "?")"
          case "$known" in
            1) taken=1 ;;
            0) alert_set bot.deaf SEV2 "el bot de los lectores no recibe lo que le escriben: Telegram no aceptó conectarlo con la página" ;;
            *) alerts_hold bot.readers bot.deaf ;;
          esac
        fi
      fi
    fi
    (( taken )) || continue
    seen+="taken $print"$'\n'
    if [[ "$who" == readers ]]; then
      alert_set bot.readers SEV1 "alguien más tiene la clave del bot de los lectores y puede leer lo que le escriben. Cámbiala en @BotFather (/revoke) y díselo a Seguridad ahora."
    else
      alert_set bot.owner SEV1 "alguien más tiene la clave del bot de tus avisos: no abras enlaces ni hagas lo que te pida. Cámbiala en @BotFather (/revoke) y díselo a Seguridad ahora."
    fi
  done
  [[ "${ALERTS_DRY_RUN:-0}" == 1 ]] || { printf '%s' "$seen" > "$last.tmp" && mv -f "$last.tmp" "$last"; }
}

group_check() {
  local key="${FBI_TELEGRAM_READERS_TOKEN:-}" row group owner all id status names print till known now seen="" open=0 tell="" file="$STATE/group.admins"
  [[ -n "$key" ]] || return 0
  now=${ALERTS_NOW:-$(date +%s)}
  row="$(psql_q "$SQL_GROUP" 2> /dev/null || echo "?")"
  [[ -n "$row" ]] || return 0   # there is no group
  IFS='|' read -r group owner <<< "$row"
  if [[ ! "$group" =~ ^-[0-9]+$ ]] || ! all="$(bot_ask "$key" "getChatAdministrators?chat_id=$group&return_bots=true")" || [[ "$all" == gone ]]; then
    alerts_hold group.admin group.bot; return 0
  fi
  known="$(cat "$file" 2> /dev/null || true)"
  while IFS=$'\t' read -r id status names; do
    if [[ "$id" == "${key%%:*}" ]]; then
      [[ "$names" != true ]] || alert_set group.bot SEV3 "el bot de los lectores puede nombrar administradores en el grupo, y no lo necesita. Quítaselo en el grupo: toca su nombre, Editar, Administradores, el bot, y apaga «Añadir administradores»."
      continue
    fi
    [[ "$id" != "$owner" && ( -n "$owner" || "$status" != creator ) ]] || continue   # him, or whoever made the group while his Telegram is not linked
    print="$(printf '%s %s' "$group" "$id" | sha256sum | cut -c1-16)"
    till="$(awk -v p="$print" '$1 == p {print $2; exit}' <<< "$known")"
    if [[ ! "$till" =~ ^[0-9]+$ ]]; then till=$(( now + GROUP_TELL_SECS )); tell=tell; fi
    (( till <= now )) || open=$(( open + 1 ))
    seen+="$print $till"$'\n'
  done < <(jq -r '.[] | [.user.id, .status, (.can_promote_members // false)] | @tsv' <<< "$all" 2> /dev/null)
  (( open == 0 )) || alert_set group.admin SEV2 "el grupo de Telegram tiene $(some "$open" "administrador nuevo" "administradores nuevos"). Si no fue cosa tuya, quita a quien no conozcas y díselo a Seguridad ahora." $tell
  [[ "${ALERTS_DRY_RUN:-0}" == 1 ]] || { printf '%s' "$seen" > "$file.tmp" && mv -f "$file.tmp" "$file"; }
}
