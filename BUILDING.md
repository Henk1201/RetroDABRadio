# Building RetroDabSat

The `RetroDABRadio/` directory is the unpacked source tree of the 2.6.0 test candidate. The IPK and source ZIP in Releases are conveniences, not build inputs.

## OpenPLi / OpenEmbedded

Copy the candidate `enigma2-plugin-extensions-retrodabradio_git.bb` into the appropriate recipes directory of your OpenPLi build layer. The recipe fetches main over HTTPS and uses gitpkgv / AUTOREV for revision tracking; a production builder may set SRCREV to a reviewed commit SHA to enable reproducible builds. The PV/PKGV prefix should be bumped for future plugin versions. Build with `bitbake enigma2-plugin-extensions-retrodabradio`.

The recipe is a proposal, not yet tested inside an actual OpenPLi build. Check the package names and the availability of the GStreamer typelibs in the target image. Timed PCM needs FAAD2, Python GObject with Gst introspection, appsrc, queue, audioconvert, audioresample and dvbaudiosink. The receiver's native OpenATV DAB path is unchanged. The portable fallback needs an actual compatible ExtePlayer3 or ALSA/GStreamer setup; use only the target image feed. The DVB sink is optional for fallback-capable devices. The package and gettext names stay unchanged to preserve compatibility. The recipe is for OpenPLi; the universal IPK remains a separate install route.

Original PantaSat notices remain in portable/README.txt and source headers. No project-wide SPDX licence has been granted. The provisional BitBake CLOSED marker is merely a build metadata placeholder; it does not grant rights or override component notices. Confirm permissions and the distribution's licence and contribution requirements before proposing this recipe for its public feed.

## Development

Submit changes as normal Git commits on a feature branch, then open a pull request. Keep changes small, provide a reception/receiver test report, and update the version and release notes for releases. Do not commit generated IPKs, Python bytecode, crash logs, personal settings or private channel lists. Release tags are immutable; the existing v2.5.4-test tag predates the source import.

The source is AI-assisted; actual tuner, decoder, audio and image compatibility tests remain important.


## Build and test the standalone IPK

Run `python3 -m unittest discover -s tests -v` from the repository root.
Install GNU gettext (for `msgfmt`), Python 3, tar and ar on the build host.
Run `python3 packaging/build_ipk.py` to build the universal IPK from this source.
The OpenPLi recipe uses `gettext-native` and runs `msgfmt --check` for each PO.
For this singular-only catalog set, an offline alternative for the standalone
build is the bundled singular-only compiler or CPython's official `Tools/i18n/msgfmt.py`:
`python3 packaging/build_ipk.py --python-msgfmt po/compile_singular.py`.
This alternative does not perform GNU's full `--check` validation; use GNU
gettext for normal builds and future plural translations.
No mutable configuration files are included in the package manifest.

The one-time preinst migration is needed only for upgrades from packages
that wrote lists within the package directory. The same migration is used in
the BitBake recipe. A fresh installation seeds the default lists at first
open, not during the build. Back up the entire /etc/enigma2/RetroDABRadio
directory. Do not copy data back into the plugin directory.

## Community translations

The `po/RetroDABRadio.pot` template and `po/<language>.po` files are standard
UTF-8 gettext source catalogs. Update your language in Poedit, Lokalize or any
PO editor, keeping format placeholders (such as %s and %d) and line breaks.
Submit the PO file in a pull request. Never edit the generated MO files.
The existing source messages (some Dutch, some English) are deliberately
preserved to avoid invalidating translations. Obsolete translations are kept
as PO comments. The Czech locale is `cs`, not `cz`.

Refresh the template when source messages change (GNU gettext):

```sh
find RetroDABRadio -name '*.py' -print | sort | xargs xgettext \
  --language=Python --from-code=UTF-8 --keyword=tr --keyword=N_ \
  --package-name=RetroDABRadio --package-version=2.6.0 \
  --output=po/RetroDABRadio.pot
for f in po/*.po; do msgmerge --update --backup=none "$f" po/RetroDABRadio.pot; done
```

Compile and check the catalogs with `python3 po/build.py /tmp/retrodab-locale`.
The plugin loads the `RetroDABRadio` gettext domain locally, not the global
Enigma2 domain. The manual language override stays in
`/etc/enigma2/RetroDABRadio/language`. Station data JSON is not a translation
catalog and remains unchanged. The packaged catalogs are read-only resources.
