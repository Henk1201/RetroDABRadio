# -*- coding: utf-8 -*-
"""RetroDabSat portable audio — original DVB route and optional compatibility outputs.
Original extraction and station decoding: PantaSat (20261209-r2).
"""
import ctypes
import functools
import os
import shlex
import shutil
import subprocess


@functools.lru_cache(maxsize=8)
def ffmpeg_entries(binary, flag):
    try:
        p = subprocess.run([binary, "-hide_banner", flag],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=5)
        if p.returncode != 0:
            return set()
        return {name for line in p.stdout.splitlines() if len(line.split()) >= 2
                for name in line.split()[1].split(b",")}
    except (OSError, subprocess.SubprocessError):
        return set()


@functools.lru_cache(maxsize=1)
def ffmpeg_output():
    """Find a usable encoder AND its elementary-stream muxer."""
    binary = shutil.which("ffmpeg")
    if not binary:
        return None, None
    encoders = ffmpeg_entries(binary, "-encoders")
    muxers = ffmpeg_entries(binary, "-muxers")
    mp2 = b"mp2" in encoders and b"mp2" in muxers
    aac = b"aac" in encoders and b"adts" in muxers
    if mp2 and (not aac or b"aresample" in ffmpeg_entries(binary, "-filters")):
        return binary, "mp2"
    if aac:
        return binary, "aac"
    return None, None


def ffmpeg_input(binary):
    """Select a supported transport, even on stripped-down OpenPLi images."""
    demux = ffmpeg_entries(binary, "-demuxers")
    dec = ffmpeg_entries(binary, "-decoders")
    if b"aac_latm" in dec:
        if b"loas" in demux:
            return "loas", "aac_latm", None
        if b"mpegts" in demux:
            return "mpegts", "aac_latm", "latm_ts.py"
    if b"aac" in dec and b"matroska" in demux:
        return "matroska", "aac", "latm_mkv.py"
    raise RuntimeError("Geen bruikbare AAC-ingang (LOAS, MPEG-TS of Matroska) in dit image")


def faad_available():
    try:
        ctypes.CDLL('libfaad.so.2')
        return True
    except OSError:
        return False


def pli_audio():
    from .image_profile import use_timed_pcm
    return use_timed_pcm()


@functools.lru_cache(maxsize=1)
def gi_available():
    try:
        python = shutil.which("python3") or "/usr/bin/python3"
        return subprocess.run([python, "-c", 'import gi; gi.require_version("Gst","1.0"); from gi.repository import Gst; Gst.init(None)'],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=8).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def timed_pcm_available(has):
    return pli_audio() and faad_available() and gi_available() and all(
        has(e) for e in ("appsrc", "queue", "audioconvert", "audioresample", "dvbaudiosink"))


def external_faad_available():
    binary, codec = ffmpeg_output()
    return bool(binary and codec == "mp2" and faad_available() and
                b"wav" in ffmpeg_entries(binary, "-demuxers") and
                b"aresample" in ffmpeg_entries(binary, "-filters"))


def alsa_available(has):
    return bool(shutil.which("gst-launch-1.0")) and all(
        has(e) for e in ("alsasink", "fdsrc", "queue", "audioconvert", "audioresample", "decodebin"))


def N_(message):
    """Mark a diagnostic for gettext without importing the GUI."""
    return message


NO_AUDIO = N_("Geen geschikte audio-uitgang gevonden. Installeer zo nodig exteplayer3 uit de eigen image-feed.")


def choose_mode(has):
    # Keep the previously tested DVB path exactly as before when the sink exists.
    if not has("dvbaudiosink"):
        if shutil.which("exteplayer3"):
            return "external-faad" if external_faad_available() else "external"
        if alsa_available(has):
            return "alsa-faad" if faad_available() and has("wavparse") else "alsa"
        return "missing"
    if timed_pcm_available(has):
        return 'faad'

    if pli_audio():
        print("[RetroDAB] Timed PCM unavailable; check faad2, python3-pygobject and GStreamer appsrc.")
    gst_mp2 = has('avenc_mp2')
    if gst_mp2 and has('avdec_aac_latm'):
        return 'avdec'
    binary, codec = ffmpeg_output()
    if gst_mp2 and has('wavparse') and faad_available():
        return 'faad'
    # Native AAC-LATM decoding and AAC encoding both use planar float.
    # Avoid the FAAD PCM/WAV intermediate on images without aresample.
    if codec == 'aac':
        return 'ffmpeg'
    if codec == 'mp2' and faad_available():
        return 'faad'
    if codec:
        return 'ffmpeg'
    return 'avdec'


def make_command(parser, adts, fifo, has, mode):
    q = shlex.quote(fifo)
    gst = 'gst-launch-1.0 -q'
    env = 'env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/home/root GST_DEBUG=2 '
    if not has("dvbaudiosink"):
        return make_compat_command(parser, adts, fifo, has, mode)
    out = ' ! queue max-size-time=1000000000 ! dvbaudiosink sync=false'
    if parser == 'mpegaudioparse' or adts:
        return 'exec '+env+gst+' fdsrc fd=0 ! typefind ! '+parser+out+' < '+q
    if mode == 'faad' and timed_pcm_available(has):
        helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pcm_player.py")
        python = shutil.which("python3") or "/usr/bin/python3"
        return "exec " + env + shlex.quote(python) + " -u " + shlex.quote(helper) + " < " + q
    if mode == 'faad' and has('wavparse') and has('avenc_mp2'):
        source = 'fdsrc fd=0 ! wavparse'
    elif mode == 'avdec' and has('avdec_aac_latm') and has('avenc_mp2'):
        source = 'fdsrc fd=0 ! typefind ! aacparse ! avdec_aac_latm'
    else:
        binary, codec = ffmpeg_output()
        if not codec:
            raise RuntimeError('Geen bruikbare MP2- of AAC/ADTS-encoder beschikbaar in dit image')
        fmt = 'wav' if mode == 'faad' else 'loas'
        prefix = ''
        ff_input = ' < '+q
        if fmt == 'loas':
            fmt, decoder, wrapper = ffmpeg_input(binary)
            if wrapper:
                helper = os.path.join(os.path.dirname(os.path.abspath(__file__)),wrapper)
                python = shutil.which('python3') or '/usr/bin/python3'
                prefix = shlex.quote(python)+' -u '+shlex.quote(helper)+' < '+q+' | '
                ff_input = ''
        if codec == 'mp2':
            encoding = '-c:a mp2 -b:a 192k -f mp2'
            sink = 'mpegaudioparse'+out
            description = 'FFmpeg MP2'
            input_options = '-f '+fmt+(' -c:a '+decoder if fmt != 'wav' else '')
            output_options = '-ac 2 -ar 48000 '
        else:
            if not has('aacparse'):
                raise RuntimeError('AAC-parser ontbreekt in GStreamer')
            # The OpenPLi FFmpeg build lacks aresample. Its native
            # AAC-LATM decoder and AAC encoder can exchange fltp frames
            # directly. Do not request channel/rate conversion.
            if mode != 'ffmpeg':
                raise RuntimeError('AAC-uitvoer vereist native AAC-decodering')
            input_options = '-noauto_conversion_filters -f '+fmt+' -c:a '+decoder
            output_options = '-sample_fmt fltp '
            encoding = '-c:a aac -profile:a aac_low -b:a 128k -f adts'
            sink = 'aacparse ! audio/mpeg,mpegversion=4,stream-format=adts'+out
            description = 'FFmpeg AAC-LC / ADTS zonder aresample'
        pipe = ('echo '+shlex.quote('RetroDabSat audio: '+description+' ('+fmt+')')+' >&2; '+
                prefix+shlex.quote(binary)+' -hide_banner -loglevel warning -probesize 32768 -analyzeduration 1000000 '+input_options+
                ' -i pipe:0 -vn '+output_options+encoding+
                ' -flush_packets 1 pipe:1'+ff_input+' | '+gst+' fdsrc fd=0 ! '+sink)
        return 'exec '+env+'sh -c '+shlex.quote(pipe)
    return ('exec '+env+gst+' '+source+
            ' ! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=2'
            ' ! avenc_mp2 bitrate=192000 ! mpegaudioparse'+out+' < '+q)


def make_compat_command(parser, adts, fifo, has, mode):
    """Build a bounded fallback, without replacing the receiver's media player."""
    q = shlex.quote(fifo)
    env = 'env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/home/root GST_DEBUG=2 '
    fmt = "mp2" if parser == "mpegaudioparse" else ("adts" if adts else "loas")
    if mode in ("external", "external-faad"):
        player = shutil.which("exteplayer3")
        if not player:
            raise RuntimeError(NO_AUDIO)
        helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "external_player.py")
        python = shutil.which("python3") or "/usr/bin/python3"
        transcode = mode == "external-faad" and fmt == "loas"
        command = " ".join(map(shlex.quote, [python, "-u", helper, "--format",
                                             "mp2" if transcode else fmt, "--player", player]))
        if transcode:
            binary, codec = ffmpeg_output()
            if not binary or codec != "mp2":
                raise RuntimeError(NO_AUDIO)
            # Decode DAB+ with existing FAAD2, then use a time-stamped MPEG audio stream.
            pipe = (shlex.quote(binary) + " -hide_banner -loglevel warning -f wav -i pipe:0"
                    " -vn -ac 2 -ar 48000 -c:a mp2 -b:a 192k -flush_packets 1 -f mp2 pipe:1 < " + q +
                    " | " + command)
            return "exec " + env + "sh -c " + shlex.quote(pipe)
        return "exec " + env + command + " < " + q
    if mode in ("alsa", "alsa-faad") and alsa_available(has):
        if mode == "alsa-faad" and fmt == "loas":
            source = "fdsrc fd=0 ! wavparse"
        else:
            if not has(parser):
                raise RuntimeError(NO_AUDIO)
            source = "fdsrc fd=0 ! " + parser + " ! decodebin"
        # PCM is clocked and buffered; do not use sync=false on ALSA.
        return ("exec " + env + "gst-launch-1.0 -q " + source +
                " ! audioconvert ! audioresample ! audio/x-raw,format=S16LE,rate=48000,channels=2"
                " ! queue max-size-time=3000000000 min-threshold-time=300000000"
                " ! alsasink sync=true buffer-time=500000 latency-time=50000 < " + q)
    raise RuntimeError(NO_AUDIO)
