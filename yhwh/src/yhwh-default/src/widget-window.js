export function createWidgetWindow(element, { preferenceKey, floatWidth }) {
  const workspace = element.parentElement;
  const edge = 12;
  let preference = localStorage.getItem(preferenceKey);
  let enabled = false, autoFloat = false, position, drag;

  function place() {
    const floating = element.dataset.placement === 'floating';
    if (!floating || !position) { element.style.inset = ''; return; }
    const x = Math.max(edge, Math.min(position.x, workspace.clientWidth - element.offsetWidth - edge));
    const y = Math.max(edge, Math.min(position.y, workspace.clientHeight - element.offsetHeight - edge));
    element.style.inset = `${y}px auto auto ${x}px`;
  }

  function update() {
    if (!enabled) {
      delete element.dataset.placement;
    } else {
      const floating = preference === 'floating' || (preference !== 'docked' && autoFloat && workspace.clientWidth >= floatWidth);
      element.dataset.placement = floating ? 'floating' : 'docked';
      const button = element.querySelector('[data-place-widget]');
      const label = floating ? 'Dock' : 'Float';
      if (button && button.textContent !== label) {
        button.textContent = label;
        button.title = floating ? 'Dock widget below the document' : 'Float widget over the workspace';
      }
    }
    place();
  }

  element.addEventListener('click', event => {
    if (!event.target.closest('[data-place-widget]')) return;
    preference = element.dataset.placement === 'floating' ? 'docked' : 'floating';
    localStorage.setItem(preferenceKey, preference);
    update();
  });
  element.addEventListener('pointerdown', event => {
    if (drag || event.button !== 0 || element.dataset.placement !== 'floating' || !event.target.closest('[data-widget-drag]') || event.target.closest('button')) return;
    const bounds = element.getBoundingClientRect();
    drag = { id: event.pointerId, x: event.clientX - bounds.left, y: event.clientY - bounds.top };
    element.setPointerCapture(event.pointerId);
  });
  element.addEventListener('pointermove', event => {
    if (event.pointerId !== drag?.id) return;
    const bounds = workspace.getBoundingClientRect();
    if (!bounds.width) return;
    const scale = bounds.width / workspace.clientWidth;
    position = { x: (event.clientX - bounds.left - drag.x) / scale, y: (event.clientY - bounds.top - drag.y) / scale };
    place();
  });
  element.addEventListener('lostpointercapture', event => {
    if (event.target === element && event.pointerId === drag?.id) drag = undefined;
  });
  const observer = new ResizeObserver(update);
  observer.observe(workspace);
  observer.observe(element);

  return { set(widgetsVisible, floatIfSpacious) { enabled = widgetsVisible; autoFloat = floatIfSpacious; update(); } };
}
