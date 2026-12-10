const I18N = window.I18N || { en: {}, zh: {} };

document.addEventListener('DOMContentLoaded', () => {
  const root = document.documentElement;
  const systemThemeQuery = window.matchMedia('(prefers-color-scheme: light)');

  loadCachedMetrics();

  // --- Theme switching ---
  const themeButtons = document.querySelectorAll('[data-theme-btn]');
  const savedTheme = localStorage.getItem('theme');
  if (savedTheme) {
    setTheme(savedTheme, { persist: false });
  } else {
    applySystemTheme();
    systemThemeQuery.addEventListener('change', () => {
      if (!localStorage.getItem('theme')) applySystemTheme();
    });
  }

  themeButtons.forEach((btn) => {
    btn.addEventListener('click', () => setTheme(btn.dataset.themeBtn));
  });

  function applySystemTheme() {
    setTheme(systemThemeQuery.matches ? 'light' : 'dark', { persist: false });
  }

  function setTheme(theme, options = {}) {
    const { persist = true } = options;
    root.setAttribute('data-theme', theme);
    if (persist) localStorage.setItem('theme', theme);
    themeButtons.forEach((b) => b.classList.toggle('active', b.dataset.themeBtn === theme));
  }

  // --- Language switching ---
  const langButtons = document.querySelectorAll('[data-lang-btn]');
  const savedLang = localStorage.getItem('lang') || 'en';
  setLang(savedLang);

  langButtons.forEach((btn) => {
    btn.addEventListener('click', () => setLang(btn.dataset.langBtn));
  });

  function setLang(lang) {
    const strings = I18N[lang];
    if (!strings) return;
    root.setAttribute('lang', lang);
    localStorage.setItem('lang', lang);
    langButtons.forEach((b) => b.classList.toggle('active', b.dataset.langBtn === lang));

    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const key = el.dataset.i18n;
      if (strings[key] !== undefined) {
        el.textContent = strings[key];
      }
    });

    document.querySelectorAll('[data-i18n-html]').forEach((el) => {
      const key = el.dataset.i18nHtml;
      if (strings[key] !== undefined) {
        el.innerHTML = strings[key];
      }
    });

    const cvLink = document.getElementById('cv-link');
    if (cvLink) {
      cvLink.href = lang === 'zh'
        ? 'resume/resume_zh.pdf'
        : 'resume/resume_en.pdf';
    }
  }

  async function loadCachedMetrics() {
    try {
      const resp = await fetch('data/metrics.json', { cache: 'no-cache' });
      if (!resp.ok) return;
      const data = await resp.json();
      const projects = data.projects || {};

      document.querySelectorAll('[data-metric-project]').forEach((el) => {
        const project = el.dataset.metricProject;
        const type = el.dataset.metricType;
        const metrics = projects[project];
        if (!metrics) return;

        if (type === 'pypi') {
          if (metrics.pypi_monthly) {
            const value = typeof metrics.pypi_monthly === 'number'
              ? `${formatCompactNumber(metrics.pypi_monthly)}/month`
              : metrics.pypi_monthly;
            el.textContent = `PyPI ${value}`;
          } else {
            el.textContent = 'PyPI';
            el.classList.add('metric-muted');
          }
        }

        if (type === 'docker') {
          if (typeof metrics.docker_pulls === 'number') {
            el.textContent = `Docker ${formatCompactNumber(metrics.docker_pulls)}`;
          } else {
            el.textContent = 'Docker';
            el.classList.add('metric-muted');
          }
        }
      });

      document.querySelectorAll('[data-project-key]').forEach((item) => {
        const metrics = projects[item.dataset.projectKey];
        if (!metrics || typeof metrics.stars !== 'number') return;
        const link = item.querySelector('a[href*="github.com/Oaklight/"]');
        if (!link) return;

        const starSpan = item.querySelector('.stars');
        if (metrics.stars > 0) {
          const target = starSpan || document.createElement('span');
          if (!starSpan) {
            target.className = 'stars';
            target.dataset.starsProject = item.dataset.projectKey;
            link.after(target);
          }
          target.textContent = '★ ' + metrics.stars;
        } else if (starSpan) {
          starSpan.remove();
        }
      });
    } catch (_) {
      // Keep build-time values if the cache is unavailable.
    }
  }

  function formatCompactNumber(value) {
    if (value >= 1000000) return `${(value / 1000000).toFixed(1).replace(/\.0$/, '')}M`;
    if (value >= 1000) return `${Math.round(value / 1000)}k`;
    return String(value);
  }

  // --- Email obfuscation ---
  const emailLink = document.getElementById('email-link');
  const emailText = document.getElementById('email-text');
  const user = 'dingpeng';
  const domain = 'uchicago.edu';

  emailText.textContent = user + ' [AT] ' + domain;

  emailLink.addEventListener('click', (e) => {
    e.preventDefault();
    const addr = user + '@' + domain;
    emailText.textContent = addr;
    emailLink.href = 'mailto:' + addr;
  });
});
