"""Собирает стартовый набор языка в формате обмена карточками (culture-diary-export, версия 2).

python3 tools/build_pack.py ru <папка с исходными картинками>

Картинки в исходной папке называются по порядку пунктов: 000 … 114 (книги, затем фильмы, затем сериалы).
Результат: <язык>/cards.json и <язык>/images/<раздел>/<slug>/<файл>.jpg
"""
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

TRANSLIT = dict(zip(
    'абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
    ['a', 'b', 'v', 'g', 'd', 'e', 'yo', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o', 'p', 'r',
     's', 't', 'u', 'f', 'kh', 'ts', 'ch', 'sh', 'shch', '', 'y', '', 'e', 'yu', 'ya'],
))
TRANSLIT.update({'ß': 'ss', 'æ': 'ae', 'œ': 'oe', 'ø': 'o', 'ł': 'l'})


def to_slug(text: str) -> str:
    """Как toSlug в bookshelf-app/src/services/markdown.ts."""
    out = []
    for c in text.lower():
        if c in TRANSLIT:
            out.append(TRANSLIT[c])
            continue
        base = unicodedata.normalize('NFD', c)
        base = re.sub(r'[̀-ͯ]', '', base)
        out.append(base if re.fullmatch(r'[a-z0-9]', base) else '-')
    return re.sub(r'-+', '-', ''.join(out)).strip('-')


def auto_slug(author: str, title: str) -> str:
    """Как autoSlug: фамилия (последнее слово) + название."""
    last = author.strip().split()[-1] if author.strip() else author
    return '-'.join(p for p in (to_slug(last), to_slug(title)) if p)


def save_image(src: Path, dest: Path) -> None:
    img = Image.open(src)
    img = img.convert('RGB')
    # Высота 450 px: хватает для полок L (260 px) на ретине без лишнего веса
    if img.height > 450:
        img = img.resize((round(img.width * 450 / img.height), 450), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, 'JPEG', quality=85, optimize=True, progressive=True)


def main() -> None:
    lang, raw_dir = sys.argv[1], Path(sys.argv[2])
    mod_books = __import__(f'data_{lang}_books')
    mod_films = __import__(f'data_{lang}_films')
    mod_series = __import__(f'data_{lang}_series')
    out_dir = ROOT / lang
    cards = []
    n = 0
    missing = []

    def add(section: str, slug: str, fields: dict, summary: str):
        nonlocal n
        src = raw_dir / f'{n:03d}'
        image = f'images/{section}/{slug}/cover.jpg'
        try:
            if not (src.exists() and src.stat().st_size > 2000):
                raise OSError('нет файла')
            save_image(src, out_dir / image)
        except OSError:
            missing.append((n, section, fields.get('title')))
            image = None
        card = {'section': section, 'slug': slug, 'fields': fields, 'summary': summary}
        if image:
            card['image'] = image
        cards.append(card)
        n += 1

    for author, title, orig, year, olang, tags, summary in mod_books.BOOKS:
        fields = {'title': title}
        if orig:
            fields['original_title'] = orig
        fields.update({'author': author, 'year': year, 'original_language': olang, 'tags': tags})
        add('books', auto_slug(author, title), fields, summary)

    for title, orig, director, year, imdb, tags, summary in mod_films.FILMS:
        fields = {'title': title}
        if orig:
            fields['original_title'] = orig
        fields.update({'director': director, 'year': year, 'imdb': f'https://www.imdb.com/title/{imdb}/', 'tags': tags})
        add('movies', auto_slug(director, title), fields, summary)

    for title, orig, creator, year, imdb, tags, summary in mod_series.SERIES:
        fields = {'title': title}
        if orig:
            fields['original_title'] = orig
        fields.update({'season': '1', 'creator': creator, 'year': year,
                       'imdb': f'https://www.imdb.com/title/{imdb}/', 'tags': tags})
        add('series', f'{to_slug(title)}-s1', fields, summary)

    slugs = [(c['section'], c['slug']) for c in cards]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        raise SystemExit(f'Повторяются имена файлов: {dupes}')

    pack = {'format': 'culture-diary-export', 'version': 2, 'exported_at': '2026-12-04T00:00:00.000Z', 'cards': cards}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'cards.json').write_text(json.dumps(pack, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{lang}: {len(cards)} карточек, без картинки: {missing}')


if __name__ == '__main__':
    main()
