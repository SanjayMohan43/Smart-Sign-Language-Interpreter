import { SignRecognizer, RECOGNIZABLE_SIGNS, drawHandLandmarks } from "/js/sign-recognizer.js";

(() => {
  const appTitle = document.getElementById("appTitle");
  const modeTabs = document.querySelectorAll(".mode-tab");
  const textToSignView = document.getElementById("textToSignView");
  const signToTextView = document.getElementById("signToTextView");

  const form = document.getElementById("translateForm");
  const textInput = document.getElementById("textInput");
  const translateBtn = document.getElementById("translateBtn");
  const micBtn = document.getElementById("micBtn");
  const clearBtn = document.getElementById("clearBtn");
  const dialectSelect = document.getElementById("dialectSelect");
  const statusMsg = document.getElementById("statusMsg");

  const avatarVideo = document.getElementById("avatarVideo");
  const activeTokenBadge = document.getElementById("activeTokenBadge");
  const activeTypeBadge = document.getElementById("activeTypeBadge");
  const progressBadge = document.getElementById("progressBadge");
  const gestureDesc = document.getElementById("gestureDesc");
  const playPauseBtn = document.getElementById("playPauseBtn");
  const replayBtn = document.getElementById("replayBtn");
  const speedSelect = document.getElementById("speedSelect");

  const sequenceGrid = document.getElementById("sequenceGrid");
  const sequenceCount = document.getElementById("sequenceCount");

  // Dictionary & Auth modal elements
  const openDictBtn = document.getElementById("openDictBtn");
  const openAuthBtn = document.getElementById("openAuthBtn");
  const dictSearchInput = document.getElementById("dictSearchInput");
  const dictList = document.getElementById("dictList");
  const addWordForm = document.getElementById("addWordForm");
  const newAnimationSelect = document.getElementById("newAnimation");
  const dictFormMsg = document.getElementById("dictFormMsg");

  const loginForm = document.getElementById("loginForm");
  const registerForm = document.getElementById("registerForm");
  const authFormsView = document.getElementById("authFormsView");
  const profileView = document.getElementById("profileView");
  const logoutBtn = document.getElementById("logoutBtn");

  // Camera Sign-to-Text & Speech elements
  const cameraVideo = document.getElementById("cameraVideo");
  const landmarkCanvas = document.getElementById("landmarkCanvas");
  const landmarkCtx = landmarkCanvas.getContext("2d");
  const cameraPlaceholder = document.getElementById("cameraPlaceholder");
  const toggleCameraBtn = document.getElementById("toggleCameraBtn");
  const recognitionModeSelect = document.getElementById("recognitionModeSelect");
  const autoSpeakToggle = document.getElementById("autoSpeakToggle");
  const mirrorToggle = document.getElementById("mirrorToggle");
  const detectedSignBadge = document.getElementById("detectedSignBadge");
  const detectedKindBadge = document.getElementById("detectedKindBadge");
  const detectedConfBadge = document.getElementById("detectedConfBadge");
  const holdProgressBar = document.getElementById("holdProgressBar");
  const cameraDesc = document.getElementById("cameraDesc");
  const cameraStatusMsg = document.getElementById("cameraStatusMsg");
  const recognizedText = document.getElementById("recognizedText");
  const speakBtn = document.getElementById("speakBtn");
  const stopSpeakBtn = document.getElementById("stopSpeakBtn");
  const speechRateSelect = document.getElementById("speechRateSelect");
  const spaceBtn = document.getElementById("spaceBtn");
  const backspaceBtn = document.getElementById("backspaceBtn");
  const clearCameraTextBtn = document.getElementById("clearCameraTextBtn");
  const sendToAvatarBtn = document.getElementById("sendToAvatarBtn");
  const detectedSequenceGrid = document.getElementById("detectedSequenceGrid");
  const detectedSequenceCount = document.getElementById("detectedSequenceCount");
  const gestureGuideGrid = document.getElementById("gestureGuideGrid");

  const signRecognizer = new SignRecognizer();
  let cameraStream = null;
  let cameraRunning = false;
  let cameraRafId = null;
  let lastVideoTime = -1;
  let signVocabMap = {};
  let detectedTokens = [];
  let lastCommittedKind = null;

  let queue = [];
  let currentIndex = 0;
  let isPlayingSequence = false;

  function setStatus(msg) {
    statusMsg.textContent = msg || "";
  }

  function highlightCard(index) {
    const cards = sequenceGrid.querySelectorAll(".sign-card");
    cards.forEach((card, idx) => {
      card.classList.toggle("active", idx === index);
    });
  }

  function playItemAt(index) {
    if (!queue.length) return;
    if (index >= queue.length) {
      isPlayingSequence = false;
      playPauseBtn.textContent = "Play";
      progressBadge.textContent = `Completed (${queue.length}/${queue.length})`;
      return;
    }

    currentIndex = index;
    const item = queue[index];
    isPlayingSequence = true;

    avatarVideo.loop = false;
    avatarVideo.src = item.url;
    avatarVideo.poster = item.thumbnail;
    avatarVideo.playbackRate = parseFloat(speedSelect.value) || 1.0;

    avatarVideo.play().catch(() => {
      // Browser autoplay fallback: user can click Play
      playPauseBtn.textContent = "Play";
      isPlayingSequence = false;
    });

    activeTokenBadge.textContent = item.display;
    activeTypeBadge.textContent = item.type === "fingerspell" && item.source_word
      ? `FINGERSPELL (${item.source_word})`
      : item.type.toUpperCase();
    progressBadge.textContent = `Sign ${index + 1} of ${queue.length}`;
    gestureDesc.textContent = item.description || `Signing '${item.display}'.`;
    playPauseBtn.textContent = "Pause";
    playPauseBtn.disabled = false;
    replayBtn.disabled = false;
    highlightCard(index);
  }

  avatarVideo.addEventListener("ended", () => {
    if (!isPlayingSequence || !queue.length) return;
    playItemAt(currentIndex + 1);
  });

  playPauseBtn.addEventListener("click", () => {
    if (!queue.length) return;
    if (avatarVideo.paused) {
      if (currentIndex >= queue.length) currentIndex = 0;
      isPlayingSequence = true;
      avatarVideo.play().catch(() => {});
      playPauseBtn.textContent = "Pause";
    } else {
      isPlayingSequence = false;
      avatarVideo.pause();
      playPauseBtn.textContent = "Play";
    }
  });

  replayBtn.addEventListener("click", () => {
    if (queue.length) playItemAt(0);
  });

  speedSelect.addEventListener("change", () => {
    avatarVideo.playbackRate = parseFloat(speedSelect.value) || 1.0;
  });

  function renderSequence(items) {
    sequenceGrid.innerHTML = "";
    sequenceCount.textContent = `${items.length} ${items.length === 1 ? "sign" : "signs"}`;

    if (!items.length) {
      sequenceGrid.innerHTML = `<p class="empty-hint">No translatable words found. Try entering letters or common words.</p>`;
      return;
    }

    items.forEach((item, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sign-card";
      btn.innerHTML = `
        <img src="${item.thumbnail}" alt="Sign for ${item.display}" loading="lazy" />
        <span class="sign-label">${item.display}</span>
        <span class="sign-kind">${item.type}</span>
      `;
      btn.addEventListener("click", () => playItemAt(idx));
      sequenceGrid.appendChild(btn);
    });
  }

  async function runTranslation(textOverride) {
    const text = (typeof textOverride === "string" ? textOverride : textInput.value).trim();
    if (!text) {
      setStatus("Please enter a word or sentence to translate.");
      return;
    }

    translateBtn.disabled = true;
    setStatus("Translating text to sign animations...");

    try {
      const res = await fetch("/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, dialect: dialectSelect.value }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Translation failed.");

      queue = data.items || [];
      renderSequence(queue);

      if (queue.length) {
        setStatus(`Playing ${queue.length} sign animation${queue.length === 1 ? "" : "s"} (${data.dialect}).`);
        playItemAt(0);
      } else {
        setStatus("No matching signs found.");
      }
    } catch (err) {
      setStatus(err.message || "Error contacting translation server.");
    } finally {
      translateBtn.disabled = false;
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    runTranslation();
  });

  clearBtn.addEventListener("click", () => {
    textInput.value = "";
    queue = [];
    currentIndex = 0;
    isPlayingSequence = false;
    avatarVideo.loop = true;
    avatarVideo.src = "/static/animations/default.mp4";
    avatarVideo.play().catch(() => {});
    activeTokenBadge.textContent = "READY";
    activeTypeBadge.textContent = "AVATAR";
    progressBadge.textContent = "";
    gestureDesc.textContent = "Enter a word or sentence above and click Translate to play sequential sign animations.";
    playPauseBtn.disabled = true;
    replayBtn.disabled = true;
    sequenceCount.textContent = "0 signs";
    sequenceGrid.innerHTML = `<p class="empty-hint">Translated words and fingerspelled letters will appear here in sequence.</p>`;
    setStatus("");
    textInput.focus();
  });

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const phrase = chip.dataset.phrase || "";
      textInput.value = phrase;
      runTranslation(phrase);
    });
  });

  // Speech-to-Sign via Web Speech API
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  let isListening = false;

  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = false;

    recognition.onstart = () => {
      isListening = true;
      micBtn.classList.add("listening");
      setStatus("Listening... speak a phrase clearly.");
    };

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      textInput.value = transcript;
      setStatus(`Recognized: "${transcript}"`);
      runTranslation(transcript);
    };

    recognition.onerror = (event) => {
      setStatus(`Microphone error: ${event.error}. You can type directly instead.`);
    };

    recognition.onend = () => {
      isListening = false;
      micBtn.classList.remove("listening");
    };
  }

  micBtn.addEventListener("click", () => {
    if (!recognition) {
      setStatus("Speech recognition is not supported in this browser. Try Chrome or Edge, or type text directly.");
      return;
    }
    if (isListening) {
      recognition.stop();
    } else {
      recognition.start();
    }
  });

  // Modal helpers
  function openModal(id) {
    document.getElementById(id).hidden = false;
  }

  function closeModal(id) {
    document.getElementById(id).hidden = true;
  }

  document.querySelectorAll("[data-close]").forEach((el) => {
    el.addEventListener("click", () => closeModal(el.dataset.close));
  });

  // Dictionary modal
  async function loadAnimationsDropdown() {
    if (newAnimationSelect.options.length) return;
    const res = await fetch("/api/animations");
    const data = await res.json();
    (data.animations || []).forEach((file) => {
      const opt = document.createElement("option");
      opt.value = file;
      opt.textContent = file;
      if (file === "hello.mp4") opt.selected = true;
      newAnimationSelect.appendChild(opt);
    });
  }

  async function loadDictionary() {
    const q = encodeURIComponent(dictSearchInput.value.trim());
    const d = encodeURIComponent(dialectSelect.value);
    const res = await fetch(`/api/dictionary?dialect=${d}&q=${q}`);
    const data = await res.json();
    dictList.innerHTML = "";

    (data.entries || []).forEach((entry) => {
      const item = document.createElement("div");
      item.className = "dict-item";
      item.innerHTML = `
        <img src="/static/thumbnails/${entry.thumbnail_file}" alt="${entry.phrase}" loading="lazy" />
        <div>
          <div class="dict-item-title">${entry.phrase.toUpperCase()}</div>
          <div class="dict-item-sub">${entry.category} &middot; ${entry.animation_file}</div>
        </div>
      `;
      item.addEventListener("click", () => {
        textInput.value = entry.phrase;
        closeModal("dictModal");
        runTranslation(entry.phrase);
      });
      dictList.appendChild(item);
    });
  }

  openDictBtn.addEventListener("click", async () => {
    openModal("dictModal");
    await Promise.all([loadAnimationsDropdown(), loadDictionary()]);
  });

  dictSearchInput.addEventListener("input", () => loadDictionary());

  addWordForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    dictFormMsg.textContent = "";
    dictFormMsg.classList.remove("error");

    const payload = {
      phrase: document.getElementById("newPhrase").value,
      dialect: document.getElementById("newDialect").value,
      animation_file: newAnimationSelect.value,
      description: document.getElementById("newDesc").value,
    };

    const res = await fetch("/api/dictionary", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      dictFormMsg.classList.add("error");
      dictFormMsg.textContent = data.error || "Could not save mapping.";
      return;
    }
    dictFormMsg.textContent = data.message || "Saved!";
    addWordForm.reset();
    await loadDictionary();
  });

  // Auth & personalization modal
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const target = tab.dataset.tab;
      loginForm.hidden = target !== "loginTab";
      registerForm.hidden = target !== "registerTab";
    });
  });

  async function refreshUserSession() {
    try {
      const res = await fetch("/api/me");
      const data = await res.json();
      if (data.user) {
        openAuthBtn.textContent = data.user.username;
        authFormsView.hidden = true;
        profileView.hidden = false;
        document.getElementById("profileUser").textContent = data.user.username;
        document.getElementById("profileEmail").textContent = data.user.email;
        document.getElementById("profileDialect").textContent = data.user.preferred_dialect;
        dialectSelect.value = data.user.preferred_dialect || "ASL";

        const historyList = document.getElementById("historyList");
        historyList.innerHTML = "";
        if (!(data.history || []).length) {
          historyList.innerHTML = `<li class="muted">No translations saved yet.</li>`;
        } else {
          data.history.forEach((h) => {
            const li = document.createElement("li");
            const dirLabel = h.direction === "sign_to_text" ? "Sign→Text" : "Text→Sign";
            li.innerHTML = `<span>${h.input_text}</span><span class="muted">${dirLabel} &middot; ${h.dialect} &middot; ${h.animation_count} signs</span>`;
            li.addEventListener("click", () => {
              dialectSelect.value = h.dialect;
              closeModal("authModal");
              if (h.direction === "sign_to_text") {
                switchMode("sign-to-text");
                recognizedText.value = h.input_text;
                speakPhrase(h.input_text);
              } else {
                switchMode("text-to-sign");
                textInput.value = h.input_text;
                runTranslation(h.input_text);
              }
            });
            historyList.appendChild(li);
          });
        }
      } else {
        openAuthBtn.textContent = "Sign In";
        authFormsView.hidden = false;
        profileView.hidden = true;
      }
    } catch {
      // Ignore silent session check errors
    }
  }

  openAuthBtn.addEventListener("click", async () => {
    await refreshUserSession();
    openModal("authModal");
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = document.getElementById("loginMsg");
    msg.textContent = "";
    const res = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        identifier: document.getElementById("loginIdentifier").value,
        password: document.getElementById("loginPassword").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      msg.textContent = data.error || "Sign in failed.";
      return;
    }
    await refreshUserSession();
    closeModal("authModal");
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = document.getElementById("registerMsg");
    msg.textContent = "";
    const res = await fetch("/api/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.getElementById("regUsername").value,
        email: document.getElementById("regEmail").value,
        password: document.getElementById("regPassword").value,
        preferred_dialect: document.getElementById("regDialect").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      msg.textContent = data.error || "Registration failed.";
      return;
    }
    await refreshUserSession();
    closeModal("authModal");
  });

  logoutBtn.addEventListener("click", async () => {
    await fetch("/api/logout", { method: "POST" });
    await refreshUserSession();
    closeModal("authModal");
  });

  // =========================================================================
  // Bidirectional Mode Switcher & Camera Sign-to-Text + Speech Synthesis
  // =========================================================================

  function switchMode(mode) {
    const isCamera = mode === "sign-to-text";
    modeTabs.forEach((tab) => {
      const active = tab.dataset.mode === mode;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
    });

    textToSignView.hidden = isCamera;
    signToTextView.hidden = !isCamera;
    appTitle.textContent = isCamera
      ? "Camera Sign-to-Text & Speech Translator"
      : "Text-to-Avatar Sign Language Translator";

    if (isCamera) {
      isPlayingSequence = false;
      avatarVideo.pause();
      loadSignVocabulary();
      renderGestureGuide();
    } else if (cameraRunning) {
      stopCamera();
    }
  }

  modeTabs.forEach((tab) => {
    tab.addEventListener("click", () => switchMode(tab.dataset.mode));
  });

  async function loadSignVocabulary() {
    try {
      const res = await fetch(`/api/sign-vocabulary?dialect=${encodeURIComponent(dialectSelect.value)}`);
      const data = await res.json();
      signVocabMap = data.signs || {};
    } catch {
      // Keep existing map on transient error
    }
  }

  dialectSelect.addEventListener("change", () => {
    if (!signToTextView.hidden) {
      loadSignVocabulary();
    }
  });

  function renderGestureGuide() {
    const mode = recognitionModeSelect.value;
    let items = [];
    if (mode === "words") {
      items = RECOGNIZABLE_SIGNS.words;
    } else if (mode === "alphabet") {
      items = RECOGNIZABLE_SIGNS.alphabet;
    } else if (mode === "numbers") {
      items = RECOGNIZABLE_SIGNS.numbers;
    } else {
      items = [...RECOGNIZABLE_SIGNS.words, ...RECOGNIZABLE_SIGNS.alphabet.slice(0, 8)];
    }

    gestureGuideGrid.innerHTML = items
      .map(
        (item) => `
        <div class="guide-item">
          <strong>${item.label}</strong>
          <span>${item.hint}</span>
        </div>
      `
      )
      .join("");
  }

  recognitionModeSelect.addEventListener("change", () => {
    signRecognizer.resetTracking();
    renderGestureGuide();
  });

  mirrorToggle.addEventListener("change", () => {
    cameraVideo.classList.toggle("mirrored", mirrorToggle.checked);
  });

  function speakPhrase(text, { interrupt = true } = {}) {
    const clean = (text || "").trim();
    if (!clean) return;
    if (!("speechSynthesis" in window)) {
      cameraStatusMsg.textContent = "Text-to-Speech is not supported in this browser.";
      return;
    }
    if (interrupt) {
      window.speechSynthesis.cancel();
    }
    const utterance = new SpeechSynthesisUtterance(clean);
    utterance.lang = "en-US";
    utterance.rate = parseFloat(speechRateSelect.value) || 1.0;
    utterance.onstart = () => {
      stopSpeakBtn.disabled = false;
    };
    utterance.onend = () => {
      stopSpeakBtn.disabled = true;
    };
    utterance.onerror = () => {
      stopSpeakBtn.disabled = true;
    };
    window.speechSynthesis.speak(utterance);
  }

  speakBtn.addEventListener("click", () => {
    const text = recognizedText.value.trim();
    if (!text) {
      cameraStatusMsg.textContent = "No recognized text to speak yet. Show signs to the camera or type below.";
      return;
    }
    cameraStatusMsg.textContent = `Speaking: "${text}"`;
    speakPhrase(text, { interrupt: true });
    saveSignToTextHistory(text);
  });

  stopSpeakBtn.addEventListener("click", () => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    stopSpeakBtn.disabled = true;
  });

  async function saveSignToTextHistory(textOverride) {
    const text = (textOverride ?? recognizedText.value).trim();
    if (!text) return;
    try {
      await fetch("/api/sign-to-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tokens: detectedTokens,
          text,
          dialect: dialectSelect.value,
          save_history: true,
        }),
      });
    } catch {
      // Ignore silent history errors
    }
  }

  function renderDetectedSequence() {
    detectedSequenceGrid.innerHTML = "";
    detectedSequenceCount.textContent = `${detectedTokens.length} ${detectedTokens.length === 1 ? "sign" : "signs"}`;
    if (!detectedTokens.length) {
      detectedSequenceGrid.innerHTML = `<p class="empty-hint">Recognized signs from your camera will appear here.</p>`;
      return;
    }

    detectedTokens.forEach((tok) => {
      const meta = signVocabMap[tok.toLowerCase()] || signVocabMap["default"];
      const thumb = meta ? `/static/thumbnails/${meta.thumbnail_file}` : "/static/thumbnails/default.png";
      const cat = meta ? meta.category : "sign";
      const card = document.createElement("button");
      card.type = "button";
      card.className = "sign-card";
      card.title = `Click to speak '${tok.toUpperCase()}'`;
      card.innerHTML = `
        <img src="${thumb}" alt="Detected sign ${tok.toUpperCase()}" loading="lazy" />
        <span class="sign-label">${tok.toUpperCase()}</span>
        <span class="sign-kind">${cat}</span>
      `;
      card.addEventListener("click", () => speakPhrase(tok));
      detectedSequenceGrid.appendChild(card);
    });
  }

  function appendRecognizedPrediction(prediction) {
    const token = prediction.token;
    const isChar = prediction.kind === "alphabet" || prediction.kind === "number";
    const current = recognizedText.value;

    if (isChar) {
      const needsSpace =
        current.length > 0 &&
        !current.endsWith(" ") &&
        lastCommittedKind !== "alphabet" &&
        lastCommittedKind !== "number";
      recognizedText.value = `${current}${needsSpace ? " " : ""}${token}`;
    } else {
      const needsSpace = current.length > 0 && !current.endsWith(" ");
      recognizedText.value = `${current}${needsSpace ? " " : ""}${token}`;
    }
    lastCommittedKind = prediction.kind;

    detectedTokens.push(token);
    renderDetectedSequence();

    const meta = signVocabMap[token.toLowerCase()];
    cameraDesc.textContent = meta?.description || `Captured '${prediction.label}'.`;
    cameraStatusMsg.textContent = `Captured sign: ${prediction.label}`;

    if (autoSpeakToggle.checked) {
      speakPhrase(prediction.token === "love" ? "I love you" : prediction.token, { interrupt: false });
    }
  }

  spaceBtn.addEventListener("click", () => {
    if (recognizedText.value && !recognizedText.value.endsWith(" ")) {
      recognizedText.value += " ";
    }
    lastCommittedKind = "word";
    recognizedText.focus();
  });

  backspaceBtn.addEventListener("click", () => {
    recognizedText.value = recognizedText.value.slice(0, -1);
    if (detectedTokens.length) {
      detectedTokens.pop();
      renderDetectedSequence();
    }
  });

  clearCameraTextBtn.addEventListener("click", () => {
    recognizedText.value = "";
    detectedTokens = [];
    lastCommittedKind = null;
    renderDetectedSequence();
    cameraStatusMsg.textContent = "";
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      stopSpeakBtn.disabled = true;
    }
  });

  sendToAvatarBtn.addEventListener("click", async () => {
    const text = recognizedText.value.trim();
    if (!text) {
      cameraStatusMsg.textContent = "Capture or type some text first before sending to the avatar.";
      return;
    }
    await saveSignToTextHistory(text);
    switchMode("text-to-sign");
    textInput.value = text;
    runTranslation(text);
  });

  function cameraLoop() {
    if (!cameraRunning) return;

    if (cameraVideo.readyState >= 2 && cameraVideo.currentTime !== lastVideoTime) {
      lastVideoTime = cameraVideo.currentTime;

      if (landmarkCanvas.width !== cameraVideo.videoWidth || landmarkCanvas.height !== cameraVideo.videoHeight) {
        landmarkCanvas.width = cameraVideo.videoWidth || 640;
        landmarkCanvas.height = cameraVideo.videoHeight || 480;
      }

      const result = signRecognizer.processFrame(cameraVideo, performance.now(), {
        mode: recognitionModeSelect.value,
        dialect: dialectSelect.value,
      });

      drawHandLandmarks(landmarkCtx, result.landmarks, landmarkCanvas.width, landmarkCanvas.height, {
        mirror: mirrorToggle.checked,
        holdProgress: result.holdProgress,
      });

      holdProgressBar.style.width = `${Math.round(result.holdProgress * 100)}%`;

      if (result.prediction) {
        detectedSignBadge.textContent = result.prediction.label;
        detectedKindBadge.textContent = result.prediction.kind.toUpperCase();
        detectedConfBadge.textContent = `${Math.round(result.prediction.confidence * 100)}%`;
      } else if (result.landmarks.length) {
        detectedSignBadge.textContent = "HAND DETECTED";
        detectedKindBadge.textContent = "ANALYZING";
        detectedConfBadge.textContent = "";
      } else {
        detectedSignBadge.textContent = "SHOW HAND";
        detectedKindBadge.textContent = "WAITING";
        detectedConfBadge.textContent = "";
      }

      if (result.committed) {
        appendRecognizedPrediction(result.committed);
      }
    }

    cameraRafId = requestAnimationFrame(cameraLoop);
  }

  async function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      cameraStatusMsg.textContent = "Camera access is unavailable in this browser or context (requires localhost or HTTPS).";
      return;
    }

    toggleCameraBtn.disabled = true;
    toggleCameraBtn.textContent = "Starting...";
    cameraStatusMsg.textContent = "Requesting camera access & loading hand-tracking model...";

    try {
      await Promise.all([
        loadSignVocabulary(),
        signRecognizer.init(),
      ]);

      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });

      cameraVideo.srcObject = cameraStream;
      await cameraVideo.play();

      cameraPlaceholder.hidden = true;
      cameraRunning = true;
      lastVideoTime = -1;
      toggleCameraBtn.textContent = "Stop Camera";
      toggleCameraBtn.classList.remove("btn-primary");
      toggleCameraBtn.classList.add("btn-danger");
      detectedSignBadge.textContent = "READY";
      detectedKindBadge.textContent = "TRACKING";
      cameraStatusMsg.textContent = "Camera active. Perform a sign and hold steadily (~0.7s) to capture.";

      cameraRafId = requestAnimationFrame(cameraLoop);
    } catch (err) {
      stopCamera();
      const msg = err?.name === "NotAllowedError"
        ? "Camera permission denied. Please allow camera access in your browser settings."
        : `Could not start sign camera: ${err?.message || "Check camera & internet connection for hand-tracking model."}`;
      cameraStatusMsg.textContent = msg;
    } finally {
      toggleCameraBtn.disabled = false;
    }
  }

  function stopCamera() {
    cameraRunning = false;
    if (cameraRafId) {
      cancelAnimationFrame(cameraRafId);
      cameraRafId = null;
    }
    if (cameraStream) {
      cameraStream.getTracks().forEach((track) => track.stop());
      cameraStream = null;
    }
    cameraVideo.srcObject = null;
    landmarkCtx.clearRect(0, 0, landmarkCanvas.width, landmarkCanvas.height);
    cameraPlaceholder.hidden = false;
    holdProgressBar.style.width = "0%";
    detectedSignBadge.textContent = "CAMERA OFF";
    detectedKindBadge.textContent = "SIGN → TEXT";
    detectedConfBadge.textContent = "";
    toggleCameraBtn.textContent = "Start Camera";
    toggleCameraBtn.classList.remove("btn-danger");
    toggleCameraBtn.classList.add("btn-primary");
    signRecognizer.resetTracking();
  }

  toggleCameraBtn.addEventListener("click", () => {
    if (cameraRunning) {
      stopCamera();
      cameraStatusMsg.textContent = "Camera stopped.";
    } else {
      startCamera();
    }
  });

  renderGestureGuide();
  refreshUserSession();
})();
