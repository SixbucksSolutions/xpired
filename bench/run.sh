#!/bin/bash
# Everything that #85 measures, the same on both hosts.
#
#   run.sh prepare   Build and try everything. Nothing in it counts.
#   run.sh measure   Three rounds of everything, after a restart and with nothing else running.
#
# ~/xpired is the build that everybody uses, and ~/pepsi has the one for this processor only.
set -uo pipefail
. "$HOME/.cargo/env"
export PATH="$HOME/.local/bin:$PATH"
usual=$HOME/xpired own=$HOME/pepsi
out=$HOME/pepsi-results/$(uname -m)
native="-C target-cpu=native"
mkdir -p "$out"

say() { echo "$(date +%T) $*" | tee -a "$out/progress.txt"; }

# Run a step, keep what it prints, and note how long it took and what else the computer did.
step() {
  local name=$1 start end code
  shift
  { echo "== $name"; date -Is; cat /proc/loadavg /proc/pressure/cpu; head -1 /proc/stat; } >>"$out/around.txt"
  start=$(date +%s.%N)
  "$@" >"$out/$name.txt" 2>&1
  code=$?
  end=$(date +%s.%N)
  { head -1 /proc/stat; grep MHz /proc/cpuinfo; } >>"$out/around.txt"
  say "$(printf '%s: %.1f s, exit %d' "$name" "$(echo "$end - $start" | bc)" "$code")"
}

speed() { (cd "$1" && uv run python tests/compare_speed.py --seeds "$2" --processes "$3" --save "$4"); }
native_speed() { (export RUSTFLAGS=$native; speed "$@"); }
check() { (cd "$usual" && uv run check.py); }
changed_check() { touch "$usual/engine/src/sight.rs"; check; }
battles() { "$own/bench/$1/release/battles" "$2" "$3"; }
rolls() { "$own/bench/$1/release/rolls"; }

facts() {
  git -C "$usual" log -1 --format=%H; git -C "$usual" status --short
  git -C "$own" log -1 --format=%H; git -C "$own" status --short
  rustc -vV; rustc --print cfg; echo "Native:"; rustc --print cfg $native
  (cd "$usual" && uv run python -VV); uname -a; lscpu; uptime; systemctl list-timers --no-pager
}

case ${1:-} in
prepare)
  (cd "$usual/engine" && cargo build --release --locked --workspace) || exit 1
  (cd "$own/engine" && RUSTFLAGS=$native cargo build --release --locked --workspace) || exit 1
  (cd "$own/bench" && cargo build --release --locked) || exit 1
  (cd "$own/bench" && RUSTFLAGS=$native CARGO_TARGET_DIR=target-native cargo build --release --locked) || exit 1
  out=$out/prepare; mkdir -p "$out"
  step facts facts
  step speed speed "$usual" 8 4 "$out/speed.json"
  step speed-native native_speed "$own" 8 4 "$out/speed-native.json"
  for build in target target-native; do step "battles-$build" battles $build 4 1; step "rolls-$build" rolls $build; done
  step check check
  ;;
measure)
  rm -f "$out"/*.txt "$out"/*.json
  # A restart makes up for updates that it missed, so let those end first.
  until ! systemctl is-active --quiet apt-daily apt-daily-upgrade; do sleep 5; done
  say "Start"
  step facts facts
  # The first one builds and fills the caches, so it does not count.
  step check-warmup check
  sleep 20
  for n in 1 2 3; do
    step "speed-1-$n" speed "$usual" 600 1 "$out/speed-1-$n.json"
    step "speed-4-$n" speed "$usual" 600 4 "$out/speed-4-$n.json"
    step "speed-native-$n" native_speed "$own" 100 1 "$out/speed-native-$n.json"
    for build in target target-native; do
      step "rolls-$build-$n" rolls $build
      step "battles-1-$build-$n" battles $build 1 5
      step "battles-4-$build-$n" battles $build 4 20
    done
    step "check-$n" check
    step "check-changed-$n" changed_check
  done
  journalctl --no-pager -o short-iso --since "@$(stat -c %Y "$out/facts.txt")" >"$out/journal.txt" 2>&1
  say "Done"
  ;;
*) echo "Use: run.sh prepare or run.sh measure" >&2; exit 2 ;;
esac
