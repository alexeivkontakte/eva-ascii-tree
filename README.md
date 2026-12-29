# EVA ASCII Christmas Tree 🎄

Живая ASCII-ёлка в терминале: 30 fps, TrueColor ANSI, падающий снег, мигающие огоньки,
гирлянда, подарки, звезда и «MERRY CHRISTMAS 2026». Чистая реализация на Python (stdlib;
numpy опционально), без pygame и внешних зависимостей для терминального режима.

## Запуск на своём железе (Acer/любой Linux/macOS)
```bash
python3 eva_tree.py            # живой режим: Space — пауза, R — рестарт, Q/Esc — выход
python3 eva_tree.py --duration 30
```
Работает в любом SSH-терминале и tmux. Скроллбар не мигает: рендер через \x1b[H.

## Кадры и страничка для веба
```bash
python3 eva_tree.py --dump-frame 400 --png shot.png          # кадр в PNG (нужен Pillow)
python3 eva_tree.py --out-html index.html --frames 240 --fps 24  # автономная страница с анимацией
```
`index.html` содержит 240 предпросчитанных ANSI-кадров (zlib+base64) и проигрывает их
через xterm.js с CDN — можно бросить на GitHub Pages, и ёлка «крутится прямо там», без сервера.

## Демо на GitHub Pages
https://alexeivkontakte.github.io/eva-ascii-tree/

Лицензия MIT. Идея формата подсмотрена у новогоднего ASCII-демо-ролика,
код написан с нуля.
