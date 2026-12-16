#!/usr/bin/env python3
"""Write a debug copy of a ROM for testing: the game starts in its own debug mode (EVENT DEBUG and SOUND DEBUG).

    python3 -I tools/emu/debug_rom.py [ROM]        # default: build/oshare-en.gbc; writes build/debug/<name>-debug.gbc

This is the Game Boy Game Genie code 042-01F-A26: at ROM 0x0201 `LD A,$13` becomes `LD A,$04`, the value stored in the
mode flag at WRAM 0xC0A7. Play it with `tools/emu/drive.py --rom build/debug/oshare-en-debug.gbc`. The copy is for local
testing only and is never published.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'build' / 'oshare-en.gbc'
    rom = bytearray(src.read_bytes())
    if rom[0x201] != 0x13:
        sys.exit(f'{src.name}: byte 0x0201 is {rom[0x201]:#04x}, expected 0x13 (not this game, or already patched)')
    rom[0x201] = 0x04
    out = ROOT / 'build' / 'debug' / (src.stem + '-debug.gbc')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(rom)
    print(out)


if __name__ == '__main__':
    main()
