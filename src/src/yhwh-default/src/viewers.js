import { mountPDF } from './pdf-viewer.js';
import { registerWheelZoom } from './wheel-zoom.js';

function button(label, action, text = label) {
  const control = document.createElement('button');
  control.type = 'button';
  control.textContent = text;
  control.title = label;
  control.setAttribute('aria-label', label);
  control.onclick = action;
  return control;
}

export function mountViewer(host, file, { source, external, adjacent, mobile }) {
  const controller = new AbortController(), { signal } = controller;
  const root = document.createElement('section');
  root.className = `file-viewer viewer-${file.viewer}`;
  root.tabIndex = -1;
  root.setAttribute('aria-label', `${file.viewer === 'pdf' ? 'PDF' : file.viewer} viewer · ${file.name}`);
  const tools = document.createElement('div');
  tools.className = 'viewer-tools';
  const heading = document.createElement('p');
  heading.className = 'viewer-status';
  heading.setAttribute('role', 'status');
  heading.textContent = 'Loading preview…';
  root.append(tools, heading);
  host.append(root);

  let handleKey, video, objectURL;
  const error = message => {
    if (signal.aborted) return;
    heading.hidden = false;
    heading.textContent = message;
  };
  function leaveFullscreen() {
    root.classList.remove('viewer-fullscreen');
    if (document.fullscreenElement === root) document.exitFullscreen().catch(() => {});
  }
  const toggleFullscreen = async () => {
    if (document.fullscreenElement === root || root.classList.contains('viewer-fullscreen')) { leaveFullscreen(); return; }
    try {
      if (root.requestFullscreen) { await root.requestFullscreen(); if (signal.aborted) leaveFullscreen(); return; }
      if (video?.webkitEnterFullscreen) { video.webkitEnterFullscreen(); return; }
    } catch {}
    if (!signal.aborted) root.classList.add('viewer-fullscreen');
  };
  const actions = document.createElement('div');
  actions.className = 'viewer-actions';
  actions.append(button('Fullscreen', toggleFullscreen),
    button(mobile ? 'Open or share' : 'Open in system app', external));
  tools.append(actions);

  if (file.viewer === 'pdf') {
    mountPDF(root, file, { signal, heading, tools, setKeyHandler: fn => { handleKey = fn; }, button })
      .catch(failure => error(`PDF preview unavailable. ${failure.message}`));
  } else {
    if (file.bytes) objectURL = URL.createObjectURL(new Blob([file.bytes], { type: file.mime }));
    const url = source || objectURL;
    if (!url) error('This file is too large for the browser preview. Use Open or share.');
    else if (file.viewer === 'image') handleKey = mountImage(root, tools, url, file, heading, error, adjacent, signal);
    else {
      video = document.createElement('video');
      video.controls = true;
      video.playsInline = true;
      video.preload = 'metadata';
      video.setAttribute('aria-label', file.name);
      video.onloadedmetadata = () => { heading.hidden = true; };
      video.onerror = () => error('This video could not be played here. Try opening it in another app.');
      root.append(video);
      video.src = url;
      const togglePlayback = () => {
        if (video.paused) video.play().catch(() => error('Playback could not start.'));
        else video.pause();
      };
      const speed = document.createElement('select');
      speed.setAttribute('aria-label', 'Playback speed');
      for (const value of [.5, .75, 1, 1.25, 1.5, 2]) speed.add(new Option(`${value}×`, value));
      speed.value = '1';
      speed.onchange = () => { video.playbackRate = Number(speed.value); };
      tools.prepend(speed);
      video.ondblclick = toggleFullscreen;
      handleKey = event => {
        if (event.ctrlKey || event.metaKey || event.altKey || video.error) return false;
        switch (event.key.toLowerCase()) {
          case ' ':
          case 'k': if (!event.repeat) togglePlayback(); break;
          case 'arrowleft':
          case 'arrowright':
            if (!Number.isFinite(video.duration)) return false;
            video.currentTime = Math.max(0, Math.min(video.duration, video.currentTime + (event.key === 'ArrowLeft' ? -5 : 5)));
            break;
          case 'arrowup':
          case 'arrowdown': video.volume = Math.max(0, Math.min(1, video.volume + (event.key === 'ArrowUp' ? .05 : -.05))); break;
          case 'm': if (!event.repeat) video.muted = !video.muted; break;
          case 'f': if (!event.repeat) toggleFullscreen(); break;
          default: return false;
        }
        return true;
      };
    }
  }

  return {
    root,
    handleKey(event) {
      if (event.key === 'Escape' && root.classList.contains('viewer-fullscreen')) { leaveFullscreen(); return true; }
      if (event.key.toLowerCase() === 'f' && !event.ctrlKey && !event.metaKey && !event.altKey &&
          file.viewer !== 'pdf' && !event.repeat) { toggleFullscreen(); return true; }
      return handleKey?.(event);
    },
    hide() { video?.pause(); leaveFullscreen(); },
    dispose() {
      controller.abort();
      if (video) { video.pause(); video.removeAttribute('src'); video.load(); }
      leaveFullscreen();
      if (objectURL) URL.revokeObjectURL(objectURL);
      root.remove();
    },
  };
}

function mountImage(root, tools, url, file, heading, error, adjacent, signal) {
  const stage = document.createElement('div');
  stage.className = 'image-stage';
  const frame = document.createElement('div');
  frame.className = 'image-frame';
  const image = document.createElement('img');
  image.alt = file.name;
  image.draggable = false;
  frame.append(image); stage.append(frame); root.append(stage);
  const previous = button('Previous image', () => step(-1), '←');
  const next = button('Next image', () => step(1), '→');
  previous.disabled = next.disabled = true;
  const zoom = button('Actual size', () => layout(scale === fitScale() ? 1 : null), 'Fit');
  const dimensions = document.createElement('span');
  dimensions.className = 'viewer-dimensions';
  const imageTools = [
    previous, next, button('Zoom out', () => changeZoom(-1), '−'), zoom,
    button('Zoom in', () => changeZoom(1), '+'), button('Rotate left', () => rotate(-90), '↶'),
    button('Rotate right', () => rotate(90), '↷'), dimensions,
  ];
  tools.prepend(...imageTools);

  let angle = 0, manualScale = null, scale = 1, neighbors = [], changing = false;
  const sideways = () => angle % 180 !== 0;
  const width = () => sideways() ? image.naturalHeight : image.naturalWidth;
  const height = () => sideways() ? image.naturalWidth : image.naturalHeight;
  const fitScale = () => Math.min(1, stage.clientWidth / width(), stage.clientHeight / height());
  function layout(value = manualScale, pointer) {
    if (!image.naturalWidth || !stage.clientWidth || !stage.clientHeight) return;
    const before = frame.getBoundingClientRect();
    const old = scale;
    manualScale = value;
    scale = value ?? fitScale();
    frame.style.width = `${width() * scale}px`;
    frame.style.height = `${height() * scale}px`;
    image.style.width = `${image.naturalWidth * scale}px`;
    image.style.height = `${image.naturalHeight * scale}px`;
    image.style.transform = `translate(-50%, -50%) rotate(${angle}deg)`;
    zoom.textContent = value == null ? 'Fit' : `${Math.round(scale * 100)}%`;
    const label = value == null ? 'Actual size' : 'Fit image';
    zoom.title = label;
    zoom.setAttribute('aria-label', label);
    if (pointer && old) {
      const after = frame.getBoundingClientRect(), factor = scale / old;
      const unit = stage.getBoundingClientRect().width / stage.offsetWidth;
      stage.scrollLeft += (after.left - pointer.clientX + (pointer.clientX - before.left) * factor) / unit;
      stage.scrollTop += (after.top - pointer.clientY + (pointer.clientY - before.top) * factor) / unit;
    }
  }
  function changeZoom(direction, pointer) {
    const floor = Math.min(.05, fitScale());
    layout(Math.max(floor, Math.min(16, scale * 1.25 ** direction)), pointer);
  }
  function rotate(delta) {
    angle = (angle + delta + 360) % 360;
    layout();
  }
  async function step(direction) {
    const filename = neighbors[direction < 0 ? 0 : 1];
    if (!filename || changing) return;
    changing = true;
    try { await adjacent.open(filename); }
    catch (failure) { error(failure.message); }
    finally { changing = false; }
  }
  adjacent.list().then(paths => {
    if (signal.aborted) return;
    neighbors = paths;
    previous.disabled = !paths[0]; next.disabled = !paths[1];
  }).catch(() => {});
  registerWheelZoom(stage, changeZoom);
  const observer = new ResizeObserver(() => layout());
  observer.observe(stage);
  signal.addEventListener('abort', () => observer.disconnect(), { once: true });
  image.onload = () => {
    heading.hidden = true;
    dimensions.textContent = `${image.naturalWidth} × ${image.naturalHeight}`;
    layout();
  };
  image.onerror = () => error('This image could not be displayed here. Try opening it in another app.');
  image.src = url;

  let pan;
  stage.onpointerdown = event => {
    if (event.pointerType === 'touch' || event.button !== 0 || !image.contains(event.target)
      || (stage.scrollWidth <= stage.clientWidth && stage.scrollHeight <= stage.clientHeight)) return;
    const unit = stage.getBoundingClientRect().width / stage.offsetWidth;
    pan = { x: event.clientX + stage.scrollLeft * unit, y: event.clientY + stage.scrollTop * unit, unit };
    stage.setPointerCapture(event.pointerId);
  };
  stage.onpointermove = event => {
    if (!pan) return;
    stage.scrollLeft = (pan.x - event.clientX) / pan.unit;
    stage.scrollTop = (pan.y - event.clientY) / pan.unit;
  };
  stage.onlostpointercapture = () => { pan = null; };

  return event => {
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    switch (event.key) {
      case 'ArrowLeft': case 'ArrowRight': {
        const direction = event.key === 'ArrowLeft' ? -1 : 1;
        if (event.shiftKey) stage.scrollLeft += direction * 60;
        else if (!neighbors[direction < 0 ? 0 : 1]) return false;
        else if (!event.repeat) step(direction);
        break;
      }
      case 'ArrowUp': case 'ArrowDown':
        if (stage.scrollHeight <= stage.clientHeight) return false;
        stage.scrollTop += event.key === 'ArrowUp' ? -60 : 60; break;
      case '+': case '=': changeZoom(1); break;
      case '-': changeZoom(-1); break;
      case '0': layout(null); break;
      case '1': layout(1); break;
      case 'r': rotate(90); break;
      case 'R': rotate(-90); break;
      default: return false;
    }
    return true;
  };
}
