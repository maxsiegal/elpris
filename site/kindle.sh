#!/bin/sh
# Low-power electricity price display for a jailbroken Kindle Paperwhite 11.
#   sh kindle.sh test    three 90-second sleeps, then gives the normal Kindle back
#   sh kindle.sh run     runs until the Kindle is restarted
# Nothing starts by itself at boot: holding the power button ~40 s always
# brings the normal Kindle back.
PATH=/usr/sbin:/usr/bin:/sbin:/bin:$PATH
D=${D:-/mnt/us/dashboard}
SITE=${SITE:-https://maxsiegal.github.io/elpris}
FB=${FB:-/mnt/us/libkh/bin/fbink}
RTCS=${RTCS:-/sys/class/rtc}
POWER=${POWER:-/sys/power/state}
MODE=$1
case "$MODE" in test|run) ;; *) echo "usage: kindle.sh test|run"; exit 1;; esac
mkdir -p "$D/frames"; cd "$D" || exit 1

if [ -z "$DETACHED" ]; then
  # Own session, so it survives SSH and the Kindle interface going away
  DETACHED=1 setsid sh "$D/kindle.sh" "$MODE" </dev/null >>"$D/log.txt" 2>&1 &
  echo "Started ($MODE). This connection will now drop."
  exit 0
fi

if [ -f pid ] && [ "$(cat pid)" != $$ ] && grep -q kindle.sh "/proc/$(cat pid)/cmdline" 2>/dev/null; then
  echo "already running"; exit 1
fi
echo $$ >pid
trap '' TERM HUP INT

say() { echo "$(date '+%m-%d %H:%M:%S') $*"; }
prop() { lipc-set-prop "$@" 2>/dev/null; }
# Keep Amazon's own sleep timer and screensaver out of the way. Without this the
# Kindle can suspend itself mid-script with no alarm set.
hold() {
  prop -i com.lab126.powerd preventScreenSaver 1
  [ "$(lipc-get-prop com.lab126.powerd state 2>/dev/null)" = active ] || prop -i com.lab126.powerd wakeUp 1
  prop com.lab126.blanket unload screensaver
  prop com.lab126.blanket unload screen_saver
}
battery() { lipc-get-prop com.lab126.powerd battLevel 2>/dev/null; }

wifi_on() {
  prop com.lab126.cmd wirelessEnable 1
  i=0
  while [ $i -lt 45 ]; do
    [ "$(lipc-get-prop com.lab126.wifid cmState 2>/dev/null)" = CONNECTED ] && return 0
    sleep 1; i=$((i+1))
  done
  say "Wi-Fi did not connect"; return 1
}

# With a key file: the encrypted images, which include heat pump data
download() {
  if [ -s key ]; then
    curl -fsS -m 60 -o new.enc "$SITE/frames.enc?$(date +%s)" &&
      tail -c +34 new.enc | openssl enc -d -aes-256-cbc -K "$(cat key)" -iv "$(head -c 32 new.enc)" >new.tgz &&
      tar -tzf new.tgz >/dev/null && return 0
    say "encrypted images failed, using the public ones"
  fi
  curl -fsS -m 60 -o new.tgz "$SITE/frames.tar.gz?$(date +%s)"
}

fetch() {
  if wifi_on && download && tar -tzf new.tgz >/dev/null; then
    rm -f frames/*.png
    tar -xzf new.tgz -C frames && got=$(( $(date +%s) / 3600 )) && say "downloaded $(ls frames | wc -l) images"
  else
    say "download failed"
  fi
  rm -f new.tgz new.enc
  prop com.lab126.cmd wirelessEnable 0
  sleep 5   # the Wi-Fi driver blocks sleep until it has shut down
}

draw() {
  f=frames/$(( $(date +%s) / 3600 )).png
  if [ -f "$f" ]; then
    "$FB" -q -c -f -g file="$f" || eips -f -g "$f"
  elif [ -f frames/none.png ]; then
    "$FB" -q -c -f -g file=frames/none.png
    say "no image for this hour"
  else
    "$FB" -q -c -f -m -y 20 "No current prices. Check the Wi-Fi."
    say "no image for this hour"
  fi
  b=$(battery)
  # The Kindle hangs upside down and the images are already turned, so the top
  # edge of the screen is the bottom edge as seen on the wall
  [ -n "$b" ] && [ "$b" -le 10 ] && "$FB" -q -g file=frames/low.png,x=0,y=0
  [ -n "$1" ] && "$FB" -q -m -y -2 "$1"
  sleep 2   # let the screen finish before sleeping
}

# Sleep $1 seconds in suspend-to-RAM; stay awake instead if that is refused,
# and never suspend without a wake-up alarm that reads back as set.
nap() {
  start=$(date +%s); rtc=
  for r in "$RTCS/rtc0" "$RTCS/rtc1"; do
    [ -f "$r/wakealarm" ] || continue
    echo 0 >"$r/wakealarm" 2>/dev/null
    echo $(( $(cat "$r/since_epoch") + $1 )) >"$r/wakealarm" 2>/dev/null
    [ -n "$(cat "$r/wakealarm" 2>/dev/null)" ] && { rtc=$r; break; }
  done
  prop -i com.lab126.powerd preventScreenSaver 0
  ok=
  if [ -n "$rtc" ] && [ "$1" -ge 30 ]; then
    sync; n=0
    while [ $n -lt 3 ] && [ $(( $(date +%s) - start )) -lt $(( $1 - 15 )) ]; do
      if echo mem 2>/dev/null >"$POWER"; then ok=1; break; fi
      n=$((n+1)); sleep 5
    done
  fi
  took=$(( $(date +%s) - start ))
  if [ -n "$ok" ]; then say "slept ${took}s of $1s via ${rtc##*/}, battery $(battery)%"
  else
    say "could not suspend (alarm: ${rtc:-none}), waiting awake"
    [ $took -lt "$1" ] && sleep $(( $1 - took ))
  fi
  hold
}

say "--- $MODE, battery $(battery)%, power state $(lipc-get-prop com.lab126.powerd state 2>/dev/null)"
hold
sleep 2
killall reader.lua 2>/dev/null; sleep 4     # KOReader
stop lab126_gui 2>/dev/null; sleep 4        # Kindle interface: it blocks suspend
LIGHT=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
prop com.lab126.powerd flIntensity 0
hold

if [ "$MODE" = test ]; then
  for t in 1 2 3; do
    fetch
    draw "Test $t of 3 - $(date +%H:%M:%S)"
    nap 90
  done
  prop -i com.lab126.powerd preventScreenSaver 0
  prop com.lab126.blanket load screensaver
  [ -n "$LIGHT" ] && prop com.lab126.powerd flIntensity "$LIGHT"
  prop com.lab126.cmd wirelessEnable 1
  start lab126_gui
  say "test finished"; rm -f pid
  exit 0
fi

while :; do
  # Go online every 3 hours for fresh weather, or hourly with heat pump data or
  # when under 10 hours of
  # images are left (tomorrow's prices are published around 13:00).
  h=$(( $(date +%s) / 3600 ))
  if [ $(( h - ${got:-0} )) -ge 3 ] || [ -s key ] || [ ! -f "frames/$((h + 10)).png" ]; then fetch; fi
  draw
  nap $(( 3600 - $(date +%s) % 3600 + 5 ))
  [ "$(wc -c <log.txt)" -gt 200000 ] && { tail -n 300 log.txt >log.old; : >log.txt; }
done
