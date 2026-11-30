{
  const page = document.body.dataset.page;
  const store = {
    get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  };
  const file = location.pathname.split('/').pop() || 'index.html';

  // شريط تقدّم القراءة
  const bar = document.querySelector('.bar i');
  const onScroll = () => {
    const h = document.documentElement;
    const p = h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight);
    if (bar) bar.style.width = (p * 100).toFixed(1) + '%';
    if (page !== 'home' && p > 0.85) {
      const done = store.get('done') || [];
      if (!done.includes(file)) { done.push(file); store.set('done', done); }
    }
  };
  addEventListener('scroll', onScroll, { passive: true });

  // صفحة القراءة: تذكّر آخر فصل ومشاركة
  const main = document.querySelector('main.read');
  if (main) {
    store.set('last', { file, title: main.dataset.title });
    const url = () => location.href.split('#')[0];
    const msg = '«' + main.dataset.title + '» من كتاب إلى الطالب الجامعي';
    const links = {
      wa: () => 'https://wa.me/?text=' + encodeURIComponent(msg + '\n' + url()),
      x: () => 'https://x.com/intent/post?text=' + encodeURIComponent(msg) + '&url=' + encodeURIComponent(url()),
      li: () => 'https://www.linkedin.com/sharing/share-offsite/?url=' + encodeURIComponent(url())
    };
    document.querySelectorAll('.share a').forEach(a => { a.href = links[a.dataset.s](); });
    const copy = (text, btn) => {
      const ok = () => { const t = btn.textContent; btn.textContent = 'تم النسخ ✓'; setTimeout(() => btn.textContent = t, 1600); };
      if (navigator.clipboard) navigator.clipboard.writeText(text).then(ok, () => {});
    };
    const cb = document.querySelector('.share button');
    if (cb) cb.addEventListener('click', () => copy(url(), cb));
    // نسخ رابط قسم بعينه
    document.querySelectorAll('.prose h2 .hl').forEach(a => a.addEventListener('click', () => {
      if (navigator.clipboard) navigator.clipboard.writeText(url() + a.getAttribute('href')).catch(() => {});
    }));
  }

  // الفيديو: يُستبدل الغلاف بمشغّل يوتيوب عند الضغط
  document.querySelectorAll('.video .vplay').forEach(b => b.addEventListener('click', () => {
    const id = b.closest('.video').dataset.id;
    const f = document.createElement('iframe');
    f.src = 'https://www.youtube-nocookie.com/embed/' + id + '?autoplay=1&rel=0' + (b.closest('.video').dataset.start ? '&start=' + b.closest('.video').dataset.start : '');
    f.title = b.getAttribute('aria-label');
    f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    f.allowFullscreen = true;
    b.replaceWith(f);
  }));


  // بطاقة السؤال: صورة مربعة من «اصطحب هذا السؤال معك» للمشاركة في الحالات
  const takes = document.querySelectorAll('.take');
  if (takes.length && main) {
    const W = 1080;
    const loadImg = src => new Promise(res => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = src; });
    const wrap = (ctx, text, maxW) => {
      const words = text.split(/\s+/); const lines = []; let line = '';
      for (const w of words) {
        const t = line ? line + ' ' + w : w;
        if (ctx.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t;
      }
      if (line) lines.push(line);
      return lines;
    };
    const makeCard = async (q) => {
      try { await Promise.all(['700 60px "Noto Naskh Arabic"', '700 60px "Aref Ruqaa"', '600 30px "IBM Plex Sans Arabic"'].map(f => document.fonts.load(f, 'ابجد'))); } catch (e) {}
      const c = document.createElement('canvas'); c.width = c.height = W;
      const x = c.getContext('2d'); x.direction = 'rtl';
      const ink = '#1c1b19', gold = '#9a6a12', mute = '#68645c';
      x.fillStyle = '#f7f5f0'; x.fillRect(0, 0, W, W);
      x.fillStyle = '#f6ecd6'; x.fillRect(0, 0, W, 14);
      x.strokeStyle = '#e3ded3'; x.lineWidth = 2; x.strokeRect(48, 48, W - 96, W - 96);
      const R = W - 110, L = 110;
      x.textAlign = 'right'; x.textBaseline = 'alphabetic';
      x.fillStyle = gold; x.font = '600 32px "IBM Plex Sans Arabic", sans-serif';
      x.fillText('اصطحب هذا السؤال معك', R, 150);
      // السؤال
      let size = 66, lines;
      do { x.font = `700 ${size}px "Noto Naskh Arabic", serif`; lines = wrap(x, q, R - L - 30); size -= 4; } while ((lines.length * size * 1.75) > 520 && size > 34);
      size += 4; const lh = size * 1.75;
      const top = 200 + (560 - lines.length * lh) / 2;
      x.fillStyle = gold; x.fillRect(R + 22, top + 10, 6, lines.length * lh - 10);
      x.fillStyle = ink;
      lines.forEach((ln, i) => x.fillText(ln, R, top + (i + 0.8) * lh));
      // التذييل
      x.fillStyle = '#e3ded3'; x.fillRect(L, 800, R - L, 2);
      x.fillStyle = ink; x.font = '700 58px "Aref Ruqaa", "Noto Naskh Arabic", serif';
      x.fillText('إلى الطالب الجامعي', R, 885);
      const cov = await loadImg('img/cover.webp');
      const covW = cov ? 230 * cov.width / cov.height : 0;
      const maxW = R - (L + covW + 40);
      const st = ((document.querySelector('.kick')?.textContent || '').match(/المحطة\s+(\d+)/) || [])[1];
      const sub = (st ? 'المحطة ' + st + ': ' : '') + main.dataset.title;
      let fs = 28; x.fillStyle = mute;
      do { x.font = `400 ${fs}px "IBM Plex Sans Arabic", sans-serif`; fs -= 2; } while (x.measureText(sub).width > maxW && fs > 20);
      const subLines = wrap(x, sub, maxW).slice(0, 2);
      subLines.forEach((ln, i) => x.fillText(ln, R, 935 + i * 36));
      x.direction = 'ltr'; x.textAlign = 'right'; x.fillStyle = gold; x.font = '600 26px "IBM Plex Sans Arabic", sans-serif';
      x.fillText(location.host + location.pathname.replace(/index\.html$/, ''), R, 935 + subLines.length * 36 + 16);
      if (cov) {
        const h = 230, w = h * cov.width / cov.height, cx = L, cy = 790;
        x.save(); x.shadowColor = 'rgba(0,0,0,.25)'; x.shadowBlur = 24; x.shadowOffsetY = 10;
        x.translate(cx + w / 2, cy + h / 2); x.rotate(-0.035); x.drawImage(cov, -w / 2, -h / 2, w, h); x.restore();
      }
      return new Promise(res => c.toBlob(b => res(b), 'image/png'));
    };

    // نافذة المعاينة
    const dlg = document.createElement('div'); dlg.className = 'cardbox'; dlg.hidden = true;
    dlg.innerHTML = '<div class="cardpanel" role="dialog" aria-label="بطاقة السؤال"><div class="fnhead"><span>بطاقة السؤال</span><button type="button" class="cx" aria-label="إغلاق">×</button></div>'
      + '<img alt="بطاقة السؤال"><p class="cardhint">احفظ الصورة وانشرها في حالة واتساب أو منشور لينكدإن.</p><div class="cardbtns"></div></div>';
    document.body.appendChild(dlg);
    const img = dlg.querySelector('img'), btns = dlg.querySelector('.cardbtns');
    const hide = () => { dlg.hidden = true; if (img.src) URL.revokeObjectURL(img.src); };
    dlg.querySelector('.cx').addEventListener('click', hide);
    dlg.addEventListener('click', e => { if (e.target === dlg) hide(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !dlg.hidden) hide(); });
    const mkBtn = (label, fn, cls) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; if (cls) b.className = cls; b.addEventListener('click', fn); btns.appendChild(b); return b; };

    takes.forEach((box, k) => {
      const q = (box.querySelector('p')?.textContent || '').replace(/\s+/g, ' ').trim();
      if (!q) return;
      const b = document.createElement('button'); b.type = 'button'; b.className = 'takeshare'; b.textContent = 'شارك هذا السؤال';
      box.appendChild(b);
      b.addEventListener('click', async () => {
        b.disabled = true; const old = b.textContent; b.textContent = 'تُجهَّز البطاقة…';
        const blob = await makeCard(q);
        b.disabled = false; b.textContent = old;
        if (!blob) return;
        const name = 'سؤال-' + (file.replace('.html', '')) + '.png';
        const f = new File([blob], name, { type: 'image/png' });
        const text = '«' + q + '»\nمن كتاب إلى الطالب الجامعي: ' + location.href.split('#')[0];
        img.src = URL.createObjectURL(blob); btns.innerHTML = '';
        if (navigator.canShare && navigator.canShare({ files: [f] })) {
          mkBtn('مشاركة', () => navigator.share({ files: [f], text }).catch(() => {}), 'main');
        }
        mkBtn('تنزيل الصورة', () => { const a = document.createElement('a'); a.href = img.src; a.download = name; document.body.appendChild(a); a.click(); a.remove(); }, navigator.canShare ? '' : 'main');
        if (window.ClipboardItem && navigator.clipboard?.write) {
          const cb = mkBtn('نسخ الصورة', () => navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]).then(() => { cb.textContent = 'تم النسخ ✓'; }, () => { cb.textContent = 'تعذّر النسخ'; }));
        }
        dlg.hidden = false; dlg.querySelector('.cx').focus();
      });
    });
  }

  // الهوامش: تظهر في نافذة صغيرة عند الضغط على الرقم، دون الانتقال إلى أسفل الصفحة
  const pop = document.createElement('div');
  pop.className = 'fnpop'; pop.setAttribute('role', 'dialog'); pop.hidden = true;
  document.body.appendChild(pop);
  let openRef = null;
  const closePop = () => { pop.hidden = true; if (openRef) openRef.setAttribute('aria-expanded', 'false'); openRef = null; };
  document.querySelectorAll('a.fnref').forEach(a => {
    a.setAttribute('aria-expanded', 'false');
    a.addEventListener('click', e => {
      const li = document.getElementById(a.getAttribute('href').slice(1));
      if (!li) return;
      e.preventDefault();
      if (openRef === a) { closePop(); return; }
      const c = li.cloneNode(true); c.querySelectorAll('.back').forEach(x => x.remove());
      pop.innerHTML = '';
      const head = document.createElement('div'); head.className = 'fnhead';
      const t = document.createElement('span'); t.textContent = 'هامش ' + li.getAttribute('value');
      const x = document.createElement('button'); x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', 'إغلاق');
      x.addEventListener('click', closePop);
      head.append(t, x);
      const body = document.createElement('div'); body.className = 'fnbody'; body.innerHTML = c.innerHTML;
      pop.append(head, body); pop.hidden = false;
      openRef = a; a.setAttribute('aria-expanded', 'true');
      if (innerWidth > 600) {
        const r = a.getBoundingClientRect(), w = Math.min(380, innerWidth - 32);
        pop.style.width = w + 'px';
        let left = Math.min(Math.max(16, r.left + r.width / 2 - w / 2), innerWidth - w - 16);
        pop.style.left = left + 'px';
        const below = r.bottom + 10 + pop.offsetHeight < innerHeight;
        pop.style.top = (below ? r.bottom + 10 : Math.max(10, r.top - pop.offsetHeight - 10)) + scrollY + 'px';
      } else { pop.style.left = pop.style.top = pop.style.width = ''; }
      x.focus({ preventScroll: true });
    });
  });
  document.addEventListener('click', e => { if (openRef && !pop.contains(e.target) && !e.target.closest('a.fnref')) closePop(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && openRef) { const a = openRef; closePop(); a.focus(); } });

  // الرئيسية: تابع من حيث توقفت + علامة على المحطات المقروءة
  if (page === 'home') {
    const last = store.get('last');
    const r = document.getElementById('resume');
    if (last && last.file && r) {
      r.hidden = false;
      r.textContent = 'تابع من حيث توقفت: ';
      const a = document.createElement('a'); a.href = last.file; a.textContent = last.title; r.appendChild(a);
    }
    const done = store.get('done') || [];
    document.querySelectorAll('.stations a').forEach(a => { if (done.includes(a.dataset.ch)) a.classList.add('done'); });
  }
}
