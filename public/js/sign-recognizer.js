/**
 * Browser-based Hand Landmark & Sign Language Recognizer
 * Uses MediaPipe Tasks Vision (HandLandmarker) + geometric & temporal motion rules.
 */

export const HAND_CONNECTIONS = [
  [0, 1], [1, 2], [2, 3], [3, 4],       // Thumb
  [0, 5], [5, 6], [6, 7], [7, 8],       // Index
  [0, 9], [9, 10], [10, 11], [11, 12],  // Middle
  [0, 13], [13, 14], [14, 15], [15, 16],// Ring
  [0, 17], [17, 18], [18, 19], [19, 20],// Pinky
  [5, 9], [9, 13], [13, 17],            // Palm arch
];

export const RECOGNIZABLE_SIGNS = {
  words: [
    { token: "hello", label: "HELLO", hint: "Open 5-finger palm raised (wave side-to-side or hold steady)" },
    { token: "thank you", label: "THANK YOU", hint: "Flat hand with fingers together moving forward/downward" },
    { token: "please", label: "PLEASE", hint: "Flat open palm moving in a circular motion" },
    { token: "sorry", label: "SORRY", hint: "Closed fist moving in a gentle circle" },
    { token: "yes", label: "YES", hint: "Closed fist nodding up and down" },
    { token: "no", label: "NO", hint: "Thumbs-down, or thumb pinching index & middle fingertips" },
    { token: "good", label: "GOOD", hint: "Thumbs-up gesture held upright" },
    { token: "help", label: "HELP", hint: "Two hands: fist resting above an open palm" },
    { token: "stop", label: "STOP", hint: "Flat palm held vertical facing camera (or two-hand chop)" },
    { token: "love", label: "I LOVE YOU", hint: "Thumb, index, and pinky extended (ILY sign)" },
    { token: "water", label: "WATER", hint: "3 middle fingers up in a 'W' shape" },
    { token: "wait", label: "WAIT", hint: "Index finger pointing straight up" },
    { token: "repeat", label: "REPEAT", hint: "Curved 'C' handshape" },
    { token: "school", label: "SCHOOL", hint: "Two open palms close together" },
    { token: "friend", label: "FRIEND", hint: "Two index fingers side-by-side" },
    { token: "emergency", label: "EMERGENCY", hint: "Curled hand/fist shaking briskly side-to-side" },
    { token: "namaste", label: "NAMASTE (ISL)", hint: "Two open palms pressed together vertically" },
  ],
  numbers: [
    { token: "0", label: "0", hint: "All fingertips curved to meet thumb in an 'O'" },
    { token: "1", label: "1", hint: "Index finger up, all others closed" },
    { token: "2", label: "2", hint: "Index and middle fingers up in a 'V'" },
    { token: "3", label: "3", hint: "Thumb, index, and middle fingers extended" },
    { token: "4", label: "4", hint: "Four fingers up, thumb tucked across palm" },
    { token: "5", label: "5", hint: "All five fingers extended and spread" },
    { token: "6", label: "6", hint: "Thumb touching pinky tip, other 3 fingers up" },
    { token: "7", label: "7", hint: "Thumb touching ring fingertip, other 3 fingers up" },
    { token: "8", label: "8", hint: "Thumb touching middle fingertip, other 3 fingers up" },
    { token: "9", label: "9", hint: "Thumb touching index fingertip ('F' / OK), other 3 up" },
  ],
  alphabet: [
    { token: "a", label: "A", hint: "Closed fist with thumb upright alongside index" },
    { token: "b", label: "B", hint: "Four fingers straight up & together, thumb tucked" },
    { token: "c", label: "C", hint: "Curved 'C' arc with thumb and fingers" },
    { token: "d", label: "D", hint: "Index finger straight up, thumb & others form circle" },
    { token: "e", label: "E", hint: "All fingertips curled tightly down onto thumb" },
    { token: "f", label: "F", hint: "Thumb & index tip pinch, middle/ring/pinky up" },
    { token: "g", label: "G", hint: "Index & thumb pointing sideways horizontally" },
    { token: "h", label: "H", hint: "Index & middle fingers pointing sideways together" },
    { token: "i", label: "I", hint: "Pinky finger straight up, others closed" },
    { token: "k", label: "K", hint: "Index & middle up in V, thumb extended between them" },
    { token: "l", label: "L", hint: "Index straight up & thumb out at 90 degrees" },
    { token: "o", label: "O", hint: "All fingertips touching thumb tip in an 'O'" },
    { token: "r", label: "R", hint: "Index & middle fingers up and crossed/overlapping" },
    { token: "s", label: "S", hint: "Tight fist with thumb wrapped across fingers" },
    { token: "u", label: "U", hint: "Index & middle fingers up and pressed together" },
    { token: "v", label: "V", hint: "Index & middle fingers up and spread apart" },
    { token: "w", label: "W", hint: "Index, middle, and ring fingers up and spread" },
    { token: "y", label: "Y", hint: "Thumb and pinky extended ('hang loose')" },
  ],
};

function dist2D(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function jointAngle(a, b, c) {
  const v1x = a.x - b.x;
  const v1y = a.y - b.y;
  const v2x = c.x - b.x;
  const v2y = c.y - b.y;
  const mag1 = Math.hypot(v1x, v1y);
  const mag2 = Math.hypot(v2x, v2y);
  if (mag1 < 1e-6 || mag2 < 1e-6) return 180;
  const cos = Math.max(-1, Math.min(1, (v1x * v2x + v1y * v2y) / (mag1 * mag2)));
  return (Math.acos(cos) * 180) / Math.PI;
}

export function extractHandFeatures(lm) {
  const wrist = lm[0];
  const palmSize = Math.max(dist2D(wrist, lm[9]), 0.04);

  const fingerSpec = [
    { name: "index", mcp: 5, pip: 6, dip: 7, tip: 8 },
    { name: "middle", mcp: 9, pip: 10, dip: 11, tip: 12 },
    { name: "ring", mcp: 13, pip: 14, dip: 15, tip: 16 },
    { name: "pinky", mcp: 17, pip: 18, dip: 19, tip: 20 },
  ];

  const fingers = {};
  for (const f of fingerSpec) {
    const pipAngle = jointAngle(lm[f.mcp], lm[f.pip], lm[f.tip]);
    const tipWristRatio = dist2D(wrist, lm[f.tip]) / Math.max(dist2D(wrist, lm[f.pip]), 0.01);
    const tipMcpRatio = dist2D(lm[f.mcp], lm[f.tip]) / palmSize;
    const extended = pipAngle > 145 && tipWristRatio > 1.28 && tipMcpRatio > 0.68;
    const halfBent = !extended && pipAngle > 95 && tipMcpRatio > 0.45;
    const curled = !extended && !halfBent;
    fingers[f.name] = { pipAngle, tipWristRatio, tipMcpRatio, extended, halfBent, curled };
  }

  const thumbAngle = jointAngle(lm[2], lm[3], lm[4]);
  const thumbOutRatio = dist2D(lm[4], lm[5]) / palmSize;
  const thumbAcrossRatio = dist2D(lm[4], lm[17]) / palmSize;
  const thumbToPalm = dist2D(lm[4], lm[9]) / palmSize;
  const thumbExtended = thumbAngle > 138 && thumbOutRatio > 0.56;

  const dThumbIndex = dist2D(lm[4], lm[8]) / palmSize;
  const dThumbMiddle = dist2D(lm[4], lm[12]) / palmSize;
  const dThumbRing = dist2D(lm[4], lm[16]) / palmSize;
  const dThumbPinky = dist2D(lm[4], lm[20]) / palmSize;

  const dIndexMiddle = dist2D(lm[8], lm[12]) / palmSize;
  const dMiddleRing = dist2D(lm[12], lm[16]) / palmSize;
  const dRingPinky = dist2D(lm[16], lm[20]) / palmSize;

  const palmDx = (lm[9].x - wrist.x) / palmSize;
  const palmDy = (lm[9].y - wrist.y) / palmSize;
  const pointingUp = palmDy < -0.55;
  const pointingDown = palmDy > 0.55;
  const pointingSide = Math.abs(palmDx) > Math.abs(palmDy) * 1.15;

  const thumbDy = (lm[4].y - lm[2].y) / palmSize;
  const thumbUp = thumbDy < -0.45 && thumbOutRatio > 0.55;
  const thumbDown = thumbDy > 0.45 && thumbOutRatio > 0.52;

  const indexDx = (lm[8].x - lm[5].x) / palmSize;
  const indexDy = (lm[8].y - lm[5].y) / palmSize;
  const indexSideways = Math.abs(indexDx) > Math.abs(indexDy) * 1.25;

  const extendedCount =
    (fingers.index.extended ? 1 : 0) +
    (fingers.middle.extended ? 1 : 0) +
    (fingers.ring.extended ? 1 : 0) +
    (fingers.pinky.extended ? 1 : 0);

  return {
    wrist,
    palmCenter: { x: (wrist.x + lm[9].x) * 0.5, y: (wrist.y + lm[9].y) * 0.5 },
    palmSize,
    fingers,
    thumb: {
      angle: thumbAngle,
      outRatio: thumbOutRatio,
      acrossRatio: thumbAcrossRatio,
      toPalm: thumbToPalm,
      extended: thumbExtended,
      up: thumbUp,
      down: thumbDown,
    },
    pinch: {
      index: dThumbIndex,
      middle: dThumbMiddle,
      ring: dThumbRing,
      pinky: dThumbPinky,
    },
    gaps: {
      indexMiddle: dIndexMiddle,
      middleRing: dMiddleRing,
      ringPinky: dRingPinky,
    },
    orientation: {
      palmDx,
      palmDy,
      pointingUp,
      pointingDown,
      pointingSide,
      indexSideways,
    },
    extendedCount,
    landmarks: lm,
  };
}

function analyzeMotion(history) {
  if (history.length < 8) {
    return { horizOsc: 0, vertOsc: 0, circular: false, movingDown: false, speed: 0 };
  }
  const recent = history.slice(-16);
  let minX = 1, maxX = 0, minY = 1, maxY = 0;
  let pathLen = 0;
  let xReversals = 0;
  let yReversals = 0;
  let prevDx = 0;
  let prevDy = 0;

  for (let i = 0; i < recent.length; i++) {
    const p = recent[i];
    if (p.x < minX) minX = p.x;
    if (p.x > maxX) maxX = p.x;
    if (p.y < minY) minY = p.y;
    if (p.y > maxY) maxY = p.y;
    if (i > 0) {
      const dx = p.x - recent[i - 1].x;
      const dy = p.y - recent[i - 1].y;
      pathLen += Math.hypot(dx, dy);
      if (Math.abs(dx) > 0.005) {
        if (prevDx !== 0 && Math.sign(dx) !== Math.sign(prevDx)) xReversals++;
        prevDx = dx;
      }
      if (Math.abs(dy) > 0.005) {
        if (prevDy !== 0 && Math.sign(dy) !== Math.sign(prevDy)) yReversals++;
        prevDy = dy;
      }
    }
  }

  const spanX = maxX - minX;
  const spanY = maxY - minY;
  const dt = Math.max(0.1, (recent[recent.length - 1].t - recent[0].t) / 1000);
  const speed = pathLen / dt;
  const netDy = recent[recent.length - 1].y - recent[0].y;

  const circular = spanX > 0.045 && spanY > 0.045 && xReversals >= 1 && yReversals >= 1 && pathLen > 0.22;
  const horizOsc = spanX > 0.055 && xReversals >= 1 ? xReversals * spanX : 0;
  const vertOsc = spanY > 0.045 && yReversals >= 1 ? yReversals * spanY : 0;
  const movingDown = netDy > 0.06 && spanY > spanX;

  return { horizOsc, vertOsc, circular, movingDown, speed, spanX, spanY };
}

function classifyNumber(f) {
  const { fingers, thumb, pinch, gaps, extendedCount } = f;

  if (
    extendedCount === 0 &&
    !thumb.extended &&
    pinch.index < 0.42 &&
    pinch.middle < 0.48
  ) {
    return { token: "0", label: "0", confidence: 0.86, kind: "number" };
  }
  if (fingers.index.extended && fingers.middle.curled && fingers.ring.curled && fingers.pinky.curled && !thumb.extended) {
    return { token: "1", label: "1", confidence: 0.91, kind: "number" };
  }
  if (fingers.index.extended && fingers.middle.extended && fingers.ring.curled && fingers.pinky.curled && !thumb.extended) {
    return { token: "2", label: "2", confidence: 0.91, kind: "number" };
  }
  if (thumb.extended && fingers.index.extended && fingers.middle.extended && fingers.ring.curled && fingers.pinky.curled) {
    return { token: "3", label: "3", confidence: 0.90, kind: "number" };
  }
  if (extendedCount === 4 && !thumb.extended) {
    return { token: "4", label: "4", confidence: 0.90, kind: "number" };
  }
  if (extendedCount === 4 && thumb.extended && gaps.indexMiddle > 0.24) {
    return { token: "5", label: "5", confidence: 0.92, kind: "number" };
  }
  if (fingers.index.extended && fingers.middle.extended && fingers.ring.extended && !fingers.pinky.extended && pinch.pinky < 0.45) {
    return { token: "6", label: "6", confidence: 0.85, kind: "number" };
  }
  if (fingers.index.extended && fingers.middle.extended && !fingers.ring.extended && fingers.pinky.extended && pinch.ring < 0.45) {
    return { token: "7", label: "7", confidence: 0.85, kind: "number" };
  }
  if (fingers.index.extended && !fingers.middle.extended && fingers.ring.extended && fingers.pinky.extended && pinch.middle < 0.45) {
    return { token: "8", label: "8", confidence: 0.85, kind: "number" };
  }
  if (!fingers.index.extended && fingers.middle.extended && fingers.ring.extended && fingers.pinky.extended && pinch.index < 0.42) {
    return { token: "9", label: "9", confidence: 0.88, kind: "number" };
  }
  return null;
}

function classifyAlphabet(f) {
  const { fingers, thumb, pinch, gaps, orientation, extendedCount, landmarks: lm, palmSize } = f;

  // L: index up + thumb out
  if (
    fingers.index.extended &&
    !fingers.middle.extended &&
    !fingers.ring.extended &&
    !fingers.pinky.extended &&
    thumb.extended &&
    orientation.pointingUp
  ) {
    return { token: "l", label: "L", confidence: 0.92, kind: "alphabet" };
  }

  // Y: thumb + pinky out
  if (
    thumb.extended &&
    !fingers.index.extended &&
    !fingers.middle.extended &&
    !fingers.ring.extended &&
    fingers.pinky.extended
  ) {
    return { token: "y", label: "Y", confidence: 0.92, kind: "alphabet" };
  }

  // I: pinky up only
  if (
    !thumb.extended &&
    !fingers.index.extended &&
    !fingers.middle.extended &&
    !fingers.ring.extended &&
    fingers.pinky.extended
  ) {
    return { token: "i", label: "I", confidence: 0.90, kind: "alphabet" };
  }

  // F: thumb + index pinch, middle + ring + pinky extended
  if (
    pinch.index < 0.42 &&
    fingers.middle.extended &&
    fingers.ring.extended &&
    fingers.pinky.extended
  ) {
    return { token: "f", label: "F", confidence: 0.90, kind: "alphabet" };
  }

  // W: index + middle + ring extended & spread
  if (
    fingers.index.extended &&
    fingers.middle.extended &&
    fingers.ring.extended &&
    fingers.pinky.curled &&
    !thumb.extended
  ) {
    return { token: "w", label: "W", confidence: 0.89, kind: "alphabet" };
  }

  // B: 4 fingers up & together, thumb tucked across palm
  if (
    extendedCount === 4 &&
    !thumb.extended &&
    gaps.indexMiddle < 0.34 &&
    gaps.middleRing < 0.34 &&
    orientation.pointingUp
  ) {
    return { token: "b", label: "B", confidence: 0.89, kind: "alphabet" };
  }

  // G / H (sideways pointing)
  if (orientation.indexSideways) {
    if (fingers.index.extended && fingers.middle.extended && fingers.ring.curled && fingers.pinky.curled) {
      return { token: "h", label: "H", confidence: 0.85, kind: "alphabet" };
    }
    if (fingers.index.extended && fingers.middle.curled && fingers.ring.curled && fingers.pinky.curled) {
      return { token: "g", label: "G", confidence: 0.86, kind: "alphabet" };
    }
  }

  // K, R, U, V (index + middle extended upright)
  if (fingers.index.extended && fingers.middle.extended && fingers.ring.curled && fingers.pinky.curled) {
    if (thumb.extended && gaps.indexMiddle > 0.25) {
      return { token: "k", label: "K", confidence: 0.84, kind: "alphabet" };
    }
    const indexTipX = lm[8].x;
    const middleTipX = lm[12].x;
    const indexPipX = lm[6].x;
    const middlePipX = lm[10].x;
    const crossed = Math.sign(indexTipX - middleTipX) !== Math.sign(indexPipX - middlePipX) && gaps.indexMiddle < 0.22;
    if (crossed) {
      return { token: "r", label: "R", confidence: 0.83, kind: "alphabet" };
    }
    if (gaps.indexMiddle >= 0.32) {
      return { token: "v", label: "V", confidence: 0.90, kind: "alphabet" };
    }
    return { token: "u", label: "U", confidence: 0.86, kind: "alphabet" };
  }

  // D: index extended upright, thumb + middle near each other
  if (
    fingers.index.extended &&
    !fingers.middle.extended &&
    !fingers.ring.extended &&
    !fingers.pinky.extended &&
    !thumb.extended &&
    orientation.pointingUp
  ) {
    if (pinch.middle < 0.52) {
      return { token: "d", label: "D", confidence: 0.87, kind: "alphabet" };
    }
    return { token: "d", label: "D", confidence: 0.80, kind: "alphabet" };
  }

  // O vs C (all fingers half-bent/curled toward thumb)
  if (extendedCount === 0) {
    if (pinch.index < 0.38 && pinch.middle < 0.48) {
      return { token: "o", label: "O", confidence: 0.87, kind: "alphabet" };
    }
    if (
      (fingers.index.halfBent || fingers.middle.halfBent) &&
      pinch.index >= 0.38 &&
      pinch.index <= 1.05 &&
      dist2D(lm[8], lm[5]) / palmSize > 0.42
    ) {
      return { token: "c", label: "C", confidence: 0.84, kind: "alphabet" };
    }
    // A vs S vs E (closed fists)
    if (thumb.up || (thumb.outRatio > 0.54 && lm[4].y < lm[6].y)) {
      return { token: "a", label: "A", confidence: 0.84, kind: "alphabet" };
    }
    if (lm[8].y > lm[6].y && lm[12].y > lm[10].y && thumb.acrossRatio < 0.72) {
      return { token: "s", label: "S", confidence: 0.82, kind: "alphabet" };
    }
    return { token: "e", label: "E", confidence: 0.78, kind: "alphabet" };
  }

  return null;
}

function classifyWords(hands, motion, dialect) {
  // Two-hand signs take precedence when both hands are visible
  if (hands.length === 2) {
    const [h1, h2] = hands;
    const avgPalm = (h1.palmSize + h2.palmSize) * 0.5;
    const wristGap = dist2D(h1.wrist, h2.wrist) / avgPalm;
    const centerGap = dist2D(h1.palmCenter, h2.palmCenter) / avgPalm;

    const h1Open = h1.extendedCount >= 3;
    const h2Open = h2.extendedCount >= 3;
    const h1Fist = h1.extendedCount === 0;
    const h2Fist = h2.extendedCount === 0;

    // NAMASTE (ISL greeting) or SCHOOL (two open hands close together)
    if (h1Open && h2Open && centerGap < 1.35) {
      if (dialect === "ISL" && h1.orientation.pointingUp && h2.orientation.pointingUp) {
        return { token: "namaste", label: "NAMASTE", confidence: 0.90, kind: "word" };
      }
      return { token: "school", label: "SCHOOL", confidence: 0.86, kind: "word" };
    }

    // HELP: one closed fist above an open palm
    if ((h1Fist && h2Open && h1.palmCenter.y < h2.palmCenter.y && centerGap < 2.2) ||
        (h2Fist && h1Open && h2.palmCenter.y < h1.palmCenter.y && centerGap < 2.2)) {
      return { token: "help", label: "HELP", confidence: 0.90, kind: "word" };
    }

    // STOP: one upright open palm touching/above lower open palm
    if (h1Open && h2Open && wristGap < 2.2 && (h1.orientation.pointingSide || h2.orientation.pointingSide)) {
      return { token: "stop", label: "STOP", confidence: 0.85, kind: "word" };
    }

    // FRIEND: two index fingers near each other
    if (
      h1.fingers.index.extended && h1.extendedCount === 1 &&
      h2.fingers.index.extended && h2.extendedCount === 1 &&
      centerGap < 2.0
    ) {
      return { token: "friend", label: "FRIEND", confidence: 0.86, kind: "word" };
    }
  }

  const f = hands[0];
  const { fingers, thumb, pinch, gaps, orientation, extendedCount, landmarks: lm, palmSize } = f;

  // I LOVE YOU (thumb + index + pinky extended)
  if (
    thumb.extended &&
    fingers.index.extended &&
    fingers.middle.curled &&
    fingers.ring.curled &&
    fingers.pinky.extended
  ) {
    return { token: "love", label: "I LOVE YOU", confidence: 0.94, kind: "phrase" };
  }

  // GOOD (thumbs up upright, 4 fingers curled)
  if (extendedCount === 0 && thumb.up) {
    return { token: "good", label: "GOOD", confidence: 0.91, kind: "word" };
  }

  // NO (thumbs down OR index + middle + thumb pinch)
  if (extendedCount === 0 && thumb.down) {
    return { token: "no", label: "NO", confidence: 0.89, kind: "word" };
  }
  if (
    !fingers.ring.extended &&
    !fingers.pinky.extended &&
    pinch.index < 0.36 &&
    pinch.middle < 0.42
  ) {
    return { token: "no", label: "NO", confidence: 0.82, kind: "word" };
  }

  // WATER ('W' handshape: 3 middle fingers extended)
  if (
    fingers.index.extended &&
    fingers.middle.extended &&
    fingers.ring.extended &&
    fingers.pinky.curled
  ) {
    return { token: "water", label: "WATER", confidence: 0.88, kind: "word" };
  }

  // WAIT (single index finger pointing straight up)
  if (
    fingers.index.extended &&
    fingers.middle.curled &&
    fingers.ring.curled &&
    fingers.pinky.curled &&
    !thumb.extended &&
    orientation.pointingUp
  ) {
    return { token: "wait", label: "WAIT", confidence: 0.86, kind: "word" };
  }

  // Open 4-5 fingers (HELLO, PLEASE, THANK YOU, STOP)
  if (extendedCount === 4) {
    if (motion.circular) {
      return { token: "please", label: "PLEASE", confidence: 0.88, kind: "word" };
    }
    if (motion.movingDown && gaps.indexMiddle < 0.35) {
      return { token: "thank you", label: "THANK YOU", confidence: 0.87, kind: "phrase" };
    }
    if (motion.horizOsc > 0.07) {
      return { token: "hello", label: "HELLO", confidence: 0.93, kind: "word" };
    }
    if (!thumb.extended && gaps.indexMiddle < 0.30 && orientation.pointingUp) {
      return { token: "stop", label: "STOP", confidence: 0.84, kind: "word" };
    }
    if (thumb.extended && orientation.pointingUp) {
      return { token: "hello", label: "HELLO", confidence: 0.85, kind: "word" };
    }
    if (gaps.indexMiddle < 0.36 && f.palmCenter.y < 0.52) {
      return { token: "thank you", label: "THANK YOU", confidence: 0.78, kind: "phrase" };
    }
  }

  // Closed fist signs (EMERGENCY, SORRY, YES)
  if (extendedCount === 0 && !thumb.extended) {
    if (motion.horizOsc > 0.085 && motion.speed > 0.45) {
      return { token: "emergency", label: "EMERGENCY", confidence: 0.88, kind: "word" };
    }
    if (motion.circular) {
      return { token: "sorry", label: "SORRY", confidence: 0.87, kind: "word" };
    }
    if (motion.vertOsc > 0.045) {
      return { token: "yes", label: "YES", confidence: 0.89, kind: "word" };
    }
    // Curved C -> REPEAT
    if (
      (fingers.index.halfBent || fingers.middle.halfBent) &&
      pinch.index >= 0.40 &&
      pinch.index <= 1.05 &&
      dist2D(lm[8], lm[5]) / palmSize > 0.42
    ) {
      return { token: "repeat", label: "REPEAT", confidence: 0.82, kind: "word" };
    }
    // Steady closed fist -> YES (when held still)
    return { token: "yes", label: "YES", confidence: 0.75, kind: "word" };
  }

  return null;
}

export class SignRecognizer {
  constructor() {
    this.handLandmarker = null;
    this.isLoaded = false;
    this.isLoading = false;
    this.motionHistory = [];
    this.candidateToken = null;
    this.candidateStart = 0;
    this.lastCommittedToken = null;
    this.lastCommittedAt = 0;
    this.holdDurationMs = 700;
    this.repeatCooldownMs = 1500;
  }

  async init() {
    if (this.isLoaded) return;
    if (this.isLoading) return;
    this.isLoading = true;

    try {
      const visionModule = await import(
        "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs"
      );
      const { FilesetResolver, HandLandmarker } = visionModule;
      const vision = await FilesetResolver.forVisionTasks(
        "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
      );

      const modelAssetPath =
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task";

      try {
        this.handLandmarker = await HandLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath, delegate: "GPU" },
          runningMode: "VIDEO",
          numHands: 2,
          minHandDetectionConfidence: 0.55,
          minHandPresenceConfidence: 0.55,
          minTrackingConfidence: 0.55,
        });
      } catch {
        // Fallback to CPU delegate if WebGL GPU delegate is unavailable
        this.handLandmarker = await HandLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath, delegate: "CPU" },
          runningMode: "VIDEO",
          numHands: 2,
          minHandDetectionConfidence: 0.55,
          minHandPresenceConfidence: 0.55,
          minTrackingConfidence: 0.55,
        });
      }

      this.isLoaded = true;
    } finally {
      this.isLoading = false;
    }
  }

  resetTracking() {
    this.motionHistory = [];
    this.candidateToken = null;
    this.candidateStart = 0;
  }

  processFrame(videoEl, timestampMs, { mode = "auto", dialect = "ASL" } = {}) {
    if (!this.isLoaded || !this.handLandmarker) {
      return { landmarks: [], prediction: null, holdProgress: 0, committed: null };
    }

    const results = this.handLandmarker.detectForVideo(videoEl, timestampMs);
    const allLandmarks = results?.landmarks || [];

    if (!allLandmarks.length) {
      this.resetTracking();
      return { landmarks: [], prediction: null, holdProgress: 0, committed: null };
    }

    const hands = allLandmarks.map((lm) => extractHandFeatures(lm));
    const primary = hands[0];

    this.motionHistory.push({
      x: primary.palmCenter.x,
      y: primary.palmCenter.y,
      t: timestampMs,
    });
    if (this.motionHistory.length > 24) {
      this.motionHistory.shift();
    }

    const motion = analyzeMotion(this.motionHistory);

    let prediction = null;
    if (mode === "words") {
      prediction = classifyWords(hands, motion, dialect);
    } else if (mode === "numbers") {
      prediction = classifyNumber(primary);
    } else if (mode === "alphabet") {
      prediction = classifyAlphabet(primary);
    } else {
      // Auto mode: prioritize clear word/phrase gestures, fall back to unambiguous alphabet/number shapes
      prediction = classifyWords(hands, motion, dialect);
      if (!prediction || prediction.confidence < 0.78) {
        const letter = classifyAlphabet(primary);
        const num = classifyNumber(primary);
        const fallback = letter && (!num || letter.confidence >= num.confidence) ? letter : num;
        if (fallback && (!prediction || fallback.confidence > prediction.confidence + 0.08)) {
          prediction = fallback;
        }
      }
    }

    if (!prediction) {
      this.candidateToken = null;
      this.candidateStart = 0;
      return { landmarks: allLandmarks, prediction: null, holdProgress: 0, committed: null };
    }

    const now = timestampMs;
    if (this.candidateToken !== prediction.token) {
      this.candidateToken = prediction.token;
      this.candidateStart = now;
      return { landmarks: allLandmarks, prediction, holdProgress: 0.08, committed: null };
    }

    const elapsed = now - this.candidateStart;
    const holdProgress = Math.min(1, elapsed / this.holdDurationMs);

    let committed = null;
    const cooldownOk =
      prediction.token !== this.lastCommittedToken ||
      now - this.lastCommittedAt >= this.repeatCooldownMs;

    if (holdProgress >= 1 && cooldownOk) {
      committed = prediction;
      this.lastCommittedToken = prediction.token;
      this.lastCommittedAt = now;
      this.candidateStart = now;
    }

    return {
      landmarks: allLandmarks,
      prediction,
      holdProgress,
      committed,
    };
  }
}

export function drawHandLandmarks(ctx, allLandmarks, width, height, { mirror = true, holdProgress = 0 } = {}) {
  ctx.clearRect(0, 0, width, height);
  if (!allLandmarks || !allLandmarks.length) return;

  const mapX = (x) => (mirror ? (1 - x) * width : x * width);
  const mapY = (y) => y * height;

  const strokeColor = holdProgress >= 0.95 ? "#16a34a" : "#38bdf8";
  const jointColor = holdProgress >= 0.95 ? "#22c55e" : "#ffffff";

  for (const lm of allLandmarks) {
    ctx.lineWidth = 3;
    ctx.strokeStyle = strokeColor;
    for (const [startIdx, endIdx] of HAND_CONNECTIONS) {
      const a = lm[startIdx];
      const b = lm[endIdx];
      ctx.beginPath();
      ctx.moveTo(mapX(a.x), mapY(a.y));
      ctx.lineTo(mapX(b.x), mapY(b.y));
      ctx.stroke();
    }

    for (let i = 0; i < lm.length; i++) {
      const p = lm[i];
      ctx.beginPath();
      ctx.arc(mapX(p.x), mapY(p.y), i === 0 ? 5 : 3.5, 0, Math.PI * 2);
      ctx.fillStyle = [4, 8, 12, 16, 20].includes(i) ? "#f59e0b" : jointColor;
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = "#0f172a";
      ctx.stroke();
    }
  }
}
