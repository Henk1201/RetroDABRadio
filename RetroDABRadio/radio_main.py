# -*- coding: utf-8 -*-
from .i18n import tr, language_menu
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList
from enigma import gFont
from Components.Pixmap import Pixmap
from enigma import eServiceCenter, eServiceReference, eTimer, iServiceInformation
import re
import os
import json
import threading
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from enigma import ePicLoad
from .satellites import ref_satellite
from . import online_lists, bouquet_tree, native_bouquets, visuals
from .visual_widgets import VisualRequest, create_logo_list, refresh_logo_list
from .portable import artwork
import tempfile
import shutil
from .layout import scaled, xy
from .radio_skin import native_skin, NATIVE_ART, NATIVE_LOGO, box_size

class RadioBlackScreen(Screen):
    # Zwarte overlay: audio blijft spelen. OK, rood of EXIT sluit deze overlay.
    skin = """<screen name="RadioBlackScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#000000">
    <widget name="black" position="0,0" size="1920,1080" backgroundColor="#000000" />
    </screen>"""
    def __init__(self, session):
        self.skin = scaled(type(self).skin)
        Screen.__init__(self, session)
        self['black'] = Label('')
        self['actions'] = ActionMap(['OkCancelActions', 'ColorActions'],
            {'ok': self.close, 'cancel': self.close, 'red': self.close}, -1)

class RetroDABRadio(Screen):
    def __init__(self, session):
        self.skin = native_skin()
        Screen.__init__(self, session)
        self.session=session
        self.old_service=session.nav.getCurrentlyPlayingServiceReference()
        self['background']=Pixmap()
        self['header']=Label('RetroDabSat radio')
        self['satellite']=Label(tr('Satelliet: onbekend'))
        self['frequency']=Label(tr('Frequentie onbekend'))
        self.frequency_keys={}
        self.scanner_open=False
        self['package']=Label('')
        self['station']=Label(tr('Kies een DAB-zender'))
        self['info']=Label(tr('DAB-zenders laden...'))
        self['art']=Pixmap()
        self['station_logo']=Pixmap()
        self['redlabel']=Label(tr('● Scherm zwart'))
        self['greenlabel']=Label(tr('● Zoeken'))
        self['yellowlabel']=Label(tr('● Pakketten'))
        self['bluelabel']=Label(tr('● Vernieuwen  |  0: Model'))
        self['list']=create_logo_list(self.row_logo,height=50,width=610)
        if hasattr(self['list'], 'onSelectionChanged'):
            self['list'].onSelectionChanged.append(self.selectionSatellite)
        self['actions']=ActionMap(['OkCancelActions','ColorActions','NumberActions'],{'0':self.toggleModel,'ok':self.play,'cancel':self.closeRadio,'blue':self.refresh,'yellow':self.nextBouquet,'green':self.scanDAB,'red':self.blackScreen},-1)
        self.radio_model = 1
        self.bouquet_index = -1
        self.bouquet_data = []
        self.playing_name = ''
        self.art_dir=tempfile.mkdtemp(prefix="vhretrodab-native-art-")
        self.art_request=VisualRequest(self,'art',lambda:box_size(NATIVE_ART))
        self.logo_request=VisualRequest(self,'station_logo',lambda:box_size(NATIVE_LOGO),self.refresh_logo_rows)
        self.playing_reference=None
        self.idle_timer = eTimer()
        self.idle_timer.callback.append(self.blackScreen)
        self.onShown.append(self.resetIdle)
        self.metadata_timer = eTimer()
        self.metadata_timer.callback.append(self.updateMetadata)
        self.onClose.append(self.stopTimer)
        self.onLayoutFinish.append(self.start)
    def start(self):
        from Tools.Directories import resolveFilename, SCOPE_PLUGINS
        from enigma import loadPNG
        self.setRadioBackground()
        self.refresh()
        self["bluelabel"].setText(tr("● Vernieuwen | DAB-lijst controleren..."))
        online_lists.start(self, self.online_finished, native=True)

    def online_finished(self, ok, changed, status):
        print("[RetroDABRadio] " + status)
        self["bluelabel"].setText(tr("● Vernieuwen | ") + status)
        if changed and not self.playing_name and not self.scanner_open:
            self.refresh()

    def setRadioBackground(self):
        from Tools.Directories import resolveFilename, SCOPE_PLUGINS
        from enigma import loadPNG
        image = ('radio_bg_full.png', 'radio_bg_photo.png')[self.radio_model]
        path = resolveFilename(SCOPE_PLUGINS, 'Extensions/RetroDABRadio/' + image)
        try: self['background'].instance.setScale(1)
        except Exception: pass
        self['background'].instance.setPixmap(loadPNG(path))
        # Both surrounding colour themes share exactly the same geometry.

    def toggleModel(self):
        self.resetIdle()
        self.radio_model = 1 - self.radio_model
        self.setRadioBackground()

    def resetIdle(self):
        # Scherm na vijf minuten zonder toetsen automatisch zwart.
        self.idle_timer.stop()
        self.idle_timer.start(300000, True)

    def blackScreen(self):
        self.idle_timer.stop()
        self.session.openWithCallback(self.blackClosed, RadioBlackScreen)

    def blackClosed(self, *args):
        self.resetIdle()

    def refresh_logo_rows(self):
        refresh_logo_list(self['list'])

    def row_logo(self,row):
        if len(row)<2 or not hasattr(row[1],"toString"): return None
        ref=row[1].toString()
        return visuals.local_logo(visuals.native_key(ref),ref=ref)

    def updateArtwork(self,artist,title,album=""):
        if not artist or not title:
            self.art_request.clear()
            return
        track=(artist,title,album)
        directory=self.art_dir
        self.art_request.request((self.playing_reference,track),lambda:artwork.album_path(directory,track))

    def refresh(self):
        self.resetIdle()
        previous = None
        if self.bouquet_data and 0 <= self.bouquet_index < len(self.bouquet_data):
            previous = self.bouquet_data[self.bouquet_index][0]
        self.bouquet_data = []
        native_sources = []
        self.frequency_keys = {}
        feed_index = native_bouquets.feed_index()
        center = eServiceCenter.getInstance()
        root = eServiceReference('1:7:2:0:0:0:0:0:0:0:FROM BOUQUET "bouquets.radio" ORDER BY bouquet')
        bouquets = center.list(root)
        if bouquets:
            while True:
                bouquet = bouquets.getNext()
                if not bouquet.valid(): break
                if not (bouquet.flags & eServiceReference.isDirectory): continue
                info = center.info(bouquet)
                name = (info.getName(bouquet) if info else '') or ''
                # Ook DAB-bouquets met namen zoals 'BBC National' herkennen.
                # De bestandsnaam is afkomstig uit de Enigma2-bouquetreferentie.
                reference = bouquet.toString()
                match = re.search(r'FROM BOUQUET\s+"([^"]+)"', reference, re.I)
                filename = match.group(1).lower() if match else ''
                if filename == bouquet_tree.FILENAME: continue
                if 'dab' not in name.lower() and not filename.startswith('userbouquet.dab'): continue
                services = center.list(bouquet)
                if not services: continue
                stations = []
                seen = set()
                while True:
                    ref = services.getNext()
                    if not ref.valid(): break
                    if ref.flags & (eServiceReference.isDirectory | eServiceReference.isMarker): continue
                    key = ref.toString()
                    if key in seen: continue
                    seen.add(key)
                    sinfo = center.info(ref)
                    sname = (sinfo.getName(ref) if sinfo else '') or key
                    stations.append((sname, ref, ref_satellite(ref)))
                    self.frequency_keys[key]=native_bouquets.key_for(ref,filename,feed_index)
                self.bouquet_data.append((name, stations))
                native_sources.append((filename,name,stations))
        self.bouquet_index = 0
        if previous:
            for index, (name, _) in enumerate(self.bouquet_data):
                if name == previous:
                    self.bouquet_index = index
                    break
        self.showBouquet()
        # Copy native service references into the new folders; original bouquets remain untouched.
        try:
            if not self.session.nav.getRecordings():
                groups=native_bouquets.groups_from(native_sources)
                if groups:
                    bouquet_tree.write("/etc/enigma2",groups)
                    from enigma import eDVBDB
                    eDVBDB.getInstance().reloadBouquets()
        except Exception as error:
            print("[RetroDABRadio] RetroDabSat radio: %s" % error)

    def selectionSatellite(self):
        try:
            item = self['list'].getCurrent()
            if item and len(item)>2:
                self['satellite'].setText(item[2])
                self['frequency'].setText(native_bouquets.frequency_text(self.frequency_keys.get(item[1].toString())))
        except Exception:
            pass

    def showBouquet(self):
        if not self.bouquet_data:
            self['list'].setList([])
            self['station'].setText(tr('Geen DAB-bouquet gevonden'))
            self['satellite'].setText(tr('Satelliet onbekend'))
            self['frequency'].setText(tr('Frequentie onbekend'))
            self['package'].setText('')
            self['info'].setText(tr('Voer DAB+ Scan uit in OpenATV en druk BLAUW'))
            return
        name, stations = self.bouquet_data[self.bouquet_index]
        self['list'].setList([(n, r, sat) for n,r,sat in stations])
        self['header'].setText('RetroDabSat radio')
        self['package'].setText(name)
        sats = sorted(set(item[2] for item in stations))
        self['satellite'].setText(sats[0] if len(sats)==1 else (tr('Meerdere satellieten') if sats else tr('Satelliet onbekend')))
        self['station'].setText(tr('Kies een DAB-zender'))
        self.selectionSatellite()
        total = sum(len(items) for _, items in self.bouquet_data)
        self['info'].setText(tr('%d zenders in dit bouquet\n%d totaal in %d DAB-bouquets') % (len(stations), total, len(self.bouquet_data)))

    def scanDAB(self):
        self.resetIdle()
        from Screens.ChoiceBox import ChoiceBox
        from Screens.MessageBox import MessageBox
        try:
            if self.session.nav.getRecordings():
                self.session.open(MessageBox,tr("Er loopt een opname. Zoeken is nu niet mogelijk."),MessageBox.TYPE_INFO)
                return
        except Exception:
            return
        self.idle_timer.stop()
        self.session.openWithCallback(self.scanChoice, ChoiceBox, title=tr("DAB+ zenders zoeken"),
            list=[(tr("Automatisch zoeken (OpenATV scanner)"), "native"),
                  (tr("Handmatig zoeken: satelliet, frequentie en PID"), "manual"),
                  (tr("5° West – Franse en Italiaanse DAB-pakketten"), "west5"),
                  ("KingOfSat · DAB", "kos"),
                  (tr("Taal / Language"), "language")])

    def scanChoice(self, choice):
        self.resetIdle()
        if not choice:
            return
        if choice[1]=="language":
            language_menu(self.session)
        elif choice[1]=="kos":
            from .kingofsat_ui import menu
            menu(self, self.kingofsat_scan)
        elif choice[1]=="native":
            self.scanNative()
        elif choice[1] in ("manual","west5"):
            try:
                from .portable.radio import VanHunenPortableRadio
                item=self["list"].getCurrent()
                key=self.frequency_keys.get(item[1].toString()) if item else None
                self.idle_timer.stop()
                self.metadata_timer.stop()
                self.scanner_open=True
                self.session.openWithCallback(self.scanFinished, VanHunenPortableRadio, native_manual=True,
                                              start_key=key, start_west5=(choice[1]=="west5"))
            except Exception as error:
                self.scanner_open=False
                self.resetIdle()
                from Screens.MessageBox import MessageBox
                self.session.open(MessageBox,tr("Handmatige scanner kon niet starten: %s")%error,MessageBox.TYPE_ERROR)

    def kingofsat_scan(self, row):
        if self.session.nav.getRecordings():
            return
        try:
            from .portable.radio import VanHunenPortableRadio
            self.idle_timer.stop()
            self.metadata_timer.stop()
            self.scanner_open=True
            self.session.openWithCallback(self.scanFinished, VanHunenPortableRadio,
                                          native_manual=True, start_preset=row)
        except Exception as error:
            self.scanner_open=False
            self.resetIdle()
            from Screens.MessageBox import MessageBox
            self.session.open(MessageBox,tr("Handmatige scanner kon niet starten: %s")%error,MessageBox.TYPE_ERROR)

    def scanNative(self):
        self.resetIdle()
        # Start de bestaande OpenATV satelliet-DAB-scanner.
        # Bij een actieve wisoptie weigeren we te scannen.
        try:
            from Components.config import config
            from Screens.MessageBox import MessageBox
            if getattr(getattr(config.dab, 'clearBeforeScan', None), 'value', False):
                self.session.open(MessageBox,
                    tr("DAB-scan niet gestart. Zet 'Bestaande zenders wissen' op NEE."),
                    MessageBox.TYPE_ERROR)
                return
            from Screens.DABScan import DABScan
            self.scanner_open=True
            self.idle_timer.stop()
            self.session.openWithCallback(self.scanFinished, DABScan, source="dvb")
        except Exception as error:
            self.scanner_open=False
            self.resetIdle()
            from Screens.MessageBox import MessageBox
            self.session.open(MessageBox, tr("DAB-scanner kon niet starten:\n%s") % error,
                MessageBox.TYPE_ERROR)

    def scanFinished(self, *args):
        self.scanner_open=False
        self.refresh()
        if self.playing_name:
            self.metadata_timer.start(1500,True)

    def nextBouquet(self):
        self.resetIdle()
        if not self.bouquet_data: return
        self.bouquet_index = (self.bouquet_index + 1) % len(self.bouquet_data)
        self.showBouquet()

    def play(self):
        self.resetIdle()
        item = self['list'].getCurrent()
        if not item: return
        name, ref, sat = item
        self['satellite'].setText(sat)
        self['frequency'].setText(native_bouquets.frequency_text(self.frequency_keys.get(ref.toString())))
        self.session.nav.playService(ref)
        self.playing_name = name
        self.playing_reference=ref.toString()
        reference=self.playing_reference
        freq=self.frequency_keys.get(reference)
        self.logo_request.request(reference,lambda:visuals.native_lookup(reference,name,freq))
        self['station'].setText(name)
        self['info'].setText(tr('Radiotekst wordt opgehaald...'))
        self.updateArtwork('', '')
        self.metadata_timer.start(1500, True)

    def updateMetadata(self):
        if not self.playing_name: return
        try:
            service = self.session.nav.getCurrentService()
            info = service and service.info()
            parts = []
            artist = ''
            title = ''
            album = ''
            if info:
                for field in ('sTagArtist', 'sTagTitle', 'sTagAlbum'):
                    code = getattr(iServiceInformation, field, None)
                    if code is not None:
                        value = info.getInfoString(code)
                        if value and value not in ('N/A', '-1'):
                            parts.append(value)
                            if field == 'sTagArtist': artist = value
                            if field == 'sTagTitle': title = value
                            if field == 'sTagAlbum': album = value
            self['info'].setText('\n'.join(parts)[:180] if parts else tr('DAB+ satellietradio  |  ') + self.playing_name[:35])
            self.updateArtwork(artist, title, album)
        except Exception:
            self['info'].setText(tr('DAB+ satellietradio'))
        self.metadata_timer.start(4000, True)

    def stopTimer(self):
        self.metadata_timer.stop()
        shutil.rmtree(self.art_dir,ignore_errors=True)
        self.idle_timer.stop()

    def closeRadio(self):
        if self.old_service: self.session.nav.playService(self.old_service)
        self.close()
def native_available():
    try:
        from Screens.DABScan import DABScan
        from Components.config import config
        return hasattr(config, 'dab')
    except Exception:
        return False

def main(session,**kwargs):
    from .portable.image_profile import detect_image
    image = detect_image()
    print("[RetroDAB] image: %s" % image)
    if image != "openpli" and native_available():
        session.open(RetroDABRadio)
    else:
        from .portable.radio import VanHunenPortableRadio
        session.open(VanHunenPortableRadio)
        # Activate the bouquet player only after explicitly opening the app.
        try:
            from .portable import plugin as backend
            backend.attach_zapping(session)
        except Exception as error:
            print('[van HUNEN DAB] Achtergrondspeler: %s' % error)

