# Building RetroDABRadio

The `RetroDABRadio/` directory is the unpacked source tree of the 2.5.5 test candidate. The IPK and source ZIP in Releases are conveniences, not build inputs.

## OpenPLi / OpenEmbedded

Copy the candidate `enigma2-plugin-extensions-retrodabradio_git.bb` into the appropriate recipes directory of your OpenPLi build layer. The recipe fetches main over HTTPS and uses gitpkgv / AUTOREV for revision tracking; a production builder may set SRCREV to a reviewed commit SHA to enable reproducible builds. The PV/PKGV prefix should be bumped for future plugin versions. Build with `bitbake enigma2-plugin-extensions-retrodabradio`.

The recipe is a proposal, not yet tested inside an actual OpenPLi build. Check the package names and the availability of the GStreamer typelibs in the target image. Timed PCM needs FAAD2, Python GObject with Gst introspection, appsrc, queue, audioconvert, audioresample and dvbaudiosink. The receiver's native OpenATV DAB path is unchanged. The recipe is for OpenPLi; the universal IPK remains a separate install route.

Original PantaSat notices remain in portable/README.txt and source headers. No project-wide SPDX licence has been granted. The provisional BitBake CLOSED marker is merely a build metadata placeholder; it does not grant rights or override component notices. Confirm permissions and the distribution's licence and contribution requirements before proposing this recipe for its public feed.

## Development

Submit changes as normal Git commits on a feature branch, then open a pull request. Keep changes small, provide a reception/receiver test report, and update the version and release notes for releases. Do not commit generated IPKs, Python bytecode, crash logs, personal settings or private channel lists. Release tags are immutable; the existing v2.5.4-test tag predates the source import.

The source is AI-assisted; actual tuner, decoder, audio and image compatibility tests remain important.


## Build and test the standalone IPK

Run `python3 -m unittest discover -s tests -v` from the repository root.
Run `python3 packaging/build_ipk.py` to build the universal IPK from this source.
No mutable configuration files are included in the package manifest.

The one-time preinst migration is needed only for upgrades from packages
that wrote lists within the package directory. The same migration is used in
the BitBake recipe. A fresh installation seeds the default lists at first
open, not during the build. Back up the entire /etc/enigma2/RetroDABRadio
directory. Do not copy data back into the plugin directory.
