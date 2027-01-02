# RetroDabSat

**Satellite DAB+ on Enigma2 — community development and testing**

Welcome! This project aims to make satellite DAB/DAB+ reception accessible on Enigma2 receivers, including OpenPLi and OpenATV. Everyone can help, including listeners without programming experience.

## Version 2.6.0 — audio compatibility test
     
- New public name: **RetroDabSat radio** (including menu, radio panel and bouquet labels).
- Where the internal DVB audio sink is available, retain the existing OpenPLi
  timed PCM / native OpenATV audio routes.
- If the internal DVB sink is not available, automatically try ExtePlayer3
  (when installed) or a compatible buffered, clocked ALSA output. No player,
  drivers or system Python are installed or replaced by the plugin.
- Preserve the existing package ID, plugin folder, bouquet identifiers and
  user-data directory to permit an in-place upgrade.
- Eight editable gettext catalogs; all existing satellite data remains.
- Compatibility candidate for OpenPLi and OpenATV, including investigation of
  the AB-COM PULSe 4K missing-DVB-audio error. Actual reception, clocking,
  receiver volume and audio quality need receiver tests. VTi is not part of
  this version.
- Build from the Git source according to [BUILDING.md](BUILDING.md).
  The earlier public release remains available below.

## Version 2.5.9 — KingOfSat all-position test candidate

- Optional KingOfSat DAB tuning source ([public DAB page](https://en.kingofsat.net/dab)),
  without a fixed satellite whitelist: every compatible listed eastern/western
  orbital position is eligible. The portable scanner only batch-scans satellites
  configured in the receiver.
- Green → KingOfSat · DAB → Enable KingOfSat, then reopen the radio. Activate
  only if the intended automated use is permitted by KingOfSat. The adapter
  checks robots.txt, tries at most once per 24 hours when the radio is opened,
  and saves validated technical tuning facts locally. It does not redistribute
  the page, station listings or graphics. The source is off by default.
- KingOfSat tuning facts take priority for unambiguous matches; existing local
  tuning and OpenATV data are retained as fallback, and user-entered presets
  still win. A failed fetch never replaces a working cache. Unsupported
  decoder/modulation or ambiguous MIS/PLS entries are skipped; no guessed ISI.
- OpenPLi/portable: new compatible transponders enter the existing frequency
  and all-configured-satellites scan workflow. Actual broadcast scans discover
  stations and build bouquets. Existing scan files are not proactively deleted.
- OpenATV/native: Green → KingOfSat · DAB opens the verified frequency picker
  and portable manual scanner. The native OpenATV automatic scanner still
  uses its own DAB XML; KingOfSat cannot always supply the native parent
  service identifiers needed by that format. Those values are not guessed.
- User settings and caches are in `/etc/enigma2/RetroDABRadio/`. Disable the
  optional source from the same menu and reopen the app.
- Source permission for repeated automated use has not been independently
  confirmed. Tests use synthetic HTML fixtures based on observed table structure.
  Live network retrieval and receiver operation require practical validation.

## Version 2.5.8 (OpenPLi / OpenATV test candidate)

- New original van HUNEN black radio cabinet, independently generated from the
  user-supplied reference photograph; no older Metrix-style radio image is
  included in the new package. See [design/README.md](design/README.md).
- Shared HD/FHD/UHD geometry: album cover, station logo and portable MOT slideshow
  have separate non-overlapping display slots, with the station logo above the
  album cover and the real PCM meter below. Native playback has no synthetic meter.
  Original image aspect ratios are preserved by the Enigma2 decoder.
- Track text next to the artwork; traffic and status remain separately readable.
- The portable slideshow slot stays empty until the broadcaster supplies MOT art.
- Native key 0 changes the surrounding colour theme, without moving artwork.
- Reception, tuning, audio, stored settings and all eight translations unchanged.
- Host-side tests cover skin layout and static package checks; actual receiver
  display and reception tests are still required.

## Version 2.5.7 (OpenPLi / OpenATV test candidate)

- Station logos separate from album artwork and broadcast MOT slideshow.
- Portable DAB: cached or manual service logos, or RadioDNS SPI when the
  broadcaster publishes an exact DAB bearer match.
- Native DAB: existing Enigma2 picons or a unique locally scanned service
  match on the same transponder; audio and native tuning are unchanged.
- DL+ traffic text displayed when transmitted as INFO.TRAFFIC by the feed.
  This is not a DAB TA interruption or TPEG decoder.
- Album artwork lookup matches artist and title and, when provided, album.
  All Internet image requests run outside the GUI. No audio is downloaded.
- Eight editable gettext translations and existing station data retained.

Manual logos: place PNG or JPG images in
`/etc/enigma2/RetroDABRadio/logos/` named `<eid>_<sid>.png` (four lowercase
hexadecimal digits per ID), for example `1234_abcd.png`.
To disable new online image lookups, create the empty file
`/etc/enigma2/RetroDABRadio/artwork-offline` and reopen the player.
Delete that file to re-enable lookups. Existing cached logos remain available.
Not every broadcaster provides a logo or traffic metadata. Direct SPI packet
carousel decoding and TPEG/automatic traffic switching are not implemented.
Receiver tests are still required for the new version.

## Version 2.5.6 (gettext migration)

Translations now use GNU gettext. The eight editable catalogs and template
are in [po/](po/). OpenPLi's build compiles them to standard MO files. The
automatic receiver language and manual language selection are unchanged.
Contributions via PO editors or pull requests are welcome.

### Storage change introduced in 2.5.5

User data is now stored in `/etc/enigma2/RetroDABRadio/`. Scan lists,
manual transponders, language choices, online lists and bouquet preferences
survive software updates. The packaged lists in `portable/defaults/elenchi/`
are read-only seed data for a fresh installation. The tuning cache is
temporary. One-time migration handles pre-2.5.5 installs; the old post-install
restore script is gone. Keep the complete data directory in settings backups.

This candidate needs testing on OpenPLi and OpenATV before publishing. The
previous public release links below remain valid.

## Downloads — previous version 2.5.4 (test)

- [Release and installation instructions](https://github.com/Henk1201/RetroDABRadio/releases/tag/v2.5.4-test)
- [Universal IPK installer](https://github.com/Henk1201/RetroDABRadio/releases/download/v2.5.4-test/enigma2-plugin-extensions-retrodabradio_2.5.4-r0_all.ipk)
- [Plugin source ZIP](https://github.com/Henk1201/RetroDABRadio/releases/download/v2.5.4-test/RetroDABRadio-2.5.4-source.zip) — includes Python files, DAB frequency lists, translations and original notices.

The updated plugin source is in [RetroDABRadio/](RetroDABRadio/) on `main`. For OpenPLi/OpenEmbedded see [the BitBake recipe](enigma2-plugin-extensions-retrodabradio_git.bb) and [build notes](BUILDING.md). The old `v2.5.4-test` tag remains unchanged; source builds should use `main` or pin a reviewed source commit.

## Help us improve

- [Report a bug or share a reception test](https://github.com/Henk1201/RetroDABRadio/issues/new)
- [View existing reports and development ideas](https://github.com/Henk1201/RetroDABRadio/issues)
- Suggest new DAB frequencies or corrections, including multistream and PLS information.
- Help check Dutch, English, German, French, Spanish, Italian, Czech and Polish translations.

### When reporting a reception problem

Please include receiver model, Enigma2 image/version, plugin version, satellite position, frequency, polarity, symbol rate, FEC, modulation, MIS/ISI, PLS mode/code, PID (if known), tuner lock, scan result and audio status. Include relevant error logs if possible. Remove passwords, IP addresses, private URLs and other personal data before posting.

## Development status

**Test version 2.5.4** fixes the startup crash on OpenPLi 10 and includes timed PCM with FAAD2, a larger UDP receive buffer, image detection and persistent language selection. Startup confirmed on GigaBlue UHD Quad 4K Pro with OpenPLi 10. Native OpenATV audio remains unchanged; further regression testing is welcome. Scanning covers known DAB frequencies on configured satellites, not a blind scan.

- OpenPLi 10: further DAB+ audio and tuner/demux compatibility testing.
- OpenATV: native DAB integration and regression testing.
- All-frequency scanning and preserving existing channel lists.
- Astra 2 (28.2°E) and Eutelsat 5 West reception reports.
- Thor (0.8°W): experimental NRK BBFrame/GSE reception; not confirmed working.

## Nederlands

Welkom bij RetroDabSat! We willen samen met satellietliefhebbers DAB+ via satelliet beter laten werken op Enigma2, OpenPLi en OpenATV. Versie 2.6.0 is de nieuwe compatibiliteitstest met een alternatieve audio-uitgang voor ontvangers zonder interne DVB-audio. Versie 2.5.8 was een testversie met een eigen zwart van HUNEN-radiodesign. Versie 2.5.7 introduceerde de testversie voor OpenPLi en OpenATV met zenderlogo’s, albumhoezen en ontvangen DL+-verkeersinformatie, inclusief standaard gettext-vertalingen. De vorige publieke download is 2.5.4. De opstartfout op OpenPLi 10 is verholpen op de geteste GigaBlue Quad 4K Pro.

Iedereen mag een [melding plaatsen](https://github.com/Henk1201/RetroDABRadio/issues/new): ontvangsttests, fouten, nieuwe frequenties, vertalingen en ideeën zijn welkom. Vermeld je ontvangermodel, softwareversie en de exacte afstemgegevens. Deel geen wachtwoorden of privégegevens.

## Credits

van HUNEN — retro-interface, integratie, audio-routing and reception testing. PantaSat — underlying portable DAB/EDI/ETI/MPE reception and scanning engine. Thanks to Hans and community contributors for improvements. Existing notices and credits remain in the source and installer. No additional project-wide license is assigned.
