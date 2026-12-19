#!/bin/sh
set -eu
PATH="$PATH:/usr/sbin:/sbin"
export PATH
cd "$(dirname "$0")"
umask 077
if [ -e .env ] || [ -L .env ]; then
  echo "Keeping the existing .env file. Edit it to change settings." >&2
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
        echo 'Cannot detect the LAN address. Pass the private IPv4 address instead of --lan.' >&2
        exit 1
      fi
      ip=$(ip -4 route get 192.0.2.1 | awk '{for (i=1;i<=NF;i++) if ($i=="src") {print $(i+1);exit}}')
      ;;
    [0-9]*) ip="$arg" ;;
    *) echo "Usage: ./init.sh [--lan | private-IPv4] [--voice] [--wyoming]" >&2; exit 1 ;;
  esac
done
if ! printf '%s\n' "$ip" | awk -F. 'NF==4 {
  for(i=1;i<=4;i++) if ($i !~ /^[0-9]+$/ || $i>255 || length($i)>3) exit 1
  if ($1==10 || ($1==192 && $2==168) || ($1==172 && $2>=16 && $2<=31) ||
      ($1==100 && $2>=64 && $2<=127) || $1==127) good=1
} END {exit !(good && NR==1)}'; then
  echo 'No private IPv4 address found. Example: ./init.sh 192.168.1.12 --voice' >&2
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
echo "Created .env (mode 600). API: http://$ip:8891/v1"
echo "Console: http://$ip:8891/settings (choose a password within 60 minutes after the start)"
if [ -n "$wyoming" ]; then echo "Wyoming without authentication: $ip:10300. Allow only Home Assistant to connect."; fi
echo "Check the address before you start. The keys for other programs are in .env."
echo "Start with: docker compose up -d --build"

