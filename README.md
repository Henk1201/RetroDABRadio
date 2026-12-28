# van HUNEN DAB Radio · RetroDABRadio

**Satellite DAB+ on Enigma2 — community development and testing**

Welcome! This project aims to make satellite DAB/DAB+ reception accessible on Enigma2 receivers, including OpenPLi and OpenATV. Everyone can help, including listeners without programming experience.

## Downloads — version 2.5.1 (test)

- [Release and installation instructions](https://github.com/Henk1201/RetroDABRadio/releases/tag/v2.5.1-test)
- [IPK installer](https://github.com/Henk1201/RetroDABRadio/releases/download/v2.5.1-test/enigma2-plugin-extensions-retrodabradio_2.5.1-r0_all.ipk)
- [Plugin source ZIP](https://github.com/Henk1201/RetroDABRadio/releases/download/v2.5.1-test/RetroDABRadio-2.5.1-source.zip) — includes Python files, DAB frequency lists, translations and original notices.

Use the named plugin source ZIP rather than GitHub's automatically generated source archive, which currently contains the repository documentation only.

## Help us improve

- [Report a bug or share a reception test](https://github.com/Henk1201/RetroDABRadio/issues/new)
- [View existing reports and development ideas](https://github.com/Henk1201/RetroDABRadio/issues)
- Suggest new DAB frequencies or corrections, including multistream and PLS information.
- Help check Dutch, English, German, French, Spanish, Italian, Czech and Polish translations.

### When reporting a reception problem

Please include receiver model, Enigma2 image/version, plugin version, satellite position, frequency, polarity, symbol rate, FEC, modulation, MIS/ISI, PLS mode/code, PID (if known), tuner lock, scan result and audio status. Include relevant error logs if possible. Remove passwords, IP addresses, private URLs and other personal data before posting.

## Development status

**Test version 2.5.1** revises the language-selection startup and adds sequential scanning of known DAB frequencies on configured satellites in OpenPLi. Software tests have been performed; receiver testing is still needed. This is not a blind scan.

- OpenPLi 10: startup, DAB+ audio and tuner/demux compatibility.
- OpenATV: native DAB integration and regression testing.
- All-frequency scanning and preserving existing channel lists.
- Astra 2 (28.2°E) and Eutelsat 5 West reception reports.
- Thor (0.8°W): experimental NRK BBFrame/GSE reception; not confirmed working.

## Nederlands

Welkom bij het van HUNEN DAB Radio-project! We willen samen met satellietliefhebbers DAB+ via satelliet beter laten werken op Enigma2, OpenPLi en OpenATV. Download de testversie en installatie-instructies hierboven.

Iedereen mag een [melding plaatsen](https://github.com/Henk1201/RetroDABRadio/issues/new): ontvangsttests, fouten, nieuwe frequenties, vertalingen en ideeën zijn welkom. Vermeld je ontvangermodel, softwareversie en de exacte afstemgegevens. Deel geen wachtwoorden of privégegevens.

## Credits

van HUNEN — retro-interface, integratie, audio-routing and reception testing. PantaSat — underlying portable DAB/EDI/ETI/MPE reception and scanning engine. Thanks to Hans and community contributors for improvements. Existing notices and credits remain in the source and installer. No additional project-wide license is assigned.
