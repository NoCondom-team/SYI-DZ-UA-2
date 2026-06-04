#!/usr/bin/env python3
"""Build UA.html and DZ.html from index.html with geo adaptation and translation."""

import re
import time
from copy import deepcopy
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString
from deep_translator import GoogleTranslator

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "index.html"

SKIP_TAGS = {"script", "style", "noscript"}
PLACEHOLDER_RE = re.compile(r"^\{[^}]+\}$")


def should_translate(text: str) -> bool:
    t = text.strip()
    if not t:
        return False
    if PLACEHOLDER_RE.match(t):
        return False
    if t.isdigit():
        return False
    if re.fullmatch(r"[\d:.\s%€₴DZDгрн\-–—]+", t, re.I):
        return False
    return bool(re.search(r"[A-Za-zÄÖÜäöüßÀ-ÿ]", t))


def collect_strings(soup: BeautifulSoup) -> list:
    nodes = []

    def walk(element):
        if getattr(element, "name", None) in SKIP_TAGS:
            return
        if isinstance(element, NavigableString) and not isinstance(element, Comment):
            if should_translate(str(element)):
                nodes.append(element)
            return
        if not hasattr(element, "children"):
            return
        for child in element.children:
            walk(child)

    body = soup.body or soup
    walk(body)
    if soup.head:
        for tag in soup.head.find_all(["title", "meta"]):
            for child in tag.children:
                if isinstance(child, NavigableString) and not isinstance(child, Comment):
                    if should_translate(str(child)):
                        nodes.append(child)
    return nodes


def split_php_html(raw: str) -> tuple:
    marker = "<!DOCTYPE"
    idx = raw.find(marker)
    if idx == -1:
        return None, raw
    return raw[:idx], raw[idx:]


def translate_batch(texts: list[str], target: str, cache: dict) -> list[str]:
    out = []
    pending_idx = []
    pending_txt = []
    for i, t in enumerate(texts):
        key = (target, t)
        if key in cache:
            out.append(cache[key])
            continue
        pending_idx.append(i)
        pending_txt.append(t)
        out.append(None)

    if pending_txt:
        translator = GoogleTranslator(source="de", target=target)
        chunk_size = 40
        for start in range(0, len(pending_txt), chunk_size):
            chunk = pending_txt[start : start + chunk_size]
            try:
                translated = translator.translate_batch(chunk)
            except Exception:
                translated = []
                for piece in chunk:
                    for attempt in range(4):
                        try:
                            translated.append(translator.translate(piece))
                            break
                        except Exception:
                            time.sleep(1.5 * (attempt + 1))
                    else:
                        translated.append(piece)
            for src, dst in zip(chunk, translated):
                cache[(target, src)] = dst
            time.sleep(0.35)

        for pos, src in zip(pending_idx, pending_txt):
            out[pos] = cache[(target, src)]

    return out


def apply_replacements(html: str, rules: list[tuple[str, str]]) -> str:
    for old, new in rules:
        html = html.replace(old, new)
    return html


UA_RULES = [
    ('lang="de"', 'lang="uk"'),
    ("Dr. Tobias Weigl", "д-р Антон Шкіряк"),
    ("Tobias Weigl", "Антон Шкіряк"),
    ("Dr. Tobias", "д-р Антон"),
    ("Dr. Weigl", "д-р Шкіряк"),
    ("Herr Dr. Weigl", "пане д-ре Шкіряку"),
    ("„Dr. Weigl", "«д-р Шкіряк"),
    ('"Dr. Weigl', '"д-р Шкіряк'),
    ("deutschen Urologen Tobias Weigl", "українського уролога Антона Шкіряка"),
    ("deutscher Urologe mit 30 Jahren Berufserfahrung", "український уролог із 30-річним досвідом"),
    ("deutschen Urologen", "українського уролога"),
    ("deutsche Mann", "український чоловік"),
    ("jeden deutschen Mann", "кожного українця"),
    ("deutsche Männer", "українські чоловіки"),
    ("deutschen Männern", "українським чоловікам"),
    ("deutschen", "українських"),
    ("deutscher", "український"),
    ("deutsches", "українськое"),
    ("deutsche", "українська"),
    ("Deutschlands", "України"),
    ("Deutschland", "Україна"),
    ("deutschlandweit", "по всій Україні"),
    ("in ganz Deutschland", "по всій Україні"),
    ("Vereinigung der Urologen Deutschlands", "Асоціації урологів України"),
    ("Nationalen Instituts für Urologie und Nephrologie Deutschlands", "Національного інституту урології та нефрології України"),
    ("wissenschaftliche Gemeinschaft Deutschlands", "наукова спільнота України"),
    ("staatliche Laboratorien in Deutschland", "державні лабораторії в Україні"),
    ("Lieferung in jede Region Deutschlands", "Доставка в будь-який регіон України"),
    ("in Deutschland lebt", "проживає в Україні"),
    ("in Deutschland lebenden", "що проживають в Україні"),
    ("in Deutschland wohnen", "проживають в Україні"),
    ("in Deutschland leben", "живуть в Україні"),
    ("Der Kurier liefert das Produkt direkt zu Ihrer Tür in ganz Deutschland", "Кур'єр доставить продукт прямо до ваших дверей по всій Україні"),
    ("dieses Land", "цю країну"),
    ("Prostalis", "Urovelmin"),
    ("PROSTALIS", "UROVELMIN"),
    ("prostalis", "urovelmin"),
    ("Jens Riewa", "Тарас Шевченко"),
    ("Jens Müller", "Олег Петренко"),
    ("Ralf Neumann", "Іван Коваленко"),
    ("Alexander Schmidt", "Олександр Бондаренко"),
    ("Kollege Florian", "колега Андрій"),
    ("Florian S.", "Андрій С."),
    ("Florian,", "Андрій,"),
    ("Hans Richter", "Василь Ричко"),
    ("Hans,", "Василь,"),
    ("Thomas O.", "Тарас О."),
    ("Thomas,", "Тарас,"),
    ("Stefan M.", "Степан М."),
    ("Stefan,", "Степан,"),
    ("Werner T.", "Володимир Т."),
    ("Werner,", "Володимир,"),
    ("Robert N.", "Роман Н."),
    ("Robert,", "Роман,"),
    ("Nikolaus B.", "Микола Б."),
    ("Nikolaus,", "Микола,"),
    ("Bernd R.", "Богдан Р."),
    ("Bernd,", "Богдан,"),
    ("Dietmar F.", "Дмитро Ф."),
    ("Dietmar,", "Дмитро,"),
    ("pattern=\"\\+49[0-9 ]+\"", 'pattern="\\+380[0-9 ]+"'),
    ('placeholder="+49 XXX XXXXXXXX"', 'placeholder="+380 XX XXX XX XX"'),
    ("ERHALTEN MIT 75 % RABATT", "ОТРИМАТИ ЗІ ЗНИЖКОЮ 100 %"),
    ("75 % Rabatt", "100 % знижка"),
    ("mit 75 % Rabatt", "зі знижкою 100 %"),
    ("75%-Rabatt", "100%-знижка"),
    ("die ersten 50 Käufer von dieser Website erhalten das Produkt mit 75 % Rabatt", "перші 50 покупців на цьому сайті отримують продукт зі знижкою 100 %"),
    ("196 €", "9 999 грн"),
    ("49 €", "0 грн"),
    ("196 Euro", "9 999 грн"),
    ("49 Euro", "0 грн"),
    ("196\n       <!-- -->\n       <!-- -->\n       €", "9 999\n       <!-- -->\n       <!-- -->\n       грн"),
    ("49\n       <!-- -->\n       <!-- -->\n       €", "0\n       <!-- -->\n       <!-- -->\n       грн"),
    ("€", "грн"),
    ("Euro", "грн"),
    ("1.000 Euro", "40 000 грн"),
    ("3.000 Euro", "120 000 грн"),
    ("dreitausend Euro", "120 000 грн"),
    ("40 000 Euro", "1 600 000 грн"),
    ("40–50.000 Euro", "1 600 000–2 000 000 грн"),
    ("2.350 Euro", "94 000 грн"),
    ("28.000", "1 120 000 грн"),
    ("140.000 Euro", "5 600 000 грн"),
    ("Tausende Euro", "тисячі гривень"),
    ("3.000 Euro für Prostalis", "120 000 грн за Urovelmin"),
    ("Preis von 49 €", "ціна 0 грн"),
    ("49 € statt 196 €", "0 грн замість 9 999 грн"),
    ("Mit 75 % Rabatt", "Зі знижкою 100 %"),
    ("Mechaniker", "механік"),
    ("Fahrer", "водій"),
    ("Rentner", "пенсіонер"),
    ("Journalist · Moderator", "журналіст · ведучий"),
]

DZ_RULES = [
    ('lang="de"', 'lang="fr"'),
    ("Dr. Tobias Weigl", "Dr Hossam Mowafi"),
    ("Tobias Weigl", "Hossam Mowafi"),
    ("Dr. Tobias", "Dr Hossam"),
    ("Dr. Weigl", "Dr Mowafi"),
    ("Herr Dr. Weigl", "Dr Mowafi"),
    ("„Dr. Weigl", "«Dr Mowafi"),
    ('"Dr. Weigl', '"Dr Mowafi'),
    ("deutschen Urologen Tobias Weigl", "l'urologue algérien Hossam Mowafi"),
    ("deutscher Urologe mit 30 Jahren Berufserfahrung", "urologue algérien avec 30 ans d'expérience"),
    ("deutschen Urologen", "urologue algérien"),
    ("deutsche Mann", "homme algérien"),
    ("jeden deutschen Mann", "chaque homme algérien"),
    ("deutsche Männer", "hommes algériens"),
    ("deutschen Männern", "hommes algériens"),
    ("deutschen", "algériens"),
    ("deutscher", "algérien"),
    ("deutsches", "algérien"),
    ("deutsche", "algérienne"),
    ("Deutschlands", "d'Algérie"),
    ("Deutschland", "Algérie"),
    ("deutschlandweit", "dans toute l'Algérie"),
    ("in ganz Deutschland", "dans toute l'Algérie"),
    ("Vereinigung der Urologen Deutschlands", "Association des urologues d'Algérie"),
    ("Nationalen Instituts für Urologie und Nephrologie Deutschlands", "Institut national d'urologie et de néphrologie d'Algérie"),
    ("wissenschaftliche Gemeinschaft Deutschlands", "communauté scientifique algérienne"),
    ("staatliche Laboratorien in Deutschland", "laboratoires publics en Algérie"),
    ("Lieferung in jede Region Deutschlands", "Livraison dans toutes les régions d'Algérie"),
    ("in Deutschland lebt", "vit en Algérie"),
    ("in Deutschland lebenden", "vivant en Algérie"),
    ("in Deutschland wohnen", "vivent en Algérie"),
    ("in Deutschland leben", "vivent en Algérie"),
    ("Der Kurier liefert das Produkt direkt zu Ihrer Tür in ganz Deutschland", "Le coursier livre le produit directement à votre porte dans toute l'Algérie"),
    ("dieses Land", "ce pays"),
    ("Prostalis", "RHINO"),
    ("PROSTALIS", "RHINO"),
    ("prostalis", "rhino"),
    ("Jens Riewa", "Karim Benali"),
    ("Jens Müller", "Mohamed Amrani"),
    ("Ralf Neumann", "Rachid Boualem"),
    ("Alexander Schmidt", "Ahmed Boudiaf"),
    ("Kollege Florian", "collègue Youssef"),
    ("Florian S.", "Youssef S."),
    ("Florian,", "Youssef,"),
    ("Hans Richter", "Hassan Richa"),
    ("Hans,", "Hassan,"),
    ("Thomas O.", "Tarik O."),
    ("Thomas,", "Tarik,"),
    ("Stefan M.", "Samir M."),
    ("Stefan,", "Samir,"),
    ("Werner T.", "Walid T."),
    ("Werner,", "Walid,"),
    ("Robert N.", "Rachid N."),
    ("Robert,", "Rachid,"),
    ("Nikolaus B.", "Nabil B."),
    ("Nikolaus,", "Nabil,"),
    ("Bernd R.", "Bilal R."),
    ("Bernd,", "Bilal,"),
    ("Dietmar F.", "Djamel F."),
    ("Dietmar,", "Djamel,"),
    ("pattern=\"\\+49[0-9 ]+\"", 'pattern="\\+213[0-9 ]+"'),
    ('placeholder="+49 XXX XXXXXXXX"', 'placeholder="+213 XXX XX XX XX"'),
    ("196 €", "23 990 DZD"),
    ("49 €", "5 990 DZD"),
    ("196 Euro", "23 990 DZD"),
    ("49 Euro", "5 990 DZD"),
    ("196\n       <!-- -->\n       <!-- -->\n       €", "23 990\n       <!-- -->\n       <!-- -->\n       DZD"),
    ("49\n       <!-- -->\n       <!-- -->\n       €", "5 990\n       <!-- -->\n       <!-- -->\n       DZD"),
    ("€", "DZD"),
    ("Euro", "DZD"),
    ("1.000 Euro", "145 000 DZD"),
    ("3.000 Euro", "435 000 DZD"),
    ("dreitausend Euro", "435 000 DZD"),
    ("40 000 Euro", "5 800 000 DZD"),
    ("40–50.000 Euro", "5 800 000–7 250 000 DZD"),
    ("2.350 Euro", "340 750 DZD"),
    ("28.000", "4 060 000 DZD"),
    ("140.000 Euro", "20 300 000 DZD"),
    ("Tausende Euro", "des milliers de dinars"),
    ("3.000 Euro für Prostalis", "435 000 DZD pour RHINO"),
    ("Preis von 49 €", "prix de 5 990 DZD"),
    ("49 € statt 196 €", "5 990 DZD au lieu de 23 990 DZD"),
    ("Mechaniker", "mécanicien"),
    ("Fahrer", "chauffeur"),
    ("Rentner", "retraité"),
    ("Journalist · Moderator", "journaliste · présentateur"),
]

# UA-specific post rules after translation target
UA_POST = [
    ("WARUM PROSTALIS", "ЧОМУ UROVELMIN"),
    ("Warum genau Prostalis", "Чому саме Urovelmin"),
]

DZ_POST = [
    ("WARUM PROSTALIS", "POURQUOI RHINO"),
    ("Warum genau Prostalis", "Pourquoi RHINO"),
]


def build_geo(name: str, rules: list, post_rules: list, target_lang: str, out_path: Path, cache: dict):
    print(f"=== Building {name} ===")
    raw = SOURCE.read_text(encoding="utf-8")
    php_prefix, html_part = split_php_html(raw)
    html_part = apply_replacements(html_part, rules)
    soup = BeautifulSoup(html_part, "html.parser")
    nodes = collect_strings(soup)
    originals = [str(n) for n in nodes]
    print(f"  Text nodes to translate: {len(originals)}")
    translated = translate_batch(originals, target_lang, cache)
    for node, new_text in zip(nodes, translated):
        node.replace_with(new_text)
    result = (php_prefix or "") + str(soup)
    result = apply_replacements(result, post_rules)
    out_path.write_text(result, encoding="utf-8")
    print(f"  Written {out_path} ({len(result)} bytes)")


def main():
    cache = {}
    build_geo("UA", UA_RULES, UA_POST, "uk", ROOT / "UA.html", cache)
    build_geo("DZ", DZ_RULES, DZ_POST, "fr", ROOT / "DZ.html", cache)
    print("Done.")


if __name__ == "__main__":
    main()
