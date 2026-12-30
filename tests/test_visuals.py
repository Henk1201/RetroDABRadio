import json
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from RetroDABRadio import visuals
from RetroDABRadio.portable import artwork, dab_engine

# Header sufficient for dimensions validation; not a rendering test.
PNG=b"\x89PNG\r\n\x1a\n"+struct.pack(">I",13)+b"IHDR"+struct.pack(">II",300,300)+b"\x08\x02\x00\x00\x00"
BEARER=("de0","100c","d220","0")
SI=b"""<serviceInformation xmlns="http://www.worlddab.org/schemas/spi/31">
<services><service><bearer id="dab:de0.100c.d221.0"/><mediaDescription><multimedia url="wrong.png" width="300" height="300" mimeValue="image/png"/></mediaDescription></service>
<service><bearer id="dab:de0.100c.d220.0"/><mediaDescription><multimedia url="correct.png" width="300" height="300" mimeValue="image/png"/></mediaDescription></service></services>
</serviceInformation>"""

class VisualsTests(unittest.TestCase):
    def test_exact_identity(self):
        self.assertEqual(visuals.identity({"eid":"100C","ecc":"E0"},{"sid":"D220"}),BEARER)
        self.assertIsNone(visuals.identity({"eid":"100C"},{"sid":"D220"}))
        f=dab_engine.FicDecoder()
        f._fig0(bytes([9,0,0xe0,0]))
        self.assertEqual(f.ecc,0xe0)
        f._fig0(bytes([9,0x80,0xe0,0,0x40,0xe1,0xc0,0x86]))
        self.assertEqual(f.service_ecc[0xc086],0xe1)

    def test_exact_bearer_and_resolution(self):
        self.assertEqual(visuals.logo_urls(SI,"dab:"+".".join(BEARER),"https://radio.example/SI.xml"),["https://radio.example/correct.png"])
        self.assertEqual(visuals.logo_urls(SI,"dab:de0.100c.d222.0","https://radio.example/SI.xml"),[])
        def dns(name,kind):
            if kind=="CNAME":
                self.assertEqual(name,"0.d220.100c.de0.dab.radiodns.org")
                return [{"type":5,"data":"radio.example."}]
            return [{"type":33,"data":"0 0 443 radio.example."}]
        def read(url,limit,timeout=5):
            if url.endswith("/SI.xml"): return SI
            self.assertTrue(url.endswith("/correct.png"))
            return PNG
        with patch.object(visuals,"dns_entries",side_effect=dns),patch.object(visuals,"read_url",side_effect=read),patch.object(visuals,"online",return_value=True):
            self.assertEqual(visuals.resolve_logo(BEARER),PNG)

    def test_cache_and_offline(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.object(visuals,"LOGOS",td),patch.object(visuals,"CACHE",os.path.join(td,"cache")),patch.object(visuals,"OFFLINE",os.path.join(td,"disable")):
                key=visuals.digest("station")
                path=visuals.save_logo(key,PNG)
                self.assertEqual(visuals.local_logo(key),path)
                self.assertIsNone(visuals.save_logo(key,b"not an image"))
                Path(visuals.OFFLINE).touch()
                self.assertIsNone(visuals.resolve_logo(BEARER))
                self.assertEqual(visuals.lookup(key,bearer=BEARER),path)

    def test_private_redirect_rejected(self):
        with patch.object(visuals.socket,"getaddrinfo",return_value=[(None,None,None,None,("192.168.1.1",443))]):
            with self.assertRaises(ValueError): visuals.check_url("https://radio.example/")

    def test_album_and_traffic_tags(self):
        event={"ev":"dlplus","item_running":True,"tags":[{"type":"ITEM.ARTIST","text":"Artist"},{"type":"ITEM.TITLE","text":"Song"},{"type":"ITEM.ALBUM","text":"Album"},{"type":"INFO.TRAFFIC","text":"Road closed"}]}
        self.assertEqual(artwork.track_from_event(event),("Artist","Song","Album"))
        self.assertEqual(artwork.traffic_from_event(event),"Road closed")
        self.assertEqual(artwork.traffic_from_event({"ev":"dls","text":"Road closed"}),"")
        self.assertIsNone(artwork.track_from_event({"ev":"dlplus","item_running":True,"tags":[{"type":"INFO.TRAFFIC","text":"Road closed"}]}))

    def test_native_scan_exact_match(self):
        with tempfile.TemporaryDirectory() as td, patch.object(visuals,"ELENCHI",td):
            data={"transponder":{"sat":"19.2E","freq":12000,"pol":"H","isi":-1},"ensembles":[{"eid":"100c","ecc":"e0","dest":"example","services":[{"sid":"d220","name":"Radio A","subch":0}]}]}
            Path(td,"sample.json").write_text(json.dumps(data))
            self.assertEqual(visuals.match_native("radio a",(192,12000000,"H",-1))[-1],BEARER)
            self.assertIsNone(visuals.match_native("radio a",(235,12000000,"H",-1)))
            self.assertIsNone(visuals.match_native("radio a",(192,12000000,"V",-1)))
            self.assertIsNone(visuals.match_native("radio a",(192,12000000,"H",2)))

if __name__=="__main__":
    unittest.main()
