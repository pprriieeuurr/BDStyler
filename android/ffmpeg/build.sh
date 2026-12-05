#!/usr/bin/env bash
# ffmpeg and ffprobe for the Android application (arm64-v8a), from pinned sources.
#
# Android runs programs only from the folder where it unpacks the native libraries of an
# application: the two programs are named like libraries, libffmpeg.so and libffprobe.so, in
# out/jniLibs/arm64-v8a/, which app/build.gradle.kts packages. The Python side of the application
# links them as "ffmpeg" and "ffprobe" in a folder of its PATH (bdstyler_android/tools.py), where
# the core and bdmvkit look for them.
#
# What is built: ffmpeg 9.0.3 (tag n9.0.3) with x264 (branch "stable", at a pinned commit), both
# checked out at their commit, whatever the tags and branches say later. The libraries of ffmpeg
# and x264 are linked into each program: the programs only need the libraries that every Android
# has (libc, libm, libdl, libz), so the libc of the phone runs them, whatever its version. Nothing
# else from outside, no network.
#
# Output, in android/ffmpeg/out/:
#   jniLibs/arm64-v8a/  the two programs, for the application;
#   test/               the same programs linked statically, which qemu-aarch64 runs on Linux:
#                       the CI checks with them what this build of ffmpeg can do (the programs of
#                       the application need the system of a phone);
#   assets/ffmpeg/      the license texts and what was built from where (README.txt), packaged in
#                       the application: ffmpeg and x264 are under the GPL;
#   sources/            the sources of both commits (git archive), which the CI attaches to each
#                       release next to the application.
#
# Usage, on Linux x86-64 or macOS, with git, make, perl, pkg-config and a C compiler for the
# machine itself (ffmpeg builds a small tool with it):
#   ANDROID_NDK_HOME=<Android NDK 29.0.14206865> android/ffmpeg/build.sh
# Work files go into android/ffmpeg/work/. Nothing is rebuilt if out/ comes from this same script
# (out/.stamp); delete out/ to build again.
set -euo pipefail

FFMPEG_REPOSITORY=https://github.com/FFmpeg/FFmpeg.git
FFMPEG_TAG=n9.0.3
FFMPEG_COMMIT=76c070aa057b590b75343e848f8b98b03c496572
X264_REPOSITORY=https://code.videolan.org/videolan/x264.git
X264_BRANCH=stable
X264_COMMIT=b35605ace3ddf7c1a5d67a2eb553f034aef41d55
NDK_VERSION=29.0.14206865
API=26  # minSdk of the application

here=$(cd "$(dirname "$0")" && pwd)
out=$here/out
work=$here/work
fail() { echo "build.sh: $*" >&2; exit 1; }

stamp="$(git hash-object "$0") NDK $NDK_VERSION"
if [ "$(cat "$out/.stamp" 2>/dev/null)" = "$stamp" ]; then
  echo "ffmpeg for Android: already built by this script ($out)"
  exit 0
fi

ndk=${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}
[ -n "$ndk" ] || fail "ANDROID_NDK_HOME: the folder of the Android NDK $NDK_VERSION"
found=$(sed -n 's/^Pkg\.Revision *= *//p' "$ndk/source.properties" 2>/dev/null | tr -d '\r')
[ "$found" = "$NDK_VERSION" ] || fail "NDK ${found:-unknown} in $ndk: $NDK_VERSION expected"
case "$(uname -s)" in
  Linux) host=linux-x86_64 ;;
  Darwin) host=darwin-x86_64 ;;
  *) fail "Linux or macOS only" ;;
esac
for tool in perl pkg-config; do
  command -v "$tool" > /dev/null || fail "$tool is missing"
done
toolchain=$ndk/toolchains/llvm/prebuilt/$host
bin=$toolchain/bin
cc=$bin/aarch64-linux-android$API-clang
jobs=$(getconf _NPROCESSORS_ONLN 2> /dev/null || echo 4)
# 16 KB pages (Android 15 and later): every segment aligned to them.
pages=-Wl,-z,max-page-size=16384

# fetch REPOSITORY COMMIT FOLDER: FOLDER holds the sources of COMMIT exactly, and nothing else.
fetch() {
  if [ "$(git -C "$3" rev-parse HEAD 2> /dev/null)" != "$2" ]; then
    rm -rf "$3"
    git init -q "$3"
    git -C "$3" fetch -q --depth 1 "$1" "$2"
    git -C "$3" -c advice.detachedHead=false checkout -q FETCH_HEAD
  fi
  [ "$(git -C "$3" rev-parse HEAD)" = "$2" ] || fail "$3 is not at $2"
  git -C "$3" clean -fdxq  # what a previous build left
}

mkdir -p "$work"
fetch "$FFMPEG_REPOSITORY" "$FFMPEG_COMMIT" "$work/ffmpeg"
fetch "$X264_REPOSITORY" "$X264_COMMIT" "$work/x264"

# x264: a static library, with its assembly code (NEON).
x264=$work/x264-install
rm -rf "$x264"
(
  cd "$work/x264"
  CC=$cc ./configure --host=aarch64-linux-android --cross-prefix="$bin/llvm-" \
    --prefix="$x264" --enable-static --enable-pic --disable-cli --disable-opencl
  make -j"$jobs"
  make install-lib-static
)

# ffmpeg: every decoder, encoder, format and filter of its own; from outside, x264 and the zlib of
# the system (PNG images). Of the devices, only "lavfi" (-f lavfi: test pictures, silence): the
# others would need the camera or the libraries of the system.
configuration=(
  --target-os=android --arch=aarch64 --enable-cross-compile
  --cc="$cc" --ar="$bin/llvm-ar" --nm="$bin/llvm-nm" --ranlib="$bin/llvm-ranlib"
  --strip="$bin/llvm-strip" --pkg-config=pkg-config --pkg-config-flags=--static
  --extra-ldflags="$pages"
  --enable-static --disable-shared --enable-pic
  --disable-autodetect --enable-pthreads --enable-zlib --enable-gpl --enable-libx264
  --disable-indevs --enable-indev=lavfi --disable-outdevs
  --disable-network --disable-ffplay --disable-doc --disable-debug
)
(
  cd "$work/ffmpeg"
  PKG_CONFIG_LIBDIR=$x264/lib/pkgconfig PKG_CONFIG_PATH='' ./configure "${configuration[@]}"
  # configure adds libandroid and libmediandk to the libraries of every program as soon as the NDK
  # has them, for MediaCodec (the video hardware of the phone), even when it is left out, as here:
  # the core encodes with x264. Nothing uses them, and they have no static version for the test
  # programs: they go.
  perl -pi -e 's/\s-l(?:android|mediandk|camera2ndk)\b//g' ffbuild/config.mak
  if grep -Eq -- '-l(android|mediandk|camera2ndk)([^[:alnum:]_]|$)' ffbuild/config.mak; then
    fail "ffbuild/config.mak still links the libraries of MediaCodec"
  fi
  make -j"$jobs" ffmpeg ffprobe
)

rm -rf "$out"
mkdir -p "$out/jniLibs/arm64-v8a" "$out/test" "$out/assets/ffmpeg" "$out/sources"
for program in ffmpeg ffprobe; do
  cp "$work/ffmpeg/$program" "$out/jniLibs/arm64-v8a/lib$program.so"
done
# The same objects, linked statically (no -pie, which needs the linker of Android): for the tests.
(
  cd "$work/ffmpeg"
  rm -f ffmpeg ffmpeg_g ffprobe ffprobe_g
  make -j"$jobs" ffmpeg ffprobe LDEXEFLAGS=-static
  cp ffmpeg ffprobe "$out/test/"
)

# What Android needs of them: a position-independent program for its linker (/system/bin/linker64),
# which needs nothing but the libraries of every Android, in segments aligned to 16 KB.
readelf=$bin/llvm-readelf
for program in "$out"/jniLibs/arm64-v8a/*.so "$out"/test/*; do
  headers=$("$readelf" --file-header --program-headers --dynamic "$program")
  grep -Eq '^ +Machine: +AArch64$' <<< "$headers" || fail "$program: not for arm64"
  if ! awk '$1 == "LOAD" && $NF != "0x4000" { bad = 1 } END { exit bad }' <<< "$headers"; then
    fail "$program: segments not aligned to 16 KB"
  fi
done
for program in "$out"/jniLibs/arm64-v8a/*.so; do
  headers=$("$readelf" --file-header --program-headers --dynamic "$program")
  grep -Eq '^ +Type: +DYN ' <<< "$headers" || fail "$program: not position-independent"
  grep -q 'interpreter: /system/bin/linker64' <<< "$headers" || fail "$program: not for linker64"
  for library in $(sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p' <<< "$headers"); do
    case $library in
      libc.so | libdl.so | libm.so | libz.so) ;;
      *) fail "$program needs $library, which Android does not offer to every application" ;;
    esac
  done
done
for program in "$out"/test/*; do
  headers=$("$readelf" --file-header --program-headers "$program")
  grep -Eq '^ +Type: +EXEC ' <<< "$headers" || fail "$program: not a static program"
  ! grep -q 'INTERP' <<< "$headers" || fail "$program: not a static program"
done

# The GPL: license texts, what was built from where, and the sources.
cp "$work/ffmpeg/LICENSE.md" "$work/ffmpeg/COPYING.GPLv2" "$work/ffmpeg/COPYING.LGPLv2.1" \
  "$out/assets/ffmpeg/"
cp "$work/x264/COPYING" "$out/assets/ffmpeg/x264-COPYING"
x264_short=${X264_COMMIT:0:10}
git -C "$work/ffmpeg" archive --format=tar.gz --prefix="ffmpeg-$FFMPEG_TAG/" \
  -o "$out/sources/ffmpeg-$FFMPEG_TAG.tar.gz" HEAD
git -C "$work/x264" archive --format=tar.gz --prefix="x264-$x264_short/" \
  -o "$out/sources/x264-$x264_short.tar.gz" HEAD
cat > "$out/assets/ffmpeg/README.txt" << EOF
ffmpeg and ffprobe of BDStyler for Android (lib/arm64-v8a/libffmpeg.so and libffprobe.so)

ffmpeg $FFMPEG_TAG: $FFMPEG_REPOSITORY, commit $FFMPEG_COMMIT
x264 ($X264_BRANCH): $X264_REPOSITORY, commit $X264_COMMIT
Built with the Android NDK $NDK_VERSION (API $API) by android/ffmpeg/build.sh of BDStyler
(https://github.com/pprriieeuurr/BDStyler); configuration of ffmpeg:
$(printf '  %s\n' "${configuration[@]}" | sed "s|$toolchain|<NDK toolchain>|g")

License: GNU General Public License, version 2 or later (COPYING.GPLv2, LICENSE.md;
x264-COPYING for x264). The sources of both commits (ffmpeg-$FFMPEG_TAG.tar.gz,
x264-$x264_short.tar.gz) are attached to each release of BDStyler on GitHub, next to the
application, in BDStyler-<version>-android-arm64-ffmpeg-sources.tar.
EOF

echo "$stamp" > "$out/.stamp"
ls -l "$out/jniLibs/arm64-v8a" "$out/test"
