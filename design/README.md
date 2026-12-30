# van HUNEN radio cabinet, version 2.5.8

The new radio cabinet image was generated for this plugin on 30 December 2026,
using the user's supplied photograph of a tabletop radio solely as a design
reference. The generated cabinet differs in its frontal layout, proportions,
large blank glass display, speaker grille, metal trim and control position.

The old radio_bg.png and radio_bg_alt.png artwork has been removed. The other
two background PNGs are completely new compositions, not modified versions of
the old assets. No Metrix/openATV radio image was used in creating them.

The original generated asset is radio-cabinet.png. To reproduce the two
Enigma2 backgrounds, run python3 design/render_background.py (requires Inkscape).
The widget geometry is in RetroDABRadio/radio_skin.py. The main source tree
does not depend on Inkscape or any external image-generation service at runtime.

The separate PantaSat reception engine, credits and passive-player logo remain
as in the supplied baseline; these are not the disputed radio backgrounds.
No project-wide licence or third-party permission is inferred from this change.
