#!/bin/bash
# Build OpenARC v1.3.2 for Debian 13 (OpenARC is not packaged there).  Runs inside debian:trixie:
#
#   mkdir src out && cd src
#   curl -LO https://github.com/flowerysong/OpenARC/releases/download/v1.3.2/openarc-1.3.2.tar.gz
#   curl -LO https://github.com/flowerysong/OpenARC/releases/download/v1.3.2/openarc-1.3.2.tar.gz.sha256
#   sha256sum -c openarc-1.3.2.tar.gz.sha256 && cd ..
#   docker run --rm -v $PWD/src:/src:ro -v $PWD/out:/out -v $PWD/build-openarc.sh:/build.sh:ro \
#       debian:trixie bash /build.sh
#
# The upstream test suite must report PASS.  out/openarc-1.3.2-debian13-amd64.tar.gz installs into
# /usr/local; pass it to the role as mail_openarc_tarball.
# /src: verified release tarball (read-only).  /out: install tree + tarball.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends build-essential pkg-config ca-certificates \
    libssl-dev libmilter-dev libbsd-dev libidn2-dev libjansson-dev \
    python3 python3-pytest python3-miltertest python3-pip >/dev/null
# Test-only Python modules (README "make check" requirements), in the throwaway container only.
for m in dirty-equals inline-snapshot; do
    if apt-get install -y -qq "python3-$m" >/dev/null 2>&1; then echo "$m: apt"
    else pip3 install -q --break-system-packages "$m" && echo "$m: pip"; fi
done
mkdir -p /build && cd /build
tar xzf /src/openarc-1.3.2.tar.gz
cd openarc-1.3.2
./configure --prefix=/usr/local --sysconfdir=/etc --with-libjansson >/build/configure.log
make -j"$(nproc)" >/build/make.log 2>&1
echo "== make check"
if make check >/build/check.log 2>&1; then echo "make check: PASS"; else echo "make check: FAIL"; fi
cp /build/check.log /out/check.log
grep -E "^(PASS|FAIL|ERROR|XFAIL|SKIP):|^# (TOTAL|PASS|FAIL|ERROR)|[0-9]+ (passed|failed)" /build/check.log | tail -25 || true
rm -rf /out/root && make install DESTDIR=/out/root >/build/install.log
tar czf /out/openarc-1.3.2-debian13-amd64.tar.gz -C /out/root .
cd /out && sha256sum openarc-1.3.2-debian13-amd64.tar.gz > openarc-1.3.2-debian13-amd64.tar.gz.sha256
echo "== binary"; LD_LIBRARY_PATH=/out/root/usr/local/lib /out/root/usr/local/sbin/openarc -V 2>&1 | head -4 || true
