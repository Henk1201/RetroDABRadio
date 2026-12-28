SUMMARY = "van HUNEN Retro DAB Radio for Enigma2"
DESCRIPTION = "Satellite DAB/DAB+ radio with portable reception and native image integration."
HOMEPAGE = "https://github.com/Henk1201/RetroDABRadio"
# Provisional: upstream has component-specific notices, but no project-wide
# SPDX licence. CLOSED is the BitBake placeholder, not a new licence grant.
# Confirm distribution permissions before inclusion in a public distribution.
LICENSE = "CLOSED"

inherit allarch gitpkgv

SRC_URI = "git://github.com/Henk1201/RetroDABRadio.git;protocol=https;branch=main"
SRCREV = "${AUTOREV}"
PV = "2.5.4+git${SRCPV}"
PKGV = "2.5.4+git${GITPKGV}"

# Newer BitBake releases unpack into UNPACKDIR, rather than WORKDIR.
S = "${@d.getVar('UNPACKDIR') or d.getVar('WORKDIR')}/git"

RDEPENDS:${PN} = "enigma2 python3-core python3-ctypes python3-pygobject faad2 gstreamer1.0 gstreamer1.0-plugins-base-app gstreamer1.0-plugins-base-audioconvert gstreamer1.0-plugins-base-audioresample gstreamer1.0-plugin-dvbmediasink"
# Optional fallback, not needed for the timed PCM path.
RRECOMMENDS:${PN} = "ffmpeg gstreamer1.0-plugins-good-wavparse"

do_install() {
    install -d ${D}${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio
    cp -R --no-preserve=ownership ${S}/RetroDABRadio/. ${D}${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio/
    find ${D} -type d -name __pycache__ -prune -exec rm -rf {} +
    find ${D} -name '*.pyc' -delete
}

FILES:${PN} = "${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio"

# Preserve already scanned JSON data across target upgrades. No nested opkg.
pkg_preinst:${PN}() {
    P="$D${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio/portable/elenchi"
    B="$D${sysconfdir}/enigma2/vhretrodab-upgrade-backup"
    OLD="$D${libdir}/enigma2/RetroDABRadio.disabled/portable/elenchi"
    if [ ! -d "$P" ] && [ -d "$OLD" ]; then P="$OLD"; fi
    if [ -d "$P" ]; then
        mkdir -p "$B"
        for f in "$P"/*.json; do
            [ -f "$f" ] || continue
            cp -p "$f" "$B/"
        done
    fi
}

pkg_postinst:${PN}() {
    P="$D${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio/portable/elenchi"
    B="$D${sysconfdir}/enigma2/vhretrodab-upgrade-backup"
    if [ -d "$B" ]; then
        mkdir -p "$P"
        for f in "$B"/*.json; do
            [ -f "$f" ] || continue
            cp -p "$f" "$P/"
            rm -f "$f"
        done
        rmdir "$B" 2>/dev/null || true
    fi
    rm -f "${P%/elenchi}/frequenze.cache"
}
