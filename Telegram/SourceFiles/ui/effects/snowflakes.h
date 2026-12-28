/*
This file is part of Telegram Desktop,
the official desktop application for the Telegram messaging service.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "ui/effects/animations.h"

#include <QtGui/QImage>

#include <array>

namespace Ui {

class Snowflakes final {
public:
	explicit Snowflakes(Fn<void()> updateCallback);

	void paint(QPainter &p, QRect rect);
	void setPaused(bool paused);

private:
	struct Particle {
		double lane = 0.;
		double progress = 0.;
		double speed = 0.;
		double phase = 0.;
		double opacity = 0.;
		int sprite = 0;
	};

	void prepareSprites();

	std::array<Particle, 20> _particles;
	std::array<QImage, 4> _sprites;
	int _scale = 0;
	int _ratio = 0;
	crl::time _last = 0;
	Animations::Basic _animation;

};

} // namespace Ui
