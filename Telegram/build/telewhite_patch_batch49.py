'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 49: fixes after the build 60. The cards of the glass profile
don't stick together and the gaps between them are equal: a gap is a
row of the stack, shown only between two shown cards. The lines between
the rows of a card are of the same length. The title of the news isn't
drawn over the back arrow.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_49.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch48
from telewhite_patch_batch48 import _edit, _place

NEWS = 'Telegram/SourceFiles/telewhite/telewhite_news.cpp'
STACK = 'Telegram/SourceFiles/info/profile/info_profile_section_stack.cpp'
TWEAKS = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.cpp'

# The cards: the gap isn't a part of a card any more.
_edit(
    STACK,
    r'''#include "telewhite/telewhite_tweaks.h"''',
    r'''#include "telewhite/telewhite_profile_ios.h"
#include "telewhite/telewhite_tweaks.h"''')
_edit(
    STACK,
    r'''std::move(row.widget),
					((i + 1 < count)
						&& (_rows[i + 1].type == RowType::Block))));''',
    r'''std::move(row.widget),
					false));''')

GAPS = [
    {
        'file': STACK,
        'find': r'''[[nodiscard]] not_null<Ui::SlideWrap<>*> CreateTextSeparator(''',
        'replace': r'''// Telewhite, batch 49: the gap between two cards of the glass profile.
[[nodiscard]] not_null<Ui::SlideWrap<>*> CreateTelewhiteCardGap(
		not_null<Ui::VerticalLayout*> layout) {
	auto inner = object_ptr<Ui::VerticalLayout>(layout);
	Ui::AddSkip(inner.data(), Telewhite::ProfileCardGap());
	return layout->add(object_ptr<Ui::SlideWrap<Ui::VerticalLayout>>(
		layout,
		std::move(inner)));
}

[[nodiscard]] not_null<Ui::SlideWrap<>*> CreateTextSeparator(''',
    },
    {
        'file': STACK,
        'find': r'''	const auto count = int(_rows.size());
	auto kinds = std::vector<RowType>();''',
        'replace': r'''	// Telewhite, batch 49: a gap goes before a card that follows another
	// card or a label. For the stack it is a hidden label, so it changes
	// nothing in what separators are shown.
	auto telewhiteGaps = std::vector<bool>();
	auto telewhiteCards = std::vector<bool>();
	if (Telewhite::GlassProfileShown()) {
		auto rows = std::vector<Row>();
		rows.reserve(_rows.size() * 2);
		for (auto &row : _rows) {
			const auto card = (row.type == RowType::Block);
			if (card
				&& !rows.empty()
				&& (rows.back().type != RowType::PlainSeparator)) {
				rows.push_back({ .type = RowType::TextSeparator });
				telewhiteGaps.push_back(true);
				telewhiteCards.push_back(false);
			}
			rows.push_back(std::move(row));
			telewhiteGaps.push_back(false);
			telewhiteCards.push_back(card);
		}
		_rows = std::move(rows);
	}

	const auto count = int(_rows.size());
	auto kinds = std::vector<RowType>();''',
    },
    {
        'file': STACK,
        'find': r'''		case RowType::TextSeparator:
			separators[i] = CreateTextSeparator(''',
        'replace': r'''		case RowType::TextSeparator:
			if (!telewhiteGaps.empty() && telewhiteGaps[i]) {
				separators[i] = CreateTelewhiteCardGap(_layout);
				intrinsic.push_back(rpl::single(false));
				break;
			}
			separators[i] = CreateTextSeparator(''',
    },
    {
        'file': STACK,
        'find': r'''			[kinds = std::move(kinds)](const std::vector<bool> &values) {
				return SectionStack::ComputeVisibility(kinds, values);
			}));''',
        'replace': r'''			[
				kinds = std::move(kinds),
				telewhiteGaps = std::move(telewhiteGaps),
				telewhiteCards = std::move(telewhiteCards)
			](const std::vector<bool> &values) {
				auto result = SectionStack::ComputeVisibility(kinds, values);
				Telewhite::ProfileCardGapsShown(
					result,
					telewhiteCards,
					telewhiteGaps);
				return result;
			}));''',
    },
]

# The lines of a card are counted from the card, it marks itself.
LINES = []
_place(
    LINES,
    TWEAKS,
    r'''	_content->setParent(this);
	_content->show();''',
    r'''	// Batch 49: the rows find their card by this property, the value
	// is the margin of the card, see IosProfileDivider().
	setProperty("telewhiteProfileCard", style::ConvertScale(kCardMargin));
	_content->setParent(this);
	_content->show();''')

FEATURES = [
    {
        'id': 'profile-card-gaps',
        'title': 'the gaps between the cards of the profile are rows',
        'pieces': GAPS,
    },
    {
        'id': 'news-bar-title',
        'title': 'the title of the news is off the back arrow',
        'pieces': [
            {
                'file': NEWS,
                'find': r'''	_back->setText(u"Новости"_q);''',
                'replace': r'''	_back->setText(u"Новости"_q);
	// Batch 49: a back button without a widget draws its text right
	// over the arrow, an empty widget moves the text off it.
	const auto spacer = new Ui::RpWidget(_back.data());
	spacer->resize(0, 0);
	_back->setWidget(spacer);''',
            },
        ],
    },
]

if LINES:
    FEATURES.append({
        'id': 'profile-divider-length',
        'title': 'the lines of a profile card are of the same length',
        'pieces': LINES,
    })

_known = {feature['id'] for feature in telewhite_patch.FEATURES}
telewhite_patch.FEATURES.extend(
    feature for feature in FEATURES if feature['id'] not in _known)


if __name__ == '__main__':
    arguments = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    ok = telewhite_patch.run(root, check=('--check' in arguments))
    sys.exit(0 if ok else 1)
