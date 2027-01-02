"""Host tests for the 2.6.0 audio compatibility candidate. No receiver drivers required."""
import importlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
# Works both in the build tree and source ZIP.
PORTABLE=ROOT/"data/usr/lib/enigma2/python/Plugins/Extensions/RetroDABRadio/portable"
if not PORTABLE.is_dir():
    PORTABLE=ROOT/"RetroDABRadio/portable"
sys.path.insert(0,str(PORTABLE))
import external_player as ep
import audio
from latm_ts import Mux


class AudioTests(unittest.TestCase):
    def test_existing_dvb_output_unchanged(self):
        has=lambda name: name=="dvbaudiosink"
        cmd=audio.make_command("mpegaudioparse",False,"/tmp/test fifo",has,"avdec")
        self.assertIn("fdsrc fd=0 ! typefind ! mpegaudioparse ! queue max-size-time=1000000000 ! dvbaudiosink sync=false",cmd)
        self.assertIn("'/tmp/test fifo'",cmd)
        adts=audio.make_command("aacparse",True,"/tmp/test fifo",has,"avdec")
        self.assertIn("typefind ! aacparse ! queue max-size-time=1000000000 ! dvbaudiosink sync=false",adts)

    def test_external_selected_only_without_dvb(self):
        def which(name):
            return "/usr/bin/"+name if name in ("exteplayer3","python3") else None
        with patch.object(audio.shutil,"which",which),patch.object(audio,"external_faad_available",return_value=False):
            self.assertEqual(audio.choose_mode(lambda _:False),"external")
            for parser,adts,fmt in [("mpegaudioparse",False,"mp2"),("aacparse",True,"adts"),("aacparse",False,"loas")]:
                cmd=audio.make_command(parser,adts,"/tmp/test fifo",lambda _:False,"external")
                self.assertIn("external_player.py",cmd)
                self.assertIn("--format "+fmt,cmd)
                self.assertIn("--player /usr/bin/exteplayer3",cmd)
                self.assertNotIn("dvbaudiosink",cmd)
            with patch.object(audio,"timed_pcm_available",return_value=True):
                self.assertEqual(audio.choose_mode(lambda name:name=="dvbaudiosink"),"faad")

    def test_faad_transcode_selected_and_classic_not_transcoded(self):
        def which(name):
            return "/usr/bin/"+name if name in ("exteplayer3","python3","ffmpeg") else None
        with patch.object(audio.shutil,"which",which),patch.object(audio,"external_faad_available",return_value=True),patch.object(audio,"ffmpeg_output",return_value=("/usr/bin/ffmpeg","mp2")):
            self.assertEqual(audio.choose_mode(lambda _:False),"external-faad")
            cmd=audio.make_command("aacparse",False,"/tmp/test",lambda _:False,"external-faad")
            self.assertIn("-f wav -i pipe:0",cmd)
            self.assertIn("--format mp2",cmd)
            cmd=audio.make_command("aacparse",True,"/tmp/test",lambda _:False,"external-faad")
            self.assertNotIn("-f wav",cmd)
            self.assertIn("--format adts",cmd)

    def test_alsa_timed_and_missing_diagnostic(self):
        def which(name):
            return "/usr/bin/gst-launch-1.0" if name=="gst-launch-1.0" else None
        with patch.object(audio.shutil,"which",which),patch.object(audio,"faad_available",return_value=True):
            has=lambda name:name!="dvbaudiosink"
            self.assertEqual(audio.choose_mode(has),"alsa-faad")
            cmd=audio.make_command("aacparse",False,"/tmp/test",has,"alsa-faad")
            self.assertIn("wavparse",cmd); self.assertIn("alsasink sync=true",cmd)
            self.assertIn("min-threshold-time=300000000",cmd)
        with patch.object(audio.shutil,"which",return_value=None):
            self.assertEqual(audio.choose_mode(lambda _:False),"missing")
            with self.assertRaisesRegex(RuntimeError,"exteplayer3"):
                audio.make_command("aacparse",False,"/tmp/test",lambda _:False,"missing")

    def test_mp2_adts_loas_parsing_mux_and_local_http_decode(self):
        # Generate synthetic single-frequency diagnostic data, not music or a broadcast.
        # FFmpeg emulates the external player's HTTP consumer on this host.
        for fmt,codec,mux,probe_codec in [
            ("mp2","mp2","mp2","mp2"),("adts","aac","adts","aac"),
            ("loas","aac","latm","aac_latm")]:
            with self.subTest(fmt=fmt), tempfile.TemporaryDirectory() as td:
                td=Path(td)
                raw=td/"audio.bin"
                subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:sample_rate=48000:duration=1.6","-ac","2","-c:a",codec,"-b:a","128k","-f",mux,str(raw)],check=True)
                payload=raw.read_bytes()
                parser=ep.FrameParser(fmt)
                frames=[]
                # deliberately split headers across boundaries
                for pos in range(0,len(payload),37):
                    frames.extend(parser.feed(payload[pos:pos+37]))
                self.assertGreater(len(frames),30)
                self.assertEqual(b"".join(frame for frame,_ in frames),payload)
                self.assertFalse(parser.buffer)
                m=Mux(ep.STREAM_TYPES[fmt])
                ts=b"".join(m.frame(frame,ticks) for frame,ticks in frames)
                self.assertEqual(len(ts)%188,0)
                self.assertTrue(all(ts[i]==0x47 for i in range(0,len(ts),188)))
                tsfile=td/"out.ts"; tsfile.write_bytes(ts)
                info=subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=codec_name","-of","csv=p=0",str(tsfile)],text=True)
                self.assertIn(probe_codec,info)
                subprocess.run(["ffmpeg","-v","error","-i",str(tsfile),"-f","null","-"],check=True)
                # Same TS over the real relay and a fake player with a real FFmpeg decoder.
                output=td/"decoded.pcm"
                player=td/"fake-exteplayer3"
                player.write_text("#!/bin/sh\nexec ffmpeg -nostdin -v error -i \"$1\" -vn -ac 2 -ar 48000 -f s16le "+str(output)+"\n")
                player.chmod(0o755)
                run=subprocess.run([sys.executable,str(PORTABLE/"external_player.py"),"--format",fmt,"--player",str(player)],
                                   input=payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25)
                self.assertEqual(run.returncode,0,run.stderr.decode())
                self.assertTrue(output.exists())
                self.assertGreater(output.stat().st_size,200000,run.stderr.decode())

if __name__=="__main__":
    unittest.main(verbosity=2)
