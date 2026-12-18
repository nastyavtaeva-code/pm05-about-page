"""Самодостаточные проверки содержимого учебной страницы без сторонних пакетов."""
from html.parser import HTMLParser
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "index.html"
CSS = ROOT / "styles.css"


class StructureCheck(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.tags = []
        self.attrs = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.append((tag, dict(attrs)))
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack:
            self.errors.append(f"Лишний закрывающий тег </{tag}>")
        elif self.stack[-1] != tag:
            self.errors.append(f"Неправильное вложение: ожидался </{self.stack[-1]}>, получен </{tag}>")
        else:
            self.stack.pop()


def verify(html_text):
    if not html_text.strip():
        raise ValueError("HTML-файл пуст")
    parser = StructureCheck()
    parser.feed(html_text)
    parser.close()
    if parser.errors or parser.stack:
        raise ValueError("Некорректная структура: " + "; ".join(parser.errors + [f"Не закрыт <{x}>" for x in parser.stack]))
    return parser


def tests():
    results = []
    def check(name, fn):
        try:
            fn()
            results.append((name, True, "OK"))
        except Exception as exc:
            results.append((name, False, str(exc)))

    def source():
        assert HTML.is_file() and CSS.is_file()
        return HTML.read_text(encoding="utf-8"), CSS.read_text(encoding="utf-8")

    check("Файлы HTML и внешней CSS-таблицы существуют", lambda: source())
    check("Пустой HTML отклоняется", lambda: _raises(lambda: verify("\n \t")))
    check("Незакрытый элемент отклоняется", lambda: _raises(lambda: verify("<html><body><p>текст")))

    def structure():
        html, _ = source()
        p = verify(html)
        assert p.tags[0] == "html" and "head" in p.tags and "body" in p.tags
        assert p.tags.index("head") < p.tags.index("body")
    check("Структура документа и вложение элементов", structure)

    def required_content():
        html, _ = source()
        p = verify(html)
        assert p.tags.count("h1") == 1 and "p" in p.tags and "ul" in p.tags and "li" in p.tags
        assert "footer" in p.tags and "© 2025 Моя визитка" in html
    check("Заголовок, описание, список и точный текст подвала", required_content)

    def photo():
        html, _ = source()
        parser = verify(html)
        img = [a for t, a in parser.attrs if t == "img"]
        assert img and img[0].get("alt", "").strip()
        asset = ROOT / img[0]["src"]
        assert asset.is_file() and asset.suffix == ".svg"
    check("Локальное изображение и непустой alt", photo)

    def links():
        html, _ = source()
        parser = verify(html)
        links = [a.get("href", "") for t, a in parser.attrs if t == "a"]
        assert any(x.startswith("mailto:") for x in links)
        assert any(x.startswith("tel:") for x in links)
        assert any(x.startswith("https://") for x in links)
    check("Ссылки mailto:, tel: и https://", links)

    def external_css():
        html, css = source()
        p = verify(html)
        assert any(t == "link" and a.get("rel") == "stylesheet" and a.get("href") == "styles.css" for t, a in p.attrs)
        for declaration in ["color:", "background:", "font-family:", "font-size:", "margin:", "padding:", "border:"]:
            assert declaration in css
    check("Подключение styles.css и базовые CSS-свойства", external_css)

    def viewport_and_responsive():
        html, css = source()
        assert 'name="viewport"' in html
        assert "@media" in css and "max-width: 760px" in css
        assert "min-width: 320px" in css
    check("Рабочий viewport и мобильный режим", viewport_and_responsive)

    return results


def _raises(fn):
    try:
        fn()
    except (ValueError, AssertionError):
        return
    raise AssertionError("Ожидалась ошибка проверки")


if __name__ == "__main__":
    rows = tests()
    for name, ok, detail in rows:
        print(("PASS" if ok else "FAIL") + " | " + name + " | " + detail)
    print(f"ИТОГО: {sum(ok for _, ok, _ in rows)}/{len(rows)}")
    raise SystemExit(0 if all(ok for _, ok, _ in rows) else 1)
