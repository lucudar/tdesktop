'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Cuts the linker map down to what telewhite_symbolize.py reads: the head
of the map and one line for each address of a function, with a name of
at most 120 characters. The whole map is over 2 GB and the release of
telewhite-build can't pack such a file, the cut one is a tenth of it.

    python telewhite_map_compact.py <folder of the build>

Every Telewhite.map and Telegram.map under the folder is cut in place.
A map that could not be cut is removed, so that the release goes
without the map and not with a broken one. Never fails the build.
'''
import os
import re
import sys

NAMES = ('telewhite.map', 'telegram.map')
SYMBOL = re.compile(
    r'^\s*([0-9a-fA-F]{4}):([0-9a-fA-F]{8})\s+(\S+)\s+([0-9a-fA-F]{8,16})'
    r'\s+f(?:\s|$)')
NAME_LIMIT = 120
SIZE_LIMIT = 1500 * 1024 * 1024


def compact(path):
    cut = path + '.cut'
    seen = set()
    kept = 0
    head = True
    with open(path, encoding='utf-8', errors='replace') as source, \
            open(cut, 'w', encoding='utf-8', newline='\n') as target:
        for line in source:
            if head:
                target.write(line.rstrip() + '\n')
                if 'Preferred load address is' in line:
                    head = False
                continue
            match = SYMBOL.match(line)
            if not match:
                continue
            address = match.group(4)
            if address in seen:
                continue
            seen.add(address)
            target.write(' %s:%s %s %s f\n' % (
                match.group(1),
                match.group(2),
                match.group(3)[:NAME_LIMIT],
                address))
            kept += 1
    if head or not kept:
        raise ValueError('not a linker map, or no functions in it')
    if os.path.getsize(cut) > SIZE_LIMIT:
        raise ValueError('the cut map is still too large')
    os.replace(cut, path)
    return kept


def main(folder):
    for base, _, files in os.walk(folder):
        for name in files:
            if name.lower() not in NAMES:
                continue
            path = os.path.join(base, name)
            try:
                was = os.path.getsize(path)
                kept = compact(path)
                print('Telewhite map: %s, %d MB -> %d MB, %d functions.' % (
                    path,
                    was // (1024 * 1024),
                    os.path.getsize(path) // (1024 * 1024),
                    kept))
            except Exception as error:
                print('Telewhite map: %s is removed, %s' % (path, error))
                for broken in (path, path + '.cut'):
                    try:
                        os.remove(broken)
                    except OSError:
                        pass


if __name__ == '__main__':
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else '.')
    except Exception as error:
        print('Telewhite map: %s' % error)
    sys.exit(0)
