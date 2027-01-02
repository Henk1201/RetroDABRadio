SUMMARY = "RetroDabSat radio for Enigma2"
DESCRIPTION = "Satellite DAB/DAB+ radio with portable reception and native image integration."
HOMEPAGE = "https://github.com/Henk1201/RetroDABRadio"
# Provisional: upstream has component-specific notices, but no project-wide
# SPDX licence. CLOSED is the BitBake placeholder, not a new licence grant.
# Confirm distribution permissions before inclusion in a public distribution.
LICENSE = "CLOSED"

inherit allarch gitpkgv

SRC_URI = "git://github.com/Henk1201/RetroDABRadio.git;protocol=https;branch=main"
SRCREV = "${AUTOREV}"
PV = "2.6.0+git${SRCPV}"
PKGV = "2.6.0+git${GITPKGV}"

# Newer BitBake releases unpack into UNPACKDIR, rather than WORKDIR.
S = "${@d.getVar('UNPACKDIR') or d.getVar('WORKDIR')}/git"

DEPENDS += "gettext-native"

RDEPENDS:${PN} = "enigma2 python3-core python3-ctypes python3-pygobject faad2 gstreamer1.0 gstreamer1.0-plugins-base-app gstreamer1.0-plugins-base-audioconvert gstreamer1.0-plugins-base-audioresample"
# Image-specific optional audio components. DVB sink is not required on
# receivers using a compatible ExtePlayer3 or ALSA output.
RRECOMMENDS:${PN} = "ffmpeg gstreamer1.0-plugins-good-wavparse gstreamer1.0-plugin-dvbmediasink"

do_compile() {
    install -d ${B}/locale
    for po in ${S}/po/*.po; do
        lang="$(basename "$po" .po)"
        install -d "${B}/locale/$lang/LC_MESSAGES"
        msgfmt --check -o "${B}/locale/$lang/LC_MESSAGES/RetroDABRadio.mo" "$po"
    done
}

do_install() {
    install -d ${D}${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio
    cp -R --no-preserve=ownership ${S}/RetroDABRadio/. ${D}${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio/
    cp -R --no-preserve=ownership ${B}/locale ${D}${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio/
    find ${D} -type d -name __pycache__ -prune -exec rm -rf {} +
    find ${D} -name '*.pyc' -delete
    find ${D} -name '.gitkeep' -delete
}

FILES:${PN} = "${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio"

# One-time transition from packages predating version 2.5.5. No postinst restore.
pkg_preinst:${PN}() {
    set -e
    R="$D"
    P="$R${libdir}/enigma2/python/Plugins/Extensions/RetroDABRadio/portable"
    OLD="$R${libdir}/enigma2/RetroDABRadio.disabled/portable"
    E="$R${sysconfdir}/enigma2"
    U="$E/RetroDABRadio"

    # Only the transition from pre-2.5.5 needs assistance before opkg
    # replaces package-owned station JSONs. Later updates do nothing.
    [ ! -f "$U/storage-version" ] || exit 0
    copy_missing() {
        [ -f "$1" ] || return 0
        [ ! -e "$2" ] && [ ! -L "$2" ] || return 0
        mkdir -p "$(dirname "$2")"
        T=$(mktemp "$(dirname "$2")/.migrate-XXXXXX")
        if ! cp -p "$1" "$T" || ! mv -f "$T" "$2"; then
            rm -f "$T"
            return 1
        fi
    }
    S="$P"
    if [ ! -d "$P/elenchi" ] && [ -d "$OLD/elenchi" ]; then S="$OLD"; fi
    L="$S/elenchi"
    if [ ! -d "$L" ] && [ -d "$E/vhretrodab-upgrade-backup" ]; then L="$E/vhretrodab-upgrade-backup"; fi
    if [ -d "$L" ]; then
        mkdir -p "$U/elenchi"
        for f in "$L"/*.json; do
            [ -f "$f" ] || continue
            copy_missing "$f" "$U/elenchi/$(basename "$f")"
        done
        touch "$U/legacy-lists-present"
    fi
    for f in "$S"/[0-9]*[EW]_*.json; do
        [ -f "$f" ] || continue
        copy_missing "$f" "$U/elenchi/$(basename "$f")"
        touch "$U/legacy-lists-present"
    done
    for name in impostazioni.txt bouquet_radio.map; do
        copy_missing "$P/$name" "$U/$name"
        copy_missing "$OLD/$name" "$U/$name"
    done
    exit 0
}
