# van HUNEN DAB Radio · RetroDABRadio

**Satellite DAB+ on Enigma2 — community development and testing**

Welcome! This project aims to make satellite DAB/DAB+ reception accessible on Enigma2 receivers, including OpenPLi and OpenATV. Everyone can help, including listeners without programming experience.

## Help us improve

- [Report a bug or share a reception test](https://github.com/Henk1201/RetroDABRadio/issues/new)
- [View existing reports and development ideas](https://github.com/Henk1201/RetroDABRadio/issues)
- Suggest new DAB frequencies or corrections, including multistream and PLS information.
- Help check Dutch, English, German, French, Spanish, Italian, Czech and Polish translations.

### When reporting a reception problem

Please include receiver model, Enigma2 image/version, plugin version, satellite position, frequency, polarity, symbol rate, FEC, modulation, MIS/ISI, PLS mode/code, PID (if known), tuner lock, scan result and audio status. Include relevant error logs if possible. Remove passwords, IP addresses, private URLs and other personal data before posting.

## Development status

Latest local **test version: 2.5.1**. This version addresses the language-selection loop and adds sequential scanning of known DAB frequencies on configured satellites in OpenPLi. Software tests have been performed; receiver testing is still needed. This is not a blind scan.

Priority topics:

- OpenPLi 10: startup, DAB+ audio and tuner/demux compatibility.
- OpenATV: native DAB integration and regression testing.
- All-frequency scanning and preserving existing channel lists.
- Astra 2 (28.2°E) and Eutelsat 5 West reception reports.
- Thor (0.8°W): experimental NRK BBFrame/GSE reception; not confirmed working.

Source code and downloadable packages will be added after checking the relevant permissions and credits. No packages have yet been published in this repository. Do not treat experimental reception parameters as confirmed.

## Nederlands

Welkom bij het van HUNEN DAB Radio-project! We willen samen met satellietliefhebbers DAB+ via satelliet beter laten werken op Enigma2, OpenPLi en OpenATV.

Iedereen mag een [melding plaatsen](https://github.com/Henk1201/RetroDABRadio/issues/new): ontvangsttests, fouten, nieuwe frequenties, vertalingen en ideeën zijn welkom. Vermeld je ontvangermodel, softwareversie en de exacte afstemgegevens. Deel geen wachtwoorden of privégegevens.

De huidige lokale testversie is 2.5.1. We zoeken onder andere hulp bij OpenPLi 10, de volledige zoekfunctie en experimentele BBFrame/GSE-ontvangst op Thor.

## Credits

van HUNEN — retro-interface, integratie, audio-routing and reception testing. PantaSat — underlying portable DAB/EDI/ETI/MPE reception and scanning engine. Thanks to Hans and community contributors for improvements. Existing credits and notices must be retained. Licensing and redistribution conditions are being checked before publishing the full source.
