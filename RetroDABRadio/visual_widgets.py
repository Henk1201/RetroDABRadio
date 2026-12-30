"""Small common Enigma2 UI adapter, with plain-list fallback on older images."""
import os
import queue
import threading
import time
from Components.MenuList import MenuList
from enigma import eTimer, ePicLoad
from .layout import xy
from . import visuals


class VisualRequest:
    """One bounded worker at a time; stale requests never update the GUI."""
    def __init__(self, screen, widget, size, on_show=None):
        self.screen=screen
        self.widget=widget
        self.size=size
        self.on_show=on_show
        self.generation=0
        self.key=None
        self.job=None
        self.thread=None
        self.results=queue.Queue()
        self.closed=False
        self.timer=eTimer()
        self.timer.callback.append(self.poll)
        self.decoders={}
        screen.onLayoutFinish.append(self.start)
        screen.onClose.append(self.close)

    def start(self):
        if not self.closed:
            self.screen[self.widget].hide()
            self.timer.start(500,False)

    def clear(self):
        self.generation+=1
        self.key=None
        self.job=None
        try: self.screen[self.widget].hide()
        except Exception: pass

    def request(self,key,job):
        if self.closed or key==self.key: return
        self.clear()
        if key is not None:
            self.key=key
            self.job=job

    def poll(self):
        if self.closed: return
        while True:
            try: gen,path=self.results.get_nowait()
            except queue.Empty: break
            if gen==self.generation and path:
                self.decode(gen,path)
        # Keep each ePicLoad alive until its callback; bound memory if a driver fails.
        for k,(_,started) in list(self.decoders.items()):
            if time.monotonic()-started>15:
                self.decoders.pop(k,None)
        if self.job is not None and (self.thread is None or not self.thread.is_alive()):
            gen,job,results=self.generation,self.job,self.results
            self.job=None
            def load():
                path=None
                try: path=job()
                except Exception as error: print("[RetroDAB] artwork:",error)
                results.put((gen,path))
            self.thread=threading.Thread(target=load,daemon=True)
            self.thread.start()

    def decode(self,gen,path):
        try:
            if not os.path.isfile(path): return
            # One independent decoder per generation. No stale callback can show a previous station.
            pic=ePicLoad()
            self.decoders[gen]=(pic,time.monotonic())
            def done(*args):
                self.decoders.pop(gen,None)
                if self.closed or gen!=self.generation: return
                try:
                    ptr=pic.getData()
                    widget=self.screen[self.widget]
                    if ptr is not None and widget.instance is not None:
                        widget.instance.setPixmap(ptr)
                        widget.show()
                        if self.on_show: self.on_show()
                except Exception as error: print("[RetroDAB] display:",error)
            pic.PictureData.get().append(done)
            w,h=self.size()
            pic.setPara((w,h,1,1,False,1,"#00000000"))
            result=pic.startDecode(path)
            if result not in (0,None):
                self.decoders.pop(gen,None)
        except Exception as error:
            print("[RetroDAB] decode:",error)

    def close(self):
        self.closed=True
        self.timer.stop()
        self.clear()
        self.decoders.clear()


def create_logo_list(logo_for_row,height=50,width=580):
    """Reuse the original row tuples, so OK, scanning and selection stay unchanged."""
    try:
        from enigma import eListboxPythonMultiContent,gFont,RT_HALIGN_LEFT,RT_VALIGN_CENTER
        from Components.MultiContent import MultiContentEntryText,MultiContentEntryPixmapAlphaTest
        from Tools.LoadPixmap import LoadPixmap
        try:
            from enigma import BT_SCALE, BT_KEEP_ASPECT_RATIO
            flags=BT_SCALE|BT_KEEP_ASPECT_RATIO
        except ImportError:
            flags=0
        component=MenuList([],content=eListboxPythonMultiContent)
        component.l.setFont(0,gFont("Regular",max(12,xy(0,29)[1])))
        component.l.setItemHeight(max(24,xy(0,height)[1]))
        def build(*row):
            pic=None
            # Some image versions pass a tuple as one argument.
            if len(row)==1 and isinstance(row[0],(tuple,list)):
                row=tuple(row[0])
            if not row: return [None]
            try:
                path=logo_for_row(row)
                if path and flags:
                    pic=LoadPixmap(path=path,cached=True)
            except Exception:
                pass
            h=xy(0,height)[1]
            w=xy(width,0)[0]
            x=xy(8,0)[0]
            result=[None]
            if pic is not None:
                sz=xy(68,height-6)
                result.append(MultiContentEntryPixmapAlphaTest(pos=(x,xy(0,3)[1]),size=sz,png=pic,flags=flags))
                x+=xy(76,0)[0]
            result.append(MultiContentEntryText(pos=(x,0),size=(max(10,w-x-xy(18,0)[0]),h),font=0,
                                                flags=RT_HALIGN_LEFT|RT_VALIGN_CENTER,text=str(row[0])))
            return result
        component.l.setBuildFunc(build)
        return component
    except Exception as error:
        print("[RetroDAB] Logo list fallback:",error)
        return MenuList([])


def refresh_logo_list(component):
    try:
        component.l.invalidate()
    except Exception:
        try: component.l.invalidateEntry(component.getSelectionIndex())
        except Exception: pass
