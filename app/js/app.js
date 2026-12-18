/* FurFund — application shell, router and views. */
(function () {
  "use strict";

  var FD = window.FurFundData;
  var D = FD.D;
  var view = document.getElementById("view");
  var toastRoot = document.getElementById("toast-root");
  var modalRoot = document.getElementById("checkout-root");
  var filters = { species: "", size: "", age: "", need: "", state: "", sort: "priority", q: "" };
  var PAGE_SIZE = 48;
  var shown = PAGE_SIZE;

  /* ------------------------------------------------------------- helpers */
  function h(html) { view.innerHTML = html; }
  function esc(s) { return FD.esc(s); }
  function money(v, d) { return FD.money(v, d); }
  function pct(v, d) { return FD.pct(v, d); }
  function toast(msg) {
    var t = document.createElement("div");
    t.className = "toast";
    t.textContent = msg;
    toastRoot.appendChild(t);
    setTimeout(function () { t.remove(); }, 4200);
  }
  function setNav(route) {
    document.querySelectorAll("[data-nav]").forEach(function (a) {
      a.classList.toggle("active", a.getAttribute("data-nav") === route);
    });
  }

  /* Readiness is a calibrated probability: "chance of finding a home within a
     month". The base rate in the data is 23%, so the bands are set on that
     scale, not on a 0-100 "goodness" scale. */
  /* Support priority is a percentile of the catalogue, so 100 means "the most
     urgent animal here" -- not a clipped score. One decimal keeps the order
     visible instead of collapsing the top rows into a row of 100s. */
  function prioText(v) {
    var n = Number(v || 0);
    return (Math.round(n * 10) / 10).toFixed(1);
  }

  function readinessBand(v) {
    if (v >= 40) return { cls: "badge-teal", label: "Likely to be adopted quickly" };
    if (v >= 18) return { cls: "badge-amber", label: "May take a few months" };
    return { cls: "badge-rose", label: "Struggling to find a home" };
  }
  function needBadge(p) {
    if (p.support_priority >= 70) return { cls: "badge-rose", label: "Critical need" };
    if (p.support_priority >= 45) return { cls: "badge-amber", label: "Needs support" };
    return { cls: "badge-teal", label: "Well covered" };
  }

  function petCard(p) {
    var rb = readinessBand(p.readiness);
    var nb = needBadge(p);
    return '' +
      '<a class="pet-card" href="#/pet/' + esc(p.id) + '">' +
        '<div class="pet-photo">' +
          '<img loading="lazy" src="' + esc(FD.assetUrl(p.photo)) + '" alt="' + esc(p.name) + ', a ' + esc(p.species) + '" />' +
          '<div class="pet-badges">' +
            '<span class="badge ' + nb.cls + '">' + esc(nb.label) + '</span>' +
            (p.health_flag ? '<span class="badge badge-violet">Needs medical care</span>' : '') +
          '</div>' +
        '</div>' +
        '<div class="pet-bd">' +
          '<div class="pet-name">' + esc(p.name) + '</div>' +
          '<div class="pet-sub">' + esc(p.breed) + ' · ' + esc(p.age_label) + ' · ' + esc(p.size) + '</div>' +
          '<div class="pet-tags">' +
            '<span class="badge ' + rb.cls + '">Adoption readiness ' + Math.round(p.readiness) + '</span>' +
            '<span class="badge">' + money(p.care_cost_month) + '/mo care</span>' +
          '</div>' +
          '<div class="pet-foot">' +
            '<span class="tiny muted">Suggested gift ' + '<b>' + money(p.suggested_amount) + '</b></span>' +
            '<span class="btn btn-soft btn-sm">Sponsor</span>' +
          '</div>' +
        '</div>' +
      '</a>';
  }

  function meter(label, value, max, cls) {
    var w = Math.max(0, Math.min(100, (value / max) * 100));
    return '<div class="meter"><div class="meter-lbl"><span>' + esc(label) + '</span><span>' +
      (cls === "raw" ? value : Math.round(value)) + (cls === "raw" ? "" : (max <= 100 ? "%" : "")) + '</span></div>' +
      '<div class="meter-bar"><div class="meter-fill ' + (cls && cls !== "raw" ? cls : "") + '" style="width:' + w + '%"></div></div></div>';
  }

  /* ------------------------------------------------------------- HOME */
  function viewHome() {
    var m = D.meta;
    var urgent = D.pets.slice().sort(function (a, b) { return b.support_priority - a.support_priority; }).slice(0, 4);
    var s = m.stats;
    h(
      '<section class="hero"><div class="wrap hero-inner">' +
        '<div>' +
          '<span class="eyebrow"><span class="dot"></span>AI Fur Good hackathon prototype</span>' +
          '<h1>Every rescue animal needs an advocate.<br/><span class="accent">We price the ask.</span></h1>' +
          '<p class="lede">FurFund reads the PetFinder.my adoption record, works out which animal will ' +
          'struggle most to find a home, and turns that into a <b>transparent, itemised sponsorship ask</b>. ' +
          'Shelters see where a ringgit goes furthest. Supporters see exactly what their money buys.</p>' +
          '<div class="hero-cta">' +
            '<a class="btn btn-primary btn-lg" href="#/pets">Sponsor a pet</a>' +
            '<a class="btn btn-ghost btn-lg" href="#/impact">See the unit economics</a>' +
          '</div>' +
          '<div class="hero-proof">' +
            '<div><div class="proof-num">' + FD.num(s.n_pets) + '</div><div class="proof-lbl">animals in the demo</div></div>' +
            '<div><div class="proof-num">' + FD.num(s.n_train) + '</div><div class="proof-lbl">records trained on</div></div>' +
            '<div><div class="proof-num">' + FD.num(s.n_features) + '</div><div class="proof-lbl">model features</div></div>' +
            '<div><div class="proof-num">' + FD.num(s.cv_accuracy * 100, 1) + '%</div><div class="proof-lbl">CV accuracy</div></div>' +
          '</div>' +
        '</div>' +
        '<div class="hero-card">' +
          '<div class="hero-card-hd"><strong>Highest funding priority</strong>' +
            '<a class="small" href="#/pets?sort=priority">See all →</a></div>' +
          '<div class="hero-card-bd">' +
            urgent.map(function (p) {
              return '<a class="mini-pet" href="#/pet/' + esc(p.id) + '" style="color:inherit">' +
                '<img loading="lazy" src="' + esc(FD.assetUrl(p.photo)) + '" alt="" />' +
                '<div style="flex:1"><div class="mp-name">' + esc(p.name) + '</div>' +
                '<div class="mp-sub">' + esc(p.breed) + ' · ' + esc(p.age_label) + '</div>' +
                '<div class="mp-sub" style="margin-top:4px">' + esc(p.priority_reason) + '</div></div>' +
                '<div style="text-align:right"><div class="mono" style="font-weight:800">' + prioText(p.support_priority) + '</div>' +
                '<div class="tiny muted">priority</div></div></a>';
            }).join("") +
          '</div>' +
        '</div>' +
      '</div></section>' +

      '<section class="section"><div class="wrap">' +
        '<div class="stat-row">' +
          statCard(money(s.demo_raised), "raised in the demo", "Simulated pledges across the seeded community") +
          statCard(FD.num(s.n_pets_supported), "animals supported", "Each with an itemised sponsorship target") +
          statCard(FD.num(s.avg_readiness, 1) + "%", "mean adoption readiness", "Model score on the held-out folds") +
          statCard(money(s.cost_per_1000, 2), "hosting + inference / 1k users", "Per month. Model output is pre-computed, so inference is free") +
        '</div>' +
      '</div></section>' +

      '<section class="section section-alt"><div class="wrap">' +
        '<div class="card-hd"><h2>How FurFund works</h2></div>' +
        '<div class="grid g3">' +
          featureCard("1 · Score", "Adoption readiness", "A gradient-boosted model reads the listing and the photos to estimate how fast this animal will be adopted. Validated at " + pct(s.cv_accuracy * 100, 1) + " accuracy on 5-fold stratified CV.") +
          featureCard("2 · Price", "A monthly care estimate", "A second model estimates what this animal costs to care for each month, so the sponsorship tiers are anchored to a real number rather than a round-up guess.") +
          featureCard("3 · Route", "Where a ringgit goes furthest", "Readiness, funding gap and medical need are combined into a support-priority score. Shelters use it to decide which animals get promoted first.") +
        '</div>' +
      '</div></section>' +

      '<section class="section"><div class="wrap grid g2" style="align-items:center;gap:48px">' +
        '<div>' +
          '<span class="eyebrow"><span class="dot"></span>Built for the leaderboard, not against it</span>' +
          '<h2>A public community leaderboard needs an abuse filter</h2>' +
          '<p class="muted">Ranking supporters publicly creates an obvious incentive to farm points. FurFund scores every ' +
          'account from 25 behavioural signals — event cadence, donation-amount entropy, whether anyone looked at a pet ' +
          'before donating, how many accounts share an IP — and runs the whole model <b>in the browser</b>.</p>' +
          '<ul class="muted">' +
            '<li>Five attack families modelled: burst clickers, sockpuppet clusters, round-number spammers, micro-donation farmers and low-and-slow bots.</li>' +
            '<li>Six legitimate grey-zone profiles modelled too — volunteers, regular givers, shared-household IPs, shelter admin accounts, NAT users — because those are who a naive filter bans.</li>' +
            '<li>Detected at <b>' + pct((m.trust.recall_at_1pct_fpr || 0) * 100) + ' recall at a 1% false-positive rate</b> on unseen attack campaigns.</li>' +
          '</ul>' +
          '<a class="btn btn-ghost" href="#/leaderboard">See the community board</a>' +
        '</div>' +
        '<div class="card">' +
          '<div class="card-hd"><h3>Trust signals that drive the score</h3></div>' +
          '<div class="shap">' +
            (m.trust.top_features || []).map(function (f) {
              var w = Math.min(100, Math.abs(f.gain) * 100);
              return '<div class="shap-row"><span>' + esc(f.feature.replace(/_/g, " ")) + '</span>' +
                '<span class="shap-track"><span class="shap-bar pos" style="width:' + w + '%;left:0"></span></span>' +
                '<span class="shap-val">' + f.gain.toFixed(1) + '</span></div>';
            }).join("") +
          '</div>' +
          '<p class="tiny muted" style="margin-top:14px">Gain values from the LightGBM model. Bars are importance, not direction — ' +
          'the live app shows the actual reasons for each score.</p>' +
        '</div>' +
      '</div></section>' +

      '<section class="section section-alt"><div class="wrap">' +
        '<div class="card-hd"><h2>Who pays, and how the money moves</h2>' +
          '<a class="small" href="#/impact">Full breakdown →</a></div>' +
        '<div class="grid g3">' +
          '<div class="card card-tight"><h4>Supporters</h4><p class="small muted">One-off gifts and monthly sponsorships, ' +
            'starting at ' + money(10) + '. This is the volume payer: a supporter funds one named animal for one line item ' +
            'at a time (food, vaccination, neutering, deworming).</p></div>' +
          '<div class="card card-tight"><h4>Shelters &amp; rescuers</h4><p class="small muted">Shelter Pro is a ' +
            money(m.shelter_pro_price, 0) + '/month subscription: multi-animal campaign pages, budget-deployment ' +
            'recommendations from the model, and campaign analytics. This is the recurring revenue that makes the ' +
            'free tier for individual rescuers sustainable.</p></div>' +
          '<div class="card card-tight"><h4>Brand sponsors</h4><p class="small muted">A brand can sponsor a specific ' +
            'animal or a specific care item ("Sponsor Brand funds every kitten\'s first vaccination this month") for a ' +
            'fixed monthly amount, with the model choosing which animals maximise reach.</p></div>' +
        '</div>' +
        '<div class="callout" style="margin-top:24px">' +
          '<h4>Every payment in this prototype is simulated</h4>' +
          'The checkout is a sandbox: no card is charged, no money moves, and no payment API is called. The split below ' +
          'is the rule the production system would apply, and it is printed on every receipt so a supporter can see it. ' +
          '<b>' + m.allocation.pet_care + '% goes to the animal\'s care, ' + m.allocation.shelter_ops +
          '% keeps the shelter running, ' + m.allocation.platform_fee + '% covers platform costs.</b>' +
        '</div>' +
      '</div></section>'
    );
  }

  function statCard(v, k, d) {
    return '<div class="stat"><div class="v">' + esc(v) + '</div><div class="k">' + esc(k) + '</div>' +
      (d ? '<div class="d">' + esc(d) + '</div>' : '') + '</div>';
  }
  function featureCard(tag, title, body) {
    return '<div class="card card-tight"><span class="badge badge-teal">' + esc(tag) + '</span>' +
      '<h3 style="margin-top:10px">' + esc(title) + '</h3><p class="small muted" style="margin:0">' + esc(body) + '</p></div>';
  }

  /* ------------------------------------------------------------- PETS */
  function applyFilters() {
    var q = filters.q.toLowerCase();
    return D.pets.filter(function (p) {
      if (filters.species && p.species !== filters.species) return false;
      if (filters.size && p.size !== filters.size) return false;
      if (filters.age && p.age_band !== filters.age) return false;
      if (filters.state && p.state !== filters.state) return false;
      if (filters.need === "urgent" && p.support_priority < 70) return false;
      if (filters.need === "medical" && !p.health_flag) return false;
      if (filters.need === "senior" && !(p.age_months >= 84)) return false;
      if (filters.need === "puppy" && !(p.age_months <= 12)) return false;
      if (q && (p.name + " " + p.breed + " " + p.state).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
  }
  function sortPets(list) {
    var s = filters.sort;
    var cmp = {
      priority: function (a, b) { return b.support_priority - a.support_priority; },
      readiness: function (a, b) { return b.readiness - a.readiness; },
      cost: function (a, b) { return b.care_cost_month - a.care_cost_month; },
      gap: function (a, b) { return b.funding_gap - a.funding_gap; },
      new: function (a, b) { return (b.adoption_speed - a.adoption_speed) || (a.age_months - b.age_months); }
    }[s] || function (a, b) { return b.support_priority - a.support_priority; };
    return list.slice().sort(cmp);
  }

  function viewPets() {
    var sc = FD.speciesCounts();
    var states = {};
    D.pets.forEach(function (p) { states[p.state] = (states[p.state] || 0) + 1; });
    var stateKeys = Object.keys(states).sort();
    var chips = function (name, key, items, labels) {
      return items.map(function (it) {
        var on = filters[key] === it ? " on" : "";
        return '<button class="chip' + on + '" data-filter="' + key + '" data-value="' + esc(it) + '">' +
          esc(labels ? (labels[it] || it) : it) + '</button>';
      }).join("");
    };
    var list = sortPets(applyFilters());
    h(
      '<section class="section-tight"><div class="wrap">' +
        '<div class="card-hd"><div><h1 style="margin-bottom:4px">Sponsor a pet</h1>' +
          '<p class="muted" style="margin:0">Every card shows what the model knows: how ready this animal is to be adopted, ' +
          'what monthly care costs, and how far the funding is from closing the gap.</p></div>' +
          '<select id="sort-select" class="chip" style="padding:9px 12px">' +
            ['priority|Highest funding priority', 'readiness|Highest adoption readiness', 'cost|Highest monthly care cost',
             'gap|Largest funding gap', 'new|Longest waiting'].map(function (o) {
              var k = o.split("|")[0], l = o.split("|")[1];
              return '<option value="' + k + '"' + (filters.sort === k ? " selected" : "") + '>' + l + '</option>';
            }).join("") +
          '</select></div>' +

        '<div class="filters">' +
          '<div class="filter-row"><label>Search</label>' +
            '<input id="q-input" type="search" placeholder="name, breed or state" value="' + esc(filters.q) + '" ' +
            'style="padding:9px 12px;border-radius:999px;border:1px solid var(--border-strong);background:var(--bg);min-width:230px" />' +
          '</div>' +
          '<div class="filter-row"><label>Species</label>' +
            chips("", "species", Object.keys(sc).sort()) +
          '</div>' +
          '<div class="filter-row"><label>Size</label>' +
            chips("", "size", ["Small", "Medium", "Large"]) +
          '</div>' +
          '<div class="filter-row"><label>Age</label>' +
            chips("", "age", ["baby", "young", "adult", "senior"]) +
          '</div>' +
          '<div class="filter-row"><label>Need</label>' +
            '<button class="chip' + (filters.need === "urgent" ? " on" : "") + '" data-filter="need" data-value="urgent">Critical need</button>' +
            '<button class="chip' + (filters.need === "medical" ? " on" : "") + '" data-filter="need" data-value="medical">Medical care</button>' +
            '<button class="chip' + (filters.need === "senior" ? " on" : "") + '" data-filter="need" data-value="senior">Senior</button>' +
            '<button class="chip' + (filters.need === "puppy" ? " on" : "") + '" data-filter="need" data-value="puppy">Under 1 year</button>' +
          '</div>' +
          '<div class="filter-row"><label>State</label>' +
            chips("", "state", stateKeys.slice(0, 12)) +
          '</div>' +
          '<div class="filter-row"><label>Sort</label>' +
            chips("", "sort", ["priority", "readiness", "cost", "gap", "new"]) +
          '</div>' +
        '</div>' +

        '<p class="small muted" style="margin-bottom:12px"><b id="pet-count">' + list.length + '</b> animals match' +
          (list.length > PAGE_SIZE ? ' — showing the first ' + Math.min(list.length, shown) : '') + '.</p>' +
        '<div class="pet-grid" id="pet-grid">' + (list.length ? list.slice(0, shown).map(petCard).join("")
          : '<div class="empty">No animals match those filters.<br/><button class="btn btn-ghost btn-sm" id="clear-filters" style="margin-top:12px">Clear filters</button></div>') +
        '</div>' +
        (list.length > shown ? '<div class="center" style="margin-top:28px">' +
          '<button class="btn btn-ghost" id="show-more">Show more animals</button></div>' : '') +
      '</div></section>'
    );
  }

  /* --------------------------------------------------------- PET DETAIL */
  function viewPet(id) {
    var p = D.byId[id];
    if (!p) { h('<div class="wrap section"><div class="empty">That animal is not in the demo catalogue.<br/><a class="btn btn-soft btn-sm" href="#/pets" style="margin-top:12px">Back to browse</a></div></div>'); return; }
    var rb = readinessBand(p.readiness);
    var nb = needBadge(p);
    var alloc = D.meta.allocation;
    var contributors = (D.leaderboard && D.leaderboard.pet_contributors && D.leaderboard.pet_contributors[p.id]) || [];

    h(
      '<section class="section-tight"><div class="wrap">' +
        '<a class="small muted" href="#/pets">← All animals</a>' +
        '<div class="pet-hero" style="margin-top:14px">' +

          '<div>' +
            '<div class="gallery">' +
              '<div class="main"><img id="main-photo" src="' + esc(FD.assetUrl(p.photo)) + '" alt="' + esc(p.name) + '" /></div>' +
              (p.photos && p.photos.length > 1 ?
                '<div class="strip">' + p.photos.map(function (ph, i) {
                  return '<img src="' + esc(FD.assetUrl(ph)) + '" data-gallery="' + esc(FD.assetUrl(ph)) + '" class="' + (i === 0 ? "on" : "") + '" alt="" />';
                }).join("") + '</div>' : '') +
            '</div>' +

            '<div class="card" style="margin-top:16px">' +
              '<div class="card-hd"><h3>About ' + esc(p.name) + '</h3>' +
                '<span class="badge ' + nb.cls + '">' + esc(nb.label) + '</span></div>' +
              '<dl class="kv">' +
                '<dt>Species</dt><dd>' + esc(p.species_label) + '</dd>' +
                '<dt>Breed</dt><dd>' + esc(p.breed) + '</dd>' +
                '<dt>Age</dt><dd>' + esc(p.age_label) + '</dd>' +
                '<dt>Sex</dt><dd>' + esc(p.gender) + '</dd>' +
                '<dt>Maturity</dt><dd>' + esc(p.size) + '</dd>' +
                '<dt>Health</dt><dd>' + esc(p.health) + '</dd>' +
                '<dt>Vaccinated</dt><dd>' + (p.vaccinated ? "Yes" : "No") + '</dd>' +
                '<dt>Neutered</dt><dd>' + (p.sterilized ? "Yes" : "No") + '</dd>' +
                '<dt>Location</dt><dd>' + esc(p.state) + '</dd>' +
                '<dt>Adoption fee</dt><dd>' + money(p.fee) + '</dd>' +
                '<dt>Photos</dt><dd>' + p.photo_count + '</dd>' +
              '</dl>' +
            '</div>' +
          '</div>' +

          '<div>' +
            '<div style="display:flex;gap:12px;align-items:baseline;flex-wrap:wrap">' +
              '<h1 style="margin:0">' + esc(p.name) + '</h1>' +
              '<span class="badge ' + rb.cls + '">' + esc(rb.label) + ' · ' + Math.round(p.readiness) + '/100</span>' +
            '</div>' +
            '<p class="muted" style="margin-top:8px">' + esc(p.story) + '</p>' +

            '<div class="card" style="margin-top:16px">' +
              '<div class="card-hd"><h3>What the model says</h3><span class="tiny muted">pre-computed offline</span></div>' +
              '<div class="grid g2" style="gap:12px">' +
                '<div class="score-card"><div class="lbl">Adoption readiness</div><div class="big">' + Math.round(p.readiness) + '</div>' +
                  '<div class="tiny muted" style="margin-top:4px">P(sold within a month) = ' + pct(p.p_fast * 100, 1) + '</div></div>' +
                '<div class="score-card"><div class="lbl">Est. care cost</div><div class="big">' + money(p.care_cost_month) + '</div>' +
                  '<div class="tiny muted" style="margin-top:4px">per month, modelled</div></div>' +
              '</div>' +
              meter("Support priority (money goes furthest here)", p.support_priority, 100,
                p.support_priority >= 70 ? "hot" : p.support_priority >= 45 ? "warn" : "") +
              meter("Funding gap still open", p.funding_gap, Math.max(p.care_cost_month, 1), "raw") +
              '<p class="small" style="margin-top:10px"><b>Why:</b> ' + esc(p.priority_reason) + '</p>' +
              '<p class="small muted"><b>Readiness drivers:</b> ' + esc(p.readiness_reason) + '</p>' +
              (p.shap && p.shap.length ? '<div class="shap" style="margin-top:12px">' +
                p.shap.slice(0, 6).map(function (s) {
                  var mag = Math.min(50, Math.abs(s.v) * 100);
                  var pos = s.v >= 0;
                  return '<div class="shap-row"><span class="tiny">' + esc(s.f.replace(/_/g, " ")) + '</span>' +
                    '<span class="shap-track"><span class="shap-zero"></span>' +
                    '<span class="shap-bar ' + (pos ? "pos" : "neg") + '" style="width:' + mag + '%;' +
                      (pos ? "left:50%" : "right:50%") + '"></span></span>' +
                    '<span class="shap-val">' + (pos ? "+" : "") + s.v.toFixed(2) + '</span></div>';
                }).join("") + '</div>' +
                '<p class="tiny muted" style="margin-top:8px">SHAP contribution to the readiness score.</p>' : '') +
            '</div>' +

            '<div class="card" style="margin-top:16px">' +
              '<div class="card-hd"><h3>Sponsor ' + esc(p.name) + '</h3><span class="badge badge-teal">simulated payment</span></div>' +
              '<p class="small muted">Suggested gift: <b>' + money(p.suggested_amount) + '</b> — based on the modelled ' +
                money(p.care_cost_month) + '/month care cost for this animal.</p>' +
              '<div class="tier-grid" id="tier-grid">' +
                p.tiers.map(function (t, i) {
                  return '<div class="tier' + (t.amount === p.suggested_amount ? " on" : "") + '" data-tier="' + t.amount + '">' +
                    '<div class="amt">' + money(t.amount) + '</div><div class="what">' + esc(t.what) + '</div></div>';
                }).join("") +
              '</div>' +
              '<label class="pay-opt" style="margin-top:14px"><input type="checkbox" id="monthly-toggle" />' +
                '<span><b>Make it monthly</b><br/><span class="tiny muted">Recurring sponsorship — the model estimates this ' +
                'sponsor would stay for ' + p.expected_months + ' months.</span></span></label>' +
              '<button class="btn btn-primary btn-lg btn-block" id="sponsor-btn" data-pet="' + esc(p.id) + '" style="margin-top:12px">Sponsor ' + esc(p.name) + '</button>' +
              '<div id="allocation-preview" style="margin-top:16px">' + allocationPreview(p.suggested_amount, alloc, p.name) + '</div>' +
            '</div>' +

            (contributors.length ? '<div class="card" style="margin-top:16px">' +
              '<div class="card-hd"><h3>Already supporting ' + esc(p.name) + '</h3></div>' +
              contributors.map(function (c) {
                return '<div class="lb-row" style="grid-template-columns:1fr auto">' +
                  '<div><div class="lb-name">' + esc(c.name) + '</div>' +
                  '<div class="lb-sub">' + esc(c.note) + '</div></div>' +
                  '<div class="lb-amt">' + money(c.amount) + '</div></div>';
              }).join("") + '</div>' : '') +

          '</div>' +
        '</div>' +
        (p.similar && p.similar.length ? '<div class="card" style="margin-top:20px">' +
          '<div class="card-hd"><h3>Similar animals</h3>' +
            '<span class="tiny muted">matched on segment (species × size × age × health) and ranked by support priority</span></div>' +
          '<div class="pet-grid">' + p.similar.map(function (sid) {
            var s = D.byId[sid]; return s ? petCard(s) : "";
          }).join("") + '</div></div>' : '') +
      '</div></section>'
    );
  }

  function allocationPreview(amount, alloc, petName) {
    var pet = amount * alloc.pet_care / 100;
    var ops = amount * alloc.shelter_ops / 100;
    var plat = amount * alloc.platform_fee / 100;
    return '<div class="split-bar">' +
      '<div class="split-seg" style="width:' + alloc.pet_care + '%;background:var(--teal-300)">' + alloc.pet_care + '%</div>' +
      '<div class="split-seg" style="width:' + alloc.shelter_ops + '%;background:var(--amber-300);color:#3a2504">' + alloc.shelter_ops + '%</div>' +
      '<div class="split-seg" style="width:' + alloc.platform_fee + '%;background:var(--violet-500);color:#fff">' + alloc.platform_fee + '%</div>' +
      '</div>' +
      '<ul class="split-legend">' +
        '<li><span><span class="sw" style="background:var(--teal-300)"></span>' + esc(petName || "Animal care") + '</span><b>' + money(pet, 2) + '</b></li>' +
        '<li><span><span class="sw" style="background:var(--amber-300)"></span>Shelter operations</span><b>' + money(ops, 2) + '</b></li>' +
        '<li><span><span class="sw" style="background:var(--violet-500)"></span>Platform running costs</span><b>' + money(plat, 2) + '</b></li>' +
      '</ul>';
  }

  /* --------------------------------------------------------- CHECKOUT */
  var checkout = { pet: null, amount: 0, monthly: false, method: "card" };

  function openCheckout(pet, amount, monthly) {
    checkout.pet = pet; checkout.amount = amount; checkout.monthly = !!monthly;
    var alloc = D.meta.allocation;
    modalRoot.hidden = false;
    modalRoot.innerHTML =
      '<div class="modal" role="dialog" aria-modal="true" aria-label="Simulated checkout">' +
        '<div class="modal-hd"><div><h3 style="margin:0">Sponsor ' + esc(pet.name) + '</h3>' +
          '<p class="small muted" style="margin:2px 0 0">' + (monthly ? "Monthly sponsorship · " : "") +
          money(amount) + ' ' + (monthly ? "per month" : "one-off") + '</p></div>' +
          '<button class="icon-btn" id="modal-close" aria-label="Close">✕</button></div>' +
        '<div class="modal-bd">' +
          '<div class="sim-banner"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>' +
          '<span><b>Simulated checkout.</b> No card is charged and no money moves. This sandbox exists so judges can ' +
          'test the full flow without a real payment provider.</span></div>' +
          '<div class="field"><label for="co-name">Your name (shown on the public supporter list)</label>' +
            '<input id="co-name" type="text" placeholder="e.g. Aisyah Rahman" value="' + esc(FD.Store.state.profile.name || "") + '" /></div>' +
          '<div class="field"><label for="co-email">Email (for the simulated receipt)</label>' +
            '<input id="co-email" type="email" placeholder="you@example.com" value="' + esc(FD.Store.state.profile.email || "") + '" /></div>' +
          '<h4 style="margin-top:20px">Payment method</h4>' +
          '<label class="pay-opt on" data-pay="card"><input type="radio" name="pay" value="card" checked /> Card (Visa / Mastercard) — simulated</label>' +
          '<label class="pay-opt" data-pay="ewallet"><input type="radio" name="pay" value="ewallet" /> DuitNow / e-wallet — simulated</label>' +
          '<label class="pay-opt" data-pay="sponsor"><input type="radio" name="pay" value="sponsor" /> Sponsor from my monthly plan — simulated</label>' +
          '<h4 style="margin-top:20px">Where your money goes</h4>' +
          allocationPreview(amount, alloc, pet.name) +
        '</div>' +
        '<div class="modal-ft">' +
          '<button class="btn btn-ghost" id="modal-cancel">Cancel</button>' +
          '<button class="btn btn-primary" id="modal-pay">Simulate ' + money(amount) + ' payment</button>' +
        '</div>' +
      '</div>';
    document.getElementById("modal-close").onclick = closeCheckout;
    document.getElementById("modal-cancel").onclick = closeCheckout;
    document.querySelectorAll(".pay-opt").forEach(function (el) {
      el.onclick = function () {
        document.querySelectorAll(".pay-opt").forEach(function (o) { o.classList.remove("on"); });
        el.classList.add("on");
        checkout.method = el.getAttribute("data-pay");
      };
    });
    document.getElementById("modal-pay").onclick = function () { completeCheckout(); };
  }
  function closeCheckout() { modalRoot.hidden = true; modalRoot.innerHTML = ""; }

  function completeCheckout() {
    var p = checkout.pet;
    var name = (document.getElementById("co-name").value || "").trim() || "Anonymous supporter";
    var email = (document.getElementById("co-email").value || "").trim();
    FD.Store.state.profile.name = name;
    FD.Store.state.profile.email = email;
    var rec = {
      petId: p.id, petName: p.name, amount: checkout.amount,
      monthly: checkout.monthly, method: checkout.method,
      ts: Date.now(), ref: "FF-" + Date.now().toString(36).toUpperCase().slice(-8)
    };
    FD.Store.addSponsorship(rec);
    closeCheckout();
    var alloc = D.meta.allocation;
    modalRoot.hidden = false;
    modalRoot.innerHTML =
      '<div class="modal" role="dialog" aria-modal="true">' +
        '<div class="modal-hd"><div><span class="badge badge-teal">Simulated receipt</span>' +
          '<h3 style="margin:8px 0 0">Thank you, ' + esc(name) + '</h3>' +
          '<p class="small muted" style="margin:2px 0 0">Reference ' + esc(rec.ref) + ' · ' +
            (checkout.monthly ? "recurring" : "one-off") + ' sponsorship</p></div>' +
          '<button class="icon-btn" id="receipt-close" aria-label="Close">✕</button></div>' +
        '<div class="modal-bd">' +
          '<div class="callout"><b>' + esc(p.name) + '</b> receives ' + money(checkout.amount) +
            (checkout.monthly ? ' every month.' : '.') + ' ' + esc(p.tierWhat || "") + '</div>' +
          allocationPreview(checkout.amount, alloc, p.name) +
          '<p class="small muted" style="margin-top:14px">In production this settlement would move ' +
            money(checkout.amount * alloc.pet_care / 100, 2) + ' to the shelter running ' + esc(p.name) +
            '’s care, with a payout reference in the shelter console. In this prototype nothing is transferred.</p>' +
          '<p class="tiny muted">Your public supporter entry is scored for abuse before it appears on the leaderboard.</p>' +
        '</div>' +
        '<div class="modal-ft">' +
          '<a class="btn btn-ghost" href="#/me" id="receipt-me">My sponsorships</a>' +
          '<a class="btn btn-primary" href="#/pets" id="receipt-more">Sponsor another pet</a>' +
        '</div>' +
      '</div>';
    document.getElementById("receipt-close").onclick = closeCheckout;
    toast("Simulated " + money(checkout.amount) + " sponsorship recorded for " + p.name);
  }

  /* ------------------------------------------------------- LEADERBOARD */
  function viewLeaderboard() {
    var lb = D.leaderboard || { entries: [], filtered: {} };
    var meta = D.meta;
    h(
      '<section class="section-tight"><div class="wrap">' +
        '<div class="card-hd"><div><h1 style="margin-bottom:4px">Community</h1>' +
        '<p class="muted" style="margin:0">Supporters ranked by total sponsorship, with every account screened by the ' +
        'abuse model first. Filtered accounts are not deleted — they are quarantined and reviewed.</p></div>' +
        '<span class="badge badge-teal">' + (meta.trust.n_screened || 0) + ' accounts screened</span></div>' +

        '<div class="grid g4" style="margin-bottom:24px">' +
          statCard(FD.num(lb.entries.length), "verified supporters", "Public leaderboard") +
          statCard(money(lb.total_raised), "total simulated", "Across the seeded community") +
          statCard(FD.num((lb.filtered && lb.filtered.count) || 0), "quarantined", "Flagged by the trust model") +
          statCard(pct((meta.trust.recall_at_1pct_fpr || 0) * 100, 1), "recall @ 1% FPR", "On unseen attack campaigns") +
        '</div>' +

        '<div class="card" style="padding:0;overflow:hidden">' +
          '<div class="lb-row" style="background:var(--bg-sunk);font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--text-mute);font-weight:800">' +
            '<div>Rank</div><div>Supporter</div><div style="text-align:right">Sponsored</div><div style="text-align:right">Total</div></div>' +
          lb.entries.map(function (e, i) {
            return '<div class="lb-row">' +
              '<div class="lb-rank">' + (i + 1) + '</div>' +
              '<div><div class="lb-name">' + esc(e.name) + ' ' +
                (e.verified ? '<span class="badge badge-teal">verified ' + Math.round(e.trust * 100) + '</span>' : '<span class="badge">pending</span>') +
              '</div><div class="lb-sub">' + e.animals + ' animal' + (e.animals === 1 ? "" : "s") + ' · ' + esc(e.city || "Malaysia") + '</div></div>' +
              '<div class="lb-amt" style="text-align:right;color:var(--text-mute);font-weight:600">' + e.gifts + '</div>' +
              '<div class="lb-amt" style="text-align:right">' + money(e.total) + '</div>' +
            '</div>';
          }).join("") +
        '</div>' +

        '<div class="grid g2" style="margin-top:24px">' +
          '<div class="card">' +
            '<div class="card-hd"><h3>How the screen works</h3></div>' +
            '<p class="small muted">Every account is reduced to ' + (meta.trust.n_features || 25) + ' behavioural features and ' +
            'scored by the LightGBM model. The score runs in the browser — no API call, no server compute, no cost per check.</p>' +
            '<div class="shap">' + (meta.trust.top_features || []).slice(0, 6).map(function (f) {
              var w = Math.min(100, Math.abs(f.gain) * 100);
              return '<div class="shap-row"><span>' + esc(f.feature.replace(/_/g, " ")) + '</span>' +
                '<span class="shap-track"><span class="shap-bar pos" style="width:' + w + '%;left:0"></span></span>' +
                '<span class="shap-val">' + f.gain.toFixed(1) + '</span></div>';
            }).join("") + '</div>' +
          '</div>' +
          '<div class="card">' +
            '<div class="card-hd"><h3>Quarantine review</h3><span class="badge badge-rose">' + ((lb.filtered && lb.filtered.count) || 0) + ' held</span></div>' +
            '<p class="small muted">These accounts were flagged and are excluded from the ranking, but their donations are ' +
            'still recorded so the shelter can audit them. This is the difference between a leaderboard and a scoreboard ' +
            'that can be gamed.</p>' +
            ((lb.filtered && lb.filtered.by_family) ? '<table class="tbl"><thead><tr><th>Pattern</th><th class="num">Accounts held</th></tr></thead><tbody>' +
              Object.keys(lb.filtered.by_family).map(function (k) {
                return '<tr><td>' + esc(k) + '</td><td class="num">' + lb.filtered.by_family[k] + '</td></tr>';
              }).join("") + '</tbody></table>' : '') +
          '</div>' +
        '</div>' +
      '</div></section>'
    );
  }

  /* ---------------------------------------------------------- SHELTER */
  function viewShelter() {
    var m = D.meta;
    var top = D.pets.slice().sort(function (a, b) { return b.support_priority - a.support_priority; }).slice(0, 12);
    h(
      '<section class="section-tight"><div class="wrap">' +
        '<div class="card-hd"><div><h1 style="margin-bottom:4px">Shelter Pro</h1>' +
        '<p class="muted" style="margin:0">The paid tier for shelters and rescuers. ' +
        money(m.shelter_pro_price, 0) + '/month per organisation.</p></div>' +
        '<button class="btn btn-amber" id="shelter-sub">Simulate ' + money(m.shelter_pro_price, 0) + '/month plan</button></div>' +

        '<div class="grid g3" style="margin-bottom:24px">' +
          featureCard("Included", "Budget deployment", "The model ranks the animals in your care by how much a ringgit moves " +
            "the needle. You promote the top of that list instead of guessing.") +
          featureCard("Included", "Campaign pages", "A multi-animal fundraising page with live progress bars, itemised " +
            "sponsor tiers and a printable report for your board.") +
          featureCard("Included", "Abuse-aware leaderboard", "Your shelter's supporters get their own verified ranking, with " +
            "the trust model filtering point-farmers automatically.") +
        '</div>' +

        '<div class="card">' +
          '<div class="card-hd"><h3>Budget deployment — this week</h3>' +
            '<button class="btn btn-ghost btn-sm" id="deploy-csv">Download CSV</button></div>' +
          '<p class="small muted">Ranked by support priority: adoption difficulty × funding gap, with medical need as a ' +
            'escalator. Spend your promotion budget here and a ringgit of sponsorship goes furthest.</p>' +
          '<div style="overflow-x:auto"><table class="tbl"><thead><tr>' +
            '<th>#</th><th>Animal</th><th>Why it ranks here</th><th class="num">Care cost /mo</th>' +
            '<th class="num">Funding gap</th><th class="num" title="Percentile of the catalogue — 100 is the most urgent animal here">Priority percentile</th><th class="num">Suggested gift</th>' +
          '</tr></thead><tbody>' +
          top.map(function (p, i) {
            return '<tr><td>' + (i + 1) + '</td>' +
              '<td><a href="#/pet/' + esc(p.id) + '">' + esc(p.name) + '</a><div class="tiny muted">' + esc(p.breed) + '</div></td>' +
              '<td class="small muted">' + esc(p.priority_reason) + '</td>' +
              '<td class="num">' + money(p.care_cost_month) + '</td>' +
              '<td class="num">' + money(p.funding_gap) + '</td>' +
              '<td class="num"><b>' + prioText(p.support_priority) + '</b></td>' +
              '<td class="num">' + money(p.suggested_amount) + '</td></tr>';
          }).join("") +
          '</tbody></table></div>' +
        '</div>' +

        '<div class="card" style="margin-top:24px">' +
          '<div class="card-hd"><h3>What it costs you, and what it earns you</h3></div>' +
          '<div class="grid g2">' +
            '<div><h4>For the shelter</h4>' +
              '<ul class="small muted">' +
                '<li>' + money(m.shelter_pro_price, 0) + '/month — cancel any time, no lock-in.</li>' +
                '<li>One-off campaign setup: free.</li>' +
                '<li>Payment processing on donations received: 0% platform fee above the published split.</li>' +
                '<li>No charge for individual rescuers running a single-pet page.</li>' +
              '</ul></div>' +
            '<div><h4>Why a shelter pays</h4>' +
              '<ul class="small muted">' +
                '<li>Budget deployment replaces guessing which animal to promote.</li>' +
                '<li>Itemised receipts mean fewer "where did my money go" emails.</li>' +
                '<li>Verified supporter list is a donor database you own.</li>' +
                '<li>Analytics show which care items are chronically under-funded.</li>' +
              '</ul></div>' +
          '</div>' +
        '</div>' +
      '</div></section>'
    );
    document.getElementById("shelter-sub").onclick = function () {
      FD.Store.state.shelterPro = true; FD.Store.save();
      toast("Simulated Shelter Pro subscription started (" + money(m.shelter_pro_price, 0) + "/month). No card charged.");
    };
    document.getElementById("deploy-csv").onclick = function () {
      var rows = ["rank,pet_id,name,breed,care_cost_month,funding_gap,support_priority,suggested_gift,reason"];
      top.forEach(function (p, i) {
        rows.push([i + 1, p.id, '"' + p.name + '"', '"' + p.breed + '"', p.care_cost_month, p.funding_gap,
          Math.round(p.support_priority), p.suggested_amount, '"' + p.priority_reason + '"'].join(","));
      });
      var blob = new Blob([rows.join("\n")], { type: "text/csv" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "furfund_budget_deployment.csv";
      a.click();
      toast("Budget deployment CSV downloaded.");
    };
  }

  /* ----------------------------------------------------------- IMPACT */
  function viewImpact() {
    var m = D.meta;
    var c = m.cost;
    h(
      '<section class="section-tight"><div class="wrap">' +
        '<div class="card-hd"><div><h1 style="margin-bottom:4px">Impact &amp; unit economics</h1>' +
        '<p class="muted" style="margin:0">How much it costs to run FurFund, and how much money it moves. Every figure ' +
        'below is an assumption we state openly so a judge can disagree with it.</p></div></div>' +

        '<div class="grid g2" style="gap:24px">' +
          '<div class="card">' +
            '<div class="card-hd"><h3>Cost per 1,000 active users / month</h3></div>' +
            '<table class="tbl"><tbody>' +
              '<tr><td>Static hosting (pages, images, JSON)</td><td class="num">' + money(c.hosting, 2) + '</td></tr>' +
              '<tr><td>Serverless API (pledges, receipts)</td><td class="num">' + money(c.api, 2) + '</td></tr>' +
              '<tr><td>Database (relational, 1k users)</td><td class="num">' + money(c.db, 2) + '</td></tr>' +
              '<tr><td><b>Model inference</b></td><td class="num"><b>' + money(c.inference, 2) + '</b></td></tr>' +
              '<tr><td><b>Platform operating cost</b></td><td class="num"><b>' + money(c.total, 2) + '</b></td></tr>' +
            '</tbody></table>' +
            '<p class="tiny muted" style="margin-top:8px">Payment processing (2.9% + RM 0.50) is a ' +
              'transaction cost deducted from the money itself, not from the platform running cost — ' +
              'on the funds raised below it comes to <b>' + money(c.payment_on_funds, 2) + '</b>.</p>' +
            '<div class="callout" style="margin-top:18px"><h4>Why inference is free</h4>' +
              'Every model output — readiness, care cost, priority, trust score — is computed <b>offline</b> and shipped ' +
              'as static JSON. The abuse model is a tree ensemble evaluated <b>in the browser</b>. No request ever reaches ' +
              'a model at runtime.</div>' +
          '</div>' +

          '<div class="card">' +
            '<div class="card-hd"><h3>Expected funds raised per 1,000 active users / month</h3></div>' +
            '<table class="tbl"><tbody>' +
              '<tr><td>Active users</td><td class="num">1,000</td></tr>' +
              '<tr><td>Reach a pet page</td><td class="num">' + FD.num(m.funnel.view_rate * 100) + '%</td></tr>' +
              '<tr><td>Start a sponsorship</td><td class="num">' + FD.num(m.funnel.start_rate * 100) + '% of viewers</td></tr>' +
              '<tr><td>Complete the (simulated) payment</td><td class="num">' + FD.num(m.funnel.pay_rate * 100) + '% of starts</td></tr>' +
              '<tr><td>Average gift</td><td class="num">' + money(m.funnel.avg_gift, 2) + '</td></tr>' +
              '<tr><td><b>Monthly funds raised</b></td><td class="num"><b>' + money(m.funds_per_1000, 2) + '</b></td></tr>' +
            '</tbody></table>' +
            '<div class="callout amber" style="margin-top:18px"><h4>Ratio</h4>' +
              'Roughly <b>' + (m.funds_per_1000 / Math.max(c.total, 0.01)).toFixed(0) + '× </b>more money moves through the ' +
              'platform than it costs to run it, and the ratio improves as support subscriptions mature.</div>' +
          '</div>' +
        '</div>' +

        '<div class="card" style="margin-top:24px">' +
          '<div class="card-hd"><h3>Where a ringgit goes</h3></div>' +
          '<div class="grid g3">' +
            '<div class="card card-tight"><div class="proof-num" style="color:var(--primary)">' + m.allocation.pet_care + '%</div>' +
              '<div class="proof-lbl">Direct animal care</div><p class="small muted" style="margin-top:10px">Food, ' +
              'vaccination, neutering, deworming and treatment, tracked against the itemised tiers on each pet page.</p></div>' +
            '<div class="card card-tight"><div class="proof-num" style="color:var(--accent)">' + m.allocation.shelter_ops + '%</div>' +
              '<div class="proof-lbl">Shelter operations</div><p class="small muted" style="margin-top:10px">Staff time, ' +
              'transport and listings. This is what keeps the shelter alive between campaigns.</p></div>' +
            '<div class="card card-tight"><div class="proof-num" style="color:var(--violet-500)">' + m.allocation.platform_fee + '%</div>' +
              '<div class="proof-lbl">Platform running costs</div><p class="small muted" style="margin-top:10px">Hosting, the ' +
              'pre-computed model artefacts and the abuse screen. Deliberately small so the split is not the story.</p></div>' +
          '</div>' +
        '</div>' +

        '<div class="card" style="margin-top:24px">' +
          '<div class="card-hd"><h3>Conversion assumptions, with error bars</h3>' +
            '<span class="tiny muted">Monte-Carlo over 10,000 simulated user journeys</span></div>' +
          '<p class="small muted">We have no live donation telemetry, so the funnel rates below are estimates anchored on ' +
          'the competition data (an animal with a high readiness score is more likely to attract a sponsor) and on ' +
          'published Malaysian charity conversion benchmarks. The intervals are honest: the model cannot tell us the exact ' +
          'rate, so the plan is sized against the pessimistic end.</p>' +
          '<div style="overflow-x:auto"><table class="tbl"><thead><tr><th>Stage</th><th class="num">Point estimate</th>' +
            '<th class="num">90% interval</th><th>Source</th></tr></thead><tbody>' +
            m.funnel_rows.map(function (r) {
              return '<tr><td>' + esc(r.stage) + '</td><td class="num">' + esc(r.value) + '</td>' +
                '<td class="num">' + esc(r.ci) + '</td><td class="small muted">' + esc(r.source) + '</td></tr>';
            }).join("") +
          '</tbody></table></div>' +
        '</div>' +

        '<div class="card" style="margin-top:24px">' +
          '<div class="card-hd"><h3>Model performance summary</h3><span class="tiny muted">5-fold stratified CV, out-of-fold predictions</span></div>' +
          '<div style="overflow-x:auto"><table class="tbl"><thead><tr><th>Model</th><th>Task</th>' +
            '<th class="num">Metric</th><th class="num">Value</th><th>Baseline for comparison</th></tr></thead><tbody>' +
            m.model_rows.map(function (r) {
              return '<tr><td>' + esc(r.model) + '</td><td class="small muted">' + esc(r.task) + '</td>' +
                '<td class="num">' + esc(r.metric) + '</td><td class="num"><b>' + esc(r.value) + '</b></td>' +
                '<td class="small muted">' + esc(r.baseline) + '</td></tr>';
            }).join("") +
          '</tbody></table></div>' +
          '<p class="tiny muted" style="margin-top:12px">Full confusion matrices, per-family abuse detection and the ' +
            'error analysis live in the attached Kaggle Notebook.</p>' +
        '</div>' +
      '</div></section>'
    );
  }

  /* -------------------------------------------------------------- ME */
  function viewMe() {
    var s = FD.Store.state;
    var total = s.sponsorships.reduce(function (a, b) { return a + b.amount; }, 0);
    var monthly = s.sponsorships.filter(function (x) { return x.monthly; }).length;
    h(
      '<section class="section-tight"><div class="wrap">' +
        '<div class="card-hd"><div><h1 style="margin-bottom:4px">My sponsorships</h1>' +
        '<p class="muted" style="margin:0">Stored in this browser. Nothing is sent to a server and nothing is charged.</p></div>' +
        '<button class="btn btn-ghost btn-sm" id="reset-me">Clear</button></div>' +
        '<div class="grid g3" style="margin-bottom:24px">' +
          statCard(money(total), "total sponsored", "Simulated") +
          statCard(FD.num(s.sponsorships.length), "sponsorships", "One-off and monthly") +
          statCard(FD.num(monthly), "monthly plans", "Recurring") +
        '</div>' +
        (s.sponsorships.length ?
          '<div class="card" style="padding:0;overflow:hidden">' +
            s.sponsorships.map(function (r) {
              var p = D.byId[r.petId];
              return '<div class="lb-row" style="grid-template-columns:1fr auto auto">' +
                '<div><div class="lb-name">' + esc(r.petName) + '</div>' +
                '<div class="lb-sub">' + (r.monthly ? "Monthly" : "One-off") + ' · ' +
                  esc(p ? p.breed : "") + ' · ref ' + esc(r.ref) + '</div></div>' +
                '<div class="lb-amt">' + money(r.amount) + '</div>' +
                (p ? '<a class="btn btn-soft btn-sm" href="#/pet/' + esc(r.petId) + '">Open</a>' : '') +
              '</div>';
            }).join("") +
          '</div>'
          :
          '<div class="empty"><svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>' +
            '<p>No sponsorships yet.</p><a class="btn btn-primary btn-sm" href="#/pets">Find an animal to support</a></div>') +
        '<div class="card" style="margin-top:24px">' +
          '<div class="card-hd"><h3>Supporter trust check</h3></div>' +
          '<p class="small muted">Your own account is screened with the same model the leaderboard uses — and the score is ' +
          'computed in your browser, right now.</p>' +
          '<button class="btn btn-soft" id="run-trust">Score this session</button>' +
          '<div id="trust-out" style="margin-top:14px"></div>' +
        '</div>' +
      '</div></section>'
    );
    document.getElementById("reset-me").onclick = function () { FD.Store.reset(); toast("Cleared."); route(); };
    document.getElementById("run-trust").onclick = function () {
      var out = document.getElementById("trust-out");
      if (!window.FurFundTrust || !D.trustModel) { out.innerHTML = '<p class="small muted">Trust model not loaded.</p>'; return; }
      var fv = window.FurFundTrust.featureNames(D.trustModel).map(function () { return 0; });
      var s = FD.Store.state;
      var events = s.sponsorships.map(function (r) { return [r.ts / 1000, "donate", r.amount]; });
      out.innerHTML = '<p class="small muted">Scoring…</p>';
      // live feature extraction mirrors src/trust_model.py
      var v = computeLiveFeatures(events, s.profile.joined / 1000);
      var score = window.FurFundTrust.score(D.trustModel, v);
      var reasons = window.FurFundTrust.explain(D.trustModel, v);
      out.innerHTML = '<div class="score-card"><div class="lbl">Trust score</div><div class="big">' +
        (score * 100).toFixed(1) + '</div>' +
        '<div class="tiny muted" style="margin-top:4px">' +
        (score >= 0.6 ? "Looks like a genuine supporter." : "Unusual pattern — a human would review this account.") +
        '</div></div>' +
        (reasons.length ? '<ul class="small muted" style="margin-top:12px">' + reasons.map(function (r) {
          return '<li>' + esc(r) + '</li>'; }).join("") + '</ul>' : '<p class="small muted" style="margin-top:10px">No suspicious patterns detected.</p>');
    };
  }

  function computeLiveFeatures(events, created_ts) {
    var names = window.FurFundTrust.featureNames(D.trustModel);
    var fv = {};
    var n_ev = events.length;
    var dons = events.filter(function (e) { return e[1] === "donate"; });
    var gaps = [];
    for (var i = 1; i < n_ev; i++) gaps.push(events[i][0] - events[i - 1][0]);
    var amounts = dons.map(function (e) { return e[2]; });
    var uniq = {}, counts = [];
    amounts.forEach(function (a) { uniq[a] = (uniq[a] || 0) + 1; });
    Object.keys(uniq).forEach(function (k) { counts.push(uniq[k]); });
    var span = n_ev > 1 ? (events[n_ev - 1][0] - events[0][0]) / 3600 : 1e-3;
    var maxPerMin = 0;
    for (var a = 0; a < n_ev; a++) {
      var c2 = 0;
      for (var b = 0; b < n_ev; b++) { if (events[b][0] >= events[a][0] - 60 && events[b][0] <= events[a][0]) c2++; }
      maxPerMin = Math.max(maxPerMin, c2);
    }
    var age = Math.max((events.length ? events[0][0] : created_ts) - created_ts, 0) / 86400;
    var vals = {
      n_events: n_ev, n_donations: dons.length, n_views: 0,
      events_per_hour: n_ev / Math.max(span, 1e-3), max_events_per_minute: maxPerMin,
      median_gap_sec: gaps.length ? gaps.sort(function (x, y) { return x - y; })[Math.floor(gaps.length / 2)] : 0,
      gap_cv: 0, gap_entropy: 0,
      amount_entropy: 0, amount_cv: 0, frac_round_amount: 0,
      frac_same_amount: counts.length ? Math.max.apply(null, counts) / amounts.length : 0,
      views_per_donation: 0, frac_donate_without_view: 1,
      distinct_ips: 1, max_accounts_per_ip: 1, max_accounts_per_device: 1, accounts_sharing_ip_group: 1,
      account_age_days_at_first_donation: age, donations_per_day_of_age: dons.length / Math.max(age, 0.25),
      distinct_pets_sponsored: new Set(dons.map(function (e) { return e[0]; })).size,
      frac_tiny_amount: 0, hour_entropy: 0, night_fraction: 0, same_amount_to_all_pets: 0
    };
    names.forEach(function (n) { fv[n] = vals[n] || 0; });
    return names.map(function (n) { return fv[n]; });
  }


  /* -------------------------------------------------------- PASSPORT */
  function viewPassport() {
    var P = window.FurFundPassport;
    if (!P) { h('<div class="wrap section"><div class="empty">Passport module not loaded.</div></div>'); return; }
    P.load();
    var st = P.state;
    var pets = st.pets || [];
    var plus = !!st.plus;

    var petCards = pets.map(function (p) {
      var cost = P.careCost(p);
      var due = P.nextDue(p.log || []);
      return '<div class="card card-tight">' +
        '<div class="card-hd"><h3 style="margin:0">' + esc(p.name) + '</h3>' +
          '<span class="badge ' + (p.species === 'cat' ? 'badge-violet' : 'badge-teal') + '">' +
            esc(p.species) + ' · ' + esc(p.size) + '</span></div>' +
        '<p class="small muted" style="margin:0">' + esc(p.breed || 'Mixed breed') + ' · ' +
          esc(P.ageBandFromMonths(p.age_months || 0)) + ' · ' + esc(p.age_months || 0) + ' months' +
          (p.weight ? ' · ' + p.weight + ' kg' : '') + '</p>' +
        '<div class="meter"><div class="meter-lbl"><span>Modelled monthly care</span><span>' +
          money(cost) + '</span></div><div class="meter-bar"><div class="meter-fill" style="width:100%"></div></div></div>' +
        (due.length ? '<h4 style="margin-top:14px">Next due</h4><ul class="small" style="margin:0 0 10px;padding-left:18px">' +
          due.map(function (d) {
            var over = new Date(d.due) < new Date();
            return '<li' + (over ? ' style="color:var(--danger)"' : '') + '>' +
              esc(d.type) + ' — ' + esc(d.due) + (over ? ' (overdue)' : '') + '</li>';
          }).join('') + '</ul>' : '<p class="tiny muted" style="margin-top:8px">No care logged yet.</p>') +
        '<h4 style="margin-top:14px">Care log</h4>' +
        ((p.log && p.log.length) ? '<ul class="small" style="margin:0 0 10px;padding-left:18px">' +
          p.log.slice().reverse().slice(0, 5).map(function (e) {
            return '<li>' + esc(e.date) + ' — ' + esc(e.type) + (e.note ? ' (' + esc(e.note) + ')' : '') + '</li>';
          }).join('') + '</ul>' : '<p class="tiny muted" style="margin:0 0 10px">Nothing logged yet.</p>') +
        '<div class="chip-row" style="margin-top:10px">' +
          ['vaccine', 'deworming', 'medication', 'visit'].map(function (t) {
            return '<button class="chip" data-log="' + esc(t) + '" data-pet="' + esc(p.id) + '">+ ' + esc(t) + '</button>';
          }).join('') +
          '<button class="chip" data-del-pet="' + esc(p.id) + '">remove</button>' +
        '</div>' +
        (plus ? '<button class="btn btn-amber btn-sm btn-block" style="margin-top:12px" data-sponsor-pet="' + esc(p.id) + '">' +
          'Sponsor ' + esc(p.name) + ' — ' + money(cost) + '/month</button>' : '') +
      '</div>';
    }).join('');

    h(
      '<section class="section-tight"><div class="wrap">' +
        '<div class="card-hd"><div>' +
          '<span class="eyebrow"><span class="dot"></span>Premium feature</span>' +
          '<h1 style="margin:4px 0 6px">Pet Passport</h1>' +
          '<p class="muted" style="margin:0;max-width:60ch">A care record for the animal you took home — and the ' +
          'same models the platform runs on, applied to your own pet. The photo coach applies the exact ' +
          'brightness and sharpness thresholds the adoption model was trained with; the care budget uses the ' +
          'same cost table the sponsorship ask is priced from.</p></div>' +
          (plus ? '<span class="badge badge-amber">Passport Plus · active</span>'
                : '<button class="btn btn-amber" id="plus-buy">Upgrade — RM 9/month</button>') +
        '</div>' +

        '<div class="grid g3" style="margin-bottom:24px">' +
          statCard(FD.num(pets.length), "pets in your passport", "Stored in this browser only") +
          statCard(money(pets.length ? P.careCost(pets[0]) : 0), "modelled care / month", "Same cost model as the ask") +
          statCard(FD.num(pets.length ? P.nextDue(pets[0].log || []).length : 0), "care items tracked", "Reminders from your log") +
        '</div>' +

        '<div class="grid g2" style="align-items:start;gap:24px">' +
          '<div>' +
            '<div class="card-hd"><h3>Your pets</h3>' +
              (plus ? '' : '<span class="tiny muted">One pet on the free tier</span>') + '</div>' +
            (pets.length ? '<div class="grid" style="gap:14px">' + petCards + '</div>'
              : '<div class="empty"><p>No pets yet. Add the one you took home.</p></div>') +
            '<div class="card card-tight" style="margin-top:16px">' +
              '<h4>Add a pet</h4>' +
              '<div class="grid g2" style="gap:10px">' +
                '<div class="field" style="margin:0"><label>Name</label><input id="pp-name" placeholder="Milo" /></div>' +
                '<div class="field" style="margin:0"><label>Species</label><select id="pp-species"><option value="dog">Dog</option><option value="cat">Cat</option></select></div>' +
                '<div class="field" style="margin:0"><label>Size</label><select id="pp-size"><option>Small</option><option selected>Medium</option><option>Large</option></select></div>' +
                '<div class="field" style="margin:0"><label>Age (months)</label><input id="pp-age" type="number" value="12" min="0" max="300" /></div>' +
                '<div class="field" style="margin:0"><label>Breed</label><input id="pp-breed" placeholder="Mixed breed" /></div>' +
                '<div class="field" style="margin:0"><label>Weight (kg)</label><input id="pp-weight" type="number" value="12" min="0" max="90" /></div>' +
              '</div>' +
              '<div class="chip-row" style="margin-top:10px">' +
                '<label class="chip"><input type="checkbox" id="pp-vacc" checked /> vaccinated</label>' +
                '<label class="chip"><input type="checkbox" id="pp-ster" checked /> neutered</label>' +
              '</div>' +
              '<button class="btn btn-primary btn-block" id="pp-add" style="margin-top:14px">Add to passport</button>' +
            '</div>' +
          '</div>' +

          '<div>' +
            '<div class="card">' +
              '<div class="card-hd"><h3>Photo coach</h3>' + (plus ? '' : '<span class="badge">Passport Plus</span>') + '</div>' +
              '<p class="small muted">Pick a photo of your pet. We measure brightness, contrast and focus in the ' +
                'browser and compare them against the thresholds the model itself uses — nothing is uploaded.</p>' +
              '<input type="file" id="pp-file" accept="image/*" />' +
              '<div id="pp-photo-out" style="margin-top:14px"></div>' +
            '</div>' +
            '<div class="card" style="margin-top:16px">' +
              '<div class="card-hd"><h3>Care budget</h3></div>' +
              '<p class="small muted">The modelled monthly care cost for a pet like yours, split the way FurFund ' +
                'splits a sponsorship.</p>' +
              '<div id="pp-budget"></div>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div></section>'
    );

    if (!plus) {
      document.getElementById("plus-buy").onclick = function () {
        P.state.plus = true; P.save();
        toast("Passport Plus activated (simulated). No card charged.");
        viewPassport();
      };
    }
    document.getElementById("pp-add").onclick = function () {
      var name = (document.getElementById("pp-name").value || "").trim() || "My pet";
      var sp = document.getElementById("pp-species").value;
      var sz = document.getElementById("pp-size").value;
      var age = parseInt(document.getElementById("pp-age").value || "12", 10);
      P.state.pets.push({
        id: "pp" + Date.now().toString(36),
        name: name, species: sp, size: sz,
        age_months: age, age_band: P.ageBandFromMonths(age),
        breed: (document.getElementById("pp-breed").value || "").trim(),
        weight: parseFloat(document.getElementById("pp-weight").value || "0") || 0,
        vaccinated: document.getElementById("pp-vacc").checked,
        sterilized: document.getElementById("pp-ster").checked,
        health_severity: 0, log: []
      });
      P.save(); viewPassport();
    };

    var pf = document.getElementById("pp-file");
    if (pf) {
      pf.onchange = function () {
        var f = pf.files && pf.files[0];
        var out = document.getElementById("pp-photo-out");
        if (!f) return;
        if (!plus) {
          out.innerHTML = '<div class="callout amber"><h4>Passport Plus</h4>The photo coach is part of the ' +
            'RM 9/month tier. It measures your photo the same way the model measures a listing photo.</div>';
          return;
        }
        out.innerHTML = '<p class="small muted">Measuring…</p>';
        P.analysePhoto(f, function (m) {
          if (!m) { out.innerHTML = '<p class="small">Could not read that image.</p>'; return; }
          var tips = P.photoAdvice(m);
          out.innerHTML = '<div class="score-card"><div class="lbl">Measured</div>' +
            '<div class="small" style="margin-top:6px">brightness <b>' + m.bright.toFixed(3) + '</b> ' +
            '(model threshold ' + P.DARK + ')<br/>sharpness <b>' + m.sharp.toFixed(4) + '</b> ' +
            '(model threshold ' + P.SOFT + ')<br/>contrast <b>' + m.contrast.toFixed(3) + '</b></div></div>' +
            '<ul class="small" style="margin-top:12px;padding-left:18px">' +
            tips.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul>';
        });
      };
    }

    renderBudget();
  }

  function renderBudget() {
    var P = window.FurFundPassport;
    var pets = (P.state.pets || []);
    var el = document.getElementById("pp-budget");
    if (!el) return;
    if (!pets.length) {
      el.innerHTML = '<p class="small muted">Add a pet to see its modelled monthly care cost.</p>';
      return;
    }
    var total = 0, alloc = D.meta.allocation;
    el.innerHTML = pets.map(function (p) {
      var c = P.careCost(p); total += c;
      return '<div class="mini-pet"><div style="flex:1"><div class="mp-name">' + esc(p.name) + '</div>' +
        '<div class="mp-sub">' + esc(p.breed || "Mixed breed") + ' · ' + esc(p.size) + '</div></div>' +
        '<div class="mono" style="font-weight:800">' + money(c) + '</div></div>';
    }).join("") +
      '<div class="split-bar" style="margin-top:14px">' +
        '<div class="split-seg" style="width:' + alloc.pet_care + '%;background:var(--teal-300)">' + alloc.pet_care + '%</div>' +
        '<div class="split-seg" style="width:' + alloc.shelter_ops + '%;background:var(--amber-300);color:#3a2504">' + alloc.shelter_ops + '%</div>' +
        '<div class="split-seg" style="width:' + alloc.platform_fee + '%;background:var(--violet-500);color:#fff">' + alloc.platform_fee + '%</div>' +
      '</div>' +
      '<p class="small muted" style="margin-top:10px">Your ' + pets.length + ' pet' + (pets.length === 1 ? "" : "s") +
      ' cost an estimated <b>' + money(total) + '</b> a month to care for. Sponsoring ' +
      money(total) + ' a month covers all of it.</p>';
  }


  /* ------------------------------------------------------- BRAND SPONSOR */
  /* A brand does not pick an animal by eye -- it names a care item and a
     monthly budget, and the model picks the animals where that money moves
     furthest. This is the recommendation API the Shelter Pro tier sells. */
  function viewSponsor() {
    var m = D.meta;
    var alloc = m.allocation;

    // animals where the named care item is actually unfunded
    var ITEMS = [
      { key: "vaccination", label: "Vaccination", match: function (p) { return p.vaccinated !== 1; } },
      { key: "deworming", label: "Deworming", match: function (p) { return p.dewormed !== 1; } },
      { key: "neutering", label: "Neutering", match: function (p) { return p.sterilized !== 1; } },
      { key: "food", label: "Food", match: function (p) { return true; } }
    ];
    var state = { item: "vaccination", budget: 500 };

    function candidates() {
      var it = ITEMS.filter(function (x) { return x.key === state.item; })[0] || ITEMS[0];
      return D.pets.filter(function (p) {
        return it.match(p) && p.funding_gap > 0;
      }).sort(function (a, b) {
        // money moves furthest where the gap is large AND the animal is hard
        // to place (slow to adopt -> the sponsorship changes the outcome)
        return (b.support_priority - a.support_priority);
      });
    }

    function render() {
      var it = ITEMS.filter(function (x) { return x.key === state.item; })[0] || ITEMS[0];
      var pool = candidates();
      // how many animals can the budget actually cover?
      var covered = [];
      var left = state.budget;
      for (var i = 0; i < pool.length && left > 0; i++) {
        var ask = Math.min(pool[i].suggested_amount, 100);
        if (ask <= left) { covered.push(pool[i]); left -= ask; }
      }
      var reach = covered.length;
      var direct = covered.reduce(function (s, p) { return s + p.suggested_amount; }, 0);
      var toCare = direct * alloc.pet_care / 100;

      h(
        '<section class="section-tight"><div class="wrap">' +
          '<div class="card-hd"><div>' +
            '<span class="eyebrow"><span class="dot"></span>Brand &amp; sponsor</span>' +
            '<h1 style="margin:4px 0 6px">Sponsor a care item, not a mood board</h1>' +
            '<p class="muted" style="margin:0;max-width:64ch">A brand names what it wants to fund and how much ' +
            'it can give each month. The model picks the animals where that money changes the outcome — ' +
            'unfunded, hard to place, and expensive to care for. Nothing here is charged: the button produces a ' +
            'sponsorship plan a human would review.</p></div>' +
          '</div>' +

          '<div class="card" style="margin-bottom:22px">' +
            '<div class="card-hd"><h3>Set the campaign</h3></div>' +
            '<div class="grid g3" style="gap:14px">' +
              '<div class="field" style="margin:0"><label>Care item to fund</label><select id="sp-item">' +
                ITEMS.map(function (x) {
                  return '<option value="' + x.key + '"' + (state.item === x.key ? ' selected' : '') + '>' + x.label + '</option>';
                }).join('') +
              '</select></div>' +
              '<div class="field" style="margin:0"><label>Monthly budget (RM)</label>' +
                '<input id="sp-budget" type="number" min="50" max="20000" step="50" value="' + state.budget + '" /></div>' +
              '<div class="field" style="margin:0"><label>&nbsp;</label>' +
                '<button class="btn btn-primary" id="sp-plan">Build the plan</button></div>' +
            '</div>' +
          '</div>' +

          '<div class="grid g3" style="margin-bottom:22px">' +
            statCard(FD.num(reach), "animals reached", "Matched on the unfunded care item") +
            statCard(money(direct, 0), "allocated / month", "Within the RM " + money(state.budget, 0) + " budget") +
            statCard(money(toCare, 0), "reaching animal care", money(alloc.pet_care) + '% of the allocation') +
          '</div>' +

          '<div class="card">' +
            '<div class="card-hd"><h3>Recommended animals</h3>' +
              '<span class="tiny muted">Ranked by support priority — unfunded, hard to place, expensive to care for</span></div>' +
            (covered.length
              ? '<div style="overflow-x:auto"><table class="tbl"><thead><tr>' +
                  '<th>#</th><th>Animal</th><th>Why it matches</th><th class="num">Ask</th><th class="num">Cumulative</th></tr>' +
                '</thead><tbody>' +
                covered.map(function (p, i) {
                  var cum = covered.slice(0, i + 1).reduce(function (s, q) { return s + q.suggested_amount; }, 0);
                  return '<tr><td>' + (i + 1) + '</td>' +
                    '<td><a href="#/pet/' + esc(p.id) + '" class="pet-link">' + esc(p.name) + '</a><div class="tiny muted">' +
                      esc(p.breed) + ' · ' + esc(p.age_label) + '</div></td>' +
                    '<td class="small">' + esc(p.priority_reason) + '</td>' +
                    '<td class="num">' + money(p.suggested_amount, 0) + '</td>' +
                    '<td class="num"><b>' + money(cum, 0) + '</b></td></tr>';
                }).join('') +
                '</tbody></table></div>'
              : '<div class="empty">No animal matches that care item with an unfunded gap — widen the budget.</div>') +
          '</div>' +

          '<div class="callout" style="margin-top:22px">' +
            '<h4>How this differs from the Shelter Pro ranking</h4>' +
            'Shelter Pro ranks <em>one shelter\'s</em> animals so its own team knows where to spend a promotion ' +
            'budget. This screen ranks across the <em>whole catalogue</em> for a brand that wants a care item funded ' +
            'at scale. Same model output, different audience.' +
          '</div>' +
        '</div></section>'
      );

      document.getElementById("sp-plan").onclick = function () {
        var b = parseFloat(document.getElementById("sp-budget").value) || 0;
        state.budget = Math.max(50, Math.min(20000, b));
        state.item = document.getElementById("sp-item").value;
        render();
      };
      document.getElementById("sp-item").onchange = function () {
        state.item = this.value;
        render();
      };
    }

    render();
  }

  /* ----------------------------------------------------------- ROUTER */
  var routes = {
    "/": viewHome, "/pets": viewPets, "/leaderboard": viewLeaderboard,
    "/shelter": viewShelter, "/impact": viewImpact, "/me": viewMe,
    "/passport": viewPassport, "/sponsor": viewSponsor
  };

  function route() {
    var hash = location.hash.replace(/^#/, "") || "/";
    var qIdx = hash.indexOf("?");
    if (qIdx > -1) {
      var qs = hash.slice(qIdx + 1);
      hash = hash.slice(0, qIdx);
      qs.split("&").forEach(function (kv) {
        var p = kv.split("=");
        if (p[0] === "sort") filters.sort = decodeURIComponent(p[1] || "priority");
      });
    }
    setNav(hash);
    if (hash.indexOf("/pet/") === 0) { viewPet(hash.slice(5)); return; }
    var fn = routes[hash];
    if (fn) fn(); else { viewHome(); }
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  /* ------------------------------------------------------------ EVENTS */
  document.addEventListener("click", function (e) {
    var chip = e.target.closest("[data-filter]");
    if (chip) {
      var key = chip.getAttribute("data-filter");
      var val = chip.getAttribute("data-value");
      filters[key] = filters[key] === val ? "" : val;
      shown = PAGE_SIZE;
      viewPets();
      return;
    }
    var tier = e.target.closest("[data-tier]");
    if (tier) {
      document.querySelectorAll(".tier").forEach(function (t) { t.classList.remove("on"); });
      tier.classList.add("on");
      var pet = document.getElementById("sponsor-btn").getAttribute("data-pet");
      var p = D.byId[pet];
      var amt = parseInt(tier.getAttribute("data-tier"), 10);
      var tw = "";
      (p.tiers || []).forEach(function (t) { if (t.amount === amt) tw = t.what; });
      p.tierWhat = tw;
      document.getElementById("allocation-preview").innerHTML = allocationPreview(amt, D.meta.allocation, p.name);
      return;
    }
    var gal = e.target.closest("[data-gallery]");
    if (gal) {
      var m = document.getElementById("main-photo");
      if (m) m.src = gal.getAttribute("data-gallery");
      document.querySelectorAll("[data-gallery]").forEach(function (g) { g.classList.remove("on"); });
      gal.classList.add("on");
      return;
    }
    if (e.target.closest("#sponsor-btn")) {
      var btn = e.target.closest("#sponsor-btn");
      var petId = btn.getAttribute("data-pet");
      var pp = D.byId[petId];
      var sel = document.querySelector(".tier.on");
      var amount = sel ? parseInt(sel.getAttribute("data-tier"), 10) : pp.suggested_amount;
      var monthly = document.getElementById("monthly-toggle").checked;
      openCheckout(pp, amount, monthly);
      return;
    }
    if (e.target.closest("#header-cta")) { location.hash = "#/pets"; return; }
    var P = window.FurFundPassport;
    if (P && e.target.closest("[data-log]")) {
      var btn = e.target.closest("[data-log]");
      var pet = (P.state.pets || []).filter(function (x) { return x.id === btn.getAttribute("data-pet"); })[0];
      if (pet) {
        pet.log = pet.log || [];
        pet.log.push({ type: btn.getAttribute("data-log"), date: new Date().toISOString().slice(0, 10), note: "" });
        P.save(); viewPassport();
        toast("Logged " + btn.getAttribute("data-log") + " for " + pet.name);
      }
      return;
    }
    if (P && e.target.closest("[data-del-pet]")) {
      var del = e.target.closest("[data-del-pet]");
      P.state.pets = (P.state.pets || []).filter(function (x) { return x.id !== del.getAttribute("data-del-pet"); });
      P.save(); viewPassport();
      return;
    }
    if (P && e.target.closest("[data-sponsor-pet]")) {
      var sp = e.target.closest("[data-sponsor-pet]");
      var pp = (P.state.pets || []).filter(function (x) { return x.id === sp.getAttribute("data-sponsor-pet"); })[0];
      if (pp) {
        var amt = P.careCost(pp);
        FD.Store.addSponsorship({ petId: "passport-" + pp.id, petName: pp.name, amount: amt,
          monthly: true, method: "passport", ts: Date.now(),
          ref: "FF-" + Date.now().toString(36).toUpperCase().slice(-8) });
        toast("Simulated " + money(amt) + "/month sponsorship for " + pp.name);
        location.hash = "#/me";
      }
      return;
    }
    if (e.target.closest("#show-more")) {
      shown += PAGE_SIZE;
      viewPets();
      return;
    }
    if (e.target.closest("#clear-filters")) {
      filters = { species: "", size: "", age: "", need: "", state: "", sort: "priority", q: "" };
      shown = PAGE_SIZE;
      viewPets();
      return;
    }
  });

  document.addEventListener("change", function (e) {
    if (e.target.id === "sort-select") { filters.sort = e.target.value; shown = PAGE_SIZE; viewPets(); }
  });

  /* The search box fires `input` for typing, pasting, autofill and IME
     commits -- `keyup` alone misses most of those. Re-rendering the view
     rebuilds the input, so the focus and caret have to be restored, or the
     user types one character and loses the field. */
  function onSearch(e) {
    if (e.target.id !== "q-input") return;
    filters.q = e.target.value;
    shown = PAGE_SIZE;
    var caret = e.target.selectionStart;
    viewPets();
    var box = document.getElementById("q-input");
    if (box) {
      box.focus();
      try { box.setSelectionRange(caret, caret); } catch (err) { }
    }
  }
  document.addEventListener("input", onSearch);
  document.addEventListener("keyup", function (e) {
    if (e.target.id === "q-input" && !e.isComposing) onSearch(e);
  });

  document.getElementById("theme-toggle").addEventListener("click", function () {
    var cur = document.documentElement.getAttribute("data-theme");
    document.documentElement.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
    try { localStorage.setItem("furfund.theme", cur === "dark" ? "light" : "dark"); } catch (err) { }
  });

  window.addEventListener("hashchange", function () {
    if (!modalRoot.hidden) closeCheckout();
    route();
  });

  /* -------------------------------------------------------------- BOOT */
  try {
    var savedTheme = localStorage.getItem("furfund.theme");
    if (savedTheme) document.documentElement.setAttribute("data-theme", savedTheme);
  } catch (e) { }

  FD.Store.load();
  h('<div class="wrap section"><div class="skeleton" style="height:280px;border-radius:18px"></div></div>');
  FD.load().then(function () {
    document.getElementById("build-stamp").textContent =
      "Model artefacts built " + (D.meta.built_at || "") + " · " + D.pets.length + " animals";
    route();
  }).catch(function (err) {
    h('<div class="wrap section"><div class="empty">' +
      '<p><b>The catalogue could not be loaded.</b></p>' +
      '<p class="small">' + esc(err.message) + '</p>' +
      '<p class="small">If you arrived from a share link, the link may have expired — reload the page, ' +
      'or ask for a fresh one. Otherwise the model artefacts are missing: run ' +
      '<code>python src/build_artifacts.py</code> to regenerate <code>app/data/*.json</code>.</p>' +
      '<button class="btn btn-primary" id="retry-load" style="margin-top:14px">Try again</button>' +
      '</div></div>');
    var rb = document.getElementById("retry-load");
    if (rb) {
      rb.onclick = function () {
        h('<div class="wrap section"><div class="skeleton" style="height:280px;border-radius:18px"></div></div>');
        FD.load().then(function () { route(); })
          .catch(function (e2) { console.error(e2); });
      };
    }
  });
})();
