/**
 * eLGU Sablayan — Deterministic Three.js 3D Cinematic World
 * Driven frame-by-frame by `renderAtTime(t)` for 100% deterministic
 * HyperFrames rendering at 30 FPS (1,140 frames, 38.000 seconds).
 *
 * Palette (Midnight Civic Tech):
 *   Midnight Navy:   #081B30
 *   Deep Black Navy: #030A14
 *   Digital Teal:    #139B9C
 *   Electric Cyan:   #59DFD4
 *   Warm Gold:       #D4AF37
 *   Soft White:      #E8EEF2
 */
import * as THREE from '/motion-graphics/node_modules/three/build/three.module.js';

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function smoothstep(edge0, edge1, x) {
  const t = clamp01((x - edge0) / (edge1 - edge0));
  return t * t * (3 - 2 * t);
}

function easeOutCubic(x) {
  const t = clamp01(x);
  return 1 - Math.pow(1 - t, 3);
}

function sceneWindow(t, start, end, fadeIn = 0.45, fadeOut = 0.45) {
  const inF = smoothstep(start, start + fadeIn, t);
  const outF = 1 - smoothstep(end - fadeOut, end, t);
  return clamp01(inF * outF);
}

// Seeded PRNG for 100% deterministic particle layout across frames/workers
function mulberry32(seed) {
  return function () {
    let t = (seed += 0x6d2b79f5);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export class ThreeWorld {
  constructor(canvas, width, height, impactTimes) {
    this.canvas = canvas;
    this.width = width;
    this.impactTimes = [0, ...impactTimes];
    this.height = height;

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
      preserveDrawingBuffer: true,
    });
    this.renderer.setPixelRatio(1);
    this.renderer.setSize(width, height, false);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.18;

    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2(0x030a14, 0.032);

    this.camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 140);
    this.camera.position.set(0, 0, 12);

    this._setupLights();
    this._setupParticles();
    this._setupOrbitalCore();
    this._setupSeal();
    this._setupLightning();
    this._setupScene01Scanner();
    this._setupScene08Ecosystem();
    this._setupScene09Finale();
  }

  _setupLights() {
    this.ambient = new THREE.AmbientLight(0x88c8e8, 0.55);
    this.scene.add(this.ambient);

    this.cyanLight = new THREE.PointLight(0x59dfd4, 3.8, 38, 1.5);
    this.cyanLight.position.set(-5, 4, 7);
    this.scene.add(this.cyanLight);

    this.goldLight = new THREE.PointLight(0xd4af37, 3.2, 42, 1.4);
    this.goldLight.position.set(6, -2, 8);
    this.scene.add(this.goldLight);

    this.rimLight = new THREE.DirectionalLight(0xe8eef2, 1.4);
    this.rimLight.position.set(0, 8, -10);
    this.scene.add(this.rimLight);
  }

  _setupParticles() {
    const rand = mulberry32(20260501);
    const count = 2000;
    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    this.particleBase = new Float32Array(count * 4); // r, theta, y, speed

    const cCyan = new THREE.Color(0x59dfd4);
    const cTeal = new THREE.Color(0x139b9c);
    const cGold = new THREE.Color(0xd4af37);

    for (let i = 0; i < count; i++) {
      const r = 1.8 + Math.pow(rand(), 0.72) * 18.0;
      const theta = rand() * Math.PI * 2;
      const y = (rand() - 0.5) * 14.0;
      const speed = 0.08 + rand() * 0.28;

      this.particleBase[i * 4 + 0] = r;
      this.particleBase[i * 4 + 1] = theta;
      this.particleBase[i * 4 + 2] = y;
      this.particleBase[i * 4 + 3] = speed;

      positions[i * 3 + 0] = Math.cos(theta) * r;
      positions[i * 3 + 1] = y;
      positions[i * 3 + 2] = Math.sin(theta) * r - 4;

      const pick = rand();
      const col = pick < 0.45 ? cCyan : pick < 0.78 ? cTeal : cGold;
      colors[i * 3 + 0] = col.r;
      colors[i * 3 + 1] = col.g;
      colors[i * 3 + 2] = col.b;
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));

    const mat = new THREE.PointsMaterial({
      size: 0.095,
      vertexColors: true,
      transparent: true,
      opacity: 0.85,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });

    this.particles = new THREE.Points(geo, mat);
    this.scene.add(this.particles);
  }

  _setupOrbitalCore() {
    this.coreGroup = new THREE.Group();
    this.scene.add(this.coreGroup);

    this.orbitalRings = [];
    const ringSpecs = [
      { r: 2.0, tube: 0.022, color: 0x59dfd4, tiltX: 0.4, tiltY: 0.2 },
      { r: 2.65, tube: 0.028, color: 0xd4af37, tiltX: -0.65, tiltY: 0.45 },
      { r: 3.35, tube: 0.016, color: 0x139b9c, tiltX: 1.05, tiltY: -0.3 },
    ];
    for (const s of ringSpecs) {
      const m = new THREE.Mesh(
        new THREE.TorusGeometry(s.r, s.tube, 16, 128),
        new THREE.MeshStandardMaterial({
          color: s.color,
          emissive: s.color,
          emissiveIntensity: 0.9,
          metalness: 0.7,
          roughness: 0.25,
          transparent: true,
          opacity: 0.8,
        })
      );
      m.rotation.set(s.tiltX, s.tiltY, 0);
      this.coreGroup.add(m);
      this.orbitalRings.push(m);
    }
  }

  _setupScene01Scanner() {
    this.s1Group = new THREE.Group();
    this.scene.add(this.s1Group);

    this.s1Rings = [];
    for (let i = 0; i < 4; i++) {
      const r = 1.6 + i * 0.75;
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(r, 0.018 + (i === 1 ? 0.014 : 0), 12, 96),
        new THREE.MeshBasicMaterial({
          color: i === 2 ? 0xd4af37 : 0x59dfd4,
          transparent: true,
          opacity: 0.72,
          blending: THREE.AdditiveBlending,
        })
      );
      this.s1Group.add(ring);
      this.s1Rings.push(ring);
    }

    // Converging horizontal scan beam
    this.s1Beam = new THREE.Mesh(
      new THREE.PlaneGeometry(14, 0.05),
      new THREE.MeshBasicMaterial({
        color: 0x59dfd4,
        transparent: true,
        opacity: 0.85,
        blending: THREE.AdditiveBlending,
        side: THREE.DoubleSide,
      })
    );
    this.s1Group.add(this.s1Beam);
  }

  _setupSeal() {
    this.seal = new THREE.Group();
    this.scene.add(this.seal);

    const bronze = new THREE.MeshStandardMaterial({
      color: 0xa1702e,
      emissive: 0x7c4516,
      emissiveIntensity: 0.35,
      metalness: 0.57,
      roughness: 0.27,
    });
    const body = new THREE.Mesh(new THREE.CylinderGeometry(1.45, 1.45, 0.24, 96), bronze);
    body.rotation.x = Math.PI / 2;
    this.seal.add(body);

    const rim = new THREE.Mesh(new THREE.TorusGeometry(1.43, 0.045, 10, 96), bronze);
    rim.position.z = 0.123;
    this.seal.add(rim);

    this.sealFace = new THREE.Mesh(new THREE.PlaneGeometry(2.73, 2.73),
      new THREE.MeshBasicMaterial({ transparent: true, toneMapped: false, fog: false, alphaTest: 0.06 }));
    this.sealFace.position.z = 0.135;
    this.seal.add(this.sealFace);
  }

  async loadSeal() {
    const texture = await new THREE.TextureLoader().loadAsync('/assets/official-logos/official_sablayan_seal.png');
    texture.colorSpace = THREE.SRGBColorSpace;
    this.sealFace.material.map = texture;
    this.sealFace.material.needsUpdate = true;
  }

  _setupLightning() {
    // Build tapered, multilayer bolts once. Animation only changes their intensity.
    this.lightning = new THREE.Group();
    this.scene.add(this.lightning);
    this.bolts = [];
    for (let index = 0; index < 4; index++) {
      const random = mulberry32(2578 + index * 1236);
      const ray = new THREE.Group();
      const main = [];
      for (let step = 0; step <= 16; step++) {
        const t = step / 16;
        main.push(new THREE.Vector3(3.8 - 2.25 * t, (random() - 0.5) * 0.50 * Math.sin(Math.PI * t), 0));
      }
      const branch = [main[7], new THREE.Vector3(2.43, 0.32, 0), new THREE.Vector3(2.07, 0.27, 0), new THREE.Vector3(1.71, 0.64, 0)];
      for (const path of [main, branch]) {
        for (const [width, color, opacity] of [[0.075, 0x329cff, 0.13], [0.024, 0x62bfff, 0.55], [0.009, 0xe9ffff, 0.95]]) {
          const vertices = [];
          for (let i = 1; i < path.length; i++) {
            const a = path[i - 1], b = path[i];
            const direction = b.clone().sub(a).normalize();
            const n = new THREE.Vector3(-direction.y, direction.x, 0).multiplyScalar(width);
            const p1 = a.clone().add(n), p2 = a.clone().sub(n);
            const p3 = b.clone().add(n), p4 = b.clone().sub(n);
            for (const p of [p1, p2, p3, p2, p4, p3]) vertices.push(p.x, p.y, 0);
          }
          const geometry = new THREE.BufferGeometry();
          geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
          const material = new THREE.MeshBasicMaterial({
            color, opacity, transparent: true, depthWrite: false,
            blending: THREE.AdditiveBlending, side: THREE.DoubleSide, toneMapped: false, fog: false,
          });
          const bolt = new THREE.Mesh(geometry, material);
          bolt.userData.peakOpacity = opacity * (path === branch ? 0.65 : 1);
          ray.add(bolt);
        }
      }
      ray.rotation.z = 0.52 + index * Math.PI / 2;
      this.lightning.add(ray);
      this.bolts.push(ray);
    }

    this.arcLight = new THREE.PointLight(0x65c6ff, 0, 13, 1.7);
    this.arcLight.position.set(0, 0.2, 1.8);
    this.scene.add(this.arcLight);
  }

  _setupScene08Ecosystem() {
    // 5 luminous orbital service nodes connected by beams to central digital core
    this.s8Group = new THREE.Group();
    this.scene.add(this.s8Group);

    this.s8Nodes = [];
    this.s8Beams = [];
    const radius = 3.9;
    for (let i = 0; i < 5; i++) {
      const angle = (i / 5) * Math.PI * 2 - Math.PI / 2;
      const x = Math.cos(angle) * radius;
      const y = Math.sin(angle) * radius * 0.46 - 0.15;
      const z = Math.sin(angle) * 1.0;

      const node = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.36, 1),
        new THREE.MeshStandardMaterial({
          color: 0x59dfd4,
          emissive: 0x139b9c,
          emissiveIntensity: 1.4,
          metalness: 0.6,
          roughness: 0.2,
        })
      );
      node.position.set(x, y, z);
      this.s8Group.add(node);
      this.s8Nodes.push(node);

      const lineGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(0, -0.15, 0),
        new THREE.Vector3(x, y, z),
      ]);
      const line = new THREE.Line(
        lineGeo,
        new THREE.LineBasicMaterial({
          color: 0xd4af37,
          transparent: true,
          opacity: 0.85,
        })
      );
      this.s8Group.add(line);
      this.s8Beams.push(line);
    }
  }

  _setupScene09Finale() {
    this.s9Group = new THREE.Group();
    this.scene.add(this.s9Group);

    this.s9PulseRing = new THREE.Mesh(
      new THREE.TorusGeometry(1.0, 0.04, 16, 128),
      new THREE.MeshBasicMaterial({
        color: 0xd4af37,
        transparent: true,
        opacity: 0.9,
        blending: THREE.AdditiveBlending,
      })
    );
    this.s9Group.add(this.s9PulseRing);

    this.s9Halo = new THREE.Mesh(
      new THREE.TorusGeometry(4.4, 0.02, 16, 128),
      new THREE.MeshBasicMaterial({
        color: 0xd4af37,
        transparent: true,
        opacity: 0.45,
        blending: THREE.AdditiveBlending,
      })
    );
    this.s9Group.add(this.s9Halo);
  }

  renderAtTime(t) {
    // 1. Update global particle field (deterministic motion + beat shimmer)
    const pos = this.particles.geometry.attributes.position.array;
    const count = pos.length / 3;
    const vortexPull = smoothstep(4.6, 6.2, t) * (1 - smoothstep(8.2, 9.2, t));
    const finaleExpand = smoothstep(34.0, 35.8, t);

    for (let i = 0; i < count; i++) {
      const r0 = this.particleBase[i * 4 + 0];
      const th0 = this.particleBase[i * 4 + 1];
      const y0 = this.particleBase[i * 4 + 2];
      const spd = this.particleBase[i * 4 + 3];

      const angle = th0 + t * spd * (1 + vortexPull * 1.6);
      const r = r0 * (1 - vortexPull * 0.42) + finaleExpand * 1.4;
      pos[i * 3 + 0] = Math.cos(angle) * r;
      pos[i * 3 + 1] = y0 + Math.sin(t * 0.7 + th0) * 0.35;
      pos[i * 3 + 2] = Math.sin(angle) * r - 4.5;
    }
    this.particles.geometry.attributes.position.needsUpdate = true;

    // A center-facing camera keeps the seal visible between the service panels.
    const awakening = this.impactTimes[1];
    const overview = this.impactTimes.at(-2);
    const finale = this.impactTimes.at(-1);
    const dolly = smoothstep(0, awakening, t) * (1 - smoothstep(8, 9, t));
    const pullback = smoothstep(overview, overview + 1.8, t);
    this.camera.position.set(0, 0, 11.8 - dolly * 1.9 + pullback * 0.7);
    this.camera.lookAt(0, 0, 0);

    const lastImpact = this.impactTimes.findLast(cue => cue <= t);
    const flash = Math.exp(-6 * (t - lastImpact));
    const service = t >= this.impactTimes[2] && t < overview;
    const signingFrame = smoothstep(finale, finale + 1.8, t);
    const sealScale = 1.17 - (service ? 0.16 : 0) + signingFrame * 0.12;
    this.seal.scale.setScalar(sealScale);
    this.seal.rotation.set(-0.11 + Math.sin(t * 0.62) * 0.08, Math.sin(t * 0.88 + 0.45) * 0.31, 0);
    this.seal.position.y = signingFrame * 1.27;

    this.arcLight.intensity = 2.2 + flash * 31;
    this.lightning.position.y = this.seal.position.y;
    this.bolts.forEach((ray, index) => {
      const drift = Math.sin(t * 1.15 + index * 1.4);
      const wave = Math.pow(0.5 + 0.5 * Math.sin(t * 6.2 + index * 1.9), 3);
      const strength = (0.19 + 0.31 * wave + 0.65 * flash) * (1 - signingFrame * 0.25);
      ray.rotation.z = 0.52 + index * Math.PI / 2 + drift * 0.18;
      for (const layer of ray.children) layer.material.opacity = layer.userData.peakOpacity * strength;
    });

    this.coreGroup.scale.setScalar(1 + flash * 0.035);
    this.coreGroup.position.y = this.seal.position.y;
    this.orbitalRings.forEach((ring, index) => {
      ring.rotation.z = t * (0.36 + index * 0.18) * (index % 2 === 0 ? 1 : -1);
      ring.material.opacity = 0.19 + 0.12 * flash + (service ? 0 : 0.18);
    });

    // 4. Scene 01 Scanner (0–5s)
    const w1 = sceneWindow(t, 0.0, 5.1, 0.4, 0.45);
    this.s1Group.visible = w1 > 0.01;
    if (this.s1Group.visible) {
      this.s1Group.scale.setScalar(0.75 + easeOutCubic(t / 1.4) * 0.35);
      this.s1Rings.forEach((r, idx) => {
        r.rotation.z = t * (0.55 + idx * 0.22) * (idx % 2 === 0 ? 1 : -1);
        r.rotation.x = Math.sin(t * 0.9 + idx) * 0.32;
        r.material.opacity = w1 * 0.72;
      });
      this.s1Beam.position.y = Math.sin(t * 2.6) * 2.4;
      this.s1Beam.material.opacity = w1 * 0.78;
    }

    // Scene 08 Ecosystem
    const w8 = sceneWindow(t, overview, finale, 0.5, 0.45);
    this.s8Group.visible = w8 > 0.01;
    if (this.s8Group.visible) {
      this.s8Group.rotation.y = (t - overview) * 0.18;
      this.s8Nodes.forEach((n, idx) => {
        n.rotation.set(t * 0.9, t * 1.1 + idx, 0);
        n.scale.setScalar(0.4 + w8 * 0.75);
      });
      this.s8Beams.forEach((b) => {
        b.material.opacity = w8 * (0.65 + 0.25 * Math.sin(t * 8));
      });
    }

    // Scene 09 Grand Finale
    const w9 = smoothstep(finale, finale + 0.6, t);
    this.s9Group.visible = w9 > 0.01;
    if (this.s9Group.visible) {
      const burst = clamp01((t - finale) / 1.8);
      this.s9PulseRing.scale.setScalar(0.4 + easeOutCubic(burst) * 11.5);
      this.s9PulseRing.material.opacity = (1 - burst) * 0.9;
      this.s9Halo.rotation.z = t * 0.12;
      this.s9Halo.material.opacity = w9 * 0.42;
    }

    this.renderer.render(this.scene, this.camera);
  }
}
