#!/usr/bin/env python3
"""Copy one debug quest into an unused slot of the regular 3DS card file."""
import argparse
from pathlib import Path
import shutil
import struct

HEADER = 120
SECTOR = 0x2000
QUEST = 0xA94
DATA = 8
NAME = 0x1B4


def quest_checksum(quest):
    data = quest[:-8]
    high = sum(data) & 0xFFFFFFFF
    low = (-sum(data) - len(data)) & 0xFFFFFFFF
    return struct.pack('>II', high, low)


def sector_checksum(sector):
    data = sector[:-4]
    high = low = 0
    for offset in range(0, len(data), 2):
        word = (data[offset] << 8) | data[offset + 1]
        high = (high + word) & 0xFFFF
        low = (low + (~word)) & 0xFFFF
    return struct.pack('<I', (high << 16) | low)


def parse(path):
    raw = bytearray(path.read_bytes())
    if len(raw) != HEADER + 4 * SECTOR or raw[:8] != b'DSVCARD1' or raw[8:12] != b'\x01\0\0\0':
        raise ValueError(f'{path}: unsupported card container')
    for base in (HEADER + 2 * SECTOR, HEADER + 3 * SECTOR):
        sector = raw[base:base + SECTOR]
        if sector_checksum(sector) != sector[-4:]:
            raise ValueError(f'{path}: invalid sector checksum at {base:#x}')
        for slot in range(3):
            at = base + DATA + slot * QUEST
            quest = raw[at:at + QUEST]
            if quest_checksum(quest) != quest[-8:]:
                raise ValueError(f'{path}: invalid quest checksum in slot {slot + 1}')
    return raw


def name(quest):
    return quest[NAME:NAME + 17].split(b'\0', 1)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('regular', type=Path)
    parser.add_argument('debug', type=Path)
    args = parser.parse_args()
    regular = parse(args.regular)
    debug = parse(args.debug)
    source = debug[HEADER + 2 * SECTOR + DATA:HEADER + 2 * SECTOR + DATA + QUEST]
    if not name(source):
        raise ValueError('debug slot 1 has no named quest')
    slots = []
    for slot in range(3):
        at = HEADER + 2 * SECTOR + DATA + slot * QUEST
        slots.append(name(regular[at:at + QUEST]))
    empty = next((slot for slot, value in enumerate(slots) if not value), None)
    if empty is None:
        raise ValueError('regular card has no empty quest slot; no save changed')
    backup = args.regular.with_suffix(args.regular.suffix + '.before-debug-merge')
    if backup.exists():
        raise ValueError(f'backup already exists: {backup}')
    for sector_index in (2, 3):
        base = HEADER + sector_index * SECTOR
        at = base + DATA + empty * QUEST
        regular[at:at + QUEST] = source
        regular[base + SECTOR - 4:base + SECTOR] = sector_checksum(regular[base:base + SECTOR])
    pending = args.regular.with_suffix(args.regular.suffix + '.merge-pending')
    shutil.copy2(args.regular, backup)
    pending.write_bytes(regular)
    parse(pending)
    pending.replace(args.regular)
    print(f'Copied debug quest into regular slot {empty + 1}; backup: {backup}')


if __name__ == '__main__':
    main()
