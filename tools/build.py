#!/usr/bin/env python3
"""
يحوّل ملف الكتاب (Word) إلى موقع HTML ثابت جاهز لـ GitHub Pages.

الاستخدام:
    python3 tools/build.py path/to/book.docx

يحتاج: pandoc ، و Python مع الحزم: beautifulsoup4 و pillow و numpy
الناتج: يكتب الصفحات والصور في المجلد الرئيسي للمستودع (بجوار مجلد tools).
"""
import html, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString
from PIL import Image
import numpy as np

# ------------------------------------------------------------------ إعدادات
BOOK_TITLE = "إلى الطالب الجامعي"
BOOK_SUB = "أعِد اكتشاف نفسك في السنوات الذهبية من عمرك"
AUTHOR = "أ.د. رائد بن عبدالله الغامدي"
# رابط تحميل الكتاب. ضع ملف الـPDF في المستودع باسم book.pdf ثم غيّر السطر إلى: PDF_URL = "book.pdf"
PDF_URL = "book.pdf"
SITE_URL = "https://raalghamdi8.github.io/ila-altalib/"
GOODREADS = "https://www.goodreads.com/book/show/249419268"
DOI = "https://doi.org/10.17605/OSF.IO/HT3SM"
LINKEDIN = "https://www.linkedin.com/in/prof-rayed-alghamdi-813abb29"
X_URL = "https://twitter.com/rayed1420"
EMAIL = "raalghamdi8@kau.edu.sa"

# كل هامش فيه رابط يوتيوب يتحول تلقائيًا إلى فيديو مضمّن بعد الفقرة التي تشير إليه.
# هنا يمكن تحسين العنوان أو إضافة المدة أو نقطة البداية (بالثواني) لفيديو بعينه:
# {رقم الهامش: {"title": ..., "note": ..., "start": ثواني}}
VIDEOS = {
    "fn11": {"title": "لقاء حواري مع ريان: Beyond CPIT221 — What is Next?", "note": "يبدأ من الدقيقة 50:15 من لقاء مدته نحو ساعتين", "start": 3015},
    "fn12": {"title": "توثيق سيناريو الرسالة التي غيّرت نتيجة ثمانين طالبًا، مع نماذج الرسائل الحقيقية"},
    "fn13": {"id": "IpdGqU9yncU", "title": "فيصل: الفرق بين الدراسة النظرية وواقع العمل",
             "note": 'مقطع من جلسة حوارية مع فيصل الشهري · <a href="https://www.youtube.com/watch?v=i27g6Q5W_V4" target="_blank" rel="noopener">اللقاء الكامل (ساعتان)</a>'},
    "fn18": {"title": "بودكاست رشفة: مقتطفات في القانون مع أمجد الحربي", "note": "اللجنة الاجتماعية في كلية الحاسبات، 2022"},
}
# مقاطع قصيرة من قناة «سلّم المهارات» توضع في آخر القسم الذي يبدأ عنوانه بالنص المذكور،
# أو بعد صورة بعينها إذا كتبت "img:اسم-الصورة" (مثل img:image42):
# {رقم الفصل: [(بداية عنوان القسم، معرّف يوتيوب، العنوان، سطر تعريفي)]}
SKILLS = "سلّم المهارات"
RASHFA = "د. رائد الغامدي · بودكاست رشفة"
FAISAL = "فيصل الشهري · " + SKILLS
CLIPS = {
    4: [("ما الذي يشعلك فعلاً", "3p91ao-K2XU", "أهمية الهوايات ودورها في تعزيز الشغف بالتخصص", SKILLS)],
    5: [("img:image42", "mMhYAwZW6_U", "ضرورة إدراك نقاط الضعف والتوقف عن المقارنة بالآخرين", RASHFA)],
    7: [("القاعة والنادي والمسابقة", "qcjMTZs-GG8", "الأنشطة اللاصفية ودورها في تنمية المهارات وصقل شخصية الطالب", SKILLS)],
    9: [("الفكرة وحدها لا تكفي", "Bvgyta5Ajs4", "لماذا يجب أن تُبرز نفسك وتميّزها؟", FAISAL)],
    11: [("خالد وثامر وفيصل", "XfQNPTO02pU", "كيف تفيدك شبكة علاقاتك الاحترافية في اقتناص الفرص؟", FAISAL),
         ("خارج القاعة عالم", "rAf_iCTCo1s", "التدريب الصيفي وضرورة استثمار الفرص", RASHFA)],
}


def video_card(vid, title, note="", start=None):
    return (f'<figure class="video" data-id="{vid}"' + (f' data-start="{start}"' if start else "") + '>'
            f'<button type="button" class="vplay" aria-label="تشغيل الفيديو: {html.escape(title)}">'
            f'<img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="" loading="lazy" onerror="this.remove()"><span class="pbtn" aria-hidden="true"></span></button>'
            f'<figcaption><strong>{html.escape(title)}</strong>' + (f" · {note}" if note else "")
            # إن كان السطر التعريفي فيه رابط (مثل رابط اللقاء الكامل) لا نضيف رابطًا ثانيًا يربك القارئ
            + ("" if "<a " in note else f' · <a href="https://www.youtube.com/watch?v={vid}' + (f"&amp;t={start}s" if start else "") + '" target="_blank" rel="noopener">شاهده على يوتيوب</a>')
            + '</figcaption></figure>')


def place_clips(body, clips):
    for head, vid, title, note in clips:
        if head.startswith("img:"):
            m = re.search(r'<figure class="fig">(?:(?!</figure>).)*?img/' + re.escape(head[4:]) + r'\.webp.*?</figure>', body, re.S)
            if not m: print("  ! لم يُعثر على الصورة:", head); continue
            body = body[:m.end()] + video_card(vid, title, note) + "\n" + body[m.end():]
            continue
        m = re.search(r'<h2 id="s\d+">.*?</a>' + re.escape(head), body)
        if not m: print("  ! لم يُعثر على القسم:", head); continue
        nxt = re.compile(r'<h2 |<aside class="box').search(body, m.end())
        pos = nxt.start() if nxt else len(body)
        body = body[:pos] + video_card(vid, title, note) + "\n" + body[pos:]
    return body


# تعديلات على النص لم تُنقل بعد إلى ملف Word: {الصفحة: [(النص القديم، النص الجديد)]}
# بعد نقلها إلى Word احذفها من هنا (السكربت ينبّه إن لم يجد النص القديم).
ALI_EXTRA = (
    '<p>وبقي في قصة علي فصلٌ لم أعرفه إلا وأنا أستأذنه في نشر هذه الصفحات. أخبرني أنه خلال دراسته تشخّص بالسرطان، عافانا الله وإياكم، '
    'فأوقف دراسته سنتين ليتعالج، ثم أتمّ علاجه بفضل الله، فعاد وأكمل حتى تخرّج. وذكّرني بشيء كنت قد نسيته: أنه درس معي مقرر أساليب الكتابة '
    'في سنته الأولى، وحين عاد بعد سنتي العلاج رأيته في أول محاضرة من مقرر الجرافيكس، فسألته: «أهلاً علي، كيف حالك؟». '
    'كتب لي أن هذه الجملة بقيت معه، لأنه لم يتوقع أن أحداً ما زال يذكر اسمه بعد كل ذلك الغياب.</p>\n'
    '<p>معركتان لم يرهما أحد، خاضهما علي بتوفيق الله سبحانه وتعالى ثم بعزيمته، وهو يحضر ويسأل ويشارك كأن شيئاً لم يكن. فإن كان علي قد ظهر وهو يحمل كل هذا، فما الذي يمنعك أنت؟</p>\n')
SADAQA = (
    '<h2 id="s-sadaqa"><a class="hl" href="#s-sadaqa" aria-label="رابط هذا القسم">#</a>الصدقة: المال الذي لا ينقص</h2>\n'
    '<p>وفي ثقافتنا بُعدٌ للمال لا تجده في كتب الإدارة المالية: البركة. قال النبي ﷺ: «ما نقصت صدقة من مال» (رواه مسلم). '
    'قد يبدو هذا غريباً بلغة الأرقام، فكيف يُخرج الإنسان من ماله ولا ينقص؟ لكن من جرّب يعرف أن البركة ليست في كثرة المال، '
    'بل فيما يفعله القليل حين يُبارَك فيه.</p>\n'
    '<p>جرّب هذا من أول مكافأة: قبل أن تصرف شيئاً، خصّص جزءاً، ولو عشرة ريالات، صدقةً تخرجها بنية خالصة. '
    'ليس لأن المبلغ سيغيّر حياة أحد، بل لأنه سيغيّر علاقتك أنت بالمال. ستتعلم أن المال الذي بين يديك أمانة تقرّر أين يذهب، '
    'لا شيئاً يذهب وحده. وهذا بالضبط ما يدور حوله هذا الفصل كله.</p>\n')
EDITS = {
    2: [("لا أحكم عليه، لكنني رأيت بعيني", "لا أحكم عليه، وأسأل الله له التوفيق، لكنني رأيت بعيني")],
    11: [("واختيرت برمجون ضمن اثنتي عشرة مبادرة فقط.", "واختيرت برمجون، بتوفيق الله ثم بجهد فريقها، ضمن اثنتي عشرة مبادرة فقط."),
         ("بعد سنتين من تخرجه، لم يجد عملاً حتى الآن.", "بعد سنتين من تخرجه، لم يجد عملاً حتى الآن، يسّر الله أمره.")],
    13: [('<h2 id="s4">', SADAQA + '<h2 id="s4">')],
    "start": [("طلاب حقيقيون جلسوا في قاعاتي، قصصهم موثق بعضها في كتابي الآخر",
               "طلاب حقيقيون جلسوا في قاعاتي، وبعض الأسماء مستعارة حفاظاً على خصوصية أصحابها، وبعض قصصهم موثّق في كتابي الآخر")],
    7: [("، وهو لا يزال طالباً.", "، وقد تخرّج اليوم وبدأ مسيرته المهنية."),
        ("ولكنه اختار ألا يختبئ، وهو لا يزال طالباً ويترك أثراً يسبقه.", "ولكنه اختار ألا يختبئ، وترك أثراً يسبقه وهو ما يزال طالباً."),
        ('<h2 id="s3">', ALI_EXTRA + '<h2 id="s3">')],
}

YT = re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([\w-]{11})")

STAGES = [
    ("المرحلة الأولى", "اعرف نفسك", "الأساس الداخلي قبل أي شيء"),
    ("المرحلة الثانية", "أظهر نفسك", "الظهور بثقة وحضور وقوة"),
    ("المرحلة الثالثة", "أدر حياتك", "العلاقات والوقت والمال والقيادة"),
]
# (رقم الفصل، العنوان، المرحلة، صورة العنوان في الكتاب، أيقونة المحطة)
CHAPTERS = [
    (1, "من أنا؟", 0, "image32", "image15"),
    (2, "العلاقة مع الله", 0, "image35", "image16"),
    (3, "الحافز الداخلي: يتحرك كل شيء حين تقرر", 0, "image36", "image17"),
    (4, "اكتشف ما يشعلك من الداخل", 0, "image37", "image18"),
    (5, "الصوت الذي في رأسك يكذب عليك أحياناً!", 0, "image41", "image19"),
    (6, "توقف عن محاربة نفسك!", 0, "image43", "image20"),
    (7, "الحضور الذي تتركه قبل ما تتكلم", 1, "image44", "image21"),
    (8, "تكلّم خلِّ الناس يسمعون", 1, "image47", "image21"),
    (9, "لا يكفي أن تكون جيداً؛ لازم يعرفون", 1, "image48", "image21"),
    (10, "هويتك الرقمية: أنت كما يراك قوقل!", 1, "image50", "image22"),
    (11, "ممتاز في الدراسة، غريب في الحياة!", 2, "image51", "image23"),
    (12, "هل يومك يمشي وأنت واقف؟", 2, "image55", "image24"),
    (13, "علاقتك بالمال تكشف شخصيتك", 2, "image57", "image25"),
    (14, "القائد مو اللي عنده منصب", 2, "image59", "image26"),
]
# صور زخرفية في ملف Word لا تُنقل للموقع (خلفية الصفحات، عدّاد المحطات، أيقونات الفهرس، شعارات التواصل)
DROP = {"image29", "image33", "image49", "image56", "image58", "image12", "image13",
        "image27", "image3", "image4", "image5", "image6", "image7", "image11", "image60", "image2", "image65"}
ICON_IMAGES = {f"image{i}" for i in range(15, 27)}

ROOT = Path(__file__).resolve().parent.parent
IMG_OUT = ROOT / "img"


def slug_of(page):  # page key -> file name
    return {"front": "front.html", "how": "how-to-read.html", "start": "start.html",
            "end": "end.html", "author": "author.html"}.get(page) or f"ch{int(page):02d}.html"


ANCHOR_PAGE = {f"Ch{n}": slug_of(n) for n, *_ in CHAPTERS}
ANCHOR_PAGE.update({"End": "end.html", "Author": "author.html"})


# ------------------------------------------------------------------ الصور
def stem(src):
    return Path(src).stem


def crop_icon(path):
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
    ink = np.array(bg.convert("L")) < 170
    rows = ink.any(1); h = len(rows)
    start = int(np.argmax(rows)); end = start; gap = 0
    for y in range(start, h):
        if rows[y]: end, gap = y, 0
        else:
            gap += 1
            if gap > h * 0.06: break
    cols = ink[start:end + 1].any(0)
    x0 = int(np.argmax(cols)); x1 = len(cols) - int(np.argmax(cols[::-1]))
    pad = 4
    a = np.array(bg.convert("L")); rgba = np.array(bg)
    rgba[..., 3] = np.clip((255 - a.astype(int)) * 3, 0, 255).astype(np.uint8)
    im = Image.fromarray(rgba)
    return im.crop((max(0, x0 - pad), max(0, start - pad), min(im.width, x1 + pad), min(h, end + 1 + pad)))


class Images:
    def __init__(self, media_dir):
        self.media = Path(media_dir); self.done = {}
        IMG_OUT.mkdir(exist_ok=True)

    def find(self, s):
        for f in self.media.iterdir():
            if f.stem == s: return f
        raise FileNotFoundError(s)

    def get(self, s):
        """Return web path of an optimised copy of image `s`."""
        if s in self.done: return self.done[s]
        src = self.find(s); im = Image.open(src)
        has_alpha = im.mode in ("RGBA", "LA", "P")
        im = im.convert("RGBA" if has_alpha else "RGB")
        if im.width > 1400:
            im = im.resize((1400, round(im.height * 1400 / im.width)), Image.LANCZOS)
        out = IMG_OUT / f"{s}.webp"
        im.save(out, "WEBP", quality=80, method=6)
        self.done[s] = f"img/{s}.webp"; return self.done[s]

    def icon(self, s):
        key = s + "-icon"
        if key not in self.done:
            out = IMG_OUT / f"{key}.png"; crop_icon(self.find(s)).save(out, optimize=True)
            self.done[key] = f"img/{key}.png"
        return self.done[key]

    def cover(self):
        im = Image.open(self.find("image2")).convert("RGB")
        im.thumbnail((900, 1350)); im.save(IMG_OUT / "cover.webp", "WEBP", quality=82, method=6)
        og = Image.new("RGB", (1200, 630), (246, 244, 239))
        c = im.copy(); c.thumbnail((420, 630)); og.paste(c, (1200 - c.width - 60, 0))
        og.save(IMG_OUT / "og.jpg", quality=85)
        return "img/cover.webp"


# ------------------------------------------------------------------ تنظيف المحتوى
def text(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def clean(nodes, imgs, soup, page_titles_img=None):
    """Transform a list of top-level pandoc elements into site HTML (string)."""
    out = []; sec = 0
    for el in nodes:
        el = BeautifulSoup(str(el), "html.parser").contents[0]
        for sp in el.find_all("span"):
            if sp.get("dir") or not sp.attrs: sp.unwrap()
        for a in el.find_all(class_="anchor"): a.decompose()
        for br in el.find_all("br"):
            br.replace_with(" ")
        # images
        for im in el.find_all("img"):
            s = stem(im["src"])
            if s in DROP or s == page_titles_img:
                im.decompose(); continue
            w = re.search(r"width:([\d.]+)in", im.get("style", ""))
            px = round(float(w.group(1)) * 96 * 1.15) if w else None
            new = soup.new_tag("img", src=imgs.get(s), alt=im.get("alt", ""), loading="lazy", decoding="async")
            if px: new["style"] = f"width:{min(px, 720)}px"
            im.replace_with(new)
        # internal links to chapter anchors
        for a in el.find_all("a", href=True):
            h = a["href"]
            if h.startswith("#") and h[1:] in ANCHOR_PAGE: a["href"] = ANCHOR_PAGE[h[1:]]
            elif h.startswith("http"): a["rel"] = "noopener"; a["target"] = "_blank"
        for tn in el.find_all(string=True):
            fixed = re.sub(r"(?<=[\u0600-\u06FF])(?=[A-Za-z])|(?<=[A-Za-z!])(?=[\u0600-\u06FF])", " ", str(tn))
            if fixed != str(tn): tn.replace_with(fixed)
        t = text(el)
        if el.name == "blockquote" and t.replace(" ", "").startswith('اضغط"ابدأ'):
            out.append('<p class="press"><a class="btn main" href="start.html">اضغط «ابدأ»</a></p>'); continue

        if el.name == "table":
            out.append(table_html(el, t, imgs)); continue
        if el.name == "blockquote":
            if el.find("img") and not t:
                out.append(f'<figure class="fig">{"".join(str(i) for i in el.find_all("img"))}</figure>')
            elif t:
                inner = "".join(str(c) for c in el.contents).strip()
                out.append(f'<blockquote class="quote">{inner}</blockquote>')
            continue
        if el.name == "p":
            pics = el.find_all("img")
            if pics and not t:
                out.append('<figure class="fig">' + "".join(str(i) for i in pics) + "</figure>"); continue
            if not t: continue
            strong_txt = "".join(text(s) for s in el.find_all(["strong", "b"]))
            if strong_txt and len(strong_txt) >= len(t) - 2 and len(t) < 95:
                sec += 1
                out.append(f'<h2 id="s{sec}"><a class="hl" href="#s{sec}" aria-label="رابط هذا القسم">#</a>{html.escape(t)}</h2>')
                continue
            inner = "".join(str(c) for c in el.contents).strip()
            inner = re.sub(r"\s+([.،؛:!؟])", r"\1", inner)
            out.append(f"<p>{inner}</p>"); continue
        out.append(str(el))
    return "\n".join(out)


# أيقونات خطية بأسلوب رسومات الكتاب: قلم للتمرين، وفانوس للسؤال الذي يرافقك
ICON_TASK = ('<svg class="bi" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l1.2-4.6L15.6 5a2 2 0 012.8 0l.6.6a2 2 0 010 2.8L8.6 18.8z"/>'
             '<path d="M13.8 6.8l3.4 3.4M4 20l4.6-1.2M14 20h6"/></svg>')
ICON_TAKE = ('<svg class="bi" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5h6M12 2v3M8 8h8l-1 11H9z"/>'
             '<path d="M12 11.5c1.2 1.3 1.6 2.3 1.6 3.1a1.6 1.6 0 01-3.2 0c0-.8.4-1.8 1.6-3.1zM7 19h10"/></svg>')


def table_html(el, t, imgs):
    cells = el.find_all(["th", "td"])
    filled = [c for c in cells if text(c) or c.find("img")]
    head = text(cells[0]) if cells else ""
    body = lambda c: "".join(str(x) for x in c.contents).strip()
    if head.startswith("قبل أن تقلب الصفحة") and len(filled) >= 2:
        return f'<aside class="box task"><h3>{ICON_TASK}قبل أن تقلب الصفحة</h3>{body(filled[1])}</aside>'
    if head.startswith("اصطحب هذا السؤال معك") and len(filled) >= 2:
        return f'<aside class="box take"><h3>{ICON_TAKE}اصطحب هذا السؤال معك</h3><p>{body(filled[1])}</p></aside>'
    if len(filled) == 1 and not filled[0].find("img"):
        return f'<p class="pull">{body(filled[0])}</p>'
    rows = el.find_all("tr")
    if rows and all(r.find("img") for r in rows) and len(rows) > 3:  # شاشة إنشاء الشخصية
        cards = []; targets = [1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 13, 14]
        for k, r in enumerate(rows):
            c = r.find_all(["th", "td"]); img = c[0].find("img")
            txt = body(c[1]).replace(":", ":", 1)
            m = re.match(r"^(.*?)\s*:", txt)
            if m and len(m.group(1)) < 60: txt = f"<strong>{m.group(1)}</strong>:" + txt[m.end():]
            go = ""
            if k < len(targets):
                n = targets[k]; go = f' <a class="go" href="{slug_of(n)}">انتقل إلى المحطة {n}</a>'
            cards.append(f'<li><img src="{img["src"]}" alt="" loading="lazy"><div>{txt}{go}</div></li>')
        return '<ol class="quest">' + "".join(cards) + "</ol>"
    return f'<div class="tbl">{el}</div>'


# ------------------------------------------------------------------ القوالب
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Aref+Ruqaa:wght@700&family=IBM+Plex+Sans+Arabic:wght@400;600&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet">')


def head(title, desc, page):
    full = title if title == BOOK_TITLE else f"{title} | {BOOK_TITLE}"
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(full)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="book"><meta property="og:url" content="{SITE_URL}{'' if page == 'home' else slug_of(page)}"><link rel="canonical" href="{SITE_URL}{'' if page == 'home' else slug_of(page)}">
<meta property="og:image" content="{SITE_URL}img/og.jpg"><meta property="og:locale" content="ar_SA"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="img/image15-icon.png">
{FONTS}<link rel="stylesheet" href="assets/style.css"></head>
<body data-page="{page}">
<header class="top"><a class="brand" href="index.html">{BOOK_TITLE}</a>
<nav><a href="index.html#map">الخريطة</a><a href="{PDF_URL}" target="_blank" rel="noopener">تحميل الكتاب</a></nav></header>
<div class="bar" aria-hidden="true"><i></i></div>
"""


def foot():
    return f"""<footer class="foot"><div class="fw">
<p class="ft">{BOOK_TITLE}<span>{BOOK_SUB}</span></p>
<p>{AUTHOR} — جدة، 1448هـ</p>
<p class="links"><a href="{PDF_URL}" target="_blank" rel="noopener">تحميل الكتاب PDF</a><a href="{GOODREADS}" target="_blank" rel="noopener">Goodreads</a><a href="{LINKEDIN}" target="_blank" rel="noopener">LinkedIn</a><a href="{X_URL}" target="_blank" rel="noopener">X</a><a href="{DOI}" target="_blank" rel="noopener">DOI</a></p>
<p class="lic">مرخّص بموجب رخصة المشاع الإبداعي: نسب المصنَّف – غير تجاري – الترخيص بالمثل 4.0 دولي (CC BY-NC-SA 4.0)</p>
</div></footer>
<script src="assets/app.js"></script></body></html>"""


SHARE = """<div class="share" aria-label="مشاركة"><span>شارك هذا الفصل</span>
<a data-s="wa" href="#" target="_blank" rel="noopener">واتساب</a><a data-s="x" href="#" target="_blank" rel="noopener">X</a><a data-s="li" href="#" target="_blank" rel="noopener">لينكدإن</a><button type="button" data-s="copy">نسخ الرابط</button></div>"""


def page_html(page, kicker, title, title_img, body, footnotes, prev, nxt, desc, imgs):
    timg = f'<img class="timg" src="{imgs.get(title_img)}" alt="{html.escape(title)}">' if title_img else ""
    words = len(re.sub(r"<[^>]+>", " ", body).split())
    mins = max(1, round(words / 180))
    nav = '<nav class="pn">'
    nav += f'<a class="prev" href="{prev[0]}"><small>السابق</small>{html.escape(prev[1])}</a>' if prev else "<span></span>"
    nav += f'<a class="next" href="{nxt[0]}"><small>التالي</small>{html.escape(nxt[1])}</a>' if nxt else "<span></span>"
    nav += "</nav>"
    fn = f'<section class="notes"><h2>هوامش</h2><ol>{footnotes}</ol></section>' if footnotes else ""
    return (head(title, desc, page) +
            f"""<main class="read" data-title="{html.escape(title)}">
<div class="chead"><p class="kick">{kicker}</p>{timg}<h1 class="{'sr' if timg else ''}">{html.escape(title)}</h1><p class="meta">قراءة في نحو {mins} دقيقة</p></div>
<article class="prose">{body}</article>
{fn}{SHARE}{nav}</main>""" + foot())


def home_html(imgs, cover):
    stages = []
    for si, (lab, name, sub) in enumerate(STAGES):
        items = "".join(
            f'<li><a href="{slug_of(n)}" data-ch="{slug_of(n)}"><img src="{imgs.icon(ic)}" alt="" loading="lazy">'
            f'<span class="n">{n}</span><span class="t">{html.escape(t)}</span></a></li>'
            for n, t, s, _, ic in CHAPTERS if s == si)
        stages.append(f'<section class="stage"><header><p>{lab}</p><h3>{name}</h3><span>{sub}</span></header><ol class="stations">{items}</ol></section>')
    return (head(BOOK_TITLE, f"{BOOK_TITLE}: {BOOK_SUB}. كتاب مجاني لطلاب الجامعة، يُقرأ فصلاً فصلاً، لـ{AUTHOR}.", "home") + f"""
<main>
<section class="hero"><div class="hw">
<div class="htxt"><p class="by">{AUTHOR}</p><h1>{BOOK_TITLE}</h1><p class="sub">{BOOK_SUB}</p>
<p class="lede">الجامعة لعبة عالم مفتوح، ولا أحد أعطاك القواعد. هذا الدليل يكتبه لاعب أنهى المراحل ورجع ليقول لك: هنا ستواجه مشكلة فلا تخف منها، وهذا الشيء الصغير لا تتجاهله.</p>
<div class="cta"><a class="btn main" id="go" href="how-to-read.html">ابدأ القراءة</a><a class="btn" href="{PDF_URL}" target="_blank" rel="noopener">تحميل الكتاب PDF</a></div>
<p class="resume" id="resume" hidden></p>
<p class="facts">ثلاث مراحل · أربع عشرة محطة · مجاني ومرخّص للمشاركة</p></div>
<figure class="cover"><img src="{cover}" alt="غلاف كتاب {BOOK_TITLE}" width="900" height="1350"></figure>
</div></section>
<section class="band" id="map"><div class="w">
<h2 class="sec">خريطة الرحلة</h2>
<p class="secsub">رتّبت فصول الكتاب كما ترتّب اللعبة مراحلها؛ كل مرحلة تبني على التي قبلها. اختر محطتك، أو ابدأ من شاشة إنشاء الشخصية.</p>
<ol class="pre"><li><a href="front.html">إهداء وشكر</a></li><li><a href="how-to-read.html">كيف تقرأ هذا الكتاب</a></li><li><a href="start.html">اضغط «ابدأ»</a></li></ol>
<div class="stages">{''.join(stages)}</div>
<ol class="pre post"><li><a href="end.html">النهاية والبداية لمرحلة جديدة</a></li><li><a href="author.html">عن الكاتب</a></li></ol>
</div></section>
</main>""" + foot())


# ------------------------------------------------------------------ البناء
def main(docx):
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["pandoc", str(docx), "-t", "html5", "--wrap=none", f"--extract-media={tmp}",
                    "-o", str(tmp / "book.html")], check=True)
    soup = BeautifulSoup((tmp / "book.html").read_text(encoding="utf8"), "html.parser")
    imgs = Images(tmp / "media")
    els = [e for e in soup.children if getattr(e, "name", None)]
    notes = {li["id"]: li for li in soup.select("aside.footnotes li")}
    els = [e for e in els if e.name != "aside"]

    def idx_where(pred, start=0):
        for i in range(start, len(els)):
            if pred(els[i]): return i
        raise ValueError("marker not found")

    has_id = lambda k: (lambda e: e.find(id=k) is not None or e.get("id") == k)
    starts_with = lambda s: (lambda e: text(e).startswith(s))
    i_ded = idx_where(lambda e: any(stem(i["src"]) == "image8" for i in e.find_all("img")))
    i_toc = idx_where(starts_with("أعــــد"), i_ded)
    i_how = i_toc + 1
    i_start = idx_where(lambda e: any(stem(i["src"]) == "image30" for i in e.find_all("img")), i_how)
    i_st1 = idx_where(lambda e: text(e) == "المرحلة الأولى", i_start)
    i_ch = [idx_where(has_id(f"Ch{n}")) for n, *_ in CHAPTERS]
    i_end = idx_where(has_id("End")); i_auth = idx_where(has_id("Author"))

    def body_range(a, b):
        nodes = els[a:b]
        # احذف عناوين المراحل الملحقة بنهاية الفصول (موجودة في مربعات نصية)
        return [e for e in nodes if text(e) not in {s[0] for s in STAGES} | {s[1] for s in STAGES}]

    pages = [
        ("front", "قبل البداية", "إهداء وشكر", None, body_range(i_ded, i_toc)),
        ("how", "قبل البداية", "كيف تقرأ هذا الكتاب", None, body_range(i_how + 1, i_start)),
        ("start", "شاشة البداية", "اضغط «ابدأ»", "image30", body_range(i_start, i_st1)),
    ]
    for k, (n, t, s, timg, _) in enumerate(CHAPTERS):
        stop = i_ch[k + 1] if k + 1 < len(CHAPTERS) else i_end
        pages.append((n, f"{STAGES[s][0]}: {STAGES[s][1]} · المحطة {n} من 14", t, timg, body_range(i_ch[k], stop)))
    pages.append(("end", "خاتمة", "النهاية والبداية لمرحلة جديدة", "image61", body_range(i_end, i_auth)))
    pages.append(("author", "عن الكاتب", "عن الكاتب", "image64", body_range(i_auth, len(els))))

    # بعض الصفحات تبدأ بعنوان نصي مكرر
    titles = [(slug_of(p[0]), p[2]) for p in pages]
    for k, (page, kicker, title, timg, nodes) in enumerate(pages):
        if page == "how" and text(els[i_how]) == "كيف تقرأ هذا الكتاب": pass
        body = clean(nodes, imgs, soup, timg)
        body = re.sub(r"(?<=[\u0621-\u064A])(?=[A-Za-z])|(?<=[A-Za-z])(?=[\u0621-\u064A])", " ", body)
        # footnotes for this page
        fns = []
        def renum(m):
            fid = m.group(1); fns.append(fid)
            return f'<a href="#{fid}" class="fnref" id="ref{fid}"><sup>{fid[2:]}</sup></a>'
        body = re.sub(r'<a[^>]*class="footnote-ref"[^>]*href="#(fn\d+)"[^>]*>.*?</a>', renum, body)
        body = re.sub(r'<a[^>]*href="#(fn\d+)"[^>]*class="footnote-ref"[^>]*>.*?</a>', renum, body)
        for fid in fns:
            m = YT.search(str(notes[fid]))
            if not m: continue
            opt = VIDEOS.get(fid, {}); vid = opt.get("id") or m.group(1)
            auto = re.sub(r"https?://\S+", "", text(notes[fid])).replace("↩︎", "").strip(" ،,:")
            card = video_card(vid, opt.get("title") or auto, opt.get("note", ""), opt.get("start"))
            body = re.sub(rf'(id="ref{fid}".*?</p>)', lambda mm: mm.group(1) + card, body, count=1, flags=re.S)
        for old, new in EDITS.get(page, []):
            if old in body: body = body.replace(old, new, 1)
            else: print("  ! تعديل لم يُطبَّق (النص غير موجود):", old[:50])
        if isinstance(page, int) and page in CLIPS:
            body = place_clips(body, CLIPS[page])
        fn_html = ""
        for fid in fns:
            li = BeautifulSoup(str(notes[fid]), "html.parser").li
            for b in li.select("a.footnote-back"): b.decompose()
            for sp in li.find_all("span"): sp.unwrap()
            for a in li.find_all("a", href=True):
                if a["href"].startswith("#") and a["href"][1:] in ANCHOR_PAGE: a["href"] = ANCHOR_PAGE[a["href"][1:]]
                else: a["target"] = "_blank"; a["rel"] = "noopener"
            inner = "".join(str(c) for c in li.find("p").contents) if li.find("p") else li.decode_contents()
            fn_html += f'<li id="{fid}" value="{fid[2:]}">{inner} <a class="back" href="#ref{fid}" aria-label="عودة إلى النص">↑</a></li>'
        plain = re.sub(r"<[^>]+>", " ", body); plain = re.sub(r"\s+", " ", plain).strip()
        desc = plain[:155].rsplit(" ", 1)[0] + "…"
        prev = titles[k - 1] if k > 0 else None
        nxt = titles[k + 1] if k + 1 < len(titles) else None
        (ROOT / slug_of(page)).write_text(
            page_html(page, kicker, title, timg, body, fn_html, prev, nxt, desc, imgs), encoding="utf8")
        print("✓", slug_of(page), title, f"({len(fns)} هوامش)")

    for n, t, s, ti, ic in CHAPTERS: imgs.icon(ic)
    (ROOT / "index.html").write_text(home_html(imgs, imgs.cover()), encoding="utf8")
    (ROOT / ".nojekyll").write_text("")
    print("✓ index.html — تم البناء")


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
