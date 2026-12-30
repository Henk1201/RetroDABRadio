"""Static geometry checks for the original cabinet and both UI paths."""
import struct
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from RetroDABRadio import radio_skin as skin, layout

ROOT=Path(__file__).resolve().parents[1]
def rect(w):
    return tuple(map(int,w.get("position").split(",")+w.get("size").split(",")))
def inside(a,b):
    x,y,w,h=a; X,Y,W,H=b
    return X<=x and Y<=y and x+w<=X+W and y+h<=Y+H
def overlap(a,b):
    x,y,w,h=a; X,Y,W,H=b
    return x<X+W and X<x+w and y<Y+H and Y<y+h
def scaled_rect(r):
    return layout.xy(*r[:2])+layout.xy(*r[2:])

class LayoutTests(unittest.TestCase):
    def test_artwork_and_meter_inside_glass_for_both_screens(self):
        for size in [(1280,720),(1920,1080),(2560,1440),(3840,2160)]:
            with self.subTest(size=size), patch.object(layout,"dimensions",return_value=size):
                for factory, names in [
                    (skin.portable_skin,["station_logo","album","slide","text"]),
                    (skin.native_skin,["station_logo","art","info"])
                ]:
                    root=ET.fromstring(factory())
                    self.assertEqual(root.get("size"),f"{size[0]},{size[1]}")
                    widgets={w.get("name"):w for w in root.findall("widget")}
                    self.assertEqual(len(widgets),len(root.findall("widget")))
                    glass=scaled_rect(skin.CABINET_DISPLAY)
                    boxes=[rect(widgets[n]) for n in names]
                    for box in boxes:
                        self.assertTrue(inside(box,glass),(size,box,glass))
                    # Station logo is directly above the album cover.
                    logo,album=boxes[:2]
                    self.assertLessEqual(logo[1]+logo[3],album[1])
                    self.assertLessEqual(abs((logo[0]+logo[2]/2)-(album[0]+album[2]/2)),1)
                    if factory==skin.portable_skin:
                        g=skin.METER
                        meter=scaled_rect((g["x"],g["base"]-g["h"],16*g["step"],g["h"]))
                        self.assertTrue(inside(meter,glass))
                        self.assertGreaterEqual(meter[1],album[1]+album[3])
                        boxes.append(meter)
                    for i,a in enumerate(boxes):
                        for b in boxes[i+1:]:
                            self.assertFalse(overlap(a,b),(size,a,b))
                    for w in widgets.values():
                        self.assertTrue(inside(rect(w),(0,0,*size)),w.get("name"))
    def test_main_backgrounds_and_legacy_art_removed(self):
        for name in ("radio_bg_photo.png","radio_bg_full.png"):
            data=(ROOT/"RetroDABRadio"/name).read_bytes()
            self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II",data[16:24]),(1920,1080))
        for name in ("radio_bg.png","radio_bg_alt.png"):
            self.assertFalse((ROOT/"RetroDABRadio"/name).exists())
if __name__=="__main__":
    unittest.main()
