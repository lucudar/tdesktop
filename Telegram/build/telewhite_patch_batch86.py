import telewhite_patch

SIDE = 'Telegram/lib_ui/ui/widgets/side_bar_button.cpp'
LAYER = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'

telewhite_patch.FEATURES.append({
    'id': 'legible-badges-and-dialogs',
    'title': 'contrast on folder badges and glass modal transitions',
    'pieces': [
        {
            'file': SIDE,
            'find': '#include "ui/widgets/side_bar_button.h"',
            'replace': '''#include "ui/widgets/side_bar_button.h"
#include "../../../SourceFiles/telewhite/telewhite_contrast.h"''',
        },
        {
            'file': SIDE,
            'find': 'p.setPen(_st.badgeFg);',
            'replace': 'p.setPen(Telewhite::BadgeInk(_st.badgeFg->c, p.brush().color()));',
        },
        {
            'file': LAYER,
            'find': '''			p.setOpacity(overSpecialOpacity);
			p.fillRect(specialLayerBox, st::layerBg);''',
            'replace': '''			p.setOpacity(overSpecialOpacity);
			if (!_telewhiteFrost.isNull() && Telewhite::SheetGlassEnabled()) {
				auto hq = PainterHighQualityEnabler(p);
				const auto radius = Telewhite::FrameRadius(style::ConvertScaleExact(1.));
				const auto shape = QRectF(specialLayerBox).adjusted(
					0., (specialLayerBox.y() > 0) ? 0. : -3. * radius,
					0., (specialLayerBox.bottom() < height() - 1) ? 0. : 3. * radius);
				p.fillPath(Telewhite::LiquidPath(shape, radius), st::layerBg);
			} else {
				p.fillRect(specialLayerBox, st::layerBg);
			}''',
        },
        {
            'file': LAYER,
            'find': '''	if (!_layerCache.isNull() && layerOpacity > 0) {
		p.setOpacity(layerOpacity);
		const auto &extend = st::boxRoundShadow.extend;''',
            'replace': '''	if (!_layerCache.isNull() && layerOpacity > 0) {
		if (!_specialLayerCache.isNull()
			&& !_telewhiteFrost.isNull()
			&& Telewhite::SheetGlassEnabled()) {
			auto hq = PainterHighQualityEnabler(p);
			p.setOpacity(std::min(1., 2. * layerOpacity));
			p.fillPath(Telewhite::LiquidPath(
				QRectF(layerBox),
				Telewhite::FrameRadius(style::ConvertScaleExact(1.))), st::boxBg);
			p.setOpacity(std::max(0., 2. * layerOpacity - 1.));
		} else {
			p.setOpacity(layerOpacity);
		}
		const auto &extend = st::boxRoundShadow.extend;''',
        },
    ],
})
