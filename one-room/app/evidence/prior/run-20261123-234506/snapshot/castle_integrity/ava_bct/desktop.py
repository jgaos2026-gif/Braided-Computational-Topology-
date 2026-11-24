from __future__ import annotations
import os, threading, tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
from .core import BCTSystem

class Desktop:
    def __init__(self, root: tk.Tk, system: BCTSystem):
        self.root=root; self.system=system
        root.title("AVA / OASIS Desktop Launcher")
        root.geometry("620x420")
        root.configure(bg="#101827")
        tk.Label(root,text="AVA / OASIS",font=("Segoe UI",24,"bold"),fg="white",bg="#101827").pack(pady=(24,4))
        tk.Label(root,text="BCT · Phoenix Castle · Local-first control environment",font=("Segoe UI",10),fg="#b8c7d9",bg="#101827").pack(pady=(0,20))
        for title,desc,fn in [("CONTROL ROOM","System status, patrol and operations",self.control),("PROOF ROOM","Integrity scans, fault injection and recovery",self.proof),("BRAID ROOM","Cold / Warm / Hot memory operations",self.braid)]:
            b=tk.Button(root,text=f"{title}\n{desc}",command=fn,bg="#20334c",fg="white",activebackground="#345477",activeforeground="white",font=("Segoe UI",12,"bold"),relief="flat",height=3)
            b.pack(fill="x",padx=35,pady=7)
        self.status=tk.StringVar(value="Local data root: "+str(system.paths.root))
        tk.Label(root,textvariable=self.status,fg="#9fb1c6",bg="#101827",wraplength=560).pack(pady=15)

    def window(self,title):
        w=tk.Toplevel(self.root); w.title(title); w.geometry("760x560"); w.configure(bg="#111b2a")
        return w
    def log_box(self,w):
        t=tk.Text(w,bg="#0b1220",fg="#d9e5f2",insertbackground="white",font=("Consolas",10),wrap="word")
        t.pack(fill="both",expand=True,padx=14,pady=14); return t
    def control(self):
        w=self.window("AVA Control Room"); t=self.log_box(w)
        def refresh():
            t.delete("1.0","end"); t.insert("end",str(self.system.status())+"\n\nRecent events:\n")
            for e in self.system.ledger.recent(): t.insert("end",f"{e['timestamp_utc']} | {e['event_type']} | {e['section']} | {e['event_hash'][:16]}…\n")
        ttk.Button(w,text="REFRESH STATUS",command=refresh).pack(pady=(0,12)); refresh()
    def proof(self):
        w=self.window("AVA Proof Room"); t=self.log_box(w)
        bar=ttk.Frame(w); bar.pack(fill="x",padx=12)
        def scan():
            section=simpledialog.askstring("Section","Section name to scan:",initialvalue="demo",parent=w)
            if section:
                result=self.system.scan_section(section); t.insert("end",f"\n{result}\n")
        def inject():
            section=simpledialog.askstring("Section","Existing section:",initialvalue="demo",parent=w)
            name=simpledialog.askstring("File","Existing filename:",initialvalue="sample.txt",parent=w)
            if section and name:
                try: t.insert("end",f"\n{self.system.inject_corruption(section,name)}\n")
                except Exception as e: messagebox.showerror("Injection refused",str(e),parent=w)
        def restore():
            section=simpledialog.askstring("Section","Section to recover:",initialvalue="demo",parent=w)
            if not section:
                return
            voters_raw=simpledialog.askstring("SB712 quorum","Two distinct Castle voter names, comma-separated\n(allowed: castle_alpha, castle_beta, castle_gamma):",initialvalue="",parent=w)
            if voters_raw is None:
                return
            voters=[v.strip() for v in voters_raw.split(",") if v.strip()]
            try:
                result=self.system.recover_section(section,voters)
                t.insert("end",f"Recovery: {result}\n")
            except Exception as e: messagebox.showerror("Recovery blocked",str(e),parent=w)
        for label,fn in [("SCAN SECTION",scan),("INJECT TEST CORRUPTION",inject),("PHOENIX RECOVER",restore)]: ttk.Button(bar,text=label,command=fn).pack(side="left",padx=4,pady=8)
        t.insert("end","Proof Room ready. Scans require a baseline checkpoint. Test only in managed sections.\n")
    def braid(self):
        w=self.window("AVA Braid Room"); t=self.log_box(w)
        def setup_demo():
            try:
                section="demo"; name="sample.txt"
                result=self.system.put_cold(section,name,b"AVA BCT demo memory record\n")
                warm=self.system.stage_warm(section,name); hot=self.system.load_hot(section,name)
                cp=self.system.checkpoint(section,"demo-healthy")
                t.insert("end",f"COLD: {result}\nWARM: {warm}\nHOT: {hot}\nCASTLE: {cp}\n")
            except Exception as e: messagebox.showerror("Braid operation failed",str(e),parent=w)
        ttk.Button(w,text="CREATE DEMO MEMORY + CASTLE CHECKPOINT",command=setup_demo).pack(pady=8)
        t.insert("end","Cold = durable managed files. Warm = SSD staging. Hot = bounded local working copy.\n")
