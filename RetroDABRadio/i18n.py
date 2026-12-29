# -*- coding: utf-8 -*-
"""GNU gettext catalogs, with Enigma2 language or a per-plugin override."""
import gettext
import logging
import os
import tempfile
from functools import lru_cache

from .storage import DATA_DIR

LANGUAGES = (
    ("nl", "Nederlands"), ("en", "English"), ("de", "Deutsch"),
    ("fr", "Français"), ("es", "Español"), ("it", "Italiano"),
    ("cs", "Čeština"), ("pl", "Polski"),
)
SUPPORTED = frozenset(code for code, _ in LANGUAGES)
SETTINGS = os.path.join(DATA_DIR, "language")
LOCALE = os.path.join(os.path.dirname(__file__), "locale")
DOMAIN = "RetroDABRadio"
log = logging.getLogger(__name__)

def normalize(value):
    code = str(value or "").lower().replace("-", "_").split("_", 1)[0].split(".", 1)[0]
    return "cs" if code == "cz" else code

def selection():
    try:
        with open(SETTINGS, encoding="utf-8") as stream:
            value = stream.read(32).strip()
    except OSError:
        return "auto"
    return value if value in SUPPORTED else "auto"

def receiver_language():
    try:
        from Components.Language import language
        value = normalize(language.getLanguage())
    except (ImportError, AttributeError, TypeError):
        return "nl"
    return value if value in SUPPORTED else "en"

def active_language():
    value = selection()
    return receiver_language() if value == "auto" else value

@lru_cache(maxsize=8)
def catalog(code):
    if code not in SUPPORTED:
        return gettext.NullTranslations()
    try:
        # Keep the domain local: never change the receiver's global gettext
        # domain or environment. The language can change while Enigma2 runs.
        return gettext.translation(DOMAIN, localedir=LOCALE,
                                   languages=[code], fallback=True)
    except (OSError, ValueError, UnicodeError) as error:
        log.warning("Cannot load %s gettext catalog: %s", code, error)
        return gettext.NullTranslations()


def tr(message):
    return catalog(active_language()).gettext(message)


def N_(message):
    """Mark a literal for extraction, but translate it only when displayed."""
    return message


def save_selection(value):
    if value != "auto" and value not in SUPPORTED:
        raise ValueError("Invalid language")
    directory = os.path.dirname(SETTINGS)
    os.makedirs(directory, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".language-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(value + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, SETTINGS)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def language_menu(session, on_selected=None):
    from Screens.ChoiceBox import ChoiceBox
    from Screens.MessageBox import MessageBox
    selected = selection()
    choices = [(tr("Automatisch (taal van ontvanger)"), "auto")] + [(name, code) for code, name in LANGUAGES]
    choices = [(("✓ " if code == selected else "") + label, code) for label, code in choices]
    def chosen(choice):
        if not choice:
            return
        try:
            save_selection(choice[1])
            if on_selected is not None:
                on_selected()
            else:
                session.open(MessageBox, tr("Taal opgeslagen. Open de DAB Radio opnieuw."), MessageBox.TYPE_INFO)
        except (OSError, ValueError) as error:
            session.open(MessageBox, tr("Taal niet opgeslagen: %s") % error, MessageBox.TYPE_ERROR)
    session.openWithCallback(chosen, ChoiceBox, title="van HUNEN DAB Radio – " + tr("Taal / Language"), list=choices)
