'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Checks that every build time patch of Telewhite still applies to the
sources, without changing a file. Loads the patch modules in the order
Telegram/configure.py imports them, so the result is the same as in the
build. Takes seconds, the CI runs it right after the checkout.

    python Telegram/build/telewhite_check.py [--root <repository>]

Exit code 0: every feature applies. 1: some are skipped (listed above).
'''
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main(arguments):
    root = os.path.dirname(os.path.dirname(HERE))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    sys.path.insert(0, HERE)
    configure = os.path.join(os.path.dirname(HERE), 'configure.py')
    with open(configure, encoding='utf-8') as f:
        modules = re.findall(
            r'^import (telewhite_patch\w*)\s*$', f.read(), re.MULTILINE)
    if 'telewhite_patch' not in modules:
        print('::error title=Telewhite check::'
              'configure.py does not import telewhite_patch.')
        return 1
    for name in modules:
        __import__(name)
    import telewhite_patch
    ok = telewhite_patch.run(root, check=True)
    if not ok:
        print('::error title=Telewhite check::Some build time patches '
              'do not apply, see the list above.')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
