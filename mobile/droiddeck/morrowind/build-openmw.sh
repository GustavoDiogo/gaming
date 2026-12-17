#!/usr/bin/env bash
# Build OpenMW .debs for DroiDeck's proot (Ubuntu 26.04 arm64) from Ubuntu's own source package.
#
# Why: Ubuntu 26.04 ships OpenMW 0.49, but the gamepad UI arrived in 0.50. The 26.10 binary
# packages need glibc 2.44 and a newer userland, which would upgrade DroiDeck's core libraries.
# Rebuilding 26.10's source package on 26.04 gives packages that use only 26.04 libraries.
#
# Runs on any arm64 Docker host (an Apple-silicon Mac builds natively). Output: ./out/*.deb
#
#   mobile/droiddeck/morrowind/build-openmw.sh            # default: the openmw source in 26.10
#   JOBS=2 OPENMW_SUITE=stonking OUT=/tmp/x mobile/droiddeck/morrowind/build-openmw.sh
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
out="${OUT:-$here/out}"
suite="${OPENMW_SUITE:-stonking}"
# OpenMW's Lua binding files need ~2 GB each to compile: 10 jobs ran an 8 GB Docker VM out of memory.
jobs="${JOBS:-4}"
mkdir -p "$out"

docker run --rm --platform linux/arm64 -e SUITE="$suite" -e JOBS="$jobs" -v "$out:/out" ubuntu:26.04 bash -euo pipefail -c '
  export DEBIAN_FRONTEND=noninteractive
  printf "Types: deb-src\nURIs: http://ports.ubuntu.com/ubuntu-ports/\nSuites: %s\nComponents: universe\n" "$SUITE" \
    > /etc/apt/sources.list.d/openmw-src.sources
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends dpkg-dev devscripts equivs ca-certificates >/dev/null
  mkdir -p /b && cd /b
  apt-get source -qq --download-only openmw
  dpkg-source -x --no-check openmw_*.dsc src >/dev/null
  cd src
  apt-get build-dep -y -qq . >/dev/null
  # Local version suffix so the origin is obvious in dpkg -l and apt never confuses it with 26.10.
  DEBFULLNAME=local DEBEMAIL=local@localhost dch --local "~dd2604." --distribution resolute \
    "Rebuild for Ubuntu 26.04 (DroiDeck)."
  DEB_BUILD_OPTIONS="nocheck parallel=$JOBS" dpkg-buildpackage -b -uc -us -j"$JOBS" > /out/build.log 2>&1 \
    || { tail -60 /out/build.log; exit 1; }
  cp ../*.deb /out/
  ls -la /out
'
