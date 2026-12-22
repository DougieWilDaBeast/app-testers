#!/usr/bin/env bash
# Blocks the hosts in $HOSTS for this Mac, and so for its Simulators.
set -e
IPS=""
for h in $HOSTS; do
  IPS="$IPS $(dig +short A "$h" @8.8.8.8 | grep -E '^[0-9.]+$' | tr '\n' ' ')"
  printf '0.0.0.0 %s\n:: %s\n' "$h" "$h" | sudo tee -a /etc/hosts >/dev/null
done
[ -n "${IPS// /}" ] && echo "block drop out quick proto { tcp udp } to { $(echo $IPS | tr ' ' ',') }" | sudo pfctl -a com.apple/agentblock -f - 2>/dev/null
sudo pfctl -E 2>/dev/null || true
sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder || true
