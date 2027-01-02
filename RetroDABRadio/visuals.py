"""Station logos: explicit local picons or RadioDNS SPI, never guess from artwork.
Network work runs outside Enigma2's GUI thread. All files are bounded.
"""
import glob
import hashlib
import ipaddress
import json
import os
import re
import socket
import tempfile
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from .storage import DATA_DIR, ELENCHI

LOGOS = os.path.join(DATA_DIR, "logos")
CACHE = os.path.join(LOGOS, "cache")
OFFLINE = os.path.join(DATA_DIR, "artwork-offline")
MAX_IMAGE = 750000
MAX_XML = 2000000
MAX_CACHE = 250
UA = "RetroDABRadio/2.6.0"
HEX4 = re.compile(r"[0-9a-f]{4}")
HOST = re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.I)


def online():
    return not os.path.exists(OFFLINE)


def norm(value):
    return " ".join(str(value or "").casefold().split())


def digest(*parts):
    return hashlib.sha256("\0".join(str(p or "") for p in parts).encode("utf-8")).hexdigest()[:32]


def portable_key(filename, ensemble, station):
    return digest("portable", os.path.basename(filename), ensemble.get("dest"),
                  station.get("sid") or station.get("src"), station.get("subch"))


def native_key(reference):
    return digest("native", reference)


def identity(ensemble, station):
    eid = str(ensemble.get("eid") or "").lower()
    sid = str(station.get("sid") or "").lower()
    ecc = str(station.get("ecc") or ensemble.get("ecc") or "").lower()
    if not HEX4.fullmatch(eid) or not HEX4.fullmatch(sid) or not re.fullmatch(r"[0-9a-f]{2}", ecc):
        return None
    # service_rows() lists primary audio components only (SCIdS=0).
    return (sid[0] + ecc, eid, sid, "0")


def valid_image(blob):
    if not blob or len(blob) > MAX_IMAGE:
        return None
    if blob.startswith(b"\x89PNG\r\n\x1a\n") and len(blob) >= 24 and blob[12:16] == b"IHDR":
        w, h = int.from_bytes(blob[16:20], "big"), int.from_bytes(blob[20:24], "big")
        return "png" if 0 < w <= 1600 and 0 < h <= 1600 else None
    if blob.startswith(b"\xff\xd8") and blob.endswith(b"\xff\xd9"):
        i = 2
        while i + 4 < len(blob):
            if blob[i] != 255:
                break
            while i < len(blob) and blob[i] == 255:
                i += 1
            if i >= len(blob):
                break
            marker = blob[i]; i += 1
            if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
                continue
            if i + 2 > len(blob):
                break
            n = int.from_bytes(blob[i:i+2], "big")
            if n < 2 or i+n > len(blob):
                break
            if marker in (0xC0,0xC1,0xC2,0xC3,0xC5,0xC6,0xC7,0xC9,0xCA,0xCB,0xCD,0xCE,0xCF) and n >= 7:
                h = int.from_bytes(blob[i+3:i+5], "big")
                w = int.from_bytes(blob[i+5:i+7], "big")
                return "jpg" if 0 < w <= 1600 and 0 < h <= 1600 else None
            if marker == 0xDA:
                break
            i += n
    return None


def local_logo(key, eid=None, sid=None, ref=None):
    """Manual per-key or EId/SId overrides take precedence over cached logos."""
    candidates = []
    if re.fullmatch(r"[0-9a-f]{32}", key or ""):
        candidates.extend(os.path.join(LOGOS, key + "." + ext) for ext in ("png","jpg"))
    eid, sid = str(eid or "").lower(), str(sid or "").lower()
    if HEX4.fullmatch(eid) and HEX4.fullmatch(sid):
        candidates.extend(os.path.join(LOGOS, eid+"_"+sid+"."+ext) for ext in ("png","jpg"))
    if ref:
        try:
            from Components.Renderer.Picon import getPiconName
            p = getPiconName(ref)
            if p: candidates.append(p)
        except Exception:
            pass
    if re.fullmatch(r"[0-9a-f]{32}", key or ""):
        candidates.extend(os.path.join(CACHE, key + "." + ext) for ext in ("png","jpg"))
    for path in candidates:
        try:
            if os.path.isfile(path) and 0 < os.path.getsize(path) <= MAX_IMAGE:
                return path
        except OSError:
            pass
    return None


def save_logo(key, blob):
    ext = valid_image(blob)
    if not ext or not re.fullmatch(r"[0-9a-f]{32}", key or ""):
        return None
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, key+"."+ext)
    fd, temp = tempfile.mkstemp(prefix=".logo-",dir=CACHE)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(blob)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp): os.unlink(temp)
    try:
        files = [p for p in glob.glob(os.path.join(CACHE,"*")) if re.fullmatch(r"[0-9a-f]{32}\.(png|jpg)",os.path.basename(p))]
        for old in sorted(files,key=os.path.getmtime)[:-MAX_CACHE]:
            if old != path:
                try: os.unlink(old)
                except OSError: pass
    except OSError:
        pass
    return path


def check_url(url):
    p = urlsplit(url)
    host = p.hostname or ""
    if (p.scheme not in ("http","https") or not HOST.fullmatch(host)
            or p.username or p.password or p.port not in (None,80,443)
            or host.endswith((".local",".localhost",".internal",".lan",".home"))
            or not re.search(r"[a-z]",host.rsplit(".",1)[-1])):
        raise ValueError("Invalid metadata URL")
    # Refuse local/private targets, including redirects.
    addresses=socket.getaddrinfo(host,p.port or (443 if p.scheme=="https" else 80),type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Non-public metadata endpoint")
    return url


class PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def read_url(url, limit, timeout=5):
    """Bounded HTTP(S) fetch with validation of initial and redirect destinations."""
    check_url(url)
    with build_opener(PublicRedirect()).open(Request(url,headers={"User-Agent":UA,"Accept":"*/*"}),timeout=timeout) as response:
        raw = response.read(limit+1)
        if len(raw)>limit: raise ValueError("Metadata too large")
        return raw


def dns_entries(name, rrtype):
    # JSON DNS-over-HTTPS avoids an extra dnspython dependency on either image.
    query = "https://dns.google/resolve?" + urlencode({"name":name,"type":rrtype})
    data = json.loads(read_url(query,65536))
    if data.get("Status") != 0:
        return []
    return data.get("Answer",[]) or []


def local_tag(element):
    return element.tag.rsplit("}",1)[-1] if isinstance(element.tag,str) else ""


def logo_urls(raw,bearer,base):
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        return []
    root = ET.fromstring(raw)
    candidates=[]
    for service in root.iter():
        if local_tag(service)!="service": continue
        if not any(local_tag(e)=="bearer" and (e.get("id") or "").lower()==bearer for e in service.iter()):
            continue
        for md in service:
            if local_tag(md)!="mediaDescription": continue
            for media in md:
                if local_tag(media)!="multimedia": continue
                try:
                    w,h=int(media.get("width","0")),int(media.get("height","0"))
                except ValueError: continue
                url=media.get("url") or ""
                mime=(media.get("mimeValue") or "").lower()
                if not url or w<=0 or h<=0 or w>1600 or h>1600: continue
                if mime and mime not in ("image/png","image/jpeg","image/jpg"): continue
                # Prefer a square logo near 300 pixels; retain wide logo proportions.
                score=(abs(w-h)/max(w,h)*200+abs(max(w,h)-300))
                candidates.append((score,urljoin(base,url)))
    return [u for _,u in sorted(set(candidates))][:4]


def resolve_logo(bearer_tuple):
    if not online() or not bearer_tuple:
        return None
    gcc,eid,sid,scids=bearer_tuple
    if not re.fullmatch(r"[0-9a-f]{3}\.[0-9a-f]{4}\.[0-9a-f]{4}\.0",".".join(bearer_tuple)):
        return None
    bearer="dab:"+".".join(bearer_tuple)
    fqdn=".".join((scids,sid,eid,gcc,"dab.radiodns.org"))
    try:
        answers=dns_entries(fqdn,"CNAME")
        domains=[str(r.get("data","")).rstrip(".").lower() for r in answers if r.get("type")==5]
        for domain in domains[-1:]:
            if not HOST.fullmatch(domain): continue
            for kind,scheme,port in (("radiospi","https",443),("radioepg","http",80)):
                rows=[]
                for rr in dns_entries("_"+kind+"._tcp."+domain,"SRV"):
                    if rr.get("type")!=33: continue
                    try:
                        pri,weight,p,host=str(rr.get("data","")).split()
                        host=host.rstrip(".")
                        if int(p)==port and HOST.fullmatch(host):
                            rows.append((int(pri),-int(weight),host))
                    except (ValueError,TypeError):
                        continue
                for _,__,host in sorted(rows)[:2]:
                    base=scheme+"://"+host+"/radiodns/spi/3.1/SI.xml"
                    try:
                        for url in logo_urls(read_url(base,MAX_XML),bearer,base):
                            try:
                                raw=read_url(url,MAX_IMAGE)
                                if valid_image(raw): return raw
                            except Exception:
                                continue
                    except Exception:
                        continue
    except Exception as error:
        print("[RetroDAB] RadioDNS:",error)
    return None


def lookup(key,eid=None,sid=None,ref=None,bearer=None):
    path=local_logo(key,eid,sid,ref)
    if path: return path
    raw=resolve_logo(bearer)
    return save_logo(key,raw) if raw else None


def match_native(name, frequency_key):
    """Use only a unique matching service in a locally scanned exact transponder.
    Never infer a country from a name or from satellite position.
    """
    if not frequency_key or not frequency_key[1]: return None
    pos,khz,pol,isi=frequency_key
    if pos is None: return None
    hits={}
    for path in glob.glob(os.path.join(ELENCHI,"*.json")):
        try:
            if os.path.getsize(path)>MAX_XML: continue
            with open(path,encoding="utf-8") as f: data=json.load(f)
            tp=data.get("transponder",{})
            sat=str(tp.get("sat",""))
            if not re.fullmatch(r"\d+(?:\.\d+)?[EW]",sat,re.I): continue
            orbit=int(round(float(sat[:-1])*10))*(1 if sat[-1].upper()=="E" else -1)%3600
            freq=int(round(float(tp["freq"])*1000))
            # Native feed index may use half MHz precision; allow 500 kHz only.
            if orbit!=pos or abs(freq-khz)>500 or str(tp.get("pol","")).upper()!=pol.upper(): continue
            scan_isi=tp.get("isi",tp.get("inputStreamId"))
            if scan_isi is None:
                m=re.search(r"-IS(\d+)",os.path.basename(path),re.I)
                scan_isi=int(m.group(1)) if m else -1
            if int(scan_isi)!=isi: continue
            for en in data.get("ensembles",[]):
                for station in en.get("services",[]):
                    if norm(station.get("name"))!=norm(name): continue
                    b=identity(en,station)
                    k=portable_key(path,en,station)
                    hits[k]=(k,en.get("eid"),station.get("sid"),b)
        except (OSError,ValueError,TypeError,KeyError):
            continue
    return next(iter(hits.values())) if len(hits)==1 else None


def native_lookup(reference,name,freq):
    key=native_key(reference)
    existing=local_logo(key,ref=reference)
    if existing: return existing
    match=match_native(name,freq)
    if not match: return None
    other,eid,sid,bearer=match
    path=lookup(other,eid,sid,bearer=bearer)
    if path and os.path.isfile(path):
        # Cache the native reference too; never modify standard Enigma2 picons.
        try:
            with open(path,"rb") as f: raw=f.read(MAX_IMAGE+1)
            return save_logo(key,raw)
        except OSError:
            pass
    return None
