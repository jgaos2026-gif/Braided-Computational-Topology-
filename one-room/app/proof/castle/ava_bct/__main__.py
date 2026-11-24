import argparse, os
from pathlib import Path
from .core import BCTSystem
from .desktop import Desktop
import tkinter as tk

def main():
    parser=argparse.ArgumentParser(description="AVA BCT Phoenix Castle local desktop")
    parser.add_argument("--root",default=os.environ.get("AVA_BCT_HOME",str(Path.home()/"AVA_BCT")),help="Data root; preferably on the 1 TB SSD")
    args=parser.parse_args()
    system=BCTSystem(Path(args.root))
    root=tk.Tk(); Desktop(root,system); root.mainloop()
if __name__=="__main__": main()
