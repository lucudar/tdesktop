'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 60, by the numbers of telewhite_perf.txt of the build b72 (50
minutes). The frost and the closing of the main menu got faster, but
the long events stayed: 199 ms before the news, 124-164 ms before a
heavy chat, 187 ms at the first letter of the search. The grabs take
1-5 ms of them, and reading the code twice did not show what the rest
is. So the build tells it itself.

While an event takes over 12 ms, a thread on the side stops the main
one for a moment every 8 ms, copies its stack and writes the places of
the stack to telewhite_stalls.txt (telewhite_stall.h). The linker map
is on again to turn the places into names: it was off since the batch
44, the map is over 2 GB and the release can't pack it, so right after
the link it is cut down to the functions (telewhite_map_compact.py).

While a layer or the main menu is shown whole, the frost under it
covers the window, and still every frame painted the chats list under
the frost (5.3 ms a frame). The background of the layers says it is
opaque then.

The copy of the window for the main menu was checked for see-through
pixels and converted by QPixmap, the window has none. The files of the
frames and of the stacks keep the lines before in a second file.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_60.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch59
from telewhite_patch_batch48 import _edit, _place

LIVE_H = 'Telegram/SourceFiles/telewhite/telewhite_live.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
SANDBOX = 'Telegram/SourceFiles/core/sandbox.cpp'
LAYER = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'
CMAKE = 'Telegram/CMakeLists.txt'

STALL = []

_place(
    STALL,
    SANDBOX,
    r'''#include "telewhite/telewhite_live.h"''',
    r'''#include "telewhite/telewhite_live.h"
#include "telewhite/telewhite_stall.h"''')

_place(
    STALL,
    SANDBOX,
    r'''	const Telewhite::PerfEventScope telewhiteTimed(receiver, e);''',
    r'''	const Telewhite::PerfEventScope telewhiteTimed(receiver, e);
	// Telewhite, batch 60: the stack of a long event goes to a file.
	const Telewhite::StallScope telewhiteStall(receiver, e);''')

_place(
    STALL,
    SNOWFALL,
    r'''perf.header = u"batch 59, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 60, scale %1, ratio %2"_q.arg(''')

_place(
    STALL,
    LIVE_H,
    r'''	auto file = QFile(perf.path);
	const auto large = (file.size() > 256 * 1024);
	if (file.open(large
		? QIODevice::OpenMode(QIODevice::WriteOnly)
		: (QIODevice::WriteOnly | QIODevice::Append))) {''',
    r'''	auto file = QFile(perf.path);
	if (file.size() > 256 * 1024) {
		// Batch 60: two files, the lines before this one are kept.
		auto old = perf.path;
		old.replace(QStringLiteral(".txt"), QStringLiteral("_old.txt"));
		QFile::remove(old);
		QFile::rename(perf.path, old);
		perf.headerWritten = false;
	}
	if (file.open(QIODevice::WriteOnly | QIODevice::Append)) {''')

MAP = []

_edit(
    CMAKE,
    r'''    # Batch 44: off, the map is over 2 GB and the release can't pack it.
    # target_link_options(Telegram PRIVATE /MAP)''',
    r'''    # Batch 44: off, the map is over 2 GB and the release can't pack it.
    # Batch 60: on again, right after the link the map is cut down to
    # the functions, see build/telewhite_map_compact.py.
    find_package(Python3 REQUIRED)
    target_link_options(Telegram PRIVATE /MAP)
    add_custom_command(TARGET Telegram POST_BUILD
    COMMAND
        ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/build/telewhite_map_compact.py
        ${CMAKE_BINARY_DIR}
    COMMENT
        "Cutting the linker map down to the functions."
    VERBATIM)''')

OPAQUE = []

_place(
    OPAQUE,
    LAYER,
    r'''	void telewhiteSetFrost(QImage frost) {
		_telewhiteFrost = std::move(frost);
		update();
	}''',
    r'''	void telewhiteSetFrost(QImage frost) {
		_telewhiteFrost = std::move(frost);
		setAttribute(
			Qt::WA_OpaquePaintEvent,
			hasBodyCache() || telewhiteCovers());
		update();
	}
	// Batch 60: a layer or the main menu is shown whole and the frost
	// under it covers the window: nothing under this widget is seen and
	// nothing under it has to be painted.
	[[nodiscard]] bool telewhiteCovers() const {
		return !_telewhiteFrost.isNull()
			&& Telewhite::SheetGlassEnabled()
			&& isShown()
			&& !animating()
			&& !_a_shown.animating();
	}''')

_place(
    OPAQUE,
    LAYER,
    r'''	_mainMenuCache = _specialLayerCache = _layerCache = QPixmap();
	removeBodyCache();''',
    r'''	_mainMenuCache = _specialLayerCache = _layerCache = QPixmap();
	removeBodyCache();
	// Telewhite, batch 60: see telewhiteCovers().
	setAttribute(Qt::WA_OpaquePaintEvent, telewhiteCovers());''')

_place(
    OPAQUE,
    LAYER,
    r'''	auto layerOpacity = _a_layerShown.value(_layerShown ? 1. : 0.);
	if (bgOpacity == 0.) {''',
    r'''	auto layerOpacity = _a_layerShown.value(_layerShown ? 1. : 0.);
	// Telewhite, batch 60: the widget said it covers the window and it
	// does not any more, what is under it is painted with the next frame.
	if (_bodyCache.isNull()
		&& testAttribute(Qt::WA_OpaquePaintEvent)
		&& ((bgOpacity < 1.)
			|| _telewhiteFrost.isNull()
			|| !Telewhite::SheetGlassEnabled())) {
		setAttribute(Qt::WA_OpaquePaintEvent, false);
		update();
	}
	if (bgOpacity == 0.) {''')

_place(
    OPAQUE,
    LAYER,
    r'''			bodyCache = QPixmap::fromImage(std::move(telewhiteShown));''',
    r'''			// Batch 60: the picture of the window has no see-through
			// pixels, QPixmap need not look for them and convert it.
			if (telewhiteShown.format()
				== QImage::Format_ARGB32_Premultiplied) {
				telewhiteShown.reinterpretAsFormat(QImage::Format_RGB32);
			}
			bodyCache = QPixmap::fromImage(std::move(telewhiteShown));''')

FEATURES = [
    {
        'id': 'stall-stacks',
        'title': 'the stack of the main thread while an event takes long',
        'pieces': STALL,
    },
    {
        'id': 'layer-covers',
        'title': 'nothing is painted under the frost of a shown layer',
        'pieces': OPAQUE,
    },
]

_known = {feature['id'] for feature in telewhite_patch.FEATURES}
telewhite_patch.FEATURES.extend(
    feature for feature in FEATURES
    if feature['pieces'] and feature['id'] not in _known)


if __name__ == '__main__':
    arguments = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    sys.exit(0 if telewhite_patch.run(
        root,
        check=('--check' in arguments)) else 1)
