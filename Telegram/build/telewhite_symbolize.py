'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Turns the "Telewhite.exe+0x1a2b3c" places of a crash report into function
names with the linker map of the same build. The CI of telewhite-build
links with /MAP and publishes the map as Telewhite-x64-map.zip next to the
release, take the map of exactly the build that crashed.

    python telewhite_symbolize.py Telewhite.map last_crash.txt
    python telewhite_symbolize.py Telewhite.map 0x1a2b3c 0x4d5e6f

Without a report file the offsets are taken from the command line, or
from the standard input when there are none. Prints every place as
"<module>+<offset>  <function>+<delta>  (<object file>)".
'''
import bisect
import os
import re
import sys

SYMBOL = re.compile(
    r'^\s*([0-9a-fA-F]{4}):([0-9a-fA-F]{8})\s+(\S+)\s+([0-9a-fA-F]{8,16})'
    r'(?:\s+([fi](?:\s+i)?))?\s*(\S.*)?$')
PLACE = re.compile(
    r'([\w.-]+\.(?:exe|dll))\s*\+\s*(0x[0-9a-fA-F]+)', re.IGNORECASE)
OFFSET = re.compile(r'^(?:0x)?[0-9a-fA-F]+$')


def load_map(path):
    '''Returns (module name, sorted RVAs, symbols by the RVA order).'''
    base = None
    module = ''
    symbols = {}
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if base is None:
                if 'Preferred load address is' in line:
                    base = int(line.split()[-1], 16)
                elif not module and line.strip():
                    module = line.strip()
                continue
            match = SYMBOL.match(line)
            if not match:
                continue
            section = int(match.group(1), 16)
            address = int(match.group(4), 16)
            if section == 0 or address < base:
                continue
            rva = address - base
            name = match.group(3)
            obj = (match.group(6) or '').strip()
            # The publics come first, keep them over the static duplicates.
            symbols.setdefault(rva, (name, obj))
    if base is None:
        raise ValueError(f'{path}: no "Preferred load address", not a map?')
    rvas = sorted(symbols)
    return module, rvas, [symbols[rva] for rva in rvas]


def demangle(name):
    '''A short readable form of an MSVC name, good enough for a report.

    ?paint@Widget@Ui@@... becomes Ui::Widget::paint, the arguments are
    dropped. Lambdas and templates keep their raw parts.'''
    if not name.startswith('?') or name.startswith('??_'):
        return name
    body = name[1:].split('@@', 1)[0]
    parts = [part for part in body.split('@') if part]
    if not parts:
        return name
    if parts[0].startswith('?0'):
        parts[0] = parts[1] if len(parts) > 1 else parts[0][2:]
    elif parts[0].startswith('?1'):
        parts[0] = '~' + (parts[1] if len(parts) > 1 else parts[0][2:])
    parts = [
        '(anonymous)' if part.startswith('?A0x') else part
        for part in parts
    ]
    return '::'.join(reversed(parts))


def lookup(rvas, symbols, offset):
    index = bisect.bisect_right(rvas, offset) - 1
    if index < 0:
        return None
    name, obj = symbols[index]
    return demangle(name), offset - rvas[index], obj


def main(arguments):
    if not arguments:
        print(__doc__.strip())
        return 2
    _, rvas, symbols = load_map(arguments[0])
    rest = arguments[1:]
    places = []
    if len(rest) == 1 and os.path.isfile(rest[0]):
        with open(rest[0], encoding='utf-8', errors='replace') as f:
            text = f.read()
        places = [
            (module, int(offset, 16))
            for module, offset in PLACE.findall(text)
            if module.lower() in ('telewhite.exe', 'telegram.exe')
        ]
    else:
        items = rest or sys.stdin.read().split()
        places = [
            ('Telewhite.exe', int(item, 16))
            for item in items
            if OFFSET.match(item)
        ]
    if not places:
        print('No Telewhite.exe+0x... places found.')
        return 1
    for module, offset in places:
        found = lookup(rvas, symbols, offset)
        if not found:
            print(f'{module}+{offset:#x}  ?')
            continue
        name, delta, obj = found
        suffix = f'  ({obj})' if obj else ''
        print(f'{module}+{offset:#x}  {name}+{delta:#x}{suffix}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
