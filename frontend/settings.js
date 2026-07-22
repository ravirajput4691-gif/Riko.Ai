/* Settings UI (backend-driven JSON settings) */

(function () {
  const DEFAULT_SAVE_DEBOUNCE_MS = 50;

  let settingsCache = null;
  let saveTimer = null;

  function $(id) {
    return document.getElementById(id);
  }

  function safeBool(v) {
    return v === true || v === 'true' || v === 1 || v === '1';
  }

  function applyThemeInstant(theme, accentColor, fontSize) {
    try {
      // accent + base font size
      if (accentColor) document.documentElement.style.setProperty('--riko-accent', accentColor);
      if (fontSize === 'small') document.documentElement.style.fontSize = '14px';
      else if (fontSize === 'large') document.documentElement.style.fontSize = '18px';
      else document.documentElement.style.fontSize = '16px';

      // theme selection (light/dark/system)
      // Current app is dark-first; we do a minimal change via class.
      const body = document.body;
      body.classList.remove('riko-theme-dark', 'riko-theme-light');
      if (theme === 'light') body.classList.add('riko-theme-light');
      else if (theme === 'system') {
        // best-effort
        const prefersLight = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches;
        body.classList.add(prefersLight ? 'riko-theme-light' : 'riko-theme-dark');
      } else {
        body.classList.add('riko-theme-dark');
      }
    } catch (e) {
      // ignore
    }
  }

  function setSavedMessage(kind, msg) {
    const el = $('riko-settings-status');
    if (!el) return;
    el.textContent = msg || '';
    el.dataset.kind = kind || '';
    el.style.opacity = msg ? '1' : '0';
  }

  function createFieldValue(field) {
    const tag = (field.tagName || '').toLowerCase();
    const type = (field.type || '').toLowerCase();
    if (tag === 'select') return field.value;
    if (type === 'checkbox') return field.checked;
    if (type === 'number') return field.value === '' ? '' : Number(field.value);
    return field.value;
  }

  async function loadSettingsAndRender() {
    if (typeof window.eel === 'undefined' || !window.eel.get_settings) {
      // Eel not available (e.g., opened via Live Server). Prevent hard-crash.
      return;
    }


    setSavedMessage('', '');
    try {
      const s = await new Promise((resolve) => {
        eel.get_settings()(function (res) {
          resolve(res || {});
        });
      });

      settingsCache = s;
      renderAllFields(s);

      // apply theme instantly
      applyThemeInstant(
        (s.appearance || {}).theme,
        (s.appearance || {}).accent_color,
        (s.appearance || {}).font_size
      );

      setSavedMessage('ok', 'Loaded');
      setTimeout(() => setSavedMessage('', ''), 700);
    } catch (e) {
      setSavedMessage('err', 'Failed to load settings');
    }
  }

  function renderAllFields(s) {
    try {
      document.querySelectorAll('[data-section][data-key]').forEach((field) => {
        const section = field.getAttribute('data-section');
        const key = field.getAttribute('data-key');
        const value = ((s[section] || {})[key] !== undefined) ? s[section][key] : '';

        const type = (field.type || '').toLowerCase();
        if (type === 'checkbox') {
          field.checked = safeBool(value);
        } else {
          field.value = (value === null || value === undefined) ? '' : String(value);
        }
      });

      // show API keys masked toggle: we only control visibility via UI
      const hideApiKeys = ((s.privacy || {}).hide_api_keys !== undefined) ? safeBool((s.privacy || {}).hide_api_keys) : true;
      const keyReveal = $('riko-settings-api-keys-reveal');
      if (keyReveal) {
        keyReveal.checked = !hideApiKeys;
        updateApiKeyVisibility(!hideApiKeys);
      }
    } catch (e) {
      // ignore render failures
    }
  }

  function updateApiKeyVisibility(reveal) {
    try {
      document.querySelectorAll('[data-sensitive="api"]').forEach((input) => {
        input.type = reveal ? 'text' : 'password';
      });
    } catch (e) {}
  }

  function closeSettings() {
    const modal = $('riko-settings-modal');
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }

  function openSettings() {
    const modal = $('riko-settings-modal');
    if (!modal) return;
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    loadSettingsAndRender();
  }

  async function saveField(section, key, value) {
    if (typeof window.eel === 'undefined' || !window.eel.update_setting) return { ok: false };


    return new Promise((resolve) => {
      eel.update_setting(section, key, value)(function (res) {
        resolve(res || { ok: true });
      });
    });
  }

  async function saveAllQueued() {
    // Not used heavily; we save per-field.
  }

  function wireUi() {
    const settingBtn = $('SettingBtn');
    if (!settingBtn) return;

    settingBtn.addEventListener('click', (e) => {
      e.preventDefault();
      openSettings();
    });

    const closeBtn = $('riko-settings-close');
    if (closeBtn) closeBtn.addEventListener('click', closeSettings);

    // ESC
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') closeSettings();
    });

    // click backdrop
    const backdrop = $('riko-settings-backdrop');
    if (backdrop) {
      backdrop.addEventListener('click', () => closeSettings());
    }

    // reveal API keys
    const reveal = $('riko-settings-api-keys-reveal');
    if (reveal) {
      reveal.addEventListener('change', function () {
        const shouldReveal = !!reveal.checked;
        updateApiKeyVisibility(shouldReveal);

        // Persist to privacy.hide_api_keys (inverse: reveal==true means hide_api_keys false)
        const hide = !shouldReveal;
        saveField('privacy', 'hide_api_keys', hide).then(() => {
          setSavedMessage('ok', 'Saved');
          setTimeout(() => setSavedMessage('', ''), 700);
        });
      });
    }

    // per-field save
    document.querySelectorAll('[data-section][data-key]').forEach((field) => {
      const evt = (field.type && field.type.toLowerCase() === 'checkbox') ? 'change' : 'change';
      field.addEventListener(evt, function () {
        const section = field.getAttribute('data-section');
        const key = field.getAttribute('data-key');
        let value = createFieldValue(field);

        // numeric coercion for specific keys
        if (field.getAttribute('data-type') === 'number') {
          const n = Number(value);
          value = Number.isFinite(n) ? n : 0;
        }

        saveField(section, key, value)
          .then((res) => {
            setSavedMessage(res && res.error ? 'err' : 'ok', res && res.error ? res.error : 'Saved');
            setTimeout(() => setSavedMessage('', ''), 900);

            // Instant theme apply
            if (section === 'appearance' && (key === 'theme' || key === 'accent_color' || key === 'font_size')) {
              // merge local cache for instant apply
              settingsCache = settingsCache || {};
              settingsCache.appearance = settingsCache.appearance || {};
              settingsCache.appearance[key] = value;
              applyThemeInstant(
                settingsCache.appearance.theme,
                settingsCache.appearance.accent_color,
                settingsCache.appearance.font_size
              );
            }
          })
          .catch(() => {
            setSavedMessage('err', 'Save failed');
            setTimeout(() => setSavedMessage('', ''), 1200);
          });
      });
    });

    // Test buttons
    const testAi = $('riko-settings-test-ai');
    if (testAi) testAi.addEventListener('click', () => {
      if (!window.eel || !window.eel.test_ai_provider) return;
      window.eel.test_ai_provider()(function (res) {

        setSavedMessage(res && res.ok ? 'ok' : 'err', res && res.ok ? 'AI test OK' : (res && res.error) ? res.error : 'AI test failed');
      });
    });

    const testMic = $('riko-settings-test-mic');
    if (testMic) testMic.addEventListener('click', () => {
      if (!window.eel || !window.eel.test_microphone) return;
      window.eel.test_microphone()(function (res) {

        setSavedMessage(res && res.ok ? 'ok' : 'err', res && res.ok ? 'Mic test OK' : (res && res.error) ? res.error : 'Mic test failed');
      });
    });

    const testTts = $('riko-settings-test-tts');
    if (testTts) testTts.addEventListener('click', () => {
      if (!window.eel || !window.eel.test_tts) return;
      window.eel.test_tts()(function (res) {

        setSavedMessage(res && res.ok ? 'ok' : 'err', res && res.ok ? 'TTS test OK' : (res && res.error) ? res.error : 'TTS test failed');
      });
    });

    const testWeather = $('riko-settings-test-weather');
    if (testWeather) testWeather.addEventListener('click', () => {
      if (!window.eel || !window.eel.test_weather) return;
      window.eel.test_weather()(function (res) {

        setSavedMessage(res && res.ok ? 'ok' : 'err', res && res.ok ? 'Weather: ' + (res.result || '') : (res && res.error) ? res.error : 'Weather test failed');
      });
    });

    const resetBtn = $('riko-settings-reset');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        if (!window.eel || !window.eel.reset_settings) return;
        window.eel.reset_settings()(function (res) {

          setSavedMessage(res && res.ok ? 'ok' : 'ok', 'Reset done');
          // reload from backend
          loadSettingsAndRender();
        });
      });
    }

    // simple search: hide sections by matching label text
    const search = $('riko-settings-search');
    if (search) {
      search.addEventListener('input', function () {
        const q = (search.value || '').toLowerCase().trim();
        document.querySelectorAll('[data-opt]').forEach((row) => {
          const label = (row.getAttribute('data-opt') || '').toLowerCase();
          row.style.display = !q || label.includes(q) ? '' : 'none';
        });
      });
    }

    // Stop speaking button (voice stop)
    const stopSpeak = $('riko-settings-stop-speaking');
    if (stopSpeak && window.eel && window.eel.process_text_command) {

      stopSpeak.addEventListener('click', () => {
        try {
          // safest: call backend TTS stop via existing eel-free function is not exposed; so fallback UI stop is not guaranteed.
          // We'll just clear response card.
          if (window.ClearResponse) window.ClearResponse();
        } catch (e) {}
      });
    }

    // Apply API key masking default
    const apiReveal = $('riko-settings-api-keys-reveal');
    if (apiReveal) updateApiKeyVisibility(!!apiReveal.checked);
  }

  window.addEventListener('DOMContentLoaded', () => {
    wireUi();
  });
})();

