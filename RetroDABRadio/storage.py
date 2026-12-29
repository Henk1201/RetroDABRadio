"""User data paths and one-time migration for RetroDABRadio 2.5.5."""
import glob
import os
import shutil
import tempfile
from threading import RLock

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
PORTABLE_DIR = os.path.join(PLUGIN_DIR, "portable")
DATA_DIR = "/etc/enigma2/RetroDABRadio"
ELENCHI = os.path.join(DATA_DIR, "elenchi")
FREQUENZE = "/tmp/vhretrodab-frequenze.cache"
VERSION_FILE = "storage-version"
LEGACY_LISTS = "legacy-lists-present"
PORTABLE_FILES = ("impostazioni.txt", "bouquet_radio.map")
ONLINE_FILES = ("language", "dab.xml", "native-sha256",
                "manual-transponders.json", "bouquet-disabled")
_lock = RLock()


def copy_missing(source, destination):
    """Copy atomically, never replacing an existing user file."""
    if not os.path.isfile(source) or os.path.lexists(destination):
        return
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".migrate-", dir=os.path.dirname(destination))
    os.close(fd)
    try:
        shutil.copy2(source, temp)
        # link is atomic and refuses to replace an existing destination.
        try:
            os.link(temp, destination)
        except FileExistsError:
            pass
    finally:
        os.unlink(temp)


def initialize(data_dir=DATA_DIR, portable_dir=PORTABLE_DIR,
               etc_dir="/etc/enigma2", disabled_dir=None):
    """Initialize once. A failed migration is retried without overwriting data."""
    with _lock:
        marker = os.path.join(data_dir, VERSION_FILE)
        lists = os.path.join(data_dir, "elenchi")
        if os.path.isfile(marker):
            os.makedirs(lists, exist_ok=True)
            return
        os.makedirs(lists, exist_ok=True)
        if disabled_dir is None:
            disabled_dir = "/usr/lib/enigma2/RetroDABRadio.disabled/portable"
        # Current old installation wins over a disabled installation. A
        # preinst capture (already in lists) wins over both.
        legacy = os.path.isfile(os.path.join(data_dir, LEGACY_LISTS))
        if not legacy:
            old = portable_dir
            if not os.path.isdir(os.path.join(old, "elenchi")) and os.path.isdir(
                    os.path.join(disabled_dir, "elenchi")):
                old = disabled_dir
            old_lists = os.path.join(old, "elenchi")
            backup = os.path.join(etc_dir, "vhretrodab-upgrade-backup")
            if os.path.isdir(old_lists):
                legacy = True
            elif os.path.isdir(backup):
                old_lists = backup
                legacy = True
            for source in sorted(glob.glob(os.path.join(old_lists, "*.json"))):
                copy_missing(source, os.path.join(lists, os.path.basename(source)))
            # Some older versions stored station lists directly under portable/.
            for source in sorted(glob.glob(os.path.join(old, "[0-9]*[EW]_*.json"))):
                copy_missing(source, os.path.join(lists, os.path.basename(source)))
                legacy = True
        for source_dir in (portable_dir, disabled_dir):
            for name in PORTABLE_FILES:
                copy_missing(os.path.join(source_dir, name), os.path.join(data_dir, name))
        old_online = os.path.join(etc_dir, "vhretrodab-online")
        for name in ONLINE_FILES:
            copy_missing(os.path.join(old_online, name), os.path.join(data_dir, name))
        # Seed only on a fresh install, not on upgrade: deleted stations
        # must not reappear simply because new software was installed.
        if not legacy:
            defaults = os.path.join(portable_dir, "defaults", "elenchi", "*.json")
            for source in sorted(glob.glob(defaults)):
                copy_missing(source, os.path.join(lists, os.path.basename(source)))
        fd, temp = tempfile.mkstemp(prefix=".storage-", dir=data_dir)
        try:
            with os.fdopen(fd, "w", encoding="ascii") as stream:
                stream.write("1\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, marker)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
