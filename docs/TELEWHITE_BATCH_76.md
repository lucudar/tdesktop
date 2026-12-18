# Telewhite, батч 76: маленькое стеклянное меню больше не роняет клиент

18.12.2026. Жалоба Wkn: правый клик по одним участникам группы сразу закрывает Telewhite, по другим работает, без Liquid Glass не падает никогда.

## Что было

`tdata/last_crash.txt` сборки b89 и шесть минидампов за 16-18.12 (разобраны по карте `Telewhite-x64-map.zip`) показывают одно и то же:

- `Assertion: "corner.height <= _startHeight" panel_animation.cpp:315`
- `PopupMenu::showPrepared` → `startShowAnimation` → `prepareShowAnimation` → `PanelAnimation::start`
- пять раз из `PeerListContent::showRowMenu`, один раз из меню аккаунтов `UrlAuthBox`.

Стеклянная копия стиля меню (батч 52, `soft-menus`) увеличивает радиус до `roundRadiusLarge * 7 / 3`. Анимация появления начинается с доли высоты меню (`startHeight` стиля), и маски углов должны в неё влезать. Меню из одного пункта (у участника, которого нельзя менять, есть только «View profile») слишком низкое для углов стеклянного радиуса, и lib_ui падает на проверке.

## Что сделано

Функция `menu-animation-corners` (`telewhite_patch_batch76.py`, `popup_menu.cpp`): маски углов анимации ограничены стартовым размером анимации по высоте и ширине. Само меню после анимации остаётся со стеклянным радиусом.

## Проверено

- `telewhite_check.py` с `TELEWHITE_STRICT=1`: 121 из 121.
- Кусок ложится один раз, в дереве после наложения ровно одно вхождение.
- MSVC код ещё не видел.

## Ещё в дампах

- 13.12, два дампа: проверка внутри `HistoryView::Photo::draw` из `HistoryView::ListWidget::paintEvent`. Текст проверки не сохранился, это отдельный баг, не меню.
- 12.12: падение в FreeType (`tt_sbit_decoder`), сборка старше b89, карта не та.
