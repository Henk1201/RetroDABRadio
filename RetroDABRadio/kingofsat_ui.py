"""Shared opt-in and cached frequency picker for the two radio screens."""
from .i18n import tr
from . import kingofsat
from .satellites import configured_positions, orbital_label


def menu(screen, selected):
    from Screens.ChoiceBox import ChoiceBox
    from Screens.MessageBox import MessageBox

    def choose(choice):
        if not choice:
            return
        if choice[1] == "enable":
            screen.session.openWithCallback(activate, MessageBox,
                tr("KingOfSat dagelijks automatisch raadplegen? Activeer alleen als dit gebruik is toegestaan."),
                MessageBox.TYPE_YESNO, default=False)
        elif choice[1] == "disable":
            kingofsat.set_enabled(False)
            screen.session.open(MessageBox, tr("Lijst opgeslagen; heropen de app"), MessageBox.TYPE_INFO)
        else:
            positions = configured_positions()
            rows = [r for r in kingofsat.load() if not positions or r["orb"] in positions]
            if not rows:
                screen.session.open(MessageBox, tr("Offline: bestaande lijst behouden"), MessageBox.TYPE_INFO)
                return
            rows.sort(key=lambda r: ((r["orb"] + 1800) % 3600 - 1800, r["khz"], r["isi"]))
            screen.session.openWithCallback(lambda choice: selected(choice[1]) if choice else None,
                ChoiceBox, title="KingOfSat · " + tr("DAB+ zenders zoeken"),
                list=[("%s · %.3f MHz %s%s" % (orbital_label(r["orb"]), r["khz"]/1000,
                       r["pol_txt"], " IS%d" % r["isi"] if r["isi"] >= 0 else ""), r) for r in rows])

    def activate(answer):
        if answer:
            kingofsat.set_enabled(True)
            screen.session.open(MessageBox, tr("Lijst opgeslagen; heropen de app"), MessageBox.TYPE_INFO)

    choices = [(tr("KingOfSat uitschakelen"), "disable"),
               (tr("Bekende frequentie opnieuw zoeken"), "list")] if kingofsat.enabled() else [
               (tr("KingOfSat inschakelen"), "enable")]
    screen.session.openWithCallback(choose, ChoiceBox, title="KingOfSat", list=choices)
