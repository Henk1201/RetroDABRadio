# -*- coding: utf-8 -*-
"""Experimental native-player audio relay for receivers without DVB GStreamer.
A private, ephemeral loopback HTTP stream transports timestamped MPEG-TS.
No tuner, Enigma2 service, system configuration or global player is changed.
"""
import argparse
import os
import select
import signal
import socket
import subprocess
import sys
import threading
import time
from latm_ts import Mux, RATES

STREAM_TYPES = {"mp2": 0x03, "adts": 0x0f, "loas": 0x11}
MP2_MPEG1 = (0,32,48,56,64,80,96,112,128,160,192,224,256,320,384,0)
MP2_LSF = (0,8,16,24,32,40,48,56,64,80,96,112,128,144,160,0)


def header(data, fmt):
    """Return (frame bytes, 90 kHz ticks), 0 for invalid sync, None for partial header."""
    n = {"mp2": 4, "adts": 7, "loas": 3}[fmt]
    if len(data) < n:
        return None
    if fmt == "loas":
        if data[0] != 0x56 or data[1] & 0xe0 != 0xe0:
            return 0
        length = ((data[1]&31)<<8) | data[2]
        return (length+3, None) if length else 0
    if fmt == "adts":
        if data[0] != 0xff or data[1]&0xf6 != 0xf0:
            return 0
        rate_idx = (data[2]>>2)&15
        length = ((data[3]&3)<<11) | (data[4]<<3) | (data[5]>>5)
        if rate_idx >= len(RATES) or length < (7 if data[1]&1 else 9):
            return 0
        return length, round(90000*1024*(1+(data[6]&3))/RATES[rate_idx])
    value = int.from_bytes(data[:4],"big")
    version = (value>>19)&3
    layer = (value>>17)&3
    bitrate = (value>>12)&15
    sr_index = (value>>10)&3
    if value&0xffe00000 != 0xffe00000 or version not in (2,3) or layer!=2 or sr_index==3:
        return 0
    rate = (44100,48000,32000)[sr_index]//(1 if version==3 else 2)
    kbps = (MP2_MPEG1 if version==3 else MP2_LSF)[bitrate]
    if not kbps:
        return 0
    length = 144000*kbps//rate + ((value>>9)&1)
    return length, round(90000*1152/rate)


class FrameParser:
    def __init__(self, fmt):
        self.fmt = fmt
        self.buffer = bytearray()

    def feed(self, chunk):
        self.buffer.extend(chunk)
        pos = 0
        while pos < len(self.buffer):
            h = header(memoryview(self.buffer)[pos:], self.fmt)
            if h is None:
                break
            if h == 0:
                pos += 1
                continue
            length, ticks = h
            if len(self.buffer)-pos < length:
                break
            yield bytes(self.buffer[pos:pos+length]), ticks
            pos += length
        if pos:
            del self.buffer[:pos]


def ts_chunks(fd, fmt, stop):
    parser = FrameParser(fmt)
    mux = Mux(STREAM_TYPES[fmt])
    # Accumulate about 300 ms of source timestamps before the first delivery.
    # This absorbs ordinary DAB superframe bursts without changing their clock.
    first_pts = mux.pts
    prebuffer = bytearray()
    while not stop.is_set():
        ready, _, _ = select.select([fd], [], [], 0.4)
        if not ready:
            continue
        chunk = os.read(fd, 16384)
        if not chunk:
            if prebuffer:
                yield bytes(prebuffer)
            return
        for frame, ticks in parser.feed(chunk):
            packet = mux.frame(frame, ticks)
            if mux.pts-first_pts < 27000:
                prebuffer.extend(packet)
            elif prebuffer:
                prebuffer.extend(packet)
                yield bytes(prebuffer)
                prebuffer.clear()
            else:
                yield packet


def run(player, fmt, fd):
    stop = threading.Event()
    started = threading.Event()
    finished = threading.Event()
    failure = []
    path = "/" + os.urandom(12).hex() + ".ts"
    proc = None

    def request_stop(signum, frame):
        stop.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    # Use only the core socket module, which the existing DAB transport already
    # requires; no extra python3-netserver or web server package is needed.
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1",0))
    server.listen(2)
    server.settimeout(0.4)
    port = server.getsockname()[1]
    ok = b"HTTP/1.0 200 OK\r\nContent-Type: video/mp2t\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n"

    def serve():
        while not stop.is_set() and not finished.is_set():
            try:
                conn, _ = server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with conn:
                conn.settimeout(5)
                conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                count = 0
                serving = False
                try:
                    request = bytearray()
                    while b"\r\n\r\n" not in request and len(request)<16384:
                        extra = conn.recv(4096)
                        if not extra:
                            break
                        request.extend(extra)
                    first = bytes(request).split(b"\r\n",1)[0].split()
                    if len(first)!=3 or first[1]!=path.encode() or first[0] not in (b"GET",b"HEAD"):
                        conn.sendall(b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                        continue
                    if first[0]==b"HEAD":
                        conn.sendall(ok)
                        continue
                    if started.is_set():
                        conn.sendall(b"HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                        continue
                    started.set()
                    serving = True
                    conn.sendall(ok)
                    for packet in ts_chunks(fd,fmt,stop):
                        conn.sendall(packet)
                        count += len(packet)
                        if count==len(packet):
                            print("[RetroDabSat] first buffered MPEG-TS audio packets sent",file=sys.stderr,flush=True)
                    if not count and not stop.is_set():
                        failure.append("No audio frames received")
                except (OSError,ValueError) as error:
                    if serving and not stop.is_set():
                        failure.append(str(error))
                finally:
                    if serving:
                        print("[RetroDabSat] relay bytes=%d"%count,file=sys.stderr,flush=True)
                        finished.set()

    worker = threading.Thread(target=serve,daemon=True)
    worker.start()
    try:
        # Keep the player's control stdin open. Audio reaches it only via HTTP.
        url = "http://127.0.0.1:%d%s" % (port,path)
        print("[RetroDabSat] ExtePlayer3, %s -> timestamped MPEG-TS (local only)"%fmt, file=sys.stderr,flush=True)
        proc = subprocess.Popen([player,url],stdin=subprocess.PIPE)
        deadline = time.monotonic()+15
        while not stop.is_set():
            rc = proc.poll()
            if rc is not None:
                print("[RetroDabSat] ExtePlayer3 exit %s" % rc,file=sys.stderr,flush=True)
                return rc if rc>0 else (0 if finished.is_set() and not failure else 1)
            if not started.is_set() and time.monotonic()>deadline:
                raise RuntimeError("ExtePlayer3 did not open local audio stream")
            if finished.is_set():
                if failure:
                    raise RuntimeError("; ".join(failure))
                # Let the player drain the last buffered TS packets.
                try:
                    return proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    return 0
            stop.wait(0.2)
        return 0
    except (OSError, RuntimeError) as error:
        print("[RetroDabSat] external audio error: "+str(error),file=sys.stderr,flush=True)
        return 1
    finally:
        stop.set()
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            except ProcessLookupError:
                pass
        if proc is not None and proc.stdin is not None:
            proc.stdin.close()
        server.close()
        worker.join(timeout=1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--format",choices=tuple(STREAM_TYPES),required=True)
    parser.add_argument("--player",required=True)
    args = parser.parse_args()
    return run(args.player,args.format,sys.stdin.fileno())


if __name__ == "__main__":
    sys.exit(main())
