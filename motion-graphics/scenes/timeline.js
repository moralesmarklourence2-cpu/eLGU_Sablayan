/**
 * eLGU Sablayan — Master GSAP + Three.js Cinematic Timeline (38.000s @ 30 FPS)
 * Registers a paused GSAP timeline on `window.__timelines["root"]` for HyperFrames.
 */
import { ThreeWorld } from '/motion-graphics/components/three-world.js';

const DURATION = 38.0;

async function initComposition() {
  const response = await fetch('/assets/audio/launch-edit.json');
  if (!response.ok) throw new Error('Cannot load the music edit');
  const edit = await response.json();
  const cues = edit.accent_frames.map(frame => frame / edit.fps);
  const [awakening, , , , , , overview, finale] = cues;
  const rootEl = document.getElementById('root-comp');
  const stageEl = document.getElementById('stage');
  const canvasEl = document.getElementById('three-canvas');

  const compW = parseInt(rootEl.dataset.width || '1920', 10);
  const compH = parseInt(rootEl.dataset.height || '1080', 10);

  // Scale logical 1920x1080 HUD stage crisply to composition size (1x for 1080p, 2x for 4K)
  function applyStageScale() {
    const scaleX = window.innerWidth / 1920;
    const scaleY = window.innerHeight / 1080;
    const scale = Math.min(scaleX, scaleY) || compW / 1920;
    stageEl.style.transform = `scale(${scale})`;
  }
  applyStageScale();
  window.addEventListener('resize', applyStageScale);

  // Initialize deterministic Three.js WebGL world at full composition resolution
  let world = null;
  try {
    const dpr = window.devicePixelRatio || 1;
    world = new ThreeWorld(canvasEl, Math.round(compW * dpr), Math.round(compH * dpr), cues);
    await world.loadSeal();
  } catch (err) {
    console.warn('[ThreeWorld] WebGL init fallback:', err);
  }

  const clock = { t: 0 };
  const tl = gsap.timeline({ paused: true });

  // Master continuous 3D clock driver (0 -> 38s linear)
  tl.to(
    clock,
    {
      t: DURATION,
      duration: DURATION,
      ease: 'none',
      onUpdate: () => {
        if (world) world.renderAtTime(clock.t);
      },
    },
    0
  );

  // Persistent HUD frame subtle fade-in
  tl.to('.hud-frame', { opacity: 1, duration: 0.8, ease: 'power2.out' }, 0.2);

  // Music-synchronized light pulses on major beat impacts
  const impactTimes = [5.0, 9.0, 13.0, 17.0, 21.0, 25.0, 29.0];
  for (const imp of impactTimes) {
    tl.fromTo(
      '#pulse-overlay',
      { opacity: 0.26 },
      { opacity: 0, duration: 0.65, ease: 'power2.out' },
      imp
    );
  }

  // =========================================================================
  // SCENE 01 — INTELLIGENT SYSTEM ACKNOWLEDGMENT (00:00 – 00:05)
  // =========================================================================
  tl.set('#scene-01', { visibility: 'visible', opacity: 1 }, 0);
  tl.fromTo(
    '#s1-pill',
    { opacity: 0, y: 18, scale: 0.94 },
    { opacity: 1, y: 0, scale: 1, duration: 0.55, ease: 'power3.out' },
    0.55
  );
  tl.fromTo(
    '#s1-scan',
    { opacity: 0, scaleX: 0.1 },
    { opacity: 1, scaleX: 1, duration: 0.65, ease: 'power2.out' },
    0.9
  );
  tl.fromTo(
    '#s1-title',
    { opacity: 0, y: 26, scale: 1.07 },
    { opacity: 1, y: 0, scale: 1, duration: 0.75, ease: 'power3.out' },
    1.55
  );
  tl.fromTo(
    '#s1-sub',
    { opacity: 0, y: 16 },
    { opacity: 1, y: 0, duration: 0.6, ease: 'power2.out' },
    3.15
  );
  tl.to(
    '#scene-01',
    { opacity: 0, scale: 1.06, duration: 0.45, ease: 'power2.in' },
    4.55
  );
  tl.set('#scene-01', { visibility: 'hidden' }, awakening);

  // =========================================================================
  // SCENE 02 — DIGITAL AWAKENING (00:05 – 00:09)
  // =========================================================================
  tl.set('#scene-02', { visibility: 'visible', opacity: 1 }, awakening);
  tl.fromTo('.awakening-wrap', { opacity: 0, x: -36 }, {
    opacity: 1, x: 0, duration: 0.6, ease: 'power2.out',
  }, awakening);
  tl.to('#scene-02', { opacity: 0, duration: 0.32 }, cues[1] - 0.32);
  tl.set('#scene-02', { visibility: 'hidden' }, cues[1]);

  edit.service_end_frames.forEach((endFrame, index) => {
    const start = cues[index + 1];
    const end = endFrame / edit.fps;
    const scene = '#scene-0' + (index + 3);
    const direction = index % 2 === 0 ? 1 : -1;
    tl.set(scene, { visibility: 'visible', opacity: 1 }, start);
    tl.fromTo(scene + ' .service-glass-card', { x: -36 * direction }, {
      x: 0, duration: 0.32, ease: 'power3.out',
    }, start);
    tl.fromTo(scene + ' .service-showcase', { x: 44 * direction, rotateY: -11 * direction, scale: 0.94 }, {
      x: 0, rotateY: 0, scale: 1, duration: 0.4, ease: 'power3.out',
    }, start);
    tl.fromTo(scene + ' .service-showcase img', { y: 14, scale: 0.985 }, {
      y: 0, scale: 1, stagger: 0.075, duration: 0.42, ease: 'power2.out',
    }, start);
    tl.set(scene, { visibility: 'hidden', opacity: 0 }, end);
  });

  // SCENE 08 — UNIFIED DIGITAL ECOSYSTEM (00:28 – 00:34)
  // =========================================================================
  tl.set('#scene-08', { visibility: 'visible', opacity: 1 }, overview);
  tl.fromTo(
    '#s8-head',
    { opacity: 0, y: -24 },
    { opacity: 1, y: 0, duration: 0.75, ease: 'power3.out' },
    29.15
  );
  tl.fromTo(
    '.eco-node',
    { opacity: 0, y: 36, scale: 0.9 },
    {
      opacity: 1,
      y: 0,
      scale: 1,
      duration: 0.65,
      stagger: 0.14,
      ease: 'power3.out',
    },
    29.45
  );
  tl.to(
    '#scene-08',
    { opacity: 0, scale: 0.94, duration: 0.45, ease: 'power2.in' },
    33.55
  );
  tl.set('#scene-08', { visibility: 'hidden' }, finale);

  // =========================================================================
  // SCENE 09 — GRAND FINALE (00:34 – 00:38, Holdable Final Frame)
  // =========================================================================
  tl.fromTo(
    '#gold-flash',
    { opacity: 0.92 },
    { opacity: 0, duration: 1.1, ease: 'power2.out' },
    34.0
  );
  tl.set('#scene-09', { visibility: 'visible', opacity: 1 }, finale);
  tl.fromTo(
    '#s9-logos',
    { opacity: 0, scale: 0.85, y: 16 },
    { opacity: 1, scale: 1, y: 0, duration: 0.75, ease: 'power3.out' },
    34.15
  );
  tl.fromTo(
    '#s9-title',
    { opacity: 0, y: 26, scale: 0.94 },
    { opacity: 1, y: 0, scale: 1, duration: 0.8, ease: 'power3.out' },
    34.45
  );
  tl.fromTo(
    '#s9-tagline',
    { opacity: 0, y: 16 },
    { opacity: 1, y: 0, duration: 0.65, ease: 'power2.out' },
    34.85
  );
  tl.fromTo(
    '#s9-badge',
    { opacity: 0, scale: 0.86 },
    { opacity: 1, scale: 1, duration: 0.65, ease: 'back.out(1.4)' },
    35.15
  );
  tl.fromTo(
    '#s9-strip',
    { opacity: 0, y: 12 },
    { opacity: 1, y: 0, duration: 0.6, ease: 'power2.out' },
    35.45
  );

  // Render initial frame immediately
  if (world) world.renderAtTime(0);

  window.__timelines = window.__timelines || {};
  window.__timelines['root'] = tl;
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initComposition);
} else {
  initComposition();
}
