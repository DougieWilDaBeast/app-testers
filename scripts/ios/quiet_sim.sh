#!/usr/bin/env bash
# Turns off background services of a booted Simulator that no tester needs. They stay off from its next
# boot on (iOS 18.5 and newer keep the setting). In run 43 (iOS 27.2) Siri, Apple Intelligence and search
# kept crashing and starting again, and three of four testers got no answer from their phone.
# Left alone on purpose: the store, the keyboard, dictation, photos, notifications and accessibility.
# Names from the simslim project's list, read 24 Dec 2026. A name this iOS doesn't have does no harm.
# Usage: quiet_sim.sh <udid>
set -uo pipefail
UDID=$1
LABELS="assistant_cdmd assistant_service siriactionsd siriinferenced siriknowledged siri.context.service siri.acousticsignature
speechmodeltrainingd intelligenceplatformd intelligencecontextd intelligenceflowd intelligencetasksd generativeexperiencesd
knowledgeconstructiond naturallanguaged textunderstandingd modelcatalogd modelmanagerd mlhostd mlruntimed suggestd parsecd
parsec-fbf proactiveeventtrackerd searchd searchtoold spotlightknowledged spotlightknowledged.updater corespotlightservice
chronod liveactivitiesd email.maild exchangesyncd dataaccess.dataaccessd calaccessd remindd familycircled ScreenTimeAgent
ScreenTimeSettingsAgent UsageTrackingAgent healthd healthappd healthcontentd healtheventsd fitcore fitcore.session
fitnesscoachingd fitnessintelligenced activityawardsd homed homeeventsd photoanalysisd mediaanalysisd mediaanalysisd.service
triald feedbackd geoanalyticsd rtcreportingd financed"
printf '%s\n' $LABELS | xargs -P 4 -I{} xcrun simctl spawn "$UDID" launchctl disable "system/com.apple.{}" >/dev/null 2>&1
echo "Background services turned off: $(xcrun simctl spawn "$UDID" launchctl print-disabled system 2>/dev/null | grep -cE 'com\.apple\..*(disabled|true)') of $(printf '%s\n' $LABELS | wc -l | tr -d ' ')"
exit 0   # a phone that couldn't be quietened is still tested
