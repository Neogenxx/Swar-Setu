/*!
 * voice-form.js: a voice layer for HTML forms (Hindi, Telugu, Tamil).
 * One script tag plus a JSON config. No dependencies, no build step, ES2017.
 *
 *   <script src="https://your-frontend/widget/voice-form.js" data-server="https://your-api"
 *           data-config="#voice-form-config" defer></script>
 *
 * data-server is the back-end API (backend/ in this repo); it must list the page's site in ALLOWED_ORIGINS.
 *
 * It never changes the host form's markup or validation: it sets .value and fires input/change.
 * Speech services are called by the server; no API keys ever reach the browser.
 */
(function () {
  'use strict';

  var me = document.currentScript;
  if (!me) return;
  var SERVER = (me.getAttribute('data-server') || '').replace(/\/+$/, '');
  var CONFIG_SEL = me.getAttribute('data-config') || '#voice-form-config';
  // The icon sits next to this script, so it loads from wherever the widget is embedded.
  var MIC_ICON = new URL('mic.png', me.src).href;

  var VAD_RMS = 0.015;        // speech energy threshold
  var END_SILENCE_MS = 1200;  // stop after this much silence once speech was heard
  var MAX_TURN_MS = 12000;
  var NO_SPEECH_MS = 8000;

  var LANG_NAMES = { hi: 'हिन्दी', te: 'తెలుగు', ta: 'தமிழ்', en: 'English' };
  var MIC_LABELS = [['hi', 'बोलिए'], ['te', 'మాట్లాడండి'], ['ta', 'பேசுங்கள்'], ['en', 'Speak']];
  var UI = {
    hi: { listening: 'सुन रही हूँ…', thinking: 'एक पल…', yes: 'हाँ', no: 'नहीं', stop: 'बंद करें', doneSpeaking: 'बोल दिया',
          correct: 'सब सही है', change: 'बदलें', locked: 'जमा करने से पहले जवाबों की पुष्टि करें।',
          error: 'आवाज़ सेवा अभी उपलब्ध नहीं है। फ़ॉर्म हाथ से भरें।', mic: 'माइक की अनुमति नहीं मिली। फ़ॉर्म हाथ से भरें।' },
    te: { listening: 'వింటున్నాను…', thinking: 'ఒక్క క్షణం…', yes: 'అవును', no: 'కాదు', stop: 'ఆపండి', doneSpeaking: 'చెప్పేశాను',
          correct: 'అన్నీ సరిగ్గా ఉన్నాయి', change: 'మార్చండి', locked: 'సమర్పించే ముందు జవాబులను నిర్ధారించండి.',
          error: 'వాయిస్ సేవ ఇప్పుడు అందుబాటులో లేదు. ఫారంను చేతితో నింపండి.', mic: 'మైక్ అనుమతి లభించలేదు. ఫారంను చేతితో నింపండి.' },
    ta: { listening: 'கேட்கிறேன்…', thinking: 'ஒரு நொடி…', yes: 'ஆம்', no: 'இல்லை', stop: 'நிறுத்து', doneSpeaking: 'சொல்லிவிட்டேன்',
          correct: 'எல்லாம் சரி', change: 'மாற்று', locked: 'சமர்ப்பிக்கும் முன் பதில்களை உறுதிப்படுத்துங்கள்.',
          error: 'குரல் சேவை இப்போது கிடைக்கவில்லை. படிவத்தைக் கையால் நிரப்புங்கள்.', mic: 'மைக் அனுமதி கிடைக்கவில்லை. படிவத்தைக் கையால் நிரப்புங்கள்.' },
    en: { listening: 'Listening…', thinking: 'One moment…', yes: 'Yes', no: 'No', stop: 'Stop', doneSpeaking: 'Done speaking',
          correct: 'All correct', change: 'Change', locked: 'Please confirm the answers before submitting.',
          error: 'The voice service is not available. Please fill the form by hand.', mic: 'Microphone permission was not given. Please fill the form by hand.' }
  };

  var state = {
    sid: null, lang: 'hi', region: 'hi', languages: ['hi', 'te', 'ta'], fields: [],
    active: false, confirmed: false, rec: null, audio: null
  };
  var dom = {};

  function Stopped() {}
  function ui() { return UI[state.lang] || UI.en; }
  function guard() { if (!state.active) throw new Stopped(); }

  // ------------------------------------------------------------ config

  function readConfig() {
    var node = document.querySelector(CONFIG_SEL);
    if (!node) throw new Error('voice-form: config ' + CONFIG_SEL + ' not found');
    var cfg = JSON.parse(node.textContent);
    state.siteRegion = cfg.region || null;  // optional: the language of the area this site serves
    state.languages = cfg.languages || ['hi', 'te', 'ta'];
    state.fields = (cfg.fields || []).map(function (f) {
      return {
        id: f.id || f.selector.replace(/^[#.]/, '').replace(/[^A-Za-z0-9_-]/g, '_'),
        type: f.type, label: f.label, options: f.options || [],
        el: document.querySelector(f.selector)
      };
    }).filter(function (f) {
      if (!f.el) console.warn('voice-form: no element for field', f.id);
      return !!f.el;
    });
  }

  // ------------------------------------------------------------ UI (shadow DOM, so host styles are untouched)

  var CSS_TEXT =
    ':host{all:initial}' +
    '*{box-sizing:border-box;font-family:system-ui,"Noto Sans","Noto Sans Devanagari","Noto Sans Telugu","Noto Sans Tamil",sans-serif}' +
    '.mic{position:fixed;right:16px;bottom:16px;z-index:2147483646;min-width:88px;min-height:88px;padding:12px 20px;border:0;border-radius:44px;' +
    'background:#0b5cad;color:#fff;font-size:20px;font-weight:700;cursor:pointer;box-shadow:0 4px 16px rgba(0,0,0,.3);display:flex;align-items:center;gap:10px}' +
    '.mic-icon{width:24px;height:24px;flex:none}' +
    '.mic:focus-visible{outline:4px solid #ffbf47;outline-offset:2px}' +
    '.mic.listening{background:#b3261e;animation:pulse 1.2s infinite}' +
    '@keyframes pulse{50%{box-shadow:0 0 0 12px rgba(179,38,30,.25)}}' +
    '.panel{position:fixed;right:16px;bottom:120px;z-index:2147483646;width:min(440px,calc(100vw - 32px));max-height:70vh;overflow:auto;' +
    'background:#fff;color:#1b1f24;border:2px solid #0b5cad;border-radius:12px;padding:16px;box-shadow:0 8px 24px rgba(0,0,0,.25)}' +
    '.panel[hidden]{display:none}' +
    '.top{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px}' +
    '.status{font-size:15px;color:#555d66}' +
    '.caption{font-size:20px;line-height:1.5;margin:4px 0 12px;white-space:pre-wrap}' +
    '.choices{display:flex;flex-wrap:wrap;gap:8px}' +
    '.summary{list-style:none;margin:0 0 12px;padding:0}' +
    '.summary li{display:flex;justify-content:space-between;gap:8px;align-items:center;padding:6px 0;border-bottom:1px solid #e3e6ea;font-size:16px}' +
    '.summary b{display:block;font-size:14px;color:#555d66;font-weight:600}' +
    'button.c{min-height:48px;padding:8px 16px;font-size:18px;border-radius:8px;border:2px solid #0b5cad;background:#fff;color:#0b5cad;cursor:pointer}' +
    'button.c.primary{background:#0b5cad;color:#fff}' +
    'button.c:focus-visible{outline:3px solid #ffbf47}' +
    'button.stop{min-height:40px;padding:4px 12px;font-size:15px;border-radius:8px;border:1px solid #8a939c;background:#f3f5f7;cursor:pointer}';

  function buildUI() {
    var host = document.createElement('div');
    host.setAttribute('data-voice-form', '');
    var root = host.attachShadow({ mode: 'open' });
    root.innerHTML =
      '<style>' + CSS_TEXT + '</style>' +
      '<div class="panel" role="dialog" aria-label="Voice form" hidden>' +
      '  <div class="top"><span class="status" aria-live="polite"></span><button type="button" class="stop"></button></div>' +
      '  <div class="caption" aria-live="polite"></div>' +
      '  <ul class="summary" hidden></ul>' +
      '  <div class="choices"></div>' +
      '</div>' +
      '<button type="button" class="mic" aria-label="Fill this form by voice"><img class="mic-icon" src="' + MIC_ICON + '" alt=""><span class="mic-label"></span></button>';
    document.body.appendChild(host);
    ['panel', 'status', 'caption', 'summary', 'choices', 'mic', 'stop'].forEach(function (k) {
      dom[k] = root.querySelector('.' + k);
    });
    dom.micLabel = root.querySelector('.mic-label');
    dom.mic.addEventListener('click', onMicClick);
    dom.stop.addEventListener('click', function () { end(false); });
    rotateLabel();
  }

  var rotateTimer = null;
  function rotateLabel() {
    var i = 0;
    function tick() {
      dom.micLabel.textContent = MIC_LABELS[i][1];
      dom.micLabel.setAttribute('lang', MIC_LABELS[i][0]);
      i = (i + 1) % MIC_LABELS.length;
    }
    tick();
    rotateTimer = setInterval(tick, 1500);
  }

  function setUiLang(lang) {
    state.lang = lang;
    dom.panel.setAttribute('lang', lang);
    dom.stop.textContent = ui().stop;
  }
  function setStatus(key) {
    dom.status.textContent = key ? ui()[key] : '';
    dom.mic.classList.toggle('listening', key === 'listening');
    if (key === 'listening') { dom.micLabel.textContent = ui().doneSpeaking; dom.micLabel.setAttribute('lang', state.lang); }
  }
  function setCaption(text) { dom.caption.textContent = text || ''; }
  function clearChoices() { dom.choices.textContent = ''; }

  function button(label, onClick, primary, lang) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'c' + (primary ? ' primary' : '');
    b.textContent = label;
    if (lang) b.setAttribute('lang', lang);
    b.addEventListener('click', onClick);
    return b;
  }

  function showSummary(items) {
    dom.summary.textContent = '';
    dom.summary.hidden = !items;
    (items || []).forEach(function (it) {
      var li = document.createElement('li');
      var text = document.createElement('span');
      var b = document.createElement('b');
      b.textContent = it.label;
      text.appendChild(b);
      text.appendChild(document.createTextNode(it.value || '–'));
      li.appendChild(text);
      dom.summary.appendChild(li);
    });
  }

  // ------------------------------------------------------------ server calls

  async function api(path, body, method) {
    var res = await fetch(SERVER + path, {
      method: method || 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) {
      var err = new Error(data.error || ('HTTP ' + res.status));
      err.speech = data.speech;
      throw err;
    }
    return data;
  }
  async function sapi(path, body) {
    guard();
    var data = await api('/api/sessions/' + state.sid + path, body || {});
    guard();
    return data;
  }
  function prompt(key, lang) {
    return sapi('/prompts/' + key + (lang ? '?language=' + lang : ''));
  }

  // ------------------------------------------------------------ audio out

  function play(spoken) {
    guard();
    if (!spoken) return Promise.resolve();
    setCaption(spoken.text);
    if (!spoken.audio) return new Promise(function (r) { setTimeout(r, 1500); }); // caption only
    return new Promise(function (resolve) {
      var a = new Audio('data:audio/wav;base64,' + spoken.audio);
      state.audio = a;
      a.onended = a.onerror = function () { state.audio = null; resolve(); };
      a.play().catch(function () { resolve(); });
    }).then(guard);
  }

  // ------------------------------------------------------------ audio in: 16 kHz mono 16-bit WAV

  var Mic = {
    stream: null, ctx: null,
    open: async function () {
      if (this.stream) return;
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true }
      });
      var AC = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AC();
      if (this.ctx.state === 'suspended') await this.ctx.resume();
    },
    record: function () {
      var ctx = this.ctx, src = ctx.createMediaStreamSource(this.stream);
      // ScriptProcessor is deprecated but needs no extra file; fine for short turns.
      var proc = ctx.createScriptProcessor(4096, 1, 1);
      var chunks = [], heard = false, silent = 0, total = 0, finished = false, resolveFn;
      var done = new Promise(function (r) { resolveFn = r; });
      function finish(cancel) {
        if (finished) return;
        finished = true;
        proc.onaudioprocess = null;
        src.disconnect(); proc.disconnect();
        resolveFn(cancel || !heard ? null : encodeWav(chunks, ctx.sampleRate));
      }
      proc.onaudioprocess = function (e) {
        var d = e.inputBuffer.getChannelData(0), sum = 0;
        chunks.push(new Float32Array(d));
        for (var i = 0; i < d.length; i++) sum += d[i] * d[i];
        var ms = d.length / ctx.sampleRate * 1000;
        total += ms;
        if (Math.sqrt(sum / d.length) > VAD_RMS) { heard = true; silent = 0; } else if (heard) silent += ms;
        if ((heard && silent > END_SILENCE_MS) || total > MAX_TURN_MS || (!heard && total > NO_SPEECH_MS)) finish(false);
      };
      src.connect(proc);
      proc.connect(ctx.destination);
      return { done: done, stop: function () { finish(false); }, cancel: function () { finish(true); } };
    },
    close: function () {
      if (this.stream) this.stream.getTracks().forEach(function (t) { t.stop(); });
      if (this.ctx) this.ctx.close();
      this.stream = this.ctx = null;
    }
  };

  function encodeWav(chunks, inRate) {
    var len = 0, off = 0, i, j;
    chunks.forEach(function (c) { len += c.length; });
    var all = new Float32Array(len);
    chunks.forEach(function (c) { all.set(c, off); off += c.length; });
    var ratio = inRate / 16000, outLen = Math.floor(len / ratio);
    var buf = new ArrayBuffer(44 + outLen * 2), dv = new DataView(buf);
    function str(o, s) { for (var k = 0; k < s.length; k++) dv.setUint8(o + k, s.charCodeAt(k)); }
    str(0, 'RIFF'); dv.setUint32(4, 36 + outLen * 2, true); str(8, 'WAVE');
    str(12, 'fmt '); dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
    dv.setUint32(24, 16000, true); dv.setUint32(28, 32000, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true);
    str(36, 'data'); dv.setUint32(40, outLen * 2, true);
    for (i = 0; i < outLen; i++) {  // average down to 16 kHz
      var start = Math.floor(i * ratio), stop = Math.min(len, Math.floor((i + 1) * ratio)), s = 0;
      for (j = start; j < stop; j++) s += all[j];
      var v = stop > start ? s / (stop - start) : (all[start] || 0);
      dv.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 0x7fff, true);
    }
    var bytes = new Uint8Array(buf), bin = '';
    for (i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }

  async function listen() {
    guard();
    setStatus('listening');
    state.rec = Mic.record();
    var audio = await state.rec.done;
    state.rec = null;
    guard();
    setStatus('thinking');
    return audio; // null = no speech heard
  }

  // Buttons and voice at once; whichever answers first wins. voice(token) resolves to a value or null.
  function choose(buttons, voice) {
    return new Promise(function (resolve, reject) {
      var token = { settled: false };
      function settle(v) {
        if (token.settled) return;
        token.settled = true;
        clearChoices();
        if (state.rec) state.rec.cancel();
        resolve(v);
      }
      clearChoices();
      buttons.forEach(function (b, i) {
        dom.choices.appendChild(button(b.label, function () { settle(b.value); }, i === 0, b.lang));
      });
      if (voice) {
        voice(token).then(function (v) {
          if (v !== null && v !== undefined) settle(v);
          else if (!token.settled) setStatus('');  // wait for a tap
        }, function (err) {
          if (token.settled) return;
          token.settled = true;
          clearChoices();
          reject(err);
        });
      }
    });
  }

  function askYesNo(lang) {
    return choose([{ label: ui().yes, value: 'yes' }, { label: ui().no, value: 'no' }], async function (token) {
      for (var i = 0; i < 2 && !token.settled; i++) {
        var audio = await listen();
        if (token.settled) return null;
        var r = await sapi('/yesno?language=' + lang, { audio: audio });
        if (r.answer) return r.answer;
      }
      return null;
    });
  }

  // ------------------------------------------------------------ form fields

  function fire(el) {
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function setValue(f, value) {
    var el = f.el, lower = String(value).toLowerCase();
    if (el.type === 'radio') {
      var radios = document.querySelectorAll('input[type=radio][name="' + CSS.escape(el.name) + '"]');
      var r = Array.prototype.find.call(radios, function (x) { return x.value.toLowerCase() === lower; });
      if (!r) return false;
      r.checked = true; fire(r);
      return true;
    }
    if (el.tagName === 'SELECT') {
      var opt = Array.prototype.find.call(el.options, function (o) {
        return o.value.toLowerCase() === lower || o.text.trim().toLowerCase() === lower;
      });
      if (!opt) return false;
      value = opt.value;
    } else if (el.type === 'date') {
      var m = /^(\d{2})-(\d{2})-(\d{4})$/.exec(value);
      if (m) value = m[3] + '-' + m[2] + '-' + m[1];
    }
    var proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype
      : el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    // native setter, so frameworks like React notice the change
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, value);
    fire(el);
    return true;
  }

  function getValue(f) {
    var el = f.el;
    if (el.type === 'radio') {
      var c = document.querySelector('input[type=radio][name="' + CSS.escape(el.name) + '"]:checked');
      return c ? c.value : '';
    }
    if (el.type === 'date' && el.value) {
      var p = el.value.split('-');
      return p[2] + '-' + p[1] + '-' + p[0];
    }
    return el.value || '';
  }

  // ------------------------------------------------------------ flow

  // The first language we speak, before the mic is on (so before speech can tell us):
  // 1. the device's language settings (e.g. a phone set to te-IN), 2. the region the site
  // owner set, 3. the first language offered. Wrong guesses are one tap away from fixed:
  // consent shows the other languages as buttons, each named in its own script.
  // No GPS (a permission pop-up before anything else) and no IP lookup.
  function guessLanguage() {
    var prefs = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || ''];
    for (var i = 0; i < prefs.length; i++) {
      var code = String(prefs[i]).slice(0, 2).toLowerCase();
      if (state.languages.indexOf(code) !== -1) return code;
    }
    if (state.siteRegion && state.languages.indexOf(state.siteRegion) !== -1) return state.siteRegion;
    return state.languages[0];
  }

  function stopAudio() {
    var a = state.audio;
    if (a) { a.pause(); if (a.onended) a.onended(); }
  }

  // Consent, spoken and on screen, before the mic turns on. Buttons show at once (no waiting
  // for the audio): yes, no, and the other languages. Tapping a language replays the notice
  // in it and makes it the session language. Returns { agreed, chosen }.
  async function consent(spoken) {
    var chosen = null;
    for (;;) {
      var others = state.languages.filter(function (l) { return l !== state.lang; });
      var pick = choose(
        [{ label: '✓ ' + ui().yes, value: true }, { label: '✗ ' + ui().no, value: false }].concat(
          others.map(function (l) { return { label: LANG_NAMES[l], lang: l, value: l }; })),
        null);
      play(spoken).catch(function () { /* stopped */ });
      var v = await pick;
      stopAudio();
      guard();
      if (typeof v === 'boolean') return { agreed: v, chosen: chosen };
      chosen = v;
      state.region = v;
      setUiLang(v);
      spoken = await prompt('consent', v);
    }
  }

  async function chooseLanguage() {
    await play(await prompt('say_anything', state.region));
    var audio = await listen();
    var det = audio ? await sapi('/detect', { audio: audio }) : { language: null };
    var candidates = [det.language, state.region, state.siteRegion].filter(function (l, i, a) {
      return l && state.languages.indexOf(l) !== -1 && a.indexOf(l) === i;
    });
    for (var i = 0; i < candidates.length; i++) {
      var lang = candidates[i];
      setUiLang(lang);
      await play(lang === det.language && det.confirm ? det.confirm : await prompt('confirm_language', lang));
      if (await askYesNo(lang) === 'yes') return lang;
    }
    // last resort: language chips, each name in its own script
    setUiLang(state.region);
    await play(await prompt('choose_language', state.region));
    return choose(state.languages.map(function (l) { return { label: LANG_NAMES[l], lang: l, value: l }; }), null);
  }

  async function fillField(f) {
    f.el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    await play(await sapi('/fields/' + f.id + '/prompt'));
    for (;;) {
      var audio = await listen();
      var r = await sapi('/fields/' + f.id + '/answer', { audio: audio });
      if (r.status === 'filled') {
        setValue(f, r.value);
        setCaption('✓ ' + r.value);
        return true;
      }
      await play(r.speech);
      if (r.status === 'skip') return false;
    }
  }

  async function readback() {
    for (;;) {
      var values = {};
      state.fields.forEach(function (f) { values[f.id] = getValue(f); });
      var rb = await sapi('/readback', { values: values });
      showSummary(rb.items);
      for (var i = 0; i < rb.speech.length; i++) await play(rb.speech[i]);
      var buttons = [{ label: ui().correct, value: { status: 'confirmed' } }].concat(rb.items.map(function (it) {
        return { label: ui().change + ': ' + it.label, value: { status: 'change', field_id: it.field_id } };
      }));
      var ans = await choose(buttons, async function (token) {
        for (var k = 0; k < 2 && !token.settled; k++) {
          var audio = await listen();
          if (token.settled) return null;
          var r = await sapi('/readback/answer', { audio: audio });
          if (r.status !== 'unclear') return r;
          await play(r.speech);
        }
        return null;
      });
      if (ans.status === 'confirmed') {
        state.confirmed = true;
        showSummary(null);
        await play(ans.speech || await prompt('done'));
        return;
      }
      showSummary(null);
      var f = state.fields.find(function (x) { return x.id === ans.field_id; });
      if (f) await fillField(f);
    }
  }

  async function run() {
    state.active = true;
    state.confirmed = false;
    clearInterval(rotateTimer);
    dom.panel.hidden = false;
    state.region = guessLanguage();
    setUiLang(state.region);
    setStatus('thinking');
    try {
      var s = await api('/api/sessions', {
        fields: state.fields.map(function (f) { return { id: f.id, type: f.type, label: f.label, options: f.options }; }),
        region: state.region,
        languages: state.languages
      });
      state.sid = s.session_id;
      setStatus('');
      var c = await consent(s.consent);
      if (!c.agreed) return end(false);
      try {
        await Mic.open();
      } catch (e) {
        setCaption(ui().mic);
        return end(true);
      }
      // a language tapped during consent is a clear choice; otherwise detect it from speech
      var lang = c.chosen || await chooseLanguage();
      setUiLang(lang);
      await sapi('/language', { language: lang });
      for (var i = 0; i < state.fields.length; i++) await fillField(state.fields[i]);
      await readback();
      end(true);
    } catch (err) {
      if (err instanceof Stopped) return;
      console.warn('voice-form:', err.message);
      setCaption(ui().error);
      if (err.speech && err.speech.audio) { try { await play(err.speech); } catch (e) { /* stopped */ } }
      end(true);
    }
  }

  // Ends the voice session. The form keeps whatever was filled and works as normal.
  function end(keepPanel) {
    var sid = state.sid;
    state.active = false;
    state.sid = null;
    if (state.rec) state.rec.cancel();
    stopAudio();
    Mic.close();
    clearChoices();
    setStatus('');
    showSummary(null);
    if (sid) fetch(SERVER + '/api/sessions/' + sid, { method: 'DELETE', keepalive: true }).catch(function () {});
    if (!keepPanel) dom.panel.hidden = true;
    rotateLabel();
  }

  function onMicClick() {
    if (state.rec) return state.rec.stop();  // "done speaking"
    if (!state.active) run();
  }

  // Submit stays locked during a voice session until the answers are confirmed.
  function onSubmit(e) {
    if (state.active && !state.confirmed) {
      e.preventDefault();
      e.stopImmediatePropagation();
      setCaption(ui().locked);
    }
  }

  function init() {
    try {
      readConfig();
    } catch (e) {
      console.warn(e.message);
      return;
    }
    if (!state.fields.length) return;
    buildUI();
    var form = state.fields[0].el.form;
    if (form) form.addEventListener('submit', onSubmit, true);
    window.addEventListener('pagehide', function () { if (state.active) end(false); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
