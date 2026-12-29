#!/bin/sh
# Build a raw iConnect second-stage U-Boot; never access device flash.
set -eu
export LC_ALL=C
if [ "$#" -ne 2 ]; then
    echo "Usage: $0 U-BOOT-TARBALL OPENWRT-UBOOT-KIRKWOOD-DIR" >&2
    exit 2
fi
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
archive=$(realpath "$1")
recipe=$(realpath "$2")
cross=${CROSS_COMPILE:-arm-linux-gnueabi-}
printf '%s  %s\n' 'fe732aaf037d9cc3c0909bad8362af366ae964bbdac6913a34081ff4ad565372' "$archive" | sha256sum -c -
(cd "$recipe" && sha256sum -c "$here/upstream-patches.sha256")
work=$(mktemp -d "$PWD/uboot-build.XXXXXX")
tar -xjf "$archive" -C "$work"
cd "$work/u-boot-2020.04"
while read -r hash path; do
    patch --batch --forward -p1 < "$recipe/$path"
done < "$here/upstream-patches.sha256"
git apply "$here/patches/900-uniter-second-stage.patch"
cp "$here/iconnect.config" .config
make ARCH=arm CROSS_COMPILE="$cross" olddefconfig
make -j"${JOBS:-2}" ARCH=arm CROSS_COMPILE="$cross" u-boot.bin
sha256sum u-boot.bin
printf 'Raw build artifact: %s/u-boot.bin\n' "$PWD"
