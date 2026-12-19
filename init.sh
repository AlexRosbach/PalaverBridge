#!/bin/sh
set -eu
PATH="$PATH:/usr/sbin:/sbin"
export PATH
cd "$(dirname "$0")"
umask 077
if [ -e .env ] || [ -L .env ]; then
  echo "Vorhandene .env bleibt erhalten. Änderungen bitte dort vornehmen." >&2
  exit 1
fi
ip=127.0.0.1
profiles=""
wyoming=""
for arg in "$@"; do
  case "$arg" in
    --voice) profiles=voice ;;
    --wyoming) wyoming=yes ;;
    --lan)
      if ! command -v ip >/dev/null 2>&1; then
        echo 'Bitte ./init.sh mit der LAN-IPv4 statt --lan starten.' >&2
        exit 1
      fi
      ip=$(ip -4 route get 192.0.2.1 | awk '{for (i=1;i<=NF;i++) if ($i=="src") {print $(i+1);exit}}')
      ;;
    [0-9]*) ip="$arg" ;;
    *) echo "Aufruf: ./init.sh [--lan | interne-IPv4] [--voice] [--wyoming]" >&2; exit 1 ;;
  esac
done
if ! printf '%s\n' "$ip" | awk -F. 'NF==4 {
  for(i=1;i<=4;i++) if ($i !~ /^[0-9]+$/ || $i>255 || length($i)>3) exit 1
  if ($1==10 || ($1==192 && $2==168) || ($1==172 && $2>=16 && $2<=31) ||
      ($1==100 && $2>=64 && $2<=127) || $1==127) good=1
} END {exit !(good && NR==1)}'; then
  echo 'Keine interne IPv4 erkannt. Beispiel: ./init.sh 192.168.1.12 --voice' >&2
  exit 1
fi
if [ -n "$wyoming" ]; then wyoming="$ip"; fi
tmp=$(mktemp ./.env.XXXXXXXX)
trap 'rm -f "$tmp"' EXIT
while IFS= read -r line; do
  case "$line" in
    BIND_IP=*) line="BIND_IP=$ip" ;;
    WYOMING_BIND_IP=*) line="WYOMING_BIND_IP=$wyoming" ;;
    COMPOSE_PROFILES=*) line="COMPOSE_PROFILES=$profiles" ;;
    *=@RANDOM@)
      key=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
      [ "${#key}" = 64 ] || exit 1
      line="${line%=*}=$key"
      ;;
  esac
  printf '%s\n' "$line"
done < .env.example > "$tmp"
ln "$tmp" .env
echo "Erstellt: .env (600). VoxBridge API: http://$ip:8891/v1"
echo "VoxBridge Einstellungen: http://$ip:8891/settings"
if [ -n "$wyoming" ]; then echo "Wyoming ohne Authentifizierung: $ip:10300. Zugriff auf Home Assistant begrenzen."; fi
echo "Vor dem Start die IP prüfen. Zugangsschlüssel stehen nur in .env."
echo "Start: docker compose up -d --build"

