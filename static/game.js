/**
 * AstroMath Invaders — Motor Arcade HTML5 Canvas (60 FPS) + Cliente API
 * Combina formación Space Invaders (1978), picadas Galaga (1981), OVNI bonus,
 * sintetizador Web Audio API, Estación Matemática y vistas de Récords/Analítica.
 */

(() => {
  "use strict";

  const CANVAS_WIDTH = 840;
  const CANVAS_HEIGHT = 560;
  const FIXED_MAX_DT = 0.05; // Evita saltos grandes al cambiar de pestaña

  const MODE_LABELS = {
    basico: "BÁSICO",
    intermedio: "INTERMEDIO",
    avanzado: "AVANZADO",
  };

  // =========================================================================
  // SINTETIZADOR RETRO CON WEB AUDIO API (SIN ARCHIVOS EXTERNOS)
  // =========================================================================
  class RetroAudio {
    constructor() {
      this.ctx = null;
      this.enabled = true;
    }

    ensureContext() {
      if (!this.enabled) return null;
      if (!this.ctx) {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return null;
        this.ctx = new AudioCtx();
      }
      if (this.ctx.state === "suspended") {
        this.ctx.resume().catch(() => {});
      }
      return this.ctx;
    }

    playTone({ freq = 440, endFreq = null, duration = 0.12, type = "square", gain = 0.09, delay = 0 }) {
      const ctx = this.ensureContext();
      if (!ctx) return;

      const now = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const amp = ctx.createGain();

      osc.type = type;
      osc.frequency.setValueAtTime(freq, now);
      if (endFreq !== null) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(25, endFreq), now + duration);
      }

      amp.gain.setValueAtTime(0.0001, now);
      amp.gain.linearRampToValueAtTime(gain, now + 0.01);
      amp.gain.exponentialRampToValueAtTime(0.0001, now + duration);

      osc.connect(amp);
      amp.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + duration + 0.02);
    }

    laser() {
      this.playTone({ freq: 880, endFreq: 210, duration: 0.1, type: "square", gain: 0.07 });
    }

    enemyHit() {
      this.playTone({ freq: 240, endFreq: 55, duration: 0.14, type: "sawtooth", gain: 0.09 });
    }

    diveAlert() {
      this.playTone({ freq: 620, endFreq: 310, duration: 0.22, type: "triangle", gain: 0.08 });
    }

    ufoBonus() {
      this.playTone({ freq: 523, endFreq: 1046, duration: 0.16, type: "sine", gain: 0.1 });
      this.playTone({ freq: 784, endFreq: 1318, duration: 0.18, type: "sine", gain: 0.09, delay: 0.09 });
    }

    playerHit() {
      this.playTone({ freq: 180, endFreq: 42, duration: 0.34, type: "sawtooth", gain: 0.14 });
    }

    waveClear() {
      [523.25, 659.25, 783.99, 1046.5].forEach((f, idx) => {
        this.playTone({ freq: f, duration: 0.14, type: "triangle", gain: 0.09, delay: idx * 0.08 });
      });
    }

    mathCorrect() {
      this.playTone({ freq: 587.33, duration: 0.12, type: "sine", gain: 0.1 });
      this.playTone({ freq: 880.0, duration: 0.2, type: "sine", gain: 0.1, delay: 0.1 });
    }

    mathWrong() {
      this.playTone({ freq: 220, endFreq: 140, duration: 0.22, type: "sawtooth", gain: 0.09 });
    }
  }

  const sfx = new RetroAudio();

  // =========================================================================
  // REFERENCIAS DOM
  // =========================================================================
  const canvas = document.getElementById("gameCanvas");
  const ctx = canvas.getContext("2d");

  const dom = {
    navButtons: document.querySelectorAll(".nav-btn"),
    views: {
      play: document.getElementById("view-play"),
      highscores: document.getElementById("view-highscores"),
      analytics: document.getElementById("view-analytics"),
    },
    playerAlias: document.getElementById("playerAlias"),
    modeSelect: document.getElementById("modeSelect"),
    levelSelect: document.getElementById("levelSelect"),
    btnStartGame: document.getElementById("btnStartGame"),
    btnPauseGame: document.getElementById("btnPauseGame"),
    btnToggleAudio: document.getElementById("btnToggleAudio"),

    hudScore: document.getElementById("hudScore"),
    hudLives: document.getElementById("hudLives"),
    hudModeLevel: document.getElementById("hudModeLevel"),
    hudDdaBadge: document.getElementById("hudDdaBadge"),
    hudAccuracy: document.getElementById("hudAccuracy"),
    hudStreak: document.getElementById("hudStreak"),
    hudDdaFeedback: document.getElementById("hudDdaFeedback"),

    canvasOverlay: document.getElementById("canvasOverlay"),
    overlayTitle: document.getElementById("overlayTitle"),
    overlaySubtitle: document.getElementById("overlaySubtitle"),
    overlayStats: document.getElementById("overlayStats"),
    btnOverlayPrimary: document.getElementById("btnOverlayPrimary"),
    btnSaveHighscore: document.getElementById("btnSaveHighscore"),
    btnOverlaySecondary: document.getElementById("btnOverlaySecondary"),

    btnTouchLeft: document.getElementById("btnTouchLeft"),
    btnTouchRight: document.getElementById("btnTouchRight"),
    btnTouchFire: document.getElementById("btnTouchFire"),

    mathModal: document.getElementById("mathModal"),
    mathModalBadge: document.getElementById("mathModalBadge"),
    mathModalTopic: document.getElementById("mathModalTopic"),
    mathMicroLesson: document.getElementById("mathMicroLesson"),
    mathEnunciado: document.getElementById("mathEnunciado"),
    mathToleranceNote: document.getElementById("mathToleranceNote"),
    btnShowHint: document.getElementById("btnShowHint"),
    mathHintBox: document.getElementById("mathHintBox"),
    mathAnswerForm: document.getElementById("mathAnswerForm"),
    mathAnswerInput: document.getElementById("mathAnswerInput"),
    btnSubmitMath: document.getElementById("btnSubmitMath"),
    btnGiveUpMath: document.getElementById("btnGiveUpMath"),
    mathAttemptsInfo: document.getElementById("mathAttemptsInfo"),
    mathTimerDisplay: document.getElementById("mathTimerDisplay"),
    mathFeedbackBox: document.getElementById("mathFeedbackBox"),
    mathExplanationBox: document.getElementById("mathExplanationBox"),
    mathDdaBox: document.getElementById("mathDdaBox"),
    btnNextWave: document.getElementById("btnNextWave"),

    hsModeFilter: document.getElementById("hsModeFilter"),
    btnRefreshHighscores: document.getElementById("btnRefreshHighscores"),
    highscoresBody: document.getElementById("highscoresBody"),

    anAliasFilter: document.getElementById("anAliasFilter"),
    anModeFilter: document.getElementById("anModeFilter"),
    btnRefreshAnalytics: document.getElementById("btnRefreshAnalytics"),
    kpiMastery: document.getElementById("kpiMastery"),
    kpiMathAcc: document.getElementById("kpiMathAcc"),
    kpiRecords: document.getElementById("kpiRecords"),
    kpiMathTime: document.getElementById("kpiMathTime"),
    kpiShotAcc: document.getElementById("kpiShotAcc"),
    kpiHintRate: document.getElementById("kpiHintRate"),
    kpiStrongest: document.getElementById("kpiStrongest"),
    kpiWeakest: document.getElementById("kpiWeakest"),
    modeBreakdownGrid: document.getElementById("modeBreakdownGrid"),
    topicMasteryList: document.getElementById("topicMasteryList"),
    recentRecordsBody: document.getElementById("recentRecordsBody"),
  };

  // =========================================================================
  // ESTADO CENTRAL DEL JUEGO
  // =========================================================================
  const state = {
    phase: "idle", // idle | playing | paused | math | gameover | victory
    sessionId: null,
    challengeId: null,
    playerAlias: "NovaPilot",
    modo: "basico",
    nivel: 1,
    tema: "",
    difficultyMod: 1.0,
    ddaStatus: "equilibrado",
    ddaFeedback: "",

    score: 0,
    lives: 3,
    streakCorrect: 0,
    streakWrong: 0,
    totalShotsFired: 0,
    totalShotsHit: 0,
    waveShotsFired: 0,
    waveShotsHit: 0,
    waveElapsedSec: 0,
    highscoreSaved: false,

    waveConfig: null,
    mathStation: null,
    mathStartTs: 0,
    mathAttemptsUsed: 0,
    mathUsedHint: false,
    mathTimerHandle: null,
    pendingNextLevel: null,
    pendingModeCompleted: false,

    // Entidades del Canvas
    stars: [],
    player: {
      x: CANVAS_WIDTH / 2 - 22,
      y: CANVAS_HEIGHT - 46,
      w: 44,
      h: 22,
      speed: 370,
      cooldown: 0,
      invulnTimer: 0,
    },
    keys: {
      left: false,
      right: false,
      fire: false,
    },
    playerBullets: [],
    enemyBullets: [],
    enemies: [],
    formationDir: 1,
    enemyFireTimer: 0,
    diveTimer: 0,
    ufoTimer: 0,
    ufo: null,
    bunkers: [],
    particles: [],
    floatingTexts: [],
    animClock: 0,
  };

  // Inicializar estrellas parallax de fondo
  function initStars() {
    state.stars = Array.from({ length: 85 }, () => ({
      x: Math.random() * CANVAS_WIDTH,
      y: Math.random() * CANVAS_HEIGHT,
      size: Math.random() < 0.25 ? 2 : 1.2,
      speed: 14 + Math.random() * 44,
      alpha: 0.35 + Math.random() * 0.65,
    }));
  }

  function createBunkers() {
    const bunkers = [];
    const count = 4;
    const blockSize = 9;
    const cols = 7;
    const rows = 4;
    const bunkerWidth = cols * blockSize;
    const spacing = (CANVAS_WIDTH - count * bunkerWidth) / (count + 1);
    const baseY = CANVAS_HEIGHT - 118;

    for (let i = 0; i < count; i += 1) {
      const startX = spacing + i * (bunkerWidth + spacing);
      for (let r = 0; r < rows; r += 1) {
        for (let c = 0; c < cols; c += 1) {
          // Arco inferior estilo Space Invaders
          if (r === rows - 1 && c >= 2 && c <= 4) continue;
          if (r === 0 && (c === 0 || c === cols - 1)) continue;
          bunkers.push({
            x: startX + c * blockSize,
            y: baseY + r * blockSize,
            w: blockSize,
            h: blockSize,
            hp: 2,
          });
        }
      }
    }
    state.bunkers = bunkers;
  }

  function spawnWaveEntities(waveConfig) {
    state.player.x = CANVAS_WIDTH / 2 - state.player.w / 2;
    state.player.cooldown = 0;
    state.player.invulnTimer = 1.0;

    state.playerBullets = [];
    state.enemyBullets = [];
    state.particles = [];
    state.floatingTexts = [];
    state.ufo = null;

    state.formationDir = 1;
    state.enemyFireTimer = waveConfig.enemy_fire_interval_ms / 1000;
    state.diveTimer = waveConfig.galaga_dive_interval_ms / 1000;
    state.ufoTimer = waveConfig.ufo_spawn_interval_ms / 1000;

    state.waveShotsFired = 0;
    state.waveShotsHit = 0;
    state.waveElapsedSec = 0;

    createBunkers();

    const rows = waveConfig.enemy_rows;
    const cols = waveConfig.enemy_cols;
    const enemyW = 34;
    const enemyH = 24;
    const gapX = 20;
    const gapY = 18;
    const totalW = cols * enemyW + (cols - 1) * gapX;
    const startX = Math.max(40, (CANVAS_WIDTH - totalW) / 2);
    const startY = 74;

    const enemies = [];
    for (let r = 0; r < rows; r += 1) {
      const tier = r === 0 ? "commander" : r === 1 ? "butterfly" : "bee";
      const color = r === 0 ? "#fb7185" : r === 1 ? "#a78bfa" : "#22d3ee";
      for (let c = 0; c < cols; c += 1) {
        const homeX = startX + c * (enemyW + gapX);
        const homeY = startY + r * (enemyH + gapY);
        enemies.push({
          id: `${r}-${c}`,
          row: r,
          col: c,
          tier,
          color,
          w: enemyW,
          h: enemyH,
          x: homeX,
          y: homeY,
          homeX,
          homeY,
          alive: true,
          mode: "formation", // formation | diving | returning
          diveAge: 0,
          diveOriginX: homeX,
          diveAmp: 75 + Math.random() * 55,
          diveFreq: 3.1 + Math.random() * 1.4,
          diveFired: false,
          points: waveConfig.points_per_enemy + (rows - 1 - r) * 10,
        });
      }
    }
    state.enemies = enemies;
  }

  // =========================================================================
  // UTILIDADES DE INTERFAZ Y HUD
  // =========================================================================
  function formatTopicName(topic) {
    if (!topic) return "—";
    return String(topic)
      .replace(/_/g, " ")
      .replace(/\b\w/g, (ch) => ch.toUpperCase());
  }

  function updateHud() {
    dom.hudScore.textContent = String(state.score).padStart(5, "0");
    dom.hudLives.textContent = state.lives > 0 ? Array(state.lives).fill("▲").join(" ") : "✕";
    dom.hudModeLevel.textContent = `${MODE_LABELS[state.modo] || state.modo.toUpperCase()} · N${state.nivel}`;

    const ddaLabel = `${state.difficultyMod.toFixed(2)}x · ${state.ddaStatus.toUpperCase()}`;
    dom.hudDdaBadge.textContent = ddaLabel;
    dom.hudDdaBadge.className = `dda-badge dda-${state.ddaStatus}`;

    const acc = state.totalShotsFired > 0
      ? Math.round((state.totalShotsHit / state.totalShotsFired) * 100)
      : 0;
    dom.hudAccuracy.textContent = `${acc}%`;
    dom.hudStreak.textContent = String(state.streakCorrect);

    if (state.ddaFeedback) {
      dom.hudDdaFeedback.textContent = state.ddaFeedback;
    }
  }

  function showOverlay({
    title,
    subtitle,
    primaryLabel,
    onPrimary,
    showSave = false,
    showAnalyticsBtn = false,
    stats = null,
  }) {
    dom.overlayTitle.textContent = title;
    dom.overlaySubtitle.textContent = subtitle;
    dom.btnOverlayPrimary.textContent = primaryLabel;
    dom.btnOverlayPrimary.onclick = onPrimary;

    if (stats && stats.length > 0) {
      dom.overlayStats.innerHTML = stats
        .map(
          (item) =>
            `<div class="overlay-stat-item"><span>${item.label}</span><strong>${item.value}</strong></div>`
        )
        .join("");
      dom.overlayStats.classList.remove("hidden");
    } else {
      dom.overlayStats.classList.add("hidden");
    }

    dom.btnSaveHighscore.classList.toggle("hidden", !showSave);
    dom.btnSaveHighscore.disabled = state.highscoreSaved;
    dom.btnSaveHighscore.textContent = state.highscoreSaved ? "Récord Guardado ✓" : "Guardar Récord";
    dom.btnOverlaySecondary.classList.toggle("hidden", !showAnalyticsBtn);
    dom.canvasOverlay.classList.remove("hidden");
  }

  function hideOverlay() {
    dom.canvasOverlay.classList.add("hidden");
  }

  function switchView(viewName) {
    dom.navButtons.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });
    Object.entries(dom.views).forEach(([key, el]) => {
      el.classList.toggle("active", key === viewName);
    });

    if (viewName !== "play" && state.phase === "playing") {
      togglePause(true);
    }
    if (viewName === "highscores") {
      fetchAndRenderHighscores();
    } else if (viewName === "analytics") {
      fetchAndRenderAnalytics();
    }
  }

  // =========================================================================
  // COMUNICACIÓN CON BACKEND FASTAPI
  // =========================================================================
  async function startNewMission() {
    sfx.ensureContext();
    state.playerAlias = (dom.playerAlias.value || "NovaPilot").trim();
    state.modo = dom.modeSelect.value;
    state.nivel = Number(dom.levelSelect.value) || 1;
    state.sessionId = null;
    state.score = 0;
    state.lives = 3;
    state.streakCorrect = 0;
    state.streakWrong = 0;
    state.totalShotsFired = 0;
    state.totalShotsHit = 0;
    state.highscoreSaved = false;
    state.difficultyMod = 1.0;

    await loadLevelFromBackend({ useExplicitMod: false });
  }

  async function loadLevelFromBackend({ useExplicitMod = true } = {}) {
    dom.btnStartGame.disabled = true;
    try {
      const payload = {
        player_alias: state.playerAlias,
        modo: state.modo,
        nivel: state.nivel,
        session_id: state.sessionId,
      };
      if (useExplicitMod) {
        payload.difficulty_mod = state.difficultyMod;
      }

      const res = await fetch("/api/start-level", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Error HTTP ${res.status}`);
      }

      const data = await res.json();
      state.sessionId = data.session_id;
      state.challengeId = data.challenge_id;
      state.modo = data.modo;
      state.nivel = data.nivel;
      state.tema = data.tema;
      state.difficultyMod = data.difficulty_mod;
      state.waveConfig = data.wave_config;
      state.mathStation = data.math_station;
      state.ddaStatus = data.wave_config.dda_status;
      state.ddaFeedback = data.wave_config.dda_feedback;

      dom.modeSelect.value = state.modo;
      dom.levelSelect.value = String(state.nivel);

      spawnWaveEntities(state.waveConfig);
      state.phase = "playing";
      dom.btnPauseGame.disabled = false;
      dom.btnPauseGame.textContent = "Pausar";
      hideOverlay();
      updateHud();
    } catch (err) {
      showOverlay({
        title: "ERROR DE CONEXIÓN",
        subtitle: `No se pudo iniciar la misión: ${err.message}`,
        primaryLabel: "Reintentar",
        onPrimary: () => startNewMission(),
      });
    } finally {
      dom.btnStartGame.disabled = false;
    }
  }

  // =========================================================================
  // ESTACIÓN MATEMÁTICA (MICRO-LECCIÓN -> RETO -> PISTA -> EVALUACIÓN)
  // =========================================================================
  function openMathStation() {
    state.phase = "math";
    state.keys.left = false;
    state.keys.right = false;
    state.keys.fire = false;
    dom.btnPauseGame.disabled = true;

    const station = state.mathStation;
    state.mathAttemptsUsed = 0;
    state.mathUsedHint = false;
    state.mathStartTs = performance.now();
    state.pendingNextLevel = null;
    state.pendingModeCompleted = false;

    dom.mathModalBadge.textContent = `ESTACIÓN MATEMÁTICA · ${MODE_LABELS[state.modo]} N${state.nivel}`;
    dom.mathModalTopic.textContent = `Tema: ${formatTopicName(state.tema)}`;
    dom.mathMicroLesson.textContent = station.micro_leccion;
    dom.mathEnunciado.textContent = station.enunciado;

    const tol = Number(station.tolerancia_decimal || 0);
    dom.mathToleranceNote.textContent =
      tol > 0
        ? `Tolerancia permitida: ±${tol} (puedes escribir decimal o fracción como 3/4).`
        : "Se requiere respuesta exacta (entero, decimal exacto o fracción equivalente).";

    dom.mathHintBox.textContent = `Pista: ${station.pista}`;
    dom.mathHintBox.classList.add("hidden");
    dom.btnShowHint.disabled = false;
    dom.btnShowHint.textContent = "Mostrar Pista (-25% bono)";

    dom.mathAnswerInput.value = "";
    dom.mathAnswerInput.disabled = false;
    dom.btnSubmitMath.disabled = false;
    dom.btnGiveUpMath.disabled = false;

    dom.mathFeedbackBox.classList.add("hidden");
    dom.mathExplanationBox.classList.add("hidden");
    dom.mathDdaBox.classList.add("hidden");
    dom.btnNextWave.classList.add("hidden");

    dom.mathAttemptsInfo.textContent = `Intentos: 0 / ${station.max_attempts}`;
    dom.mathTimerDisplay.textContent = "00.0s";

    if (state.mathTimerHandle) {
      clearInterval(state.mathTimerHandle);
    }
    state.mathTimerHandle = setInterval(() => {
      const elapsed = (performance.now() - state.mathStartTs) / 1000;
      dom.mathTimerDisplay.textContent = `${elapsed.toFixed(1)}s`;
    }, 100);

    dom.mathModal.classList.remove("hidden");
    setTimeout(() => dom.mathAnswerInput.focus(), 60);
  }

  function closeMathStation() {
    if (state.mathTimerHandle) {
      clearInterval(state.mathTimerHandle);
      state.mathTimerHandle = null;
    }
    dom.mathModal.classList.add("hidden");
  }

  async function submitMathAnswer({ finalize = false } = {}) {
    const rawVal = dom.mathAnswerInput.value.trim();
    if (!finalize && !rawVal) {
      dom.mathFeedbackBox.textContent = "Ingresa una respuesta numérica antes de verificar.";
      dom.mathFeedbackBox.className = "feedback-box error";
      dom.mathFeedbackBox.classList.remove("hidden");
      return;
    }

    const nextAttemptNumber = state.mathAttemptsUsed + 1;
    const elapsedMathSec = Math.max(0.1, (performance.now() - state.mathStartTs) / 1000);

    dom.btnSubmitMath.disabled = true;
    dom.btnGiveUpMath.disabled = true;

    try {
      const res = await fetch("/api/submit-answer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          challenge_id: state.challengeId,
          session_id: state.sessionId,
          player_alias: state.playerAlias,
          user_answer: rawVal || "0",
          arcade_score: state.score,
          shots_fired: state.waveShotsFired,
          shots_hit: state.waveShotsHit,
          wave_time_sec: Number(state.waveElapsedSec.toFixed(2)),
          math_time_sec: Number(elapsedMathSec.toFixed(2)),
          math_attempts: nextAttemptNumber,
          used_hint: state.mathUsedHint,
          difficulty_mod: state.difficultyMod,
          streak_correct: state.streakCorrect,
          streak_wrong: state.streakWrong,
          finalize,
        }),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Error HTTP ${res.status}`);
      }

      const data = await res.json();
      state.mathAttemptsUsed = data.attempts_used;
      dom.mathAttemptsInfo.textContent = `Intentos: ${state.mathAttemptsUsed} / ${state.mathStation.max_attempts}`;

      if (!data.resolved) {
        sfx.mathWrong();
        const errMsg = data.parse_error
          ? `Formato inválido: ${data.parse_error}`
          : `Respuesta incorrecta. Te quedan ${data.attempts_remaining} intento(s).`;
        dom.mathFeedbackBox.textContent = errMsg;
        dom.mathFeedbackBox.className = "feedback-box error";
        dom.mathFeedbackBox.classList.remove("hidden");

        dom.btnSubmitMath.disabled = false;
        dom.btnGiveUpMath.disabled = false;
        dom.mathAnswerInput.select();
        return;
      }

      // Reto resuelto (acierto o agotó intentos / vio solución)
      if (state.mathTimerHandle) {
        clearInterval(state.mathTimerHandle);
        state.mathTimerHandle = null;
      }
      dom.mathAnswerInput.disabled = true;
      dom.btnShowHint.disabled = true;

      if (data.correct) {
        sfx.mathCorrect();
        state.streakCorrect += 1;
        state.streakWrong = 0;
        state.score = data.total_arcade_score;
        dom.mathFeedbackBox.textContent = `¡Correcto! Respuesta verificada (+${data.math_bonus_awarded} pts de bono matemático).`;
        dom.mathFeedbackBox.className = "feedback-box ok";
      } else {
        sfx.mathWrong();
        state.streakCorrect = 0;
        state.streakWrong += 1;
        dom.mathFeedbackBox.textContent = `Reto cerrado. La respuesta correcta era: ${data.respuesta_correcta}.`;
        dom.mathFeedbackBox.className = "feedback-box error";
      }
      dom.mathFeedbackBox.classList.remove("hidden");

      dom.mathExplanationBox.textContent = `Explicación paso a paso:\n${data.explicacion_paso_a_paso}`;
      dom.mathExplanationBox.classList.remove("hidden");

      if (data.dda) {
        state.difficultyMod = data.dda.new_mod;
        state.ddaStatus = data.dda.dda_status;
        state.ddaFeedback = data.dda.feedback;
        const deltaSign = data.dda.delta > 0 ? "+" : "";
        dom.mathDdaBox.textContent = `Motor DDA: ${data.dda.previous_mod.toFixed(2)}x → ${data.dda.new_mod.toFixed(2)}x (${deltaSign}${data.dda.delta.toFixed(2)}) · ${data.dda.feedback}`;
        dom.mathDdaBox.classList.remove("hidden");
      }

      state.pendingNextLevel = data.next_level;
      state.pendingModeCompleted = Boolean(data.mode_completed);

      if (state.pendingModeCompleted) {
        dom.btnNextWave.textContent = "¡Sector Completado! Ver Resumen";
      } else if (data.correct) {
        dom.btnNextWave.textContent = `Avanzar al Nivel ${state.pendingNextLevel}`;
      } else {
        dom.btnNextWave.textContent = `Reintentar Nivel ${state.nivel} (DDA Ajustado)`;
      }

      dom.btnNextWave.classList.remove("hidden");
      updateHud();
    } catch (err) {
      dom.mathFeedbackBox.textContent = `Error al verificar: ${err.message}`;
      dom.mathFeedbackBox.className = "feedback-box error";
      dom.mathFeedbackBox.classList.remove("hidden");
      dom.btnSubmitMath.disabled = false;
      dom.btnGiveUpMath.disabled = false;
    }
  }

  async function saveCurrentHighscore() {
    if (state.highscoreSaved) return;
    dom.btnSaveHighscore.disabled = true;
    dom.btnSaveHighscore.textContent = "Guardando...";

    try {
      let masteryIndex = 0;
      const anRes = await fetch(`/api/analytics?player_alias=${encodeURIComponent(state.playerAlias)}`);
      if (anRes.ok) {
        const anData = await anRes.json();
        masteryIndex = Number(anData.summary?.mastery_index || 0);
      }

      const res = await fetch("/api/highscores", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          player_alias: state.playerAlias,
          modo: state.modo,
          nivel_alcanzado: state.nivel,
          score: state.score,
          mastery_index: masteryIndex,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.highscoreSaved = true;
      dom.btnSaveHighscore.textContent = data.rank
        ? `Récord Guardado (#${data.rank}) ✓`
        : "Récord Guardado ✓";
    } catch (err) {
      dom.btnSaveHighscore.disabled = false;
      dom.btnSaveHighscore.textContent = "Reintentar Guardar";
      dom.hudDdaFeedback.textContent = `No se pudo guardar el récord: ${err.message}`;
    }
  }

  // =========================================================================
  // LÓGICA ARCADE A 60 FPS (SPACE INVADERS + GALAGA + OVNI)
  // =========================================================================
  function spawnExplosion(x, y, color, count = 14) {
    for (let i = 0; i < count; i += 1) {
      const angle = (Math.PI * 2 * i) / count + Math.random() * 0.4;
      const speed = 55 + Math.random() * 145;
      state.particles.push({
        x,
        y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        life: 0.35 + Math.random() * 0.25,
        maxLife: 0.6,
        size: 2 + Math.random() * 2.5,
        color,
      });
    }
  }

  function addFloatingText(x, y, text, color = "#fbbf24") {
    state.floatingTexts.push({
      x,
      y,
      text,
      color,
      life: 0.95,
    });
  }

  function rectsOverlap(a, b) {
    return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
  }

  function damagePlayer() {
    if (state.player.invulnTimer > 0) return;
    sfx.playerHit();
    state.lives -= 1;
    state.player.invulnTimer = 1.8;
    spawnExplosion(
      state.player.x + state.player.w / 2,
      state.player.y + state.player.h / 2,
      "#fb7185",
      22
    );
    updateHud();

    if (state.lives <= 0) {
      triggerGameOver();
    }
  }

  function triggerGameOver() {
    state.phase = "gameover";
    dom.btnPauseGame.disabled = true;
    const acc = state.totalShotsFired > 0
      ? `${Math.round((state.totalShotsHit / state.totalShotsFired) * 100)}%`
      : "0%";

    showOverlay({
      title: "MISIÓN INTERRUMPIDA",
      subtitle: `Tu nave fue destruida en ${MODE_LABELS[state.modo]} Nivel ${state.nivel}. Guarda tu récord o intenta de nuevo.`,
      primaryLabel: "Jugar de Nuevo",
      onPrimary: () => startNewMission(),
      showSave: true,
      showAnalyticsBtn: true,
      stats: [
        { label: "Score Final", value: state.score },
        { label: "Nivel", value: `N${state.nivel}` },
        { label: "Precisión", value: acc },
      ],
    });
  }

  function triggerModeVictory() {
    state.phase = "victory";
    dom.btnPauseGame.disabled = true;
    sfx.waveClear();
    const acc = state.totalShotsFired > 0
      ? `${Math.round((state.totalShotsHit / state.totalShotsFired) * 100)}%`
      : "0%";

    showOverlay({
      title: `¡SECTOR ${MODE_LABELS[state.modo]} COMPLETADO!`,
      subtitle: "Dominaste los 10 niveles de este sector matemático. Guarda tu puntuación en el Salón de Récords.",
      primaryLabel: "Nueva Misión",
      onPrimary: () => startNewMission(),
      showSave: true,
      showAnalyticsBtn: true,
      stats: [
        { label: "Score Total", value: state.score },
        { label: "Racha Math", value: state.streakCorrect },
        { label: "Precisión", value: acc },
      ],
    });
  }

  function firePlayerLaser() {
    if (state.player.cooldown > 0 || state.playerBullets.length >= 3) return;
    state.player.cooldown = 0.22;
    state.playerBullets.push({
      x: state.player.x + state.player.w / 2 - 2,
      y: state.player.y - 12,
      w: 4,
      h: 13,
      vy: -520,
    });
    state.waveShotsFired += 1;
    state.totalShotsFired += 1;
    sfx.laser();
    updateHud();
  }

  function launchGalagaDive() {
    const cfg = state.waveConfig;
    if (!cfg || !cfg.galaga_dive_enabled) return;

    const currentDivers = state.enemies.filter((e) => e.alive && e.mode !== "formation").length;
    if (currentDivers >= cfg.max_concurrent_divers) return;

    const candidates = state.enemies.filter((e) => e.alive && e.mode === "formation");
    if (candidates.length === 0) return;

    const chosen = candidates[Math.floor(Math.random() * candidates.length)];
    chosen.mode = "diving";
    chosen.diveAge = 0;
    chosen.diveOriginX = chosen.x;
    chosen.diveFired = false;
    sfx.diveAlert();
  }

  function fireEnemyBullet() {
    const alive = state.enemies.filter((e) => e.alive);
    if (alive.length === 0 || !state.waveConfig) return;

    // Priorizar enemigos de la fila más baja por columna (clásico Space Invaders)
    const bottomByCol = new Map();
    for (const enemy of alive) {
      const prev = bottomByCol.get(enemy.col);
      if (!prev || enemy.y > prev.y) {
        bottomByCol.set(enemy.col, enemy);
      }
    }
    const shooters = Array.from(bottomByCol.values());
    const shooter = shooters[Math.floor(Math.random() * shooters.length)];

    state.enemyBullets.push({
      x: shooter.x + shooter.w / 2 - 2.5,
      y: shooter.y + shooter.h,
      w: 5,
      h: 12,
      vy: state.waveConfig.enemy_bullet_speed_px,
    });
  }

  function updateGame(dt) {
    state.animClock += dt;

    // Fondo estelar siempre vivo
    for (const star of state.stars) {
      star.y += star.speed * dt;
      if (star.y > CANVAS_HEIGHT) {
        star.y = -2;
        star.x = Math.random() * CANVAS_WIDTH;
      }
    }

    if (state.phase !== "playing" || !state.waveConfig) return;

    const cfg = state.waveConfig;
    state.waveElapsedSec += dt;

    // Movimiento del jugador
    if (state.keys.left) state.player.x -= state.player.speed * dt;
    if (state.keys.right) state.player.x += state.player.speed * dt;
    state.player.x = Math.max(16, Math.min(CANVAS_WIDTH - state.player.w - 16, state.player.x));

    if (state.player.cooldown > 0) state.player.cooldown -= dt;
    if (state.player.invulnTimer > 0) state.player.invulnTimer -= dt;
    if (state.keys.fire) firePlayerLaser();

    // Velocidad creciente de formación conforme quedan menos enemigos
    const aliveEnemies = state.enemies.filter((e) => e.alive);
    if (aliveEnemies.length === 0) {
      state.score += cfg.wave_clear_bonus;
      sfx.waveClear();
      updateHud();
      openMathStation();
      return;
    }

    const survivalRatio = aliveEnemies.length / Math.max(1, cfg.total_enemies);
    const speedBoost = 1 + (1 - survivalRatio) * 0.85;
    const dx = cfg.enemy_speed_px * speedBoost * state.formationDir * dt;

    let hitEdge = false;
    for (const enemy of aliveEnemies) {
      enemy.homeX += dx;
      if (enemy.mode === "formation") {
        enemy.x = enemy.homeX;
        enemy.y = enemy.homeY;
        if (enemy.x <= 18 || enemy.x + enemy.w >= CANVAS_WIDTH - 18) {
          hitEdge = true;
        }
      }
    }

    if (hitEdge) {
      state.formationDir *= -1;
      for (const enemy of aliveEnemies) {
        enemy.homeY += cfg.enemy_drop_px;
        if (enemy.mode === "formation") {
          enemy.y = enemy.homeY;
        }
        if (enemy.y + enemy.h >= state.player.y - 4) {
          // Invasión completada: daño directo y reinicio de altura
          damagePlayer();
          if (state.phase !== "playing") return;
          for (const e of aliveEnemies) {
            e.homeY = Math.max(64, e.homeY - 90);
            if (e.mode === "formation") e.y = e.homeY;
          }
          break;
        }
      }
    }

    // Actualizar picadas Galaga
    for (const enemy of aliveEnemies) {
      if (enemy.mode === "diving") {
        enemy.diveAge += dt;
        enemy.y += cfg.dive_speed_px * dt;
        enemy.x =
          enemy.diveOriginX +
          Math.sin(enemy.diveAge * enemy.diveFreq) * enemy.diveAmp;
        enemy.x = Math.max(16, Math.min(CANVAS_WIDTH - enemy.w - 16, enemy.x));

        // Disparo a mitad de picada
        if (!enemy.diveFired && enemy.y > CANVAS_HEIGHT * 0.42) {
          enemy.diveFired = true;
          state.enemyBullets.push({
            x: enemy.x + enemy.w / 2 - 2.5,
            y: enemy.y + enemy.h,
            w: 5,
            h: 12,
            vy: cfg.enemy_bullet_speed_px * 1.15,
          });
        }

        if (rectsOverlap(enemy, state.player)) {
          enemy.alive = false;
          spawnExplosion(enemy.x + enemy.w / 2, enemy.y + enemy.h / 2, enemy.color, 16);
          damagePlayer();
          if (state.phase !== "playing") return;
        } else if (enemy.y > CANVAS_HEIGHT + 25) {
          // Reingreso estilo Galaga desde la parte superior
          enemy.y = -28;
          enemy.mode = "returning";
        }
      } else if (enemy.mode === "returning") {
        const toX = enemy.homeX - enemy.x;
        const toY = enemy.homeY - enemy.y;
        const dist = Math.hypot(toX, toY);
        const returnSpeed = cfg.dive_speed_px * 1.15;
        if (dist <= returnSpeed * dt + 2) {
          enemy.x = enemy.homeX;
          enemy.y = enemy.homeY;
          enemy.mode = "formation";
        } else {
          enemy.x += (toX / dist) * returnSpeed * dt;
          enemy.y += (toY / dist) * returnSpeed * dt;
        }
      }
    }

    // Temporizadores de disparo enemigo, picada Galaga y OVNI bonus
    state.enemyFireTimer -= dt;
    if (state.enemyFireTimer <= 0) {
      fireEnemyBullet();
      state.enemyFireTimer = (cfg.enemy_fire_interval_ms / 1000) * (0.75 + Math.random() * 0.5);
    }

    state.diveTimer -= dt;
    if (state.diveTimer <= 0) {
      launchGalagaDive();
      state.diveTimer = (cfg.galaga_dive_interval_ms / 1000) * (0.8 + Math.random() * 0.45);
    }

    if (!state.ufo) {
      state.ufoTimer -= dt;
      if (state.ufoTimer <= 0) {
        const fromLeft = Math.random() < 0.5;
        state.ufo = {
          x: fromLeft ? -52 : CANVAS_WIDTH + 10,
          y: 28,
          w: 48,
          h: 20,
          vx: fromLeft ? 155 : -155,
          bonus: cfg.ufo_bonus_points,
        };
      }
    } else {
      state.ufo.x += state.ufo.vx * dt;
      if (state.ufo.x < -70 || state.ufo.x > CANVAS_WIDTH + 70) {
        state.ufo = null;
        state.ufoTimer = cfg.ufo_spawn_interval_ms / 1000;
      }
    }

    // Balas del jugador
    for (let i = state.playerBullets.length - 1; i >= 0; i -= 1) {
      const b = state.playerBullets[i];
      b.y += b.vy * dt;
      if (b.y + b.h < 0) {
        state.playerBullets.splice(i, 1);
        continue;
      }

      // Colisión con búnkeres
      let consumed = false;
      for (let k = state.bunkers.length - 1; k >= 0; k -= 1) {
        if (rectsOverlap(b, state.bunkers[k])) {
          state.bunkers[k].hp -= 1;
          if (state.bunkers[k].hp <= 0) state.bunkers.splice(k, 1);
          state.playerBullets.splice(i, 1);
          consumed = true;
          break;
        }
      }
      if (consumed) continue;

      // Colisión con OVNI bonus
      if (state.ufo && rectsOverlap(b, state.ufo)) {
        state.score += state.ufo.bonus;
        state.waveShotsHit += 1;
        state.totalShotsHit += 1;
        sfx.ufoBonus();
        spawnExplosion(state.ufo.x + state.ufo.w / 2, state.ufo.y + state.ufo.h / 2, "#fbbf24", 24);
        addFloatingText(state.ufo.x, state.ufo.y + 12, `+${state.ufo.bonus} OVNI!`, "#fbbf24");
        state.ufo = null;
        state.ufoTimer = cfg.ufo_spawn_interval_ms / 1000;
        state.playerBullets.splice(i, 1);
        updateHud();
        continue;
      }

      // Colisión con enemigos
      for (const enemy of aliveEnemies) {
        if (rectsOverlap(b, enemy)) {
          enemy.alive = false;
          const pts = enemy.mode === "diving" ? Math.round(enemy.points * 1.5) : enemy.points;
          state.score += pts;
          state.waveShotsHit += 1;
          state.totalShotsHit += 1;
          sfx.enemyHit();
          spawnExplosion(enemy.x + enemy.w / 2, enemy.y + enemy.h / 2, enemy.color, 14);
          addFloatingText(enemy.x + 6, enemy.y, `+${pts}`, enemy.color);
          state.playerBullets.splice(i, 1);
          updateHud();
          break;
        }
      }
    }

    // Balas enemigas
    for (let i = state.enemyBullets.length - 1; i >= 0; i -= 1) {
      const eb = state.enemyBullets[i];
      eb.y += eb.vy * dt;
      if (eb.y > CANVAS_HEIGHT) {
        state.enemyBullets.splice(i, 1);
        continue;
      }

      let consumed = false;
      for (let k = state.bunkers.length - 1; k >= 0; k -= 1) {
        if (rectsOverlap(eb, state.bunkers[k])) {
          state.bunkers[k].hp -= 1;
          if (state.bunkers[k].hp <= 0) state.bunkers.splice(k, 1);
          state.enemyBullets.splice(i, 1);
          consumed = true;
          break;
        }
      }
      if (consumed) continue;

      if (rectsOverlap(eb, state.player)) {
        state.enemyBullets.splice(i, 1);
        damagePlayer();
        if (state.phase !== "playing") return;
      }
    }

    // Partículas y textos flotantes
    for (let i = state.particles.length - 1; i >= 0; i -= 1) {
      const p = state.particles[i];
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.life -= dt;
      if (p.life <= 0) state.particles.splice(i, 1);
    }

    for (let i = state.floatingTexts.length - 1; i >= 0; i -= 1) {
      const ft = state.floatingTexts[i];
      ft.y -= 36 * dt;
      ft.life -= dt;
      if (ft.life <= 0) state.floatingTexts.splice(i, 1);
    }
  }

  // =========================================================================
  // RENDERIZADO RETRO CANVAS 2D
  // =========================================================================
  function drawEnemySprite(enemy, frameAlt) {
    const { x, y, w, h, color, tier } = enemy;
    ctx.fillStyle = color;

    if (tier === "commander") {
      // Nave comandante estilo Galaga
      ctx.fillRect(x + 12, y, 10, 6);
      ctx.fillRect(x + 6, y + 6, 22, 8);
      ctx.fillRect(x + 2, y + 14, 30, 5);
      ctx.fillRect(frameAlt ? x + 4 : x + 8, y + 19, 6, 5);
      ctx.fillRect(frameAlt ? x + 24 : x + 20, y + 19, 6, 5);
    } else if (tier === "butterfly") {
      ctx.fillRect(x + 6, y + 2, 22, 12);
      ctx.fillRect(x, frameAlt ? y + 4 : y + 8, 6, 10);
      ctx.fillRect(x + w - 6, frameAlt ? y + 4 : y + 8, 6, 10);
      ctx.fillRect(x + 10, y + 14, 14, 6);
    } else {
      ctx.fillRect(x + 8, y + 2, 18, 12);
      ctx.fillRect(x + 3, y + 8, 28, 7);
      ctx.fillRect(frameAlt ? x + 4 : x + 8, y + 15, 5, 6);
      ctx.fillRect(frameAlt ? x + 25 : x + 21, y + 15, 5, 6);
    }

    // Visor / ojos oscuros
    ctx.fillStyle = "#040711";
    ctx.fillRect(x + 10, y + 8, 4, 4);
    ctx.fillRect(x + 20, y + 8, 4, 4);
  }

  function drawPlayerShip() {
    const p = state.player;
    if (p.invulnTimer > 0 && Math.floor(state.animClock * 16) % 2 === 0) {
      return;
    }

    ctx.fillStyle = "#22d3ee";
    ctx.beginPath();
    ctx.moveTo(p.x + p.w / 2, p.y - 4);
    ctx.lineTo(p.x + p.w, p.y + p.h);
    ctx.lineTo(p.x + p.w - 8, p.y + p.h);
    ctx.lineTo(p.x + p.w / 2, p.y + p.h - 6);
    ctx.lineTo(p.x + 8, p.y + p.h);
    ctx.lineTo(p.x, p.y + p.h);
    ctx.closePath();
    ctx.fill();

    // Cabina central
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(p.x + p.w / 2 - 3, p.y + 5, 6, 8);
  }

  function renderGame() {
    ctx.fillStyle = "#040711";
    ctx.fillRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);

    // Estrellas
    for (const star of state.stars) {
      ctx.fillStyle = `rgba(226, 232, 240, ${star.alpha.toFixed(2)})`;
      ctx.fillRect(star.x, star.y, star.size, star.size);
    }

    // Línea base de defensa
    ctx.strokeStyle = "rgba(34, 211, 238, 0.25)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, CANVAS_HEIGHT - 16);
    ctx.lineTo(CANVAS_WIDTH, CANVAS_HEIGHT - 16);
    ctx.stroke();

    // Búnkeres destructibles
    for (const block of state.bunkers) {
      ctx.fillStyle = block.hp >= 2 ? "#34d399" : "#15803d";
      ctx.fillRect(block.x, block.y, block.w - 1, block.h - 1);
    }

    // OVNI bonus
    if (state.ufo) {
      const u = state.ufo;
      ctx.fillStyle = "#fbbf24";
      ctx.beginPath();
      ctx.ellipse(u.x + u.w / 2, u.y + u.h / 2 + 2, u.w / 2, u.h / 2.2, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#fef08a";
      ctx.beginPath();
      ctx.ellipse(u.x + u.w / 2, u.y + 6, u.w / 4, 6, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    // Enemigos
    const frameAlt = Math.floor(state.animClock * 3.5) % 2 === 0;
    for (const enemy of state.enemies) {
      if (enemy.alive) {
        drawEnemySprite(enemy, frameAlt);
      }
    }

    // Nave del jugador
    if (state.phase !== "idle") {
      drawPlayerShip();
    }

    // Proyectiles
    ctx.fillStyle = "#38bdf8";
    for (const b of state.playerBullets) {
      ctx.fillRect(b.x, b.y, b.w, b.h);
    }

    ctx.fillStyle = "#fb7185";
    for (const eb of state.enemyBullets) {
      ctx.fillRect(eb.x, eb.y, eb.w, eb.h);
    }

    // Partículas
    for (const p of state.particles) {
      const alpha = Math.max(0, p.life / p.maxLife);
      ctx.globalAlpha = alpha;
      ctx.fillStyle = p.color;
      ctx.fillRect(p.x, p.y, p.size, p.size);
    }
    ctx.globalAlpha = 1;

    // Textos flotantes
    ctx.font = "bold 13px 'JetBrains Mono', monospace";
    for (const ft of state.floatingTexts) {
      ctx.globalAlpha = Math.max(0, ft.life);
      ctx.fillStyle = ft.color;
      ctx.fillText(ft.text, ft.x, ft.y);
    }
    ctx.globalAlpha = 1;
  }

  let lastFrameTime = performance.now();
  function gameLoop(now) {
    const dt = Math.min((now - lastFrameTime) / 1000, FIXED_MAX_DT);
    lastFrameTime = now;
    updateGame(dt);
    renderGame();
    requestAnimationFrame(gameLoop);
  }

  function togglePause(forcePause = false) {
    if (state.phase === "playing") {
      state.phase = "paused";
      dom.btnPauseGame.textContent = "Reanudar";
      showOverlay({
        title: "JUEGO EN PAUSA",
        subtitle: "Toma un respiro. Tu oleada y tu puntuación siguen intactas.",
        primaryLabel: "Reanudar Misión",
        onPrimary: () => togglePause(false),
      });
    } else if (state.phase === "paused" && !forcePause) {
      state.phase = "playing";
      dom.btnPauseGame.textContent = "Pausar";
      hideOverlay();
    }
  }

  // =========================================================================
  // VISTAS DE RÉCORDS Y ANALÍTICA
  // =========================================================================
  async function fetchAndRenderHighscores() {
    const mode = dom.hsModeFilter.value;
    const qs = mode ? `?modo=${encodeURIComponent(mode)}&limit=25` : "?limit=25";

    try {
      const res = await fetch(`/api/highscores${qs}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const rows = data.highscores || [];

      if (rows.length === 0) {
        dom.highscoresBody.innerHTML =
          '<tr><td colspan="7" class="empty-cell">Sin récords registrados para este filtro.</td></tr>';
        return;
      }

      dom.highscoresBody.innerHTML = rows
        .map((item, idx) => {
          const dateShort = String(item.timestamp || "").replace("T", " ").slice(0, 19);
          return `
            <tr>
              <td><strong>#${idx + 1}</strong></td>
              <td>${escapeHtml(item.player_alias)}</td>
              <td>${MODE_LABELS[item.modo] || escapeHtml(item.modo)}</td>
              <td>N${Number(item.nivel_alcanzado || 1)}</td>
              <td class="accent-cyan"><strong>${Number(item.score || 0)}</strong></td>
              <td>${Number(item.mastery_index || 0).toFixed(1)} / 100</td>
              <td class="muted">${escapeHtml(dateShort)}</td>
            </tr>
          `;
        })
        .join("");
    } catch (err) {
      dom.highscoresBody.innerHTML = `<tr><td colspan="7" class="empty-cell">Error cargando récords: ${escapeHtml(err.message)}</td></tr>`;
    }
  }

  async function fetchAndRenderAnalytics() {
    const params = new URLSearchParams();
    const alias = dom.anAliasFilter.value.trim();
    const mode = dom.anModeFilter.value;
    if (alias) params.set("player_alias", alias);
    if (mode) params.set("modo", mode);

    const qs = params.toString() ? `?${params.toString()}` : "";
    try {
      const res = await fetch(`/api/analytics${qs}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const s = data.summary;

      dom.kpiMastery.textContent = `${Number(s.mastery_index || 0).toFixed(1)} / 100`;
      dom.kpiMathAcc.textContent = `${(Number(s.global_math_accuracy || 0) * 100).toFixed(1)}%`;
      dom.kpiRecords.textContent = `${s.total_records || 0} retos registrados`;

      const t = s.math_time_sec_stats || { mean: 0, median: 0, p90: 0 };
      dom.kpiMathTime.textContent = `${t.mean.toFixed(1)}s / ${t.median.toFixed(1)}s / ${t.p90.toFixed(1)}s`;
      dom.kpiShotAcc.textContent = `${(Number(s.arcade_shot_accuracy || 0) * 100).toFixed(1)}%`;
      dom.kpiHintRate.textContent = `Uso de pistas: ${(Number(s.hint_usage_rate || 0) * 100).toFixed(1)}%`;
      dom.kpiStrongest.textContent = formatTopicName(s.strongest_topic);
      dom.kpiWeakest.textContent = formatTopicName(s.weakest_topic);

      // Desglose por modo
      const breakdown = data.mode_breakdown || {};
      dom.modeBreakdownGrid.innerHTML = ["basico", "intermedio", "avanzado"]
        .map((m) => {
          const info = breakdown[m] || { records: 0, math_accuracy: 0, mastery_index: 0, arcade_shot_accuracy: 0 };
          return `
            <div class="mode-card">
              <h4>${MODE_LABELS[m]}</h4>
              <div class="mode-card-stats">
                <div><span class="muted">Retos:</span> <strong>${info.records}</strong></div>
                <div><span class="muted">Dominio:</span> <strong>${Number(info.mastery_index).toFixed(1)}</strong></div>
                <div><span class="muted">Acierto Math:</span> <strong>${(info.math_accuracy * 100).toFixed(0)}%</strong></div>
                <div><span class="muted">Precisión:</span> <strong>${(info.arcade_shot_accuracy * 100).toFixed(0)}%</strong></div>
              </div>
            </div>
          `;
        })
        .join("");

      // Mapa de dominio por tema
      const topicEntries = Object.entries(s.topic_mastery_map || {}).sort((a, b) => a[1] - b[1]);
      if (topicEntries.length === 0) {
        dom.topicMasteryList.innerHTML =
          '<p class="muted">Sin datos por tema todavía. Completa una Estación Matemática para poblar el mapa.</p>';
      } else {
        dom.topicMasteryList.innerHTML = topicEntries
          .map(([topic, rate]) => {
            const pct = Math.round(Number(rate) * 100);
            return `
              <div class="topic-bar-row">
                <span class="topic-name">${escapeHtml(formatTopicName(topic))}</span>
                <div class="topic-bar-track">
                  <div class="topic-bar-fill" style="width: ${pct}%"></div>
                </div>
                <strong>${pct}%</strong>
              </div>
            `;
          })
          .join("");
      }

      // Registros recientes
      const recent = data.recent_records || [];
      if (recent.length === 0) {
        dom.recentRecordsBody.innerHTML =
          '<tr><td colspan="8" class="empty-cell">Sin registros de telemetría para este filtro.</td></tr>';
      } else {
        dom.recentRecordsBody.innerHTML = recent
          .map((row) => {
            const okBadge = row.math_correct
              ? '<span class="accent-green">Sí</span>'
              : '<span class="accent-pink">No</span>';
            return `
              <tr>
                <td>${escapeHtml(row.player_alias)}</td>
                <td>${MODE_LABELS[row.modo] || escapeHtml(row.modo)} · N${row.nivel}</td>
                <td>${escapeHtml(formatTopicName(row.tema))}</td>
                <td>${okBadge}</td>
                <td>${Number(row.math_time_sec || 0).toFixed(1)}s</td>
                <td>${row.used_hint ? "Sí" : "No"}</td>
                <td>${Number(row.difficulty_mod || 1).toFixed(2)}x</td>
                <td>${Number(row.arcade_score || 0)}</td>
              </tr>
            `;
          })
          .join("");
      }
    } catch (err) {
      dom.topicMasteryList.innerHTML = `<p class="muted">Error cargando analítica: ${escapeHtml(err.message)}</p>`;
    }
  }

  function escapeHtml(text) {
    return String(text ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // =========================================================================
  // EVENT LISTENERS (TECLADO, TÁCTIL Y FORMULARIOS)
  // =========================================================================
  dom.navButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  dom.btnStartGame.addEventListener("click", () => startNewMission());
  dom.btnOverlayPrimary.addEventListener("click", () => startNewMission());
  dom.btnPauseGame.addEventListener("click", () => togglePause(false));
  dom.btnSaveHighscore.addEventListener("click", () => saveCurrentHighscore());
  dom.btnOverlaySecondary.addEventListener("click", () => switchView("analytics"));

  dom.btnToggleAudio.addEventListener("click", () => {
    sfx.enabled = !sfx.enabled;
    dom.btnToggleAudio.textContent = sfx.enabled ? "SFX: ON" : "SFX: OFF";
    dom.btnToggleAudio.setAttribute("aria-pressed", String(sfx.enabled));
  });

  dom.btnShowHint.addEventListener("click", () => {
    state.mathUsedHint = true;
    dom.mathHintBox.classList.remove("hidden");
    dom.btnShowHint.disabled = true;
    dom.btnShowHint.textContent = "Pista Activada";
  });

  dom.mathAnswerForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitMathAnswer({ finalize: false });
  });

  dom.btnGiveUpMath.addEventListener("click", () => {
    submitMathAnswer({ finalize: true });
  });

  dom.btnNextWave.addEventListener("click", async () => {
    closeMathStation();
    if (state.pendingModeCompleted) {
      triggerModeVictory();
      return;
    }
    if (state.pendingNextLevel) {
      state.nivel = state.pendingNextLevel;
    }
    await loadLevelFromBackend({ useExplicitMod: true });
  });

  dom.btnRefreshHighscores.addEventListener("click", fetchAndRenderHighscores);
  dom.hsModeFilter.addEventListener("change", fetchAndRenderHighscores);
  dom.btnRefreshAnalytics.addEventListener("click", fetchAndRenderAnalytics);
  dom.anModeFilter.addEventListener("change", fetchAndRenderAnalytics);

  window.addEventListener("keydown", (event) => {
    // No interceptar teclas mientras el usuario escribe en inputs o en la Estación Matemática
    const tag = event.target?.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || state.phase === "math") {
      return;
    }

    if (event.code === "ArrowLeft" || event.code === "KeyA") {
      state.keys.left = true;
      event.preventDefault();
    } else if (event.code === "ArrowRight" || event.code === "KeyD") {
      state.keys.right = true;
      event.preventDefault();
    } else if (event.code === "Space") {
      state.keys.fire = true;
      event.preventDefault();
    } else if (event.code === "KeyP") {
      if (state.phase === "playing" || state.phase === "paused") {
        togglePause(false);
      }
    }
  });

  window.addEventListener("keyup", (event) => {
    if (event.code === "ArrowLeft" || event.code === "KeyA") state.keys.left = false;
    if (event.code === "ArrowRight" || event.code === "KeyD") state.keys.right = false;
    if (event.code === "Space") state.keys.fire = false;
  });

  // Controles táctiles
  function bindTouchControl(button, keyName) {
    const start = (e) => {
      e.preventDefault();
      state.keys[keyName] = true;
    };
    const end = (e) => {
      e.preventDefault();
      state.keys[keyName] = false;
    };
    button.addEventListener("pointerdown", start);
    button.addEventListener("pointerup", end);
    button.addEventListener("pointerleave", end);
    button.addEventListener("pointercancel", end);
  }

  bindTouchControl(dom.btnTouchLeft, "left");
  bindTouchControl(dom.btnTouchRight, "right");
  bindTouchControl(dom.btnTouchFire, "fire");

  // Arranque inicial
  initStars();
  updateHud();
  requestAnimationFrame(gameLoop);
})();