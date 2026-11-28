import { ORIGIN } from '../../../lib/circus.cjs';
import { text } from '../../../lib/text.cjs';
import copy from '../../../etc/default/text-verses.json';

const ui = text(copy);

export function createCircus(fetchPair) {
  const panel = document.querySelector('#circus-panel');
  const toggle = document.querySelector('#circus-toggle');
  const documentPane = panel.parentElement;
  const readingPane = document.querySelector('#center-panels');
  const site = ORIGIN + '/';
  panel.setAttribute('aria-label', ui('circus'));
  toggle.textContent = ui('circus-short');
  toggle.title = ui('circus');
  toggle.setAttribute('aria-label', ui('circus'));
  panel.innerHTML = `<div class="circus-pairing" aria-live="polite"><div class="circus-art"></div><div class="circus-text"><p class="circus-quote" hidden></p><p class="circus-error muted" role="status" hidden></p></div></div>
    <div class="circus-actions"><a href="${site}">${ui('original-site')} ↗</a><button type="button" title="${ui('another-pair')}" aria-label="${ui('another-pair')}">↻</button></div>`;
  const art = panel.querySelector('.circus-art');
  const quote = panel.querySelector('.circus-quote');
  const status = panel.querySelector('.circus-error');
  const source = panel.querySelector('a');
  const next = panel.querySelector('button');
  let enabled = false, view, pending, prepared, failure;
  let collapsed = localStorage.getItem('yhwh:circus:collapsed') !== 'false';

  function updateVisibility() {
    const full = enabled && view === 'margins';
    const inDocument = enabled && view === 'document';
    toggle.hidden = !inDocument;
    toggle.setAttribute('aria-expanded', String(inDocument && !collapsed));
    panel.hidden = !enabled || (!full && (!inDocument || collapsed));
    const parent = full ? readingPane : documentPane;
    if (panel.parentElement !== parent) {
      if (full) parent.append(panel);
      else documentPane.insertBefore(panel, document.querySelector('#title-row'));
    }
  }

  function showError(message) {
    status.textContent = message;
    status.hidden = !message;
  }

  function showPair({ pair, image }) {
    art.replaceChildren(image);
    quote.textContent = pair.quote;
    quote.hidden = false;
    source.href = pair.permalink || site;
    source.textContent = ui(pair.permalink ? 'original-pair' : 'original-site') + ' ↗';
    showError('');
  }

  function preload() {
    next.disabled = true;
    failure = undefined;
    const request = Promise.resolve().then(fetchPair).then(async pair => {
      const image = new Image();
      image.className = 'circus-image';
      image.alt = ui('cartoon-alt');
      image.src = pair.image;
      await image.decode();
      return { pair, image };
    });
    pending = request;
    request.then(result => {
      if (pending !== request) return;
      pending = undefined;
      if (quote.hidden) {
        showPair(result);
        preload();
      } else {
        prepared = result;
        next.disabled = false;
      }
    }, error => {
      if (pending !== request) return;
      pending = undefined;
      failure = error.message;
      if (quote.hidden) showError(failure);
      next.disabled = false;
    });
  }

  next.onclick = () => {
    if (prepared) { showPair(prepared); prepared = undefined; }
    else if (failure) showError(failure);
    preload();
  };
  function setCollapsed(value) {
    collapsed = value;
    localStorage.setItem('yhwh:circus:collapsed', String(value));
    updateVisibility();
  }
  toggle.onclick = () => setCollapsed(!collapsed);

  return {
    setSurface(active, surface) {
      const modeChanged = enabled !== active;
      enabled = active;
      view = surface;
      updateVisibility();
      if (!modeChanged) return;
      if (enabled) preload();
      else {
        pending = prepared = failure = undefined;
        art.replaceChildren();
        quote.hidden = true;
        showError('');
        source.href = site;
        source.textContent = ui('original-site') + ' ↗';
      }
    },
    open() {
      setCollapsed(false);
      toggle.focus({ preventScroll: true });
    },
  };
}
