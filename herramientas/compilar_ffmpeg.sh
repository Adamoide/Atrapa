#!/usr/bin/env bash
# Compila un FFmpeg para Windows (64 bits) solo con lo que usa Atrapa, desde Linux (mingw-w64).
# El FFmpeg "completo" que llevaba el instalador ocupaba ~196 MB; este, unos 30 MB.
#   Librerías externas: x264 (MP4/H.264), libvpx (WebM/VP9), opus, lame (MP3), dav1d (leer AV1), zlib (PNG).
#   Todo lo propio de FFmpeg (formatos, filtros, AAC, FLAC...) se mantiene, que es lo que usa yt-dlp.
# Uso:  herramientas/compilar_ffmpeg.sh CARPETA_SALIDA
# Necesita: mingw-w64, nasm, meson, ninja, cmake, make, pkg-config, git, curl.
set -euo pipefail

FFMPEG=n8.1.4
X264=stable
VPX=v1.15.2
OPUS=v1.5.2
LAME=3.100
DAV1D=1.5.1
ZLIB=v1.3.1

OUT=$(realpath -m "${1:?Falta la carpeta de salida}")
WORK=${WORK:-$PWD/ffmpeg-build}
PREFIX=$WORK/prefix
HOST=x86_64-w64-mingw32
JOBS=$(nproc)
mkdir -p "$WORK/src" "$PREFIX" "$OUT"
export PKG_CONFIG_LIBDIR=$PREFIX/lib/pkgconfig PKG_CONFIG_PATH=
export CFLAGS="-O2" LDFLAGS="-static-libgcc"

get() {  # get NOMBRE URL_GIT ETIQUETA
  [ -d "$WORK/src/$1" ] || git clone -q --depth 1 --branch "$3" "$2" "$WORK/src/$1"
}

cat > "$WORK/cross.txt" <<CROSS
[binaries]
c = '$HOST-gcc'
cpp = '$HOST-g++'
ar = '$HOST-ar'
strip = '$HOST-strip'
windres = '$HOST-windres'
pkg-config = 'pkg-config'
[host_machine]
system = 'windows'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
CROSS

# zlib
get zlib https://github.com/madler/zlib.git $ZLIB
( cd "$WORK/src/zlib" && make -s -f win32/Makefile.gcc PREFIX=$HOST- -j$JOBS libz.a \
  && install -D -m644 libz.a "$PREFIX/lib/libz.a" && install -m644 zlib.h zconf.h -D -t "$PREFIX/include" \
  && mkdir -p "$PREFIX/lib/pkgconfig" \
  && printf 'prefix=%s\nlibdir=${prefix}/lib\nincludedir=${prefix}/include\nName: zlib\nDescription: zlib\nVersion: 1.3.1\nLibs: -L${libdir} -lz\nCflags: -I${includedir}\n' "$PREFIX" > "$PREFIX/lib/pkgconfig/zlib.pc" )

# x264
get x264 https://github.com/mirror/x264.git $X264
( cd "$WORK/src/x264" && ./configure --host=$HOST --cross-prefix=$HOST- --prefix="$PREFIX" --enable-static --disable-cli --enable-pic >/dev/null \
  && make -s -j$JOBS && make -s install )

# libvpx (VP9 para WebM)
get libvpx https://github.com/webmproject/libvpx.git $VPX
( cd "$WORK/src/libvpx" && CROSS=$HOST- ./configure --target=x86_64-win64-gcc --prefix="$PREFIX" --enable-static --disable-shared \
    --disable-examples --disable-tools --disable-docs --disable-unit-tests --enable-vp9-highbitdepth >/dev/null \
  && make -s -j$JOBS && make -s install )

# opus
get opus https://github.com/xiph/opus.git $OPUS
( cd "$WORK/src/opus" && cmake -S . -B b -G Ninja -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_C_COMPILER=$HOST-gcc \
    -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DOPUS_BUILD_PROGRAMS=OFF \
    -DOPUS_BUILD_TESTING=OFF -DOPUS_FORTIFY_SOURCE=OFF -DOPUS_STACK_PROTECTOR=OFF >/dev/null && cmake --build b && cmake --install b >/dev/null )

# lame (MP3)
if [ ! -d "$WORK/src/lame" ]; then
  curl -sSL "https://downloads.sourceforge.net/project/lame/lame/$LAME/lame-$LAME.tar.gz" | tar -xz -C "$WORK/src"
  mv "$WORK/src/lame-$LAME" "$WORK/src/lame"
fi
( cd "$WORK/src/lame" && ./configure --host=$HOST --prefix="$PREFIX" --enable-static --disable-shared --disable-frontend \
    --disable-decoder --disable-gtktest >/dev/null && make -s -j$JOBS && make -s install >/dev/null )

# dav1d (para poder convertir vídeos AV1, que YouTube usa a menudo)
get dav1d https://github.com/videolan/dav1d.git $DAV1D
( cd "$WORK/src/dav1d" && meson setup b --cross-file "$WORK/cross.txt" --prefix="$PREFIX" --libdir=lib --default-library=static \
    --buildtype=release -Denable_tools=false -Denable_tests=false >/dev/null && ninja -C b >/dev/null && ninja -C b install >/dev/null )

# FFmpeg
get ffmpeg https://github.com/FFmpeg/FFmpeg.git $FFMPEG
cd "$WORK/src/ffmpeg"
./configure --prefix="$WORK/ffmpeg-out" --arch=x86_64 --target-os=mingw32 --cross-prefix=$HOST- --pkg-config=pkg-config \
  --enable-shared --disable-static --enable-gpl --enable-version3 \
  --disable-doc --disable-ffplay --disable-avdevice --disable-debug \
  --enable-schannel --enable-zlib --enable-libx264 --enable-libvpx --enable-libopus --enable-libmp3lame --enable-libdav1d \
  --extra-cflags="-I$PREFIX/include" --extra-ldflags="-L$PREFIX/lib -static-libgcc" \
  --extra-libs="-lpthread" >/dev/null \
  || { tail -40 ffbuild/config.log; exit 1; }
make -s -j$JOBS
make -s install
cp "$WORK"/ffmpeg-out/bin/{ffmpeg,ffprobe}.exe "$WORK"/ffmpeg-out/bin/*.dll "$OUT/"
$HOST-strip "$OUT"/*.exe "$OUT"/*.dll
# La única DLL de mingw que hace falta (hilos); se copia si alguna pieza la pide.
deps=$(for f in "$OUT"/*.dll "$OUT"/*.exe; do $HOST-objdump -p "$f"; done)
if grep -q "DLL Name: libwinpthread-1.dll" <<<"$deps"; then
  cp "$($HOST-gcc -print-file-name=libwinpthread-1.dll)" "$OUT/"
fi
du -sh "$OUT"; ls -la "$OUT"
