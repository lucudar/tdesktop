/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#include "telewhite/telewhite_news.h"

#include "telewhite/telewhite_mods.h"
#include "base/timer.h"
#include "data/data_channel.h"
#include "data/data_messages.h"
#include "data/data_peer.h"
#include "data/data_session.h"
#include "dialogs/dialogs_indexed_list.h"
#include "dialogs/dialogs_main_list.h"
#include "dialogs/dialogs_row.h"
#include "history/history.h"
#include "history/history_item.h"
#include "history/history_view_swipe_back_session.h"
#include "history/view/history_view_element.h"
#include "history/view/history_view_list_widget.h"
#include "main/main_session.h"
#include "mtproto/sender.h"
#include "profile/profile_back_button.h"
#include "ui/chat/chat_style.h"
#include "ui/chat/chat_theme.h"
#include "ui/widgets/elastic_scroll.h"
#include "ui/widgets/shadow.h"
#include "ui/painter.h"
#include "ui/ui_utility.h"
#include "window/section_memento.h"
#include "window/section_widget.h"
#include "window/window_adaptive.h"
#include "window/window_session_controller.h"
#include "styles/style_chat.h"
#include "styles/style_chat_helpers.h"
#include "styles/style_info.h"
#include "styles/style_window.h"

#include <QtCore/QMimeData>

namespace Telewhite {
namespace {

constexpr auto kNewsFirstLimit = 10;
constexpr auto kNewsNextLimit = 30;
constexpr auto kNewsParallel = 3;
constexpr auto kNewsRequestInterval = crl::time(150);
constexpr auto kNewsFloodPause = crl::time(15000);
constexpr auto kNewsUnknownDate = std::numeric_limits<TimeId>::max();

std::vector<const HistoryView::ElementDelegate*> NewsLists;

// A channel is loaded from its last post down. A post of the feed is
// shown only when every channel is loaded below its date, so nothing
// appears above the posts that are already on the screen.
class NewsFeed final {
public:
	explicit NewsFeed(not_null<Main::Session*> session);

	void rescan();
	[[nodiscard]] Data::MessagesSlice slice(
		Data::MessagePosition around,
		int limitBefore,
		int limitAfter);
	[[nodiscard]] rpl::producer<> updates() const;
	[[nodiscard]] QString status() const;
	[[nodiscard]] bool hasProtected() const;

private:
	struct Channel {
		not_null<History*> history;
		MsgId oldestId = 0;
		TimeId oldestDate = 0;
		int requests = 0;
		bool requested = false;
		bool allLoaded = false;
	};

	[[nodiscard]] TimeId frontier() const;
	[[nodiscard]] int shownFrom() const;
	[[nodiscard]] int shownCount() const;
	[[nodiscard]] bool hasMore() const;
	bool insert(Data::MessagePosition position);
	void addChannel(not_null<History*> history);
	void newItem(not_null<HistoryItem*> item);
	void requestMore();
	void request(int index);
	void done(PeerId peerId, const MTPmessages_Messages &result);
	void failed(PeerId peerId, const MTP::Error &error);
	void finished(int shownWas, bool moreWas);

	const not_null<Main::Session*> _session;
	MTP::Sender _api;
	std::vector<Channel> _channels;
	base::flat_map<PeerId, int> _indices;
	std::vector<Data::MessagePosition> _known;
	TimeId _shownAfter = kNewsUnknownDate;
	int _requestsActive = 0;
	crl::time _nextRequestTime = 0;
	bool _demand = false;
	base::Timer _timer;
	rpl::event_stream<> _updates;
	rpl::lifetime _lifetime;

};

class NewsBar final : public Ui::RpWidget {
public:
	NewsBar(
		QWidget *parent,
		not_null<Window::SessionController*> controller);

	void setStatus(const QString &status);

	// When animating mode is enabled the content is hidden and the
	// whole bar acts like a back button.
	void setAnimatingMode(bool enabled);

protected:
	void mousePressEvent(QMouseEvent *e) override;
	void paintEvent(QPaintEvent *e) override;
	int resizeGetHeight(int newWidth) override;

private:
	const not_null<Window::SessionController*> _controller;
	object_ptr<Profile::BackButton> _back;
	bool _animatingMode = false;

};

class NewsMemento final : public Window::SectionMemento {
public:
	explicit NewsMemento(std::shared_ptr<NewsFeed> feed);

	object_ptr<Window::SectionWidget> createWidget(
		QWidget *parent,
		not_null<Window::SessionController*> controller,
		Window::Column column,
		const QRect &geometry) override;

	[[nodiscard]] not_null<HistoryView::ListMemento*> list() {
		return &_list;
	}

private:
	const std::shared_ptr<NewsFeed> _feed;
	HistoryView::ListMemento _list;

};

class NewsWidget final
	: public Window::SectionWidget
	, private HistoryView::WindowListDelegate {
public:
	NewsWidget(
		QWidget *parent,
		not_null<Window::SessionController*> controller,
		std::shared_ptr<NewsFeed> feed);
	~NewsWidget();

	bool hasTopBarShadow() const override {
		return true;
	}

	QPixmap grabForShowAnimation(
		const Window::SectionSlideParams &params) override;

	bool showInternal(
		not_null<Window::SectionMemento*> memento,
		const Window::SectionShow &params) override;
	std::shared_ptr<Window::SectionMemento> createMemento() override;

	void setInternalState(
		const QRect &geometry,
		not_null<NewsMemento*> memento);

	// Float player interface.
	bool floatPlayerHandleWheelEvent(QEvent *e) override;
	QRect floatPlayerAvailableRect() override;

	// ListDelegate interface.
	HistoryView::Context listContext() override;
	bool listScrollTo(int top, bool syntetic = true) override;
	void listCancelRequest() override;
	void listDeleteRequest() override;
	void listTryProcessKeyInput(not_null<QKeyEvent*> e) override;
	rpl::producer<Data::MessagesSlice> listSource(
		Data::MessagePosition aroundId,
		int limitBefore,
		int limitAfter) override;
	bool listAllowsMultiSelect() override;
	bool listIsItemGoodForSelection(not_null<HistoryItem*> item) override;
	bool listIsLessInOrder(
		not_null<HistoryItem*> first,
		not_null<HistoryItem*> second) override;
	bool listInvertedOrder() override;
	void listSelectionChanged(HistoryView::SelectedItems &&items) override;
	void listMarkReadTill(not_null<HistoryItem*> item) override;
	void listMarkContentsRead(
		const base::flat_set<not_null<HistoryItem*>> &items) override;
	HistoryView::MessagesBarData listMessagesBar(
		const std::vector<not_null<HistoryView::Element*>> &elements,
		bool markLastAsRead) override;
	void listContentRefreshed() override;
	void listUpdateDateLink(
		ClickHandlerPtr &link,
		not_null<HistoryView::Element*> view) override;
	bool listElementHideReply(
		not_null<const HistoryView::Element*> view) override;
	bool listElementShownUnread(
		not_null<const HistoryView::Element*> view) override;
	bool listIsGoodForAroundPosition(
		not_null<const HistoryView::Element*> view) override;
	void listSendBotCommand(
		const QString &command,
		const FullMsgId &context) override;
	void listSearch(
		const QString &query,
		const FullMsgId &context) override;
	void listHandleViaClick(not_null<UserData*> bot) override;
	not_null<Ui::ChatTheme*> listChatTheme() override;
	HistoryView::CopyRestrictionType listCopyRestrictionType(
		HistoryItem *item) override;
	HistoryView::CopyRestrictionType listCopyMediaRestrictionType(
		not_null<HistoryItem*> item) override;
	HistoryView::CopyRestrictionType listSelectRestrictionType() override;
	auto listAllowedReactionsValue()
		-> rpl::producer<Data::AllowedReactions> override;
	void listShowPremiumToast(not_null<DocumentData*> document) override;
	void listOpenPhoto(
		not_null<PhotoData*> photo,
		FullMsgId context) override;
	void listOpenDocument(
		not_null<DocumentData*> document,
		FullMsgId context,
		bool showInMediaView) override;
	void listPaintEmpty(
		QPainter &p,
		const Ui::ChatPaintContext &context) override;
	QString listElementAuthorRank(
		not_null<const HistoryView::Element*> view) override;
	bool listElementHideTopicButton(
		not_null<const HistoryView::Element*> view) override;
	History *listTranslateHistory() override;
	void listAddTranslatedItems(
		not_null<HistoryView::TranslateTracker*> tracker) override;
	Ui::ElasticScroll *listScrollArea() const override;
	bool listThanosEffectEnabled() const override;

private:
	void resizeEvent(QResizeEvent *e) override;
	void paintEvent(QPaintEvent *e) override;

	void showAnimatedHook(
		const Window::SectionSlideParams &params) override;
	void showFinishedHook() override;
	void doSetInnerFocus() override;
	void checkActivation() override;

	void onScroll();
	void updateInnerVisibleArea();
	void updateControlsGeometry();
	void updateAdaptiveLayout();
	void recountChatWidth();

	const std::shared_ptr<NewsFeed> _feed;
	const std::shared_ptr<Ui::ChatTheme> _theme;
	const HistoryView::ElementDelegate *_registered = nullptr;
	QPointer<HistoryView::ListWidget> _inner;
	object_ptr<NewsBar> _bar;
	object_ptr<Ui::PlainShadow> _barShadow;

	bool _skipScrollEvent = false;
	std::unique_ptr<Ui::ElasticScroll> _scroll;

};

NewsFeed::NewsFeed(not_null<Main::Session*> session)
: _session(session)
, _api(&session->mtp())
, _timer([=] {
	if (_demand) {
		requestMore();
	}
}) {
	_session->data().newItemAdded(
	) | rpl::on_next([=](not_null<HistoryItem*> item) {
		newItem(item);
	}, _lifetime);

	_session->data().chatsListLoadedEvents(
	) | rpl::on_next([=](Data::Folder *folder) {
		if (!folder) {
			rescan();
		}
	}, _lifetime);

	rescan();
}

void NewsFeed::rescan() {
	const auto was = _channels.size();
	const auto list = _session->data().chatsList();
	for (const auto &row : list->indexed()->all()) {
		if (const auto history = row->history()) {
			if (history->peer->isBroadcast()) {
				addChannel(history);
			}
		}
	}
	if (_channels.size() != was) {
		_updates.fire({});
	}
}

void NewsFeed::addChannel(not_null<History*> history) {
	const auto peerId = history->peer->id;
	if (_indices.contains(peerId)) {
		return;
	}
	auto channel = Channel{ .history = history };
	const auto last = history->lastMessage();
	if (last && last->isRegular()) {
		channel.oldestId = last->id;
		channel.oldestDate = last->date();
		if (!last->isService()) {
			insert(last->position());
		}
	} else {
		// The last post is unknown: nothing older than now may be
		// shown until this channel is loaded.
		channel.oldestDate = kNewsUnknownDate;
	}
	_indices.emplace(peerId, int(_channels.size()));
	_channels.push_back(channel);
}

void NewsFeed::newItem(not_null<HistoryItem*> item) {
	const auto history = item->history();
	const auto peer = history->peer;
	if (!peer->isBroadcast() || !item->isRegular()) {
		return;
	}
	const auto i = _indices.find(peer->id);
	if (i == end(_indices)) {
		if (history->inChatList() && !history->folder()) {
			addChannel(history);
			_updates.fire({});
		}
		return;
	}
	auto &channel = _channels[i->second];
	if (!channel.oldestId) {
		channel.oldestId = item->id;
		channel.oldestDate = item->date();
	}
	if (!item->isService() && insert(item->position())) {
		_updates.fire({});
	}
}

bool NewsFeed::insert(Data::MessagePosition position) {
	const auto i = std::lower_bound(
		begin(_known),
		end(_known),
		position);
	if (i != end(_known) && (*i == position)) {
		return false;
	}
	_known.insert(i, position);
	return true;
}

TimeId NewsFeed::frontier() const {
	auto result = TimeId(0);
	for (const auto &channel : _channels) {
		if (!channel.allLoaded) {
			result = std::max(result, channel.oldestDate);
		}
	}
	return result;
}

int NewsFeed::shownFrom() const {
	// Posts of one album have one date and may be split between two
	// parts of a channel, so the date of the border itself waits.
	const auto after = _shownAfter;
	const auto i = std::partition_point(
		begin(_known),
		end(_known),
		[=](const Data::MessagePosition &position) {
			return position.date <= after;
		});
	return int(i - begin(_known));
}

int NewsFeed::shownCount() const {
	return int(_known.size()) - shownFrom();
}

bool NewsFeed::hasMore() const {
	for (const auto &channel : _channels) {
		if (!channel.allLoaded) {
			return true;
		}
	}
	return false;
}

bool NewsFeed::hasProtected() const {
	for (const auto &channel : _channels) {
		if (!channel.history->peer->allowsForwarding()) {
			return true;
		}
	}
	return false;
}

QString NewsFeed::status() const {
	if (_channels.empty()) {
		return u"В списке чатов нет каналов"_q;
	} else if (!shownCount() && hasMore()) {
		return u"Загружаю посты…"_q;
	}
	return u"Каналов в ленте: %1"_q.arg(int(_channels.size()));
}

rpl::producer<> NewsFeed::updates() const {
	return _updates.events_starting_with({});
}

Data::MessagesSlice NewsFeed::slice(
		Data::MessagePosition around,
		int limitBefore,
		int limitAfter) {
	if (!around || (around == Data::UnreadMessagePosition)) {
		around = Data::MaxMessagePosition;
	}
	const auto from = begin(_known) + shownFrom();
	const auto till = end(_known);
	const auto i = std::lower_bound(from, till, around);
	const auto before = std::min(limitBefore, int(i - from));
	const auto after = std::min(limitAfter, int(till - i));
	const auto more = hasMore();

	auto result = Data::MessagesSlice();
	result.ids.reserve(before + after);
	for (auto j = i - before, e = i + after; j != e; ++j) {
		result.ids.push_back(j->fullId);
	}
	if (i != till) {
		result.nearestToAround = i->fullId;
	} else if (i != from) {
		result.nearestToAround = (i - 1)->fullId;
	}
	result.skippedAfter = int(till - i) - after;
	result.skippedBefore = int(i - from) - before + (more ? 1 : 0);

	_demand = more && (int(i - from) < limitBefore);
	if (_demand) {
		requestMore();
	}
	return result;
}

void NewsFeed::requestMore() {
	while (_requestsActive < kNewsParallel) {
		const auto now = crl::now();
		if (now < _nextRequestTime) {
			if (!_timer.isActive()) {
				_timer.callOnce(_nextRequestTime - now);
			}
			return;
		}
		auto best = -1;
		for (auto i = 0, count = int(_channels.size()); i != count; ++i) {
			const auto &channel = _channels[i];
			if (channel.allLoaded || channel.requested) {
				continue;
			} else if ((best < 0)
				|| (channel.oldestDate > _channels[best].oldestDate)) {
				best = i;
			}
		}
		if (best < 0) {
			return;
		}
		_nextRequestTime = now + kNewsRequestInterval;
		request(best);
	}
}

void NewsFeed::request(int index) {
	auto &channel = _channels[index];
	const auto peer = channel.history->peer;
	const auto peerId = peer->id;
	const auto limit = channel.requests ? kNewsNextLimit : kNewsFirstLimit;
	channel.requested = true;
	++channel.requests;
	++_requestsActive;
	_api.request(MTPmessages_GetHistory(
		peer->input(),
		MTP_int(int(channel.oldestId.bare)), // offset_id
		MTP_int(0), // offset_date
		MTP_int(0), // add_offset
		MTP_int(limit),
		MTP_int(0), // max_id
		MTP_int(0), // min_id
		MTP_long(0) // hash
	)).done([=](const MTPmessages_Messages &result) {
		done(peerId, result);
	}).fail([=](const MTP::Error &error) {
		failed(peerId, error);
	}).send();
}

void NewsFeed::done(PeerId peerId, const MTPmessages_Messages &result) {
	const auto i = _indices.find(peerId);
	if (i == end(_indices)) {
		return;
	}
	const auto index = i->second;
	const auto shownWas = shownCount();
	const auto moreWas = hasMore();
	const auto owner = &_session->data();
	const auto wasId = _channels[index].oldestId;
	owner->processExistingMessages(
		_channels[index].history->peer->asChannel(),
		result);

	auto count = 0;
	auto oldestId = wasId;
	auto oldestDate = _channels[index].oldestDate;
	const auto parse = [&](const MTPVector<MTPMessage> &messages) {
		for (const auto &message : messages.v) {
			const auto id = IdFromMessage(message);
			if (!id) {
				continue;
			}
			++count;
			if (!oldestId || (id < oldestId)) {
				oldestId = id;
			}
			const auto date = DateFromMessage(message);
			if ((date > 0) && (date < oldestDate)) {
				oldestDate = date;
			}
			const auto item = owner->message(peerId, id);
			if (item && item->isRegular() && !item->isService()) {
				insert(item->position());
			}
		}
	};
	result.match([](const MTPDmessages_messagesNotModified &) {
	}, [&](const auto &data) {
		parse(data.vmessages());
	});

	auto &channel = _channels[index];
	channel.requested = false;
	--_requestsActive;
	channel.oldestId = oldestId;
	channel.oldestDate = oldestDate;
	if (!count || (oldestId == wasId)) {
		// Nothing older came: the channel is loaded till its start.
		channel.allLoaded = true;
		if (channel.oldestDate == kNewsUnknownDate) {
			channel.oldestDate = 0;
		}
	}
	finished(shownWas, moreWas);
}

void NewsFeed::failed(PeerId peerId, const MTP::Error &error) {
	const auto i = _indices.find(peerId);
	if (i == end(_indices)) {
		return;
	}
	const auto shownWas = shownCount();
	const auto moreWas = hasMore();
	auto &channel = _channels[i->second];
	channel.requested = false;
	--_requestsActive;
	if (MTP::IsFloodError(error)) {
		// The server asks to wait: the channel stays, the feed pauses.
		_nextRequestTime = crl::now() + kNewsFloodPause;
		_timer.callOnce(kNewsFloodPause);
		return;
	}
	// A channel that can't be read doesn't hold the rest of the feed.
	channel.allLoaded = true;
	finished(shownWas, moreWas);
}

void NewsFeed::finished(int shownWas, bool moreWas) {
	if (!_channels.empty()) {
		_shownAfter = std::min(_shownAfter, frontier());
	}
	if ((shownCount() != shownWas) || (hasMore() != moreWas)) {
		_updates.fire({});
	} else if (_demand) {
		requestMore();
	}
}

NewsBar::NewsBar(
	QWidget *parent,
	not_null<Window::SessionController*> controller)
: RpWidget(parent)
, _controller(controller)
, _back(this) {
	_back->moveToLeft(0, 0);
	_back->setClickedCallback([=] {
		_controller->showBackFromStack();
	});
	_back->setText(u"Новости"_q);
}

void NewsBar::setStatus(const QString &status) {
	_back->setSubtext(status);
}

int NewsBar::resizeGetHeight(int newWidth) {
	_back->resizeToWidth(newWidth);
	_back->moveToLeft(0, 0);
	return _back->height();
}

void NewsBar::setAnimatingMode(bool enabled) {
	if (_animatingMode != enabled) {
		_animatingMode = enabled;
		setCursor(_animatingMode ? style::cur_pointer : style::cur_default);
		if (_animatingMode) {
			setAttribute(Qt::WA_OpaquePaintEvent, false);
			hideChildren();
		} else {
			setAttribute(Qt::WA_OpaquePaintEvent);
			showChildren();
		}
		show();
	}
}

void NewsBar::paintEvent(QPaintEvent *e) {
	if (!_animatingMode) {
		auto p = QPainter(this);
		p.fillRect(e->rect(), st::topBarBg);
	}
}

void NewsBar::mousePressEvent(QMouseEvent *e) {
	if (e->button() == Qt::LeftButton) {
		_controller->showBackFromStack();
	} else {
		RpWidget::mousePressEvent(e);
	}
}

NewsMemento::NewsMemento(std::shared_ptr<NewsFeed> feed)
: _feed(std::move(feed))
, _list(Data::MaxMessagePosition) {
}

object_ptr<Window::SectionWidget> NewsMemento::createWidget(
		QWidget *parent,
		not_null<Window::SessionController*> controller,
		Window::Column column,
		const QRect &geometry) {
	if (column == Window::Column::Third) {
		return nullptr;
	}
	auto result = object_ptr<NewsWidget>(parent, controller, _feed);
	result->setInternalState(geometry, this);
	return result;
}

NewsWidget::NewsWidget(
	QWidget *parent,
	not_null<Window::SessionController*> controller,
	std::shared_ptr<NewsFeed> feed)
: Window::SectionWidget(parent, controller, rpl::single<PeerData*>(nullptr))
, HistoryView::WindowListDelegate(controller)
, _feed(std::move(feed))
, _theme(controller->defaultChatTheme())
, _bar(this, controller)
, _barShadow(this)
, _scroll(std::make_unique<Ui::ElasticScroll>(
	this,
	controller->chatStyle()->value(lifetime(), st::historyScroll))) {
	controller->chatStyle()->paletteChanged(
	) | rpl::on_next([=] {
		_scroll->updateBars();
	}, _scroll->lifetime());

	controller->setChatStyleTheme(_theme);

	_bar->move(0, 0);
	_bar->resizeToWidth(width());
	_bar->show();

	_barShadow->raise();
	controller->adaptive().value(
	) | rpl::on_next([=] {
		updateAdaptiveLayout();
	}, lifetime());

	_scroll->setHandleTouch(false);
	_inner = _scroll->setOwnedWidget(object_ptr<HistoryView::ListWidget>(
		this,
		&controller->session(),
		static_cast<HistoryView::ListDelegate*>(this)));
	_registered = _inner.data();
	NewsLists.push_back(_registered);
	_inner->lower();
	_scroll->move(0, _bar->height());
	_scroll->show();
	_scroll->setOverscrollBg(QColor(0, 0, 0, 0));
	_scroll->setOverscrollEdges([=] {
		return _inner->loadedAtTopKnown() && _inner->loadedAtTop();
	}, [=] {
		return _inner->loadedAtBottomKnown() && _inner->loadedAtBottom();
	});
	_scroll->scrolls(
	) | rpl::on_next([=] {
		onScroll();
	}, lifetime());

	_inner->scrollKeyEvents(
	) | rpl::on_next([=](not_null<QKeyEvent*> e) {
		_scroll->keyPressEvent(e);
	}, lifetime());

	Window::SetupSwipeBackSection(this, _scroll.get(), _inner);

	_feed->updates(
	) | rpl::on_next([=] {
		_bar->setStatus(_feed->status());
	}, lifetime());
}

NewsWidget::~NewsWidget() {
	NewsLists.erase(
		ranges::remove(NewsLists, _registered),
		end(NewsLists));
}

void NewsWidget::updateAdaptiveLayout() {
	_barShadow->moveToLeft(
		controller()->adaptive().isOneColumn() ? 0 : st::lineWidth,
		_bar->height());
}

QPixmap NewsWidget::grabForShowAnimation(
		const Window::SectionSlideParams &params) {
	if (params.withTopBarShadow) _barShadow->hide();
	auto result = Ui::GrabWidget(this);
	if (params.withTopBarShadow) _barShadow->show();
	return result;
}

void NewsWidget::checkActivation() {
	_inner->checkActivation();
}

void NewsWidget::doSetInnerFocus() {
	_inner->setFocus();
}

bool NewsWidget::showInternal(
		not_null<Window::SectionMemento*> memento,
		const Window::SectionShow &params) {
	// The feed is already open: one more click in the menu shows it.
	return (dynamic_cast<NewsMemento*>(memento.get()) != nullptr);
}

void NewsWidget::setInternalState(
		const QRect &geometry,
		not_null<NewsMemento*> memento) {
	setGeometry(geometry);
	Ui::SendPendingMoveResizeEvents(this);
	_inner->restoreState(memento->list());
}

std::shared_ptr<Window::SectionMemento> NewsWidget::createMemento() {
	auto result = std::make_shared<NewsMemento>(_feed);
	_inner->saveState(result->list());
	return result;
}

void NewsWidget::resizeEvent(QResizeEvent *e) {
	if (!width() || !height()) {
		return;
	}
	recountChatWidth();
	updateControlsGeometry();
}

void NewsWidget::recountChatWidth() {
	const auto layout = (width() < st::adaptiveChatWideWidth)
		? Window::Adaptive::ChatLayout::Normal
		: Window::Adaptive::ChatLayout::Wide;
	controller()->adaptive().setChatLayout(layout);
}

void NewsWidget::updateControlsGeometry() {
	const auto contentWidth = width();

	const auto newScrollTop = _scroll->isHidden()
		? std::nullopt
		: base::make_optional(_scroll->scrollTop() + takeTopDelta());
	_bar->resizeToWidth(contentWidth);
	_barShadow->resize(contentWidth, st::lineWidth);

	const auto top = _bar->height();
	const auto scrollSize = QSize(contentWidth, height() - top);
	if (_scroll->size() != scrollSize) {
		_skipScrollEvent = true;
		_scroll->resize(scrollSize);
		_inner->resizeToWidth(scrollSize.width(), _scroll->height());
		_skipScrollEvent = false;
	}
	_scroll->move(0, top);
	if (!_scroll->isHidden()) {
		if (newScrollTop) {
			_scroll->scrollToY(*newScrollTop);
		}
		updateInnerVisibleArea();
	}
}

void NewsWidget::paintEvent(QPaintEvent *e) {
	if (animatingShow()) {
		SectionWidget::paintEvent(e);
		return;
	} else if (controller()->contentOverlapped(this, e)) {
		return;
	}

	const auto aboveHeight = _bar->height();
	const auto bg = e->rect().intersected(
		QRect(0, aboveHeight, width(), height() - aboveHeight));
	SectionWidget::PaintBackground(controller(), _theme.get(), this, bg);
}

void NewsWidget::onScroll() {
	if (_skipScrollEvent) {
		return;
	}
	updateInnerVisibleArea();
}

void NewsWidget::updateInnerVisibleArea() {
	const auto scrollTop = _scroll->scrollTop();
	_inner->setVisibleTopBottom(scrollTop, scrollTop + _scroll->height());
}

void NewsWidget::showAnimatedHook(
		const Window::SectionSlideParams &params) {
	_bar->setAnimatingMode(true);
	if (params.withTopBarShadow) {
		_barShadow->show();
	}
}

void NewsWidget::showFinishedHook() {
	_bar->setAnimatingMode(false);
	_inner->showFinished();
}

bool NewsWidget::floatPlayerHandleWheelEvent(QEvent *e) {
	return _scroll->viewportEvent(e);
}

QRect NewsWidget::floatPlayerAvailableRect() {
	return mapToGlobal(_scroll->geometry());
}

HistoryView::Context NewsWidget::listContext() {
	// As in the pinned messages: the arrow at a post opens it in its
	// channel.
	return HistoryView::Context::Pinned;
}

bool NewsWidget::listScrollTo(int top, bool syntetic) {
	top = std::clamp(top, 0, _scroll->scrollTopMax());
	if (_scroll->scrollTop() == top) {
		updateInnerVisibleArea();
		return false;
	}
	_scroll->scrollToY(top);
	return true;
}

void NewsWidget::listCancelRequest() {
	controller()->showBackFromStack();
}

void NewsWidget::listDeleteRequest() {
}

void NewsWidget::listTryProcessKeyInput(not_null<QKeyEvent*> e) {
}

rpl::producer<Data::MessagesSlice> NewsWidget::listSource(
		Data::MessagePosition aroundId,
		int limitBefore,
		int limitAfter) {
	const auto feed = _feed;
	return feed->updates(
	) | rpl::map([=] {
		return feed->slice(aroundId, limitBefore, limitAfter);
	});
}

bool NewsWidget::listAllowsMultiSelect() {
	return false;
}

bool NewsWidget::listIsItemGoodForSelection(
		not_null<HistoryItem*> item) {
	return false;
}

bool NewsWidget::listIsLessInOrder(
		not_null<HistoryItem*> first,
		not_null<HistoryItem*> second) {
	return first->position() > second->position();
}

bool NewsWidget::listInvertedOrder() {
	return true;
}

void NewsWidget::listSelectionChanged(HistoryView::SelectedItems &&items) {
}

void NewsWidget::listMarkReadTill(not_null<HistoryItem*> item) {
}

void NewsWidget::listMarkContentsRead(
	const base::flat_set<not_null<HistoryItem*>> &items) {
}

HistoryView::MessagesBarData NewsWidget::listMessagesBar(
		const std::vector<not_null<HistoryView::Element*>> &elements,
		bool markLastAsRead) {
	return {};
}

void NewsWidget::listContentRefreshed() {
}

void NewsWidget::listUpdateDateLink(
	ClickHandlerPtr &link,
	not_null<HistoryView::Element*> view) {
}

bool NewsWidget::listElementHideReply(
		not_null<const HistoryView::Element*> view) {
	return false;
}

bool NewsWidget::listElementShownUnread(
		not_null<const HistoryView::Element*> view) {
	return false;
}

bool NewsWidget::listIsGoodForAroundPosition(
		not_null<const HistoryView::Element*> view) {
	return view->data()->isRegular();
}

void NewsWidget::listSendBotCommand(
	const QString &command,
	const FullMsgId &context) {
}

void NewsWidget::listSearch(
		const QString &query,
		const FullMsgId &context) {
	controller()->searchMessages(query, Dialogs::Key());
}

void NewsWidget::listHandleViaClick(not_null<UserData*> bot) {
}

not_null<Ui::ChatTheme*> NewsWidget::listChatTheme() {
	return _theme.get();
}

HistoryView::CopyRestrictionType NewsWidget::listCopyRestrictionType(
		HistoryItem *item) {
	// The feed never weakens the protection of a channel: a check
	// without a post is as strict as the strictest channel of the feed.
	if (item) {
		return HistoryView::CopyRestrictionTypeFor(
			item->history()->peer,
			item);
	}
	return _feed->hasProtected()
		? HistoryView::CopyRestrictionType::Channel
		: HistoryView::CopyRestrictionType::None;
}

HistoryView::CopyRestrictionType NewsWidget::listCopyMediaRestrictionType(
		not_null<HistoryItem*> item) {
	return HistoryView::CopyMediaRestrictionTypeFor(
		item->history()->peer,
		item);
}

HistoryView::CopyRestrictionType NewsWidget::listSelectRestrictionType() {
	return _feed->hasProtected()
		? HistoryView::CopyRestrictionType::Channel
		: HistoryView::CopyRestrictionType::None;
}

auto NewsWidget::listAllowedReactionsValue()
-> rpl::producer<Data::AllowedReactions> {
	return rpl::single(Data::AllowedReactions());
}

void NewsWidget::listShowPremiumToast(not_null<DocumentData*> document) {
}

void NewsWidget::listOpenPhoto(
		not_null<PhotoData*> photo,
		FullMsgId context) {
	controller()->openPhoto(photo, { .id = context });
}

void NewsWidget::listOpenDocument(
		not_null<DocumentData*> document,
		FullMsgId context,
		bool showInMediaView) {
	controller()->openDocument(
		document,
		showInMediaView,
		{ .id = context });
}

void NewsWidget::listPaintEmpty(
	QPainter &p,
	const Ui::ChatPaintContext &context) {
}

QString NewsWidget::listElementAuthorRank(
		not_null<const HistoryView::Element*> view) {
	return {};
}

bool NewsWidget::listElementHideTopicButton(
		not_null<const HistoryView::Element*> view) {
	return true;
}

History *NewsWidget::listTranslateHistory() {
	return nullptr;
}

void NewsWidget::listAddTranslatedItems(
	not_null<HistoryView::TranslateTracker*> tracker) {
}

Ui::ElasticScroll *NewsWidget::listScrollArea() const {
	return _scroll.get();
}

bool NewsWidget::listThanosEffectEnabled() const {
	return false;
}

} // namespace

bool NewsShown() {
	return Enabled(Mod::NewsFeed);
}

std::shared_ptr<Window::SectionMemento> MakeNewsMemento(
		not_null<Main::Session*> session) {
	return std::make_shared<NewsMemento>(
		std::make_shared<NewsFeed>(session));
}

bool IsNewsList(const HistoryView::ElementDelegate *delegate) {
	return ranges::contains(NewsLists, delegate);
}

} // namespace Telewhite
