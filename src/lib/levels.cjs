const { levels, stripe, welcomeHeading } = require('../../etc/default/levels.json');
const [dawkins, nietzsche, samuel, genesis, exodus, yue] = levels;
const selectableLevels = levels.filter(level => level !== samuel);
const freeMaximum = exodus.energy;

function levelAt(energy = genesis.energy, samuelMode = false) {
  if (samuelMode) return samuel;
  if (energy <= 0) return dawkins;
  if (energy < samuel.energy) return nietzsche;
  if (energy < genesis.energy) return genesis;
  return selectableLevels.findLast(level => energy >= level.energy) || genesis;
}

function themeEnergy(theme) {
  if (theme === 'yhwh') return genesis.energy;
  if (theme === 'pro') return exodus.energy;
  return selectableLevels.find(level => level.id === theme && !level.offer)?.energy;
}

function freeEnergy({ mode, theme, energy }) {
  // Earlier profiles could select Samuel manually. Keep conversation available in Genesis.
  if (mode === 'samuel') return genesis.energy;
  const modeEnergy = themeEnergy(mode);
  const amount = Number(energy ?? genesis.energy);
  if (modeEnergy !== undefined) return amount >= 0 && amount <= freeMaximum && levelAt(amount).id === levelAt(modeEnergy).id ? amount : modeEnergy;
  if (theme === 'samuel') return genesis.energy;
  if (theme === 'dawkins') return 0;
  // Older settings used Nietzsche for the entire range below 100.
  if (theme === 'nietzsche') return amount > 0 && amount < samuel.energy ? amount : nietzsche.energy;
  if (['genesis', 'exodus', 'pro'].includes(theme)) {
    return amount <= freeMaximum && levelAt(amount).id === theme ? amount : themeEnergy(theme);
  }
  if (theme === 'yhwh' && amount >= samuel.energy && amount < genesis.energy) return nietzsche.energy;
  return Number.isFinite(amount) ? Math.max(0, Math.min(freeMaximum, amount)) : genesis.energy;
}

function unlockedLevels(energy) {
  return selectableLevels.filter(level => level.energy <= energy);
}

function songEmbedURL(song) {
  const watch = new URL(song);
  const player = new URL(`https://www.youtube.com/embed/${watch.searchParams.get('v')}`);
  player.searchParams.set('autoplay', '1');
  const start = watch.searchParams.get('t');
  if (start) player.searchParams.set('start', start.replace(/s$/, ''));
  return player;
}

function editionState(value) {
  // The previous premium slot carries over to 曰. The older 120 slot
  // continues to select Exodus.
  const unlocked = value?.unlocked === yue.energy ? yue.energy : freeMaximum;
  const selected = value?.selected === exodus.energy || (unlocked === yue.energy && value?.selected === yue.energy)
    ? value.selected : undefined;
  return { unlocked, selected };
}

function nextUpgrade(unlocked) {
  return levels.find(level => level.offer && level.energy > unlocked);
}

function unstealUpgrade(value) {
  const { unlocked, selected } = editionState(value);
  if (unlocked !== yue.energy) return;
  return { unlocked: freeMaximum, selected: selected === yue.energy ? freeMaximum : selected };
}

function createLevelAsides() {
  const positions = new Map();
  return level => {
    const asides = level.asides;
    if (!asides?.length) return;
    const position = positions.get(level.id) ?? Math.floor(Math.random() * asides.length);
    positions.set(level.id, (position + 1) % asides.length);
    return asides[position];
  };
}

function addressCopy(text, level, nameIndex = 0) {
  const names = level.names;
  return names ? text?.replace(/\bAbe\b/gi, () => names[nameIndex % names.length]) : text;
}

module.exports = { levels, stripe, welcomeHeading, levelAt, themeEnergy, freeEnergy, freeMaximum, unlockedLevels, songEmbedURL, editionState, nextUpgrade, unstealUpgrade, createLevelAsides, addressCopy };
