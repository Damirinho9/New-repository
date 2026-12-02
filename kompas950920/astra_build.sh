#!/bin/bash
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get -o Acquire::Retries=8 update
apt-get -o Acquire::Retries=8 install -y --no-install-recommends \
  wget curl ca-certificates gnupg python3 xvfb xauth dbus dbus-x11 locales desktop-file-utils libatomic1 libxss1 \
  procps iproute2 file unzip \
  libxcb-res0 libxcb-dri2-0 libxcb-xkb1 libxcb-xinput0 libxcb-cursor0 \
  libxcb-ewmh2 libxcb-icccm4 libxcb-keysyms1 libxcb-image0 \
  libxcb-render-util0 libxcb-util1 libxcb-xinerama0 libxkbcommon-x11-0 \
  libxcb-composite0 libxcb-shape0 libxv1 libopengl0 libglu1-mesa

rm -f /etc/apt/sources.list.d/ascon.list /etc/apt/sources.list.d/ascon-personal.list /etc/apt/sources.list.d/ascon-stable.list
echo "deb [trusted=yes] https://repo.ascon.ru/stable/deb 1.8_x86-64 main" > /etc/apt/sources.list.d/ascon-stable.list
echo "deb [trusted=yes] https://repo.ascon.ru/personal/deb 1.8_x86-64 main" > /etc/apt/sources.list.d/ascon-personal.list
apt-get -o Acquire::Retries=8 update
apt-get -o Acquire::Retries=8 install -y --no-install-recommends ascon-kompas-study-v25 || {
  dpkg --configure -a
  apt-get -f install -y --no-install-recommends
  apt-get -o Acquire::Retries=8 install -y --no-install-recommends ascon-kompas-study-v25
}

BIN=/opt/ascon/kompas3d-v25/Bin
test -x "$BIN/kStudy"
test -f "$BIN/ksapi.py"
test -f "$BIN/constants.py"
ldd "$BIN/kStudy" | tee /workspace/logs/kstudy-ldd.txt
if grep -q "not found" /workspace/logs/kstudy-ldd.txt; then
  grep "not found" /workspace/logs/kstudy-ldd.txt
  exit 12
fi

mkdir -p /tmp/xdg "$HOME/.config/ascon/KOMPAS-3D Study/25" "$HOME/.config/ascon/KOMPAS-3D/25" /workspace/out /workspace/logs
chmod 700 /tmp/xdg
export XDG_RUNTIME_DIR=/tmp/xdg

RES=$(find "$BIN" /opt/ascon/kompas3d-v25 -type f -name QtResources.bin -print -quit 2>/dev/null || true)
if [ -n "$RES" ]; then
  cp -f "$RES" "$HOME/.config/ascon/KOMPAS-3D Study/25/QtResources.bin" || true
  cp -f "$RES" "$HOME/.config/ascon/KOMPAS-3D/25/QtResources.bin" || true
fi

Xvfb :99 -screen 0 1920x1080x24 -ac +extension GLX +render -noreset >/workspace/logs/xvfb.out 2>/workspace/logs/xvfb.err &
XV=$!
KP=""
cleanup() {
  [ -z "$KP" ] || kill "$KP" 2>/dev/null || true
  kill "$XV" 2>/dev/null || true
}
trap cleanup EXIT
sleep 2

export DISPLAY=:99
export QT_QPA_PLATFORM=xcb
export LIBGL_ALWAYS_SOFTWARE=1
export LD_LIBRARY_PATH="$BIN"
export PYTHONPATH="$BIN"
export PYTHONIOENCODING=utf-8
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy || true

dbus-run-session -- "$BIN/kStudy" -automation >/workspace/logs/study.out 2>/workspace/logs/study.err &
KP=$!

ready=0
for i in $(seq 1 180); do
  if ss -ltnp 2>/dev/null | grep -q kStudy; then
    ready=1
    break
  fi
  kill -0 "$KP" 2>/dev/null || break
  sleep 1
done

echo "READY=$ready" | tee /workspace/logs/startup.txt
pgrep -a kStudy | tee -a /workspace/logs/startup.txt || true
ss -ltnp | grep -E "kStudy|LISTEN" | tee -a /workspace/logs/startup.txt || true
tail -120 /workspace/logs/study.err | tee /workspace/logs/study-tail.txt || true
test "$ready" = 1

python3 /workspace/kompas950920/astra_probe.py | tee /workspace/logs/license-probe.txt
python3 /workspace/kompas950920/build_native.py | tee /workspace/logs/native-build.txt

test -s /workspace/out/950920_Схема_исправлено.cdw
grep -q NATIVE_CDW_OK /workspace/logs/native-build.txt
grep -q REOPEN_TYPE /workspace/logs/native-build.txt

python3 /workspace/kompas950920/validate_cdw.py | tee /workspace/logs/container-check.txt
