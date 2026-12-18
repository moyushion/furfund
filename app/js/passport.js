/* FurFund — Pet Passport.
 *
 * The pet-owner-facing premium feature. It is not a mock-up: the photo coach
 * applies the exact thresholds the adoption-readiness model was trained with
 * (measured brightness / sharpness), and the care budget uses the same cost
 * table the sponsorship ask is priced from. Everything is stored in the
 * browser; nothing is uploaded.
 */
(function (global) {
  "use strict";

  var FD = global.FurFundData;
  var KEY = "furfund.passport.v1";

  var state = { pets: [], plus: false };

  function load() {
    try {
      state = JSON.parse(localStorage.getItem(KEY)) || { pets: [], plus: false };
    } catch (e) { state = { pets: [], plus: false }; }
    if (!state.pets) state.pets = [];
    return state;
  }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { } }

  // ---- the care-cost model (mirrors src/build_artifacts.py) ---------------
  var FOOD = { "dog|Small": 45, "dog|Medium": 70, "dog|Large": 95,
               "cat|Small": 38, "cat|Medium": 38, "cat|Large": 45 };
  var HEALTH_ADD = [0, 20, 45, 80];

  function careCost(p) {
    var c = FOOD[p.species + "|" + p.size] || 60;
    if (p.age_band === "baby") c += 10;
    else if (p.age_band === "senior") c += 15;
    c += HEALTH_ADD[p.health_severity || 0] || 0;
    if (!p.sterilized) c += 8;
    if (p.vaccinated) c += 6;
    return Math.round(c / 5) * 5;
  }

  // ---- the photo-quality thresholds the model was trained with -------------
  var DARK = 0.33;        // mean brightness
  var SOFT = 0.006;       // Laplacian variance

  function analysePhoto(file, cb) {
    var reader = new FileReader();
    reader.onload = function (e) {
      var img = new Image();
      img.onload = function () {
        var c = document.createElement("canvas");
        c.width = 64; c.height = 64;
        var ctx = c.getContext("2d");
        ctx.drawImage(img, 0, 0, 64, 64);
        var d = ctx.getImageData(0, 0, 64, 64).data;
        var n = 64 * 64, sum = 0, sum2 = 0, sr = 0, sg = 0, sb = 0;
        for (var i = 0; i < d.length; i += 4) {
          var g = (d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114) / 255;
          sum += g; sum2 += g * g; sr += d[i]; sg += d[i + 1]; sb += d[i + 2];
        }
        var bright = sum / n;
        var contrast = Math.sqrt(Math.max(sum2 / n - bright * bright, 0));
        // Laplacian variance on the grayscale image
        var gray = new Float32Array(n);
        for (var j = 0, k = 0; j < d.length; j += 4, k++) {
          gray[k] = (d[j] * 0.299 + d[j + 1] * 0.587 + d[j + 2] * 0.114) / 255;
        }
        var lap = 0, lap2 = 0, cnt = 0;
        for (var y = 1; y < 63; y++) {
          for (var x = 1; x < 63; x++) {
            var v = gray[y * 64 + x] * 4 - gray[(y - 1) * 64 + x] - gray[(y + 1) * 64 + x] -
                    gray[y * 64 + x - 1] - gray[y * 64 + x + 1];
            lap += v; lap2 += v * v; cnt++;
          }
        }
        var sharp = cnt ? (lap2 / cnt - Math.pow(lap / cnt, 2)) : 0;
        cb({ bright: bright, contrast: contrast, sharp: sharp });
      };
      img.onerror = function () { cb(null); };
      img.src = e.target.result;
    };
    reader.readAsDataURL(file);
  }

  function photoAdvice(m) {
    var tips = [];
    if (m.bright < DARK) tips.push("This photo is dim (" + m.bright.toFixed(2) + " < " + DARK + "). Rescue listings are shot indoors — open a window or add a soft light; the model's photo features treat dim shots as a listing weakness.");
    if (m.sharp < SOFT) tips.push("This photo looks soft (" + m.sharp.toFixed(4) + " < " + SOFT + "). Move closer and tap the screen to focus before shooting.");
    if (m.contrast < 0.12) tips.push("Low contrast — the animal's outline disappears against the background.");
    if (!tips.length) tips.push("Good light and sharp focus. The model's photo features score this listing well.");
    return tips;
  }

  function ageBandFromMonths(m) {
    if (m < 3) return "baby";
    if (m < 12) return "young";
    if (m < 36) return "adult";
    return "senior";
  }

  function nextDue(log) {
    var byType = {};
    log.forEach(function (e) {
      var prev = byType[e.type];
      if (!prev || e.date > prev.date) byType[e.type] = e;
    });
    var months = { vaccine: 12, deworming: 3, medication: 1, visit: 6 };
    var out = [];
    Object.keys(byType).forEach(function (t) {
      var d = new Date(byType[t].date);
      d.setMonth(d.getMonth() + (months[t] || 6));
      out.push({ type: t, due: d.toISOString().slice(0, 10) });
    });
    return out.sort(function (a, b) { return a.due < b.due ? -1 : 1; });
  }

  global.FurFundPassport = {
    state: state, load: load, save: save,
    careCost: careCost, analysePhoto: analysePhoto, photoAdvice: photoAdvice,
    ageBandFromMonths: ageBandFromMonths, nextDue: nextDue,
    DARK: DARK, SOFT: SOFT
  };
})(window);
