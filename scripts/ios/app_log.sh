#!/usr/bin/env bash
# Writes what the app logs as errors to a file, at most 5 MB, until it is stopped. Never to the public run log.
# Usage: app_log.sh <udid> <the app's executable name> <file>
UDID=$1; EXE=$2; FILE=$3
: > "$FILE"
case "$EXE" in ""|*[!A-Za-z0-9._\ -]*) echo "no usable app name: only shader errors are kept" >> "$FILE"; EXE="" ;; esac
WANT='eventMessage CONTAINS "Compiler failed"'
[ -z "$EXE" ] || WANT="$WANT OR (process == \"$EXE\" AND (messageType == error OR messageType == fault))"
xcrun simctl spawn "$UDID" log stream --style compact --predicate "$WANT" > >(head -c 5000000 >> "$FILE") 2>> "$FILE" &
STREAM=$!
trap 'kill "$STREAM" 2>/dev/null; wait "$STREAM" 2>/dev/null; exit 0' TERM INT
wait "$STREAM"
