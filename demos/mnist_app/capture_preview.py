"""Briefly render a separate preview window; leave any user app instance intact."""
import ctypes as c
from ctypes import wintypes as w
import gc
import struct
import time
import tkinter as tk
import zlib

from app import App
from model import HERE


def main():
    root=tk.Tk()
    app=App(root)
    root.geometry('1160x830+20+20')
    root.attributes('-topmost',True)
    try:
        end=time.monotonic()+10
        while time.monotonic()<end:
            root.update()
            if time.monotonic()>end-9 and not app.busy and app.reference:
                break
            time.sleep(.03)
        if app.busy or app.rtl_result is None:
            raise ValueError('Preview did not load verified sample data')
        for widget in (app.export_button,app.status_label,app.preview,app.phase_info):
            bottom=widget.winfo_rooty()-root.winfo_rooty()+widget.winfo_height()
            if bottom>root.winfo_height()-10:
                raise ValueError('Widget clipped: '+str(widget))
        width,height=root.winfo_width(),root.winfo_height()
        u,g=c.windll.user32,c.windll.gdi32
        u.GetDC.argtypes=[w.HWND];u.GetDC.restype=w.HDC
        u.ReleaseDC.argtypes=[w.HWND,w.HDC]
        g.BitBlt.argtypes=[w.HDC,c.c_int,c.c_int,c.c_int,c.c_int,w.HDC,c.c_int,c.c_int,w.DWORD]
        g.CreateCompatibleDC.argtypes=[w.HDC];g.CreateCompatibleDC.restype=w.HDC
        g.CreateCompatibleBitmap.argtypes=[w.HDC,c.c_int,c.c_int];g.CreateCompatibleBitmap.restype=w.HBITMAP
        g.SelectObject.argtypes=[w.HDC,w.HGDIOBJ];g.SelectObject.restype=w.HGDIOBJ
        g.DeleteObject.argtypes=[w.HGDIOBJ];g.DeleteDC.argtypes=[w.HDC]
        g.GetDIBits.argtypes=[w.HDC,w.HBITMAP,w.UINT,w.UINT,c.c_void_p,c.c_void_p,w.UINT]
        hwnd=0
        dc=u.GetDC(hwnd)
        memory=g.CreateCompatibleDC(dc)
        bitmap=g.CreateCompatibleBitmap(dc,width,height)
        previous=g.SelectObject(memory,bitmap)
        try:
            root.update()
            if not g.BitBlt(memory,0,0,width,height,dc,root.winfo_rootx(),root.winfo_rooty(),0x00CC0020):
                raise ValueError('Screen capture failed')
            # BITMAPINFOHEADER, top-down 32-bit BGRA.
            header=c.create_string_buffer(struct.pack('<IiiHHIIiiII',40,width,-height,1,32,0,width*height*4,0,0,0,0))
            pixels=c.create_string_buffer(width*height*4)
            g.SelectObject(memory,previous)
            if g.GetDIBits(memory,bitmap,0,height,pixels,header,0)!=height:
                raise ValueError('GetDIBits failed')
            raw=pixels.raw
            rows=[]
            for y in range(height):
                row=raw[y*width*4:(y+1)*width*4]
                rgb=bytearray(width*3)
                rgb[0::3]=row[2::4];rgb[1::3]=row[1::4];rgb[2::3]=row[0::4]
                rows.append(b'\0'+rgb)
            def chunk(name,data):
                return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
            png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))
            png+=chunk(b'IDAT',zlib.compress(b''.join(rows)))+chunk(b'IEND',b'')
            (HERE/'PREVIEW.png').write_bytes(png)
            print(f'PASS: {width}x{height}, controls fit, app preview saved.')
        finally:
            g.SelectObject(memory,previous)
            g.DeleteObject(bitmap);g.DeleteDC(memory);u.ReleaseDC(hwnd,dc)
    finally:
        app.close()
        app=None;root=None
        gc.collect()


if __name__=='__main__':
    main()
