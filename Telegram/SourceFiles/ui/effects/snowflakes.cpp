/*
This file is part of Telegram Desktop,
the official desktop application for the Telegram messaging service.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#include "ui/effects/snowflakes.h"

#include "ui/style/style_core_scale.h"

#include <QtCore/QRandomGenerator>
#include <QtGui/QPainter>

#include <algorithm>
#include <cmath>

namespace Ui {
namespace {

[[nodiscard]] QImage PrepareSprite(double radius, bool crystal, int ratio) {
	const auto r = style::ConvertScaleExact(radius);
	// Supersampling keeps the raster painter from snapping small shifts to whole pixels.
	const auto density = 2 * ratio;
	const auto side = int(std::ceil((r + 1.) * 2. * ratio)) * 2;
	auto image = QImage(side, side, QImage::Format_ARGB32_Premultiplied);
	image.setDevicePixelRatio(density);
	image.fill(Qt::transparent);
	auto p = QPainter(&image);
	p.setRenderHint(QPainter::Antialiasing);
	p.translate(side / (2. * density), side / (2. * density));
	if (crystal) {
		p.setPen(QPen(
			QColor(236, 246, 255),
			style::ConvertScaleExact(0.95),
			Qt::SolidLine,
			Qt::RoundCap));
		for (auto i = 0; i != 6; ++i) {
			p.drawLine(QPointF(), QPointF(0., -r));
			const auto stem = QPointF(0., -0.55 * r);
			p.drawLine(stem, QPointF(0.28 * r, -0.81 * r));
			p.drawLine(stem, QPointF(-0.28 * r, -0.81 * r));
			p.rotate(60.);
		}
	} else {
		p.setPen(Qt::NoPen);
		p.setBrush(Qt::white);
		p.drawEllipse(QPointF(), r, r);
	}
	p.end();
	return image;
}

} // namespace

Snowflakes::Snowflakes(Fn<void()> updateCallback)
: _animation([=](crl::time now) {
	if (now <= _last) {
		return;
	}
	const auto dt = std::min((now - _last) / 1000., 0.08);
	_last = now;
	for (auto &particle : _particles) {
		particle.progress += dt * particle.speed;
		particle.progress -= std::floor(particle.progress);
		particle.phase += dt * (0.65 + 2. * particle.speed);
	}
	updateCallback();
}) {
	const auto random = [] {
		return QRandomGenerator::global()->generateDouble();
	};
	auto index = 0;
	for (auto &particle : _particles) {
		const auto crystal = (index % 5 == 2);
		const auto foreground = (index % 2 == 0);
		particle.lane = (index + random()) / _particles.size();
		particle.progress = ((index * 7) % _particles.size() + random())
			/ _particles.size();
		particle.speed = (foreground ? 0.17 : 0.105) + random() * 0.065;
		particle.phase = random() * 6.283185307;
		particle.opacity = (foreground ? 0.67 : 0.39) + random() * 0.21;
		particle.sprite = (crystal ? 2 : 0) + (foreground ? 1 : 0);
		++index;
	}
}

void Snowflakes::prepareSprites() {
	_scale = style::Scale();
	_ratio = style::DevicePixelRatio();
	_sprites[0] = PrepareSprite(1., false, _ratio);
	_sprites[1] = PrepareSprite(1.7, false, _ratio);
	_sprites[2] = PrepareSprite(4., true, _ratio);
	_sprites[3] = PrepareSprite(5.5, true, _ratio);
}

void Snowflakes::paint(QPainter &p, QRect rect) {
	if (rect.isEmpty()) {
		return;
	}
	if (_scale != style::Scale() || _ratio != style::DevicePixelRatio()) {
		prepareSprites();
	}
	const auto opacity = p.opacity();
	const auto side = std::min(style::ConvertScale(18), rect.width() / 2);
	const auto span = rect.width() - 2 * side;
	p.save();
	p.setClipRect(rect, Qt::IntersectClip);
	p.setRenderHint(QPainter::SmoothPixmapTransform);
	for (const auto &particle : _particles) {
		const auto t = particle.progress;
		const auto fade = std::min({ 1., t * 7., (1. - t) * 5. });
		const auto drift = std::sin(particle.phase) * side * 0.45;
		const auto x = rect.x() + side + particle.lane * span + drift;
		const auto &image = _sprites[particle.sprite];
		const auto half = image.deviceIndependentSize().width() / 2.;
		const auto y = rect.y() + half + (rect.height() - 2. * half) * t;
		p.setOpacity(opacity * particle.opacity * fade);
		p.drawImage(
			QRectF(x - half, y - half, 2. * half, 2. * half),
			image,
			QRectF(image.rect()));
	}
	p.restore();
}

void Snowflakes::setPaused(bool paused) {
	if (paused) {
		_animation.stop();
	} else if (!_animation.animating()) {
		_last = crl::now();
		_animation.start();
	}
}

} // namespace Ui
