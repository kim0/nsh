#!/bin/bash
# Arguments: upstream source checkout (clean and pinned), scratch fixture directory.
set -euo pipefail
base=d351740a3b59d770cc17b70b1ea9ac8c35a100c4
scratch="$(realpath "$2")"; cd "$1"; test "$(git rev-parse HEAD)" = "$base"
git diff --quiet HEAD
pkg-config --atleast-version=4.16 gtk4
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 RUSTUP_TOOLCHAIN="${RUSTUP_TOOLCHAIN:-stable}"
# Example uses the existing backend crate and upstream Cargo.lock; do not modify product sources.
f=crates/nsh-platform-linux/examples/a3_release.rs
test ! -e "$f"; mkdir -p "$(dirname "$f")"; cp "$scratch/a3_release.rs" "$f"
trap 'rm -f "$f"' EXIT
cargo build --locked -p nsh-platform-linux --no-default-features --example a3_release
export GTK_A11Y=atspi GDK_BACKEND=x11 GSK_RENDERER=cairo
export A3_RESULTS="${A3_RESULTS:-$scratch}"; mkdir -p "$A3_RESULTS"
dbus-run-session -- xvfb-run -a -s '-screen 0 1280x1024x24' bash -euc '
  openbox >/tmp/a3-openbox.log 2>&1 & wm=$!
  trap "kill $wm 2>/dev/null || true" EXIT
  timeout 10 sh -c "until xprop -root _NET_SUPPORTING_WM_CHECK | grep -Eq \"0x[0-9a-fA-F]+\"; do sleep .1; done"
  python3 "$1/drive.py" "$PWD/target/debug/examples/a3_release"
' _ "$scratch"
