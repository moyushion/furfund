/* FurFund — data layer.
 * All model outputs are pre-computed offline and shipped as static JSON, so
 * the browser never runs a model and the server never runs one either:
 * inference cost at runtime is exactly zero.
 */
(function (global) {
  "use strict";

  var D = {
    meta: null,
    pets: [],
    byId: {},
    segments: [],
    leaderboard: null,
    trustModel: null,
    ready: false,
    error: null
  };

  /* The published app is fronted by a share link; the share code is passed
     along on every asset request so the app also works when cookies are
     unavailable (for example in a judge\'s incognito session). */
  var SHARE = (function () {
    try {
      return new URLSearchParams(window.location.search).get("sharecode");
    } catch (e) {
      return null;
    }
  })();

  function assetUrl(path) {
    if (!SHARE) return path;
    return path + (path.indexOf("?") >= 0 ? "&" : "?") + "sharecode=" + encodeURIComponent(SHARE);
  }

  /* A hosted static site can hand back a 403 for a moment (the share link is
     validated per request), so a single failed fetch is retried a couple of
     times before we give up and tell the user what to do. */
  function fetchJSON(path, attempt) {
    attempt = attempt || 0;
    return fetch(assetUrl(path), { cache: "no-cache" }).then(function (r) {
      if (!r.ok) throw new Error(path + " -> HTTP " + r.status);
      return r.json();
    }).catch(function (e) {
      if (attempt < 2) {
        return new Promise(function (resolve) {
          setTimeout(resolve, 400 * (attempt + 1));
        }).then(function () { return fetchJSON(path, attempt + 1); });
      }
      throw e;
    });
  }

  function load() {
    var base = document.body.getAttribute("data-base") || "";
    return Promise.all([
      fetchJSON(base + "data/meta.json"),
      fetchJSON(base + "data/pets.json"),
      fetchJSON(base + "data/leaderboard.json").catch(function () { return null; }),
      fetchJSON(base + "data/trust_model.json").catch(function () { return null; })
    ]).then(function (res) {
      D.meta = res[0];
      D.pets = res[1].pets || res[1];
      D.leaderboard = res[2];
      D.trustModel = res[3];
      D.pets.forEach(function (p) { D.byId[p.id] = p; });
      D.ready = true;
      return D;
    }).catch(function (e) {
      D.error = e.message || String(e);
      throw e;
    });
  }

  /* ---------------------------------------------------------- formatting */
  var RM = "RM ";
  function money(v, digits) {
    if (v === null || v === undefined || isNaN(v)) return "—";
    var d = digits === undefined ? 0 : digits;
    return RM + Number(v).toLocaleString("en-MY", {
      minimumFractionDigits: d, maximumFractionDigits: d
    });
  }
  function pct(v, digits) {
    if (v === null || v === undefined || isNaN(v)) return "—";
    return Number(v).toFixed(digits === undefined ? 0 : digits) + "%";
  }
  function num(v, digits) {
    if (v === null || v === undefined || isNaN(v)) return "—";
    return Number(v).toLocaleString("en-MY", {
      minimumFractionDigits: digits || 0, maximumFractionDigits: digits || 0
    });
  }
  function ageLabel(m) {
    if (m === null || m === undefined) return "Unknown";
    if (m < 12) return m + " mo";
    var y = Math.floor(m / 12), mo = m % 12;
    return y + (mo ? " yr " + mo + " mo" : " yr");
  }
  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  /* -------------------------------------------------------------- store */
  var KEY = "furfund.state.v1";
  var Store = {
    state: null,
    load: function () {
      try {
        this.state = JSON.parse(localStorage.getItem(KEY)) || {};
      } catch (e) { this.state = {}; }
      if (!this.state.sponsorships) this.state.sponsorships = [];
      if (!this.state.profile) this.state.profile = { name: "", email: "", joined: Date.now() };
      return this.state;
    },
    save: function () {
      try { localStorage.setItem(KEY, JSON.stringify(this.state)); } catch (e) { /* private mode */ }
    },
    addSponsorship: function (rec) {
      this.state.sponsorships.unshift(rec);
      this.state.sponsorships = this.state.sponsorships.slice(0, 60);
      this.save();
    },
    reset: function () { this.state = { sponsorships: [], profile: { name: "", email: "", joined: Date.now() } }; this.save(); }
  };

  /* ------------------------------------------------------------ helpers */
  function speciesCounts() {
    var m = {};
    D.pets.forEach(function (p) { m[p.species] = (m[p.species] || 0) + 1; });
    return m;
  }

  function segmentName(seg) {
    if (!seg) return "";
    var bits = [];
    if (seg.species) bits.push(seg.species);
    if (seg.size) bits.push(seg.size.toLowerCase());
    if (seg.age_band) bits.push(seg.age_band.replace(/_/g, " "));
    if (seg.health) bits.push(seg.health.toLowerCase());
    return bits.join(" · ");
  }

  global.FurFundData = {
    D: D,
    load: load,
    money: money, pct: pct, num: num, ageLabel: ageLabel, esc: esc,
    assetUrl: assetUrl,
    Store: Store, speciesCounts: speciesCounts, segmentName: segmentName
  };
})(window);
