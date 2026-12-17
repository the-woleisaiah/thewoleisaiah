/* ═══════════════════════════════════════════════════════
   thewoleisaiah — Main JavaScript
════════════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {

  /* ── Scroll Reveal ─────────────────────────────────── */
  const revealObserver = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        e.target.classList.add('visible');
        revealObserver.unobserve(e.target);
      }
    });
  }, { threshold: 0.08, rootMargin: '0px 0px -40px 0px' });

  document.querySelectorAll('.reveal').forEach(el => revealObserver.observe(el));

  // Fire hero reveals immediately on load
  setTimeout(() => {
    document.querySelectorAll(
      '.hero-section .reveal, .about-hero .reveal, .fw-hero .reveal, ' +
      '.contact-hero .reveal, .work-hero .reveal, .blog-hero .reveal, ' +
      '.services-hero .reveal, .page-hero .reveal'
    ).forEach((el, i) => {
      setTimeout(() => el.classList.add('visible'), 80 + i * 100);
    });
  }, 50);

  /* ── Nav scroll state ──────────────────────────────── */
  const nav = document.querySelector('.site-nav');
  if (nav) {
    window.addEventListener('scroll', () => {
      nav.classList.toggle('scrolled', window.scrollY > 60);
    }, { passive: true });
  }

  /* ── Active nav link ───────────────────────────────── */
  const page = window.location.pathname.split('/').pop() || 'index.html';
  document.querySelectorAll('.nav-links a').forEach(a => {
    if (a.getAttribute('href') === page || (page === '' && a.getAttribute('href') === 'index.html')) {
      a.classList.add('active');
    }
  });

  /* ── Mobile nav ────────────────────────────────────── */
  const hamburger  = document.querySelector('.nav-hamburger');
  const mobileNav  = document.querySelector('.mobile-nav');
  const mobileClose = document.querySelector('.mobile-nav-close');

  if (hamburger && mobileNav) {
    const openMenu = () => {
      mobileNav.classList.add('open');
      mobileNav.setAttribute('aria-hidden', 'false');
      hamburger.setAttribute('aria-expanded', 'true');
      document.body.style.overflow = 'hidden';
    };
    const closeMenu = () => {
      mobileNav.classList.remove('open');
      mobileNav.setAttribute('aria-hidden', 'true');
      hamburger.setAttribute('aria-expanded', 'false');
      document.body.style.overflow = '';
    };
    hamburger.addEventListener('click', openMenu);
    if (mobileClose) mobileClose.addEventListener('click', closeMenu);
    mobileNav.querySelectorAll('a').forEach(a => a.addEventListener('click', closeMenu));
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && mobileNav.classList.contains('open')) closeMenu();
    });
  }

  /* ── Animated counters ─────────────────────────────── */
  const counterObserver = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (!e.isIntersecting) return;
      const el = e.target;
      const target = parseInt(el.dataset.count, 10);
      const suffix = el.dataset.suffix || '';
      let start = 0;
      const step = (ts) => {
        if (!start) start = ts;
        const p = Math.min((ts - start) / 1400, 1);
        el.textContent = Math.floor((1 - Math.pow(1 - p, 3)) * target) + suffix;
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
      counterObserver.unobserve(el);
    });
  }, { threshold: 0.5 });
  document.querySelectorAll('[data-count]').forEach(el => counterObserver.observe(el));

  /* ── FAQ accordion ─────────────────────────────────── */
  document.querySelectorAll('.faq-item').forEach(item => {
    const q = item.querySelector('.faq-question');
    const a = item.querySelector('.faq-answer');
    if (!q || !a) return;
    q.addEventListener('click', () => {
      const open = item.classList.contains('open');
      document.querySelectorAll('.faq-item.open').forEach(i => {
        i.classList.remove('open');
        i.querySelector('.faq-answer').style.maxHeight = '0';
      });
      if (!open) {
        item.classList.add('open');
        a.style.maxHeight = a.scrollHeight + 'px';
      }
    });
  });

  /* ── Contact / newsletter forms ─────────────────────────
     The site is hosted on Vercel (static), so forms post to FormSubmit,
     which emails each submission to the address below. The first
     submission triggers a one-time activation email to that inbox. */
  const FORM_ENDPOINT = 'https://formsubmit.co/ajax/thewoleisaiah@gmail.com';
  document.querySelectorAll('form.contact-form, form#contactForm').forEach(form => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const submitBtn = form.querySelector('button[type="submit"]');
      const originalLabel = submitBtn ? submitBtn.innerHTML : '';
      const successEl = document.getElementById('formSuccess');
      if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = 'Sending…'; }

      const data = Object.fromEntries(new FormData(form).entries());
      delete data['form-name'];
      if (data._honey) return;   // spam bot filled the hidden field
      const isNewsletter = form.getAttribute('name') === 'newsletter';
      data._subject = isNewsletter ? 'New newsletter subscriber — thewoleisaiah.com'
                                   : 'New project inquiry — thewoleisaiah.com';
      data._template = 'table';
      data._captcha = 'false';
      if (data.email) data._replyto = data.email;

      try {
        const res = await fetch(FORM_ENDPOINT, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
          body: JSON.stringify(data)
        });
        const json = await res.json().catch(() => ({}));
        if (!res.ok || String(json.success) !== 'true') throw new Error(json.message || ('Status ' + res.status));

        if (successEl && form.id === 'contactForm') {
          form.style.display = 'none';
          successEl.style.display = 'block';
          successEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
        } else {
          form.reset();
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = isNewsletter ? 'Subscribed ✓' : 'Sent ✓';
            setTimeout(() => { submitBtn.innerHTML = originalLabel; }, 4000);
          }
        }
      } catch (err) {
        console.error('Form submission failed:', err);
        if (submitBtn) { submitBtn.disabled = false; submitBtn.innerHTML = originalLabel; }
        // Never lose the message: offer a ready-made email with everything they typed
        const lines = Object.entries(data)
          .filter(([k, v]) => !k.startsWith('_') && v)
          .map(([k, v]) => `${k[0].toUpperCase() + k.slice(1)}: ${v}`);
        const mailto = 'mailto:thewoleisaiah@gmail.com'
          + '?subject=' + encodeURIComponent(data._subject || 'Enquiry from thewoleisaiah.com')
          + '&body=' + encodeURIComponent(lines.join('\n'));
        let note = form.querySelector('.form-fallback');
        if (!note) {
          note = document.createElement('p');
          note.className = 'form-fallback';
          note.setAttribute('role', 'alert');
          form.appendChild(note);
        }
        note.innerHTML = 'Sorry, the form couldn’t send just now. '
          + '<a href="' + mailto + '">Send it by email instead</a> (your message is already filled in), '
          + 'or write to <a href="mailto:thewoleisaiah@gmail.com">thewoleisaiah@gmail.com</a>.';
      }
    });
  });

  /* ── Light / Dark theme toggle ─────────────────────────
     The initial theme is set pre-paint by a tiny inline <head>
     script (reads localStorage / prefers-color-scheme). Here we
     just build the nav button and let the visitor flip it. */
  (function themeToggle() {
    const root = document.documentElement;
    const navRight = document.querySelector('.nav-right');
    if (!navRight) return;

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'theme-toggle';
    btn.setAttribute('aria-label', 'Toggle light and dark theme');

    const sync = () => {
      const isDark = root.getAttribute('data-theme') === 'dark';
      btn.innerHTML = isDark
        ? '<i class="fa-solid fa-sun" aria-hidden="true"></i>'
        : '<i class="fa-solid fa-moon" aria-hidden="true"></i>';
      btn.setAttribute('aria-pressed', String(isDark));
      btn.title = isDark ? 'Switch to light mode' : 'Switch to dark mode';
    };
    sync();

    btn.addEventListener('click', () => {
      const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('theme', next); } catch (e) { /* storage blocked — session only */ }
      sync();
    });

    navRight.insertBefore(btn, navRight.firstChild);
  })();

  /* ── Reading / Scroll Progress Bar ─────────────────── */
  (function initScrollProgress() {
    let bar = document.querySelector('.scroll-progress-bar');
    if (!bar) {
      bar = document.createElement('div');
      bar.className = 'scroll-progress-bar';
      bar.setAttribute('aria-hidden', 'true');
      document.body.prepend(bar);
    }
    const updateProgress = () => {
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      if (docHeight > 0) {
        const scrolled = (window.scrollY / docHeight) * 100;
        bar.style.width = Math.min(Math.max(scrolled, 0), 100) + '%';
      }
    };
    window.addEventListener('scroll', updateProgress, { passive: true });
    updateProgress();
  })();

  /* ── Back to Top Floating Button ───────────────────── */
  (function initBackToTop() {
    let btn = document.querySelector('.back-to-top');
    if (!btn) {
      btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'back-to-top';
      btn.setAttribute('aria-label', 'Back to top of page');
      btn.innerHTML = '<i class="fa-solid fa-arrow-up" aria-hidden="true"></i>';
      document.body.appendChild(btn);
    }
    const toggleBtn = () => {
      btn.classList.toggle('visible', window.scrollY > 400);
    };
    window.addEventListener('scroll', toggleBtn, { passive: true });
    toggleBtn();
    btn.addEventListener('click', () => {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  })();

  /* ── Smooth Internal Anchors ───────────────────────── */
  document.querySelectorAll('a[href^="#"]:not([href="#"])').forEach(anchor => {
    anchor.addEventListener('click', (e) => {
      const targetId = anchor.getAttribute('href');
      const targetEl = document.querySelector(targetId);
      if (targetEl) {
        e.preventDefault();
        targetEl.scrollIntoView({ behavior: 'smooth' });
      }
    });
  });

});

/* ═══════════════════════════════════════════════════════
   MOTION — in-view triggers, card tilt, contents highlight
════════════════════════════════════════════════════════ */
(function motion() {
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Elements that animate when they scroll into view
  const targets = document.querySelectorAll(
    '.cs-content .cs-frame, .cs-palette, .cs-type, .cs-values, .cs-points'
  );
  if (reduce || !('IntersectionObserver' in window)) {
    targets.forEach(el => el.classList.add('in'));
  } else {
    const io = new IntersectionObserver((entries) => {
      entries.forEach(e => {
        if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
      });
    }, { threshold: 0.15, rootMargin: '0px 0px -8% 0px' });
    targets.forEach(el => io.observe(el));
  }

  // Project cards tilt toward the cursor (mouse only)
  if (!reduce && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
    document.querySelectorAll('.project-visual').forEach(card => {
      let frame = 0;
      card.addEventListener('pointermove', (ev) => {
        const r = card.getBoundingClientRect();
        const x = (ev.clientX - r.left) / r.width - 0.5;
        const y = (ev.clientY - r.top) / r.height - 0.5;
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(() => {
          card.classList.add('is-tilting');
          card.style.setProperty('--ry', (x * 7).toFixed(2) + 'deg');
          card.style.setProperty('--rx', (-y * 7).toFixed(2) + 'deg');
          card.style.setProperty('--mx', x.toFixed(3));
          card.style.setProperty('--my', y.toFixed(3));
        });
      });
      card.addEventListener('pointerleave', () => {
        cancelAnimationFrame(frame);
        card.classList.remove('is-tilting');
        ['--rx', '--ry', '--mx', '--my'].forEach(v => card.style.removeProperty(v));
      });
    });
  }

  // Case studies: highlight the chapter you are reading
  const links = [...document.querySelectorAll('.cs-toc a[href^="#"]')];
  if (links.length && 'IntersectionObserver' in window) {
    const byId = new Map(links.map(a => [a.getAttribute('href').slice(1), a]));
    const spy = new IntersectionObserver((entries) => {
      entries.forEach(e => {
        if (e.isIntersecting) {
          links.forEach(a => a.classList.remove('is-active'));
          const a = byId.get(e.target.id);
          if (a) a.classList.add('is-active');
        }
      });
    }, { rootMargin: '-35% 0px -60% 0px' });
    byId.forEach((_, id) => { const el = document.getElementById(id); if (el) spy.observe(el); });
  }
})();

/* Journal topic filters */
(function journalFilters() {
  const buttons = document.querySelectorAll('.filters [data-filter]');
  const cards = document.querySelectorAll('#journal-container [data-category]');
  buttons.forEach(btn => btn.addEventListener('click', () => {
    const f = btn.dataset.filter;
    buttons.forEach(b => b.classList.toggle('active', b === btn));
    cards.forEach(c => { c.hidden = !(f === 'all' || c.dataset.category === f); });
  }));
})();

/* Contact form: budget ranges in the visitor's currency (about $500 minimum) */
(function budgetCurrency() {
  const cur = document.getElementById('currency');
  const budget = document.getElementById('budget');
  if (!cur || !budget) return;
  const BANDS = {
    NGN: ['₦100,000 – ₦500,000', '₦500,000 – ₦1,500,000', '₦1,500,000 – ₦4,000,000', '₦4,000,000 – ₦10,000,000', '₦10,000,000+'],
    USD: ['$500 – $1,500', '$1,500 – $3,000', '$3,000 – $7,500', '$7,500 – $15,000', '$15,000+'],
    GBP: ['£400 – £1,200', '£1,200 – £2,400', '£2,400 – £6,000', '£6,000 – £12,000', '£12,000+'],
    EUR: ['€450 – €1,400', '€1,400 – €2,800', '€2,800 – €7,000', '€7,000 – €14,000', '€14,000+'],
    CAD: ['C$650 – C$2,000', 'C$2,000 – C$4,000', 'C$4,000 – C$10,000', 'C$10,000 – C$20,000', 'C$20,000+'],
  };
  const fill = () => {
    const keep = budget.selectedIndex;
    budget.innerHTML = '<option value="Not sure yet">Not sure yet, let\'s discuss</option>'
      + BANDS[cur.value].map(b => `<option>${b}</option>`).join('');
    budget.selectedIndex = keep;
  };
  // Start in the visitor's likely currency
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
    if (tz === 'Africa/Lagos') cur.value = 'NGN';
    else if (tz === 'Europe/London') cur.value = 'GBP';
    else if (/^Europe\//.test(tz)) cur.value = 'EUR';
    else if (/^America\/(Toronto|Vancouver|Edmonton|Winnipeg|Halifax|Regina|St_Johns|Montreal)/.test(tz)) cur.value = 'CAD';
  } catch (e) { /* keep USD */ }
  fill();
  cur.addEventListener('change', fill);
})();

/* Footer year */
document.querySelectorAll('[data-year]').forEach(el => { el.textContent = new Date().getFullYear(); });

/* Footer wordmark: the name drawn as a grid of dim squares; a few at a time glow blue and fade back. */
(function () {
  const canvas = document.querySelector('.footer-pixels');
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext('2d');
  const WORD = 'thewoleisaiah';
  const DIM = [30, 56, 92], GLOW = [5, 140, 252];
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let cells = [], sparks = [], step = 8, size = 6, raf = 0, visible = false, lastW = 0;

  const newSpark = (now) => ({ cell: (Math.random() * cells.length) | 0, t0: now, life: 1600 + Math.random() * 2400 });

  function layout() {
    const w = Math.round(canvas.getBoundingClientRect().width);
    if (!w) return;
    lastW = w;
    step = Math.max(3, Math.round(w / 180));
    size = Math.max(2, step - Math.max(1, Math.round(step * 0.22)));
    const family = getComputedStyle(document.documentElement).getPropertyValue('--display').trim() || 'sans-serif';
    const off = document.createElement('canvas'), o = off.getContext('2d');
    let px = 200;
    o.font = `800 ${px}px ${family}`;
    px = Math.floor(px * (0.96 * w) / o.measureText(WORD).width);
    o.font = `800 ${px}px ${family}`;
    const m = o.measureText(WORD);
    const h = Math.ceil((m.actualBoundingBoxAscent + m.actualBoundingBoxDescent) * 1.08);
    off.width = w; off.height = h;
    o.font = `800 ${px}px ${family}`;
    o.textAlign = 'center'; o.fillStyle = '#fff';
    o.fillText(WORD, w / 2, m.actualBoundingBoxAscent * 1.04);
    const data = o.getImageData(0, 0, w, h).data;
    cells = [];
    for (let y = 0; y + step <= h; y += step)
      for (let x = 0; x + step <= w; x += step) {
        const cx = x + (step >> 1), cy = y + (step >> 1);
        if (data[(cy * w + cx) * 4 + 3] > 120) cells.push([x, y]);
      }
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.style.height = h + 'px';
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const now = performance.now();
    sparks = Array.from({ length: Math.round(cells.length * 0.045) }, () => {
      const s = newSpark(now); s.t0 = now - Math.random() * s.life; return s;
    });
    draw(now);
  }

  function draw(now) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = `rgb(${DIM})`;
    for (const [x, y] of cells) ctx.fillRect(x, y, size, size);
    if (still) return;
    for (let i = 0; i < sparks.length; i++) {
      let s = sparks[i], p = (now - s.t0) / s.life;
      if (p >= 1) { s = sparks[i] = newSpark(now); p = 0; }
      const c = cells[s.cell]; if (!c) continue;
      const k = Math.sin(Math.PI * p);
      ctx.fillStyle = `rgb(${DIM.map((d, j) => Math.round(d + (GLOW[j] - d) * k))})`;
      ctx.fillRect(c[0], c[1], size, size);
    }
  }

  function loop(now) { draw(now); raf = visible ? requestAnimationFrame(loop) : 0; }

  const start = () => {
    layout();
    new ResizeObserver(() => { const w = Math.round(canvas.getBoundingClientRect().width); if (w && w !== lastW) layout(); }).observe(canvas);
    if (still) return;
    new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible && !raf) raf = requestAnimationFrame(loop);
    }).observe(canvas);
  };
  (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(start);
})();

/* Social & church media gallery: tabs, year filter, full-size viewer */
(function () {
  const gal = document.querySelector('.gallery');
  if (!gal) return;
  const tabs = gal.querySelectorAll('.g-tab');
  tabs.forEach(t => t.addEventListener('click', () => {
    tabs.forEach(x => { x.classList.toggle('active', x === t); x.setAttribute('aria-selected', x === t); });
    gal.querySelectorAll('.g-panel').forEach(p => { p.hidden = p.id !== t.dataset.tab; });
  }));
  gal.querySelectorAll('.g-panel').forEach(panel => {
    const chips = panel.querySelectorAll('.g-years .filter-btn');
    chips.forEach(c => c.addEventListener('click', () => {
      chips.forEach(x => x.classList.toggle('active', x === c));
      panel.querySelectorAll('.g-month').forEach(m => { m.hidden = c.dataset.yr !== 'all' && m.dataset.yr !== c.dataset.yr; });
    }));
  });
  const lb = document.querySelector('.lightbox');
  if (!lb || typeof lb.showModal !== 'function') return;   // old browsers: links just open the image
  const img = lb.querySelector('img'), cap = lb.querySelector('figcaption strong'), date = lb.querySelector('figcaption .mono-tag');
  let list = [], i = 0;
  const show = () => { const a = list[i]; img.src = a.getAttribute('href'); img.alt = a.dataset.title; cap.textContent = a.dataset.title; date.textContent = a.dataset.date; };
  const step = d => { i = (i + d + list.length) % list.length; show(); };
  gal.addEventListener('click', e => {
    const a = e.target.closest('.g-item');
    if (!a) return;
    e.preventDefault();
    list = [...a.closest('.g-panel').querySelectorAll('.g-month:not([hidden]) .g-item')];
    i = list.indexOf(a); show(); lb.showModal();
  });
  lb.querySelector('.lb-prev').addEventListener('click', () => step(-1));
  lb.querySelector('.lb-next').addEventListener('click', () => step(1));
  lb.querySelector('.lb-close').addEventListener('click', () => lb.close());
  lb.addEventListener('click', e => { if (e.target === lb) lb.close(); });
  lb.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') step(-1); if (e.key === 'ArrowRight') step(1); });
  lb.addEventListener('close', () => { img.removeAttribute('src'); });
})();
