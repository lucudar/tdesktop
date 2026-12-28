'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 65, by three screenshots of the build b76.

The snow of the whole window was moved by a timer of the main thread
(43 long events, 0.8 s in 40 minutes of b76). It lives in its own
transparent window now and is drawn by its own thread, see
telewhite/telewhite_snow_layer.h.

The separators of a glass menu were thick bars from edge to edge.

The back button of "News" was as wide as the bar: a click in the empty
part of the bar closed the feed. The feed got its sorting: the order
and the period.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_65.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch64
from telewhite_patch_batch48 import _place

SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'
SEPARATOR = 'Telegram/lib_ui/ui/widgets/menu/menu_separator.cpp'
NEWS = 'Telegram/SourceFiles/telewhite/telewhite_news.cpp'

SNOW = []

_place(
    SNOW,
    SNOWFALL,
    r'''} // namespace

void SetupSnowfall(not_null<Ui::RpWidget*> parent) {''',
    r'''} // namespace

} // namespace Telewhite

#include "base/invoke_queued.h"
#include "telewhite/telewhite_snow_layer.h"

namespace Telewhite {
namespace {

#ifdef Q_OS_WIN
// Batch 65: the snow of the whole window in its own window and thread.
// This object only tells that window where the main one is.
class SnowLayerHost final : public QObject {
public:
	SnowLayerHost(not_null<Ui::RpWidget*> parent, Fn<void()> failed);

protected:
	bool eventFilter(QObject *o, QEvent *e) override;

private:
	void setActive(bool active);
	void syncSoon();
	void sync();
	void look();

	const not_null<Ui::RpWidget*> _parent;
	const Fn<void()> _failed;
	QPointer<QWidget> _top;
	std::unique_ptr<SnowLayer> _layer;
	double _ratio = 0.;
	bool _active = false;
	bool _broken = false;
	bool _queued = false;
	rpl::lifetime _lifetime;

};

SnowLayerHost::SnowLayerHost(
	not_null<Ui::RpWidget*> parent,
	Fn<void()> failed)
: QObject(parent.get())
, _parent(parent)
, _failed(std::move(failed)) {
	_parent->installEventFilter(this);

	EnabledValue(
		Mod::Snowfall
	) | rpl::on_next([=](bool enabled) {
		setActive(enabled);
	}, _lifetime);

	OptionValue(
		Option::SnowDensity
	) | rpl::skip(1) | rpl::on_next([=] {
		look();
	}, _lifetime);

	OptionValue(
		Option::SnowSpeed
	) | rpl::skip(1) | rpl::on_next([=] {
		look();
	}, _lifetime);

	style::PaletteChanged(
	) | rpl::on_next([=] {
		look();
	}, _lifetime);
}

bool SnowLayerHost::eventFilter(QObject *o, QEvent *e) {
	const auto type = e->type();
	if ((type == QEvent::Move) || (type == QEvent::Resize)) {
		sync();
	} else if ((type == QEvent::Show)
		|| (type == QEvent::Hide)
		|| (type == QEvent::ScreenChangeInternal)
		|| (type == QEvent::WindowStateChange)
		|| (type == QEvent::WinIdChange)
		|| (type == QEvent::ParentChange)) {
		syncSoon();
	}
	return QObject::eventFilter(o, e);
}

void SnowLayerHost::setActive(bool active) {
	if (_active == active) {
		return;
	}
	_active = active;
	if (!_active) {
		_layer = nullptr;
	}
	sync();
}

void SnowLayerHost::syncSoon() {
	if (_queued) {
		return;
	}
	_queued = true;
	InvokeQueued(this, [=] {
		_queued = false;
		sync();
	});
}

void SnowLayerHost::sync() {
	const auto top = _parent->window();
	if (_top.data() != top) {
		if (_top && (_top.data() != _parent.get())) {
			_top->removeEventFilter(this);
		}
		_top = top;
		if (top && (top != _parent.get())) {
			top->installEventFilter(this);
		}
	}
	const auto wanted = _active
		&& !_broken
		&& top
		&& top->isVisible()
		&& _parent->isVisible()
		&& !top->isMinimized()
		&& (_parent->width() > 0)
		&& (_parent->height() > 0);
	if (!wanted) {
		if (_layer) {
			_layer->setShown(false);
		}
		return;
	}
	const auto owner = reinterpret_cast<HWND>(top->winId());
	if (_layer && (_layer->owner() != owner)) {
		_layer = nullptr;
	}
	if (!_layer) {
		auto layer = std::make_unique<SnowLayer>();
		if (!layer->start(owner)) {
			_broken = true;
			if (_failed) {
				_failed();
			}
			return;
		}
		_layer = std::move(layer);
		_ratio = 0.;
	}
	const auto ratio = top->devicePixelRatioF();
	if (ratio != _ratio) {
		_ratio = ratio;
		look();
	}
	const auto origin = _parent->mapTo(top, QPoint());
	_layer->place(
		int(std::lround(origin.x() * ratio)),
		int(std::lround(origin.y() * ratio)),
		int(std::lround(_parent->width() * ratio)),
		int(std::lround(_parent->height() * ratio)));
	_layer->setShown(true);
}

void SnowLayerHost::look() {
	if (!_layer) {
		return;
	}
	const auto ratio = _top ? _top->devicePixelRatioF() : 1.;
	const auto color = FlakeColor();
	_layer->setLook(
		OptionIndex(Option::SnowDensity),
		OptionIndex(Option::SnowSpeed),
		(std::uint32_t(color.red()) << 16)
			| (std::uint32_t(color.green()) << 8)
			| std::uint32_t(color.blue()),
		int(std::lround(style::Scale() * 10. * ratio)));
}
#endif // Q_OS_WIN

} // namespace

void SetupSnowfall(not_null<Ui::RpWidget*> parent) {''')

_place(
    SNOW,
    SNOWFALL,
    r'''		PerfWatch(window);
	}
	Ui::CreateChild<SnowOverlay>(''',
    r'''		PerfWatch(window);
	}
	// Batch 65: the snow of the whole window is a window of its own
	// with a thread of its own, the widget is left for the case when
	// that window can't be made.
	const auto telewhiteOverlay = parent->lifetime().make_state<
		rpl::variable<bool>>(true);
#ifdef Q_OS_WIN
	*telewhiteOverlay = false;
	new SnowLayerHost(parent, [=] {
		*telewhiteOverlay = true;
	});
#endif // Q_OS_WIN
	Ui::CreateChild<SnowOverlay>(''')

_place(
    SNOW,
    SNOWFALL,
    r'''		EnabledValue(Mod::Snowfall),
		parent->sizeValue() | rpl::map([](QSize size) {''',
    r'''		rpl::combine(
			EnabledValue(Mod::Snowfall),
			telewhiteOverlay->value()
		) | rpl::map([](bool enabled, bool overlay) {
			return enabled && overlay;
		}),
		parent->sizeValue() | rpl::map([](QSize size) {''')

MENU = []

_place(
    MENU,
    SEPARATOR,
    r'''		p.fillRect(0, 0, width(), _height, _bg);
		p.fillRect(
			_padding.left(),
			_padding.top(),
			width() - _padding.left() - _padding.right(),
			_lineWidth,
			_fg);''',
    r'''		// Telewhite, batch 65: a thick bar from edge to edge cut the
		// glass of a menu in pieces, a hairline with insets is there.
		const auto telewhiteTop = window();
		if (telewhiteTop
			&& telewhiteTop->property("telewhiteGlassBackdrop").isValid()) {
			const auto inset = style::ConvertScale(12);
			auto color = (_fg->c.lightnessF() < 0.5)
				? QColor(255, 255, 255)
				: QColor(0, 0, 0);
			color.setAlphaF(0.12f);
			p.fillRect(
				inset,
				(_height - st::lineWidth) / 2,
				width() - 2 * inset,
				st::lineWidth,
				color);
			return;
		}
		p.fillRect(0, 0, width(), _height, _bg);
		p.fillRect(
			_padding.left(),
			_padding.top(),
			width() - _padding.left() - _padding.right(),
			_lineWidth,
			_fg);''')

FEED = []

_place(
    FEED,
    NEWS,
    r'''#include "telewhite/telewhite_mods.h"
#include "base/timer.h"''',
    r'''#include "telewhite/telewhite_mods.h"
#include "base/invoke_queued.h"
#include "base/timer.h"
#include "base/unixtime.h"
#include "ui/abstract_button.h"''')

_place(
    FEED,
    NEWS,
    r'''// A channel is loaded from its last post down. A post of the feed is''',
    r'''// Batch 65: the sorting of the feed, one for all accounts. The period:
// 0 - all posts, 1 - a day, 2 - a week, 3 - a month, 4 - a year.
struct NewsSort {
	int period = 0;
	bool oldFirst = false;
	bool loaded = false;
};

[[nodiscard]] NewsSort &NewsSortNow() {
	static auto result = NewsSort();
	if (!result.loaded) {
		result.loaded = true;
		const auto parts = Core::App().settings().readPref<QByteArray>(
			std::string("telewhite-news-sort")).split(',');
		if (parts.size() == 2) {
			result.period = std::clamp(parts[0].toInt(), 0, 4);
			result.oldFirst = (parts[1].toInt() == 1);
		}
	}
	return result;
}

[[nodiscard]] rpl::event_stream<> &NewsSortChanges() {
	static auto result = rpl::event_stream<>();
	return result;
}

void SaveNewsSort(int period, bool oldFirst) {
	auto &sort = NewsSortNow();
	sort.period = std::clamp(period, 0, 4);
	sort.oldFirst = oldFirst;
	Core::App().settings().writePref<QByteArray>(
		std::string("telewhite-news-sort"),
		QByteArray::number(sort.period)
			+ ','
			+ QByteArray::number(sort.oldFirst ? 1 : 0));
	Core::App().saveSettingsDelayed();
	NewsSortChanges().fire({});
}

// The posts older than this are not in the feed and are not loaded.
[[nodiscard]] TimeId NewsPeriodStart() {
	const auto period = NewsSortNow().period;
	if (period <= 0) {
		return 0;
	}
	const auto days = (period == 1)
		? 1
		: (period == 2)
		? 7
		: (period == 3)
		? 30
		: 365;
	return base::unixtime::now() - TimeId(86400) * days;
}

// A channel is loaded from its last post down. A post of the feed is''')

_place(
    FEED,
    NEWS,
    r'''	HiddenChanges().events(
	) | rpl::on_next([=] {
		reset();
	}, _lifetime);''',
    r'''	HiddenChanges().events(
	) | rpl::on_next([=] {
		reset();
	}, _lifetime);

	// Batch 65: another period shows other posts of the loaded ones.
	NewsSortChanges().events(
	) | rpl::on_next([=] {
		_updates.fire({});
	}, _lifetime);''')

_place(
    FEED,
    NEWS,
    r'''	const auto after = _shownAfter;
	const auto i = std::partition_point(''',
    r'''	const auto after = std::max(_shownAfter, NewsPeriodStart() - 1);
	const auto i = std::partition_point(''')

_place(
    FEED,
    NEWS,
    r'''bool NewsFeed::hasMore() const {
	for (const auto &channel : _channels) {
		if (!channel.allLoaded) {
			return true;
		}
	}
	return false;
}''',
    r'''bool NewsFeed::hasMore() const {
	// Batch 65: a channel loaded below the period has nothing more.
	const auto start = NewsPeriodStart();
	for (const auto &channel : _channels) {
		if (!channel.allLoaded && (channel.oldestDate >= start)) {
			return true;
		}
	}
	return false;
}''')

_place(
    FEED,
    NEWS,
    r'''	while (_requestsActive < kNewsParallel) {
		const auto now = crl::now();''',
    r'''	const auto telewhiteStart = NewsPeriodStart();
	while (_requestsActive < kNewsParallel) {
		const auto now = crl::now();''')

_place(
    FEED,
    NEWS,
    r'''			if (channel.allLoaded || channel.requested) {
				continue;
			} else if ((best < 0)''',
    r'''			if (channel.allLoaded
				|| channel.requested
				|| (channel.oldestDate < telewhiteStart)) {
				continue;
			} else if ((best < 0)''')

_place(
    FEED,
    NEWS,
    r'''	void setStatus(const QString &status);

	// When animating mode is enabled the content is hidden and the''',
    r'''	void setStatus(const QString &status);
	// Batch 65: the order of the posts is of the list itself, the
	// section is opened again for another one.
	void setReopen(Fn<void()> reopen);

	// When animating mode is enabled the content is hidden and the''')

_place(
    FEED,
    NEWS,
    r'''	object_ptr<Ui::LinkButton> _channels;
	bool _animatingMode = false;''',
    r'''	object_ptr<Ui::LinkButton> _channels;
	object_ptr<Ui::LinkButton> _sort;
	object_ptr<Ui::AbstractButton> _backArea;
	base::unique_qptr<Ui::PopupMenu> _sortMenu;
	Fn<void()> _reopen;
	bool _animatingMode = false;

	void showSortMenu();''')

_place(
    FEED,
    NEWS,
    r''', _channels(this, u"Каналы"_q) {''',
    r''', _channels(this, u"Каналы"_q)
, _sort(this, u"Сортировка"_q)
, _backArea(this) {
	// Batch 65: the back button is as wide as the bar, a click in the
	// empty part of the bar closed the feed. Only its left part with
	// the arrow and the title is pressed now.
	_back->setAttribute(Qt::WA_TransparentForMouseEvents);
	_backArea->setPointerCursor(true);
	_backArea->setClickedCallback([=] {
		_controller->showBackFromStack();
	});
	_sort->setClickedCallback([=] {
		showSortMenu();
	});''')

_place(
    FEED,
    NEWS,
    r'''	_channels->moveToRight(
		st::boxRowPadding.right(),
		(_back->height() - _channels->height()) / 2,
		newWidth);
	return _back->height();''',
    r'''	_channels->moveToRight(
		st::boxRowPadding.right(),
		(_back->height() - _channels->height()) / 2,
		newWidth);
	_sort->moveToRight(
		2 * st::boxRowPadding.right() + _channels->width(),
		(_back->height() - _sort->height()) / 2,
		newWidth);
	const auto telewhiteTaken = 3 * st::boxRowPadding.right()
		+ _channels->width()
		+ _sort->width();
	_backArea->setGeometry(
		0,
		0,
		std::clamp(
			newWidth - telewhiteTaken,
			0,
			style::ConvertScale(220)),
		_back->height());
	_backArea->raise();
	return _back->height();''')

_place(
    FEED,
    NEWS,
    r'''void NewsBar::mousePressEvent(QMouseEvent *e) {
	if (e->button() == Qt::LeftButton) {''',
    r'''void NewsBar::setReopen(Fn<void()> reopen) {
	_reopen = std::move(reopen);
}

void NewsBar::showSortMenu() {
	_sortMenu = base::make_unique_q<Ui::PopupMenu>(
		this,
		st::defaultPopupMenu);
	const auto now = NewsSortNow();
	const auto mark = [](bool chosen, const QString &text) {
		return (chosen ? u"\x2713 "_q : u"     "_q) + text;
	};
	const auto order = [=](bool oldFirst, const QString &text) {
		_sortMenu->addAction(mark(now.oldFirst == oldFirst, text), [=] {
			if (NewsSortNow().oldFirst == oldFirst) {
				return;
			}
			SaveNewsSort(NewsSortNow().period, oldFirst);
			if (const auto reopen = _reopen) {
				InvokeQueued(this, [=] {
					reopen();
				});
			}
		});
	};
	const auto period = [=](int value, const QString &text) {
		_sortMenu->addAction(mark(now.period == value, text), [=] {
			if (NewsSortNow().period != value) {
				SaveNewsSort(value, NewsSortNow().oldFirst);
			}
		});
	};
	order(false, u"Сначала новые"_q);
	order(true, u"Сначала старые"_q);
	_sortMenu->addSeparator();
	period(0, u"За всё время"_q);
	period(1, u"За день"_q);
	period(2, u"За неделю"_q);
	period(3, u"За месяц"_q);
	period(4, u"За год"_q);
	_sortMenu->popup(QCursor::pos());
}

void NewsBar::mousePressEvent(QMouseEvent *e) {
	// Batch 65: the whole bar is a back button only while it slides.
	if (_animatingMode && (e->button() == Qt::LeftButton)) {''')

_place(
    FEED,
    NEWS,
    r'''	bool _skipScrollEvent = false;
	std::unique_ptr<Ui::ElasticScroll> _scroll;''',
    r'''	bool _skipScrollEvent = false;
	std::unique_ptr<Ui::ElasticScroll> _scroll;
	// Batch 65: the order this list was made with.
	const bool _oldFirst = NewsSortNow().oldFirst;''')

_place(
    FEED,
    NEWS,
    r'''	_feed->updates(
	) | rpl::on_next([=] {
		_bar->setStatus(_feed->status());
	}, lifetime());''',
    r'''	_feed->updates(
	) | rpl::on_next([=] {
		_bar->setStatus(_feed->status());
	}, lifetime());

	_bar->setReopen([=] {
		controller->showSection(
			std::make_shared<NewsMemento>(_feed),
			Window::SectionShow(
				Window::SectionShow::Way::Backward,
				anim::type::instant));
	});''')

_place(
    FEED,
    NEWS,
    r'''	return (dynamic_cast<NewsMemento*>(memento.get()) != nullptr);''',
    r'''	return (dynamic_cast<NewsMemento*>(memento.get()) != nullptr)
		&& (_oldFirst == NewsSortNow().oldFirst);''')

_place(
    FEED,
    NEWS,
    r'''	return first->position() > second->position();
}

bool NewsWidget::listInvertedOrder() {
	return true;
}''',
    r'''	return _oldFirst
		? (first->position() < second->position())
		: (first->position() > second->position());
}

bool NewsWidget::listInvertedOrder() {
	// The list asks while the widget is made, by the same setting.
	return !NewsSortNow().oldFirst;
}''')

HEADERS = []

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 64, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 65, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 64."''',
    r'''"# Telewhite, the stacks of the long events: batch 65."''')

FEATURES = [
    {
        'id': 'snow-own-window',
        'title': 'the snow of the window: its own window and thread',
        'pieces': SNOW,
    },
    {
        'id': 'menu-hairlines',
        'title': 'the separators of a glass menu are hairlines',
        'pieces': MENU,
    },
    {
        'id': 'news-sorting',
        'title': 'the feed: the bar is not a back button, the sorting',
        'pieces': FEED,
    },
    {
        'id': 'log-headers-65',
        'title': 'the headers of the logs: batch 65',
        'pieces': HEADERS,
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
