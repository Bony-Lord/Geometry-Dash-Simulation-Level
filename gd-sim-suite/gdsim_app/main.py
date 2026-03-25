from __future__ import annotations

import argparse
import tkinter as tk

from .app import GDSimDesktopApp



def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="GD Sim Desktop GUI")
    ap.add_argument("--gmd", help="Optional .gmd file to load on startup")
    ap.add_argument("--macro", help="Optional macro json to load on startup")
    ap.add_argument("--smoke-test", action="store_true", help="Automatically close shortly after launch for CI smoke tests")
    ap.add_argument("--autoclose-ms", type=int, default=900, help="Close delay used with --smoke-test")
    return ap



def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = tk.Tk()
    app = GDSimDesktopApp(root, preload_gmd=args.gmd, preload_macro=args.macro)
    if args.smoke_test:
        root.after(max(150, args.autoclose_ms), root.destroy)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
