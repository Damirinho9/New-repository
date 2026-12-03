#!/bin/bash
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get -o Acquire::Retries=8 update
apt-get -o Acquire::Retries=8 install -y --no-install-recommends \
  wget curl ca-certificates gnupg python3 xvfb xauth dbus dbus-x11 locales desktop-file-utils \
  libatomic1 libxss1 procps iproute2 file unzip binutils \
  libxcb-res0 libxcb-dri2-0 libxcb-xkb1 libxcb-xinput0 libxcb-cursor0 \
  libxcb-ewmh2 libxcb-icccm4 libxcb-keysyms1 libxcb-image0 \
  libxcb-render-util0 libxcb-util1 libxcb-xinerama0 libxkbcommon-x11-0 \
  libxcb-composite0 libxcb-shape0 libxv1 libopengl0 libglu1-mesa

if apt-cache show clang-18 >/dev/null 2>&1; then
  apt-get -o Acquire::Retries=8 install -y --no-install-recommends \
    clang-18 libc++-18-dev libc++abi-18-dev libunwind-18-dev
  CXX=/usr/bin/clang++-18
else
  apt-get -o Acquire::Retries=8 install -y --no-install-recommends \
    clang libc++-dev libc++abi-dev libunwind-dev
  CXX=$(command -v clang++)
fi
test -x "$CXX"

rm -f /etc/apt/sources.list.d/ascon.list /etc/apt/sources.list.d/ascon-personal.list /etc/apt/sources.list.d/ascon-stable.list
echo "deb [trusted=yes] https://repo.ascon.ru/stable/deb 1.8_x86-64 main" > /etc/apt/sources.list.d/ascon-stable.list
echo "deb [trusted=yes] https://repo.ascon.ru/personal/deb 1.8_x86-64 main" > /etc/apt/sources.list.d/ascon-personal.list
apt-get -o Acquire::Retries=8 update
apt-get -o Acquire::Retries=8 install -y --no-install-recommends \
  ascon-kompas-study-v25 ascon-kompas-sdk-v25 || {
    dpkg --configure -a
    apt-get -f install -y --no-install-recommends
    apt-get -o Acquire::Retries=8 install -y --no-install-recommends \
      ascon-kompas-study-v25 ascon-kompas-sdk-v25
  }

BIN=/opt/ascon/kompas3d-v25/Bin
INC=/opt/ascon/kompas3d-v25/SDK/KsAPI/Include
test -x "$BIN/kStudy"
test -f "$BIN/libksAPI.so"
test -d "$INC"

mkdir -p /workspace/out /workspace/logs
ldd "$BIN/kStudy" | tee /workspace/logs/kstudy-ldd.txt
if grep -q "not found" /workspace/logs/kstudy-ldd.txt; then
  grep "not found" /workspace/logs/kstudy-ldd.txt
  exit 12
fi

python3 /workspace/kompas950920/make_geom_tsv.py | tee /workspace/logs/geometry.txt
test -s /tmp/950920_geom.tsv

"$CXX" -std=c++20 -stdlib=libc++ -O2 -fPIC -shared -pthread \
  -I"$INC" /workspace/kompas950920/study_writer.cpp \
  -L"$BIN" -Wl,-rpath,"$BIN" -lksAPI -lc++abi \
  -o /tmp/950920_writer.so

"$CXX" -std=c++20 -O2 -fPIC -shared -pthread \
  /workspace/kompas950920/study_bootstrap.cpp -ldl \
  -o /tmp/950920_bootstrap.so

ldd /tmp/950920_writer.so | tee /workspace/logs/writer-ldd.txt
if grep -q "not found" /workspace/logs/writer-ldd.txt; then
  grep "not found" /workspace/logs/writer-ldd.txt
  exit 13
fi

export HOME=/tmp/study-home
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_RUNTIME_DIR=/tmp/xdg
mkdir -p "$XDG_RUNTIME_DIR" "$XDG_CONFIG_HOME/ascon/KOMPAS-3D Study/25" "$XDG_CONFIG_HOME/ascon/KOMPAS-3D/25"
chmod 700 "$XDG_RUNTIME_DIR"

RES=$(find "$BIN" -type f -name QtResources.bin -print -quit 2>/dev/null || true)
if [ -n "$RES" ]; then
  cp -f "$RES" "$XDG_CONFIG_HOME/ascon/KOMPAS-3D Study/25/QtResources.bin" || true
  cp -f "$RES" "$XDG_CONFIG_HOME/ascon/KOMPAS-3D/25/QtResources.bin" || true
fi

rm -f /tmp/950920_writer.log /tmp/950920_bootstrap.log /tmp/950920_bootstrap_once.lock /tmp/950920_Схема_исправлено.cdw
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy || true

Xvfb :99 -screen 0 1920x1080x24 -ac +extension GLX +render -noreset >/workspace/logs/xvfb.out 2>/workspace/logs/xvfb.err &
XV=$!
KP=""
cleanup() {
  [ -z "$KP" ] || kill -TERM -- "-$KP" 2>/dev/null || kill "$KP" 2>/dev/null || true
  kill "$XV" 2>/dev/null || true
}
trap cleanup EXIT
sleep 2
export DISPLAY=:99 QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 LD_LIBRARY_PATH="$BIN"

setsid dbus-run-session -- env \
  HOME="$HOME" XDG_CONFIG_HOME="$XDG_CONFIG_HOME" XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" \
  DISPLAY=:99 QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 \
  LD_LIBRARY_PATH="$BIN" LD_PRELOAD=/tmp/950920_bootstrap.so \
  "$BIN/kStudy" >/workspace/logs/study.out 2>/workspace/logs/study.err &
KP=$!

ok=0
for i in $(seq 1 240); do
  sleep 1
  if grep -q '^RESULT=PASS_NATIVE_950920_CDW$' /tmp/950920_writer.log 2>/dev/null; then
    ok=1
    break
  fi
  if grep -q '^WRITER_FATAL$' /tmp/950920_bootstrap.log 2>/dev/null; then break; fi
  if grep -q '^WRITER_RETRY_LIMIT$' /tmp/950920_bootstrap.log 2>/dev/null; then break; fi
  kill -0 "$KP" 2>/dev/null || break
done

cp /tmp/950920_writer.log /workspace/logs/writer.log 2>/dev/null || true
cp /tmp/950920_bootstrap.log /workspace/logs/bootstrap.log 2>/dev/null || true
cat /workspace/logs/writer.log || true
cat /workspace/logs/bootstrap.log || true
tail -160 /workspace/logs/study.err | tee /workspace/logs/study-tail.txt || true

test "$ok" = 1
test -s /tmp/950920_Схема_исправлено.cdw
cp /tmp/950920_Схема_исправлено.cdw /workspace/out/950920_Схема_исправлено.cdw

python3 /workspace/kompas950920/validate_cdw.py | tee /workspace/logs/container-check.txt
