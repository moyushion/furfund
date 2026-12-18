/* FurFund — client-side abuse scoring.
 *
 * The trust model is a gradient-boosted tree ensemble trained offline. We ship
 * the tree dump as JSON and evaluate it *in the browser*, so every donation
 * gets a trust score with zero server compute and zero API cost. That is a
 * large part of why FurFund can run for ~RM 0 per 1,000 users.
 */
(function (global) {
  "use strict";

  function sigmoid(x) {
    if (x >= 0) return 1 / (1 + Math.exp(-x));
    var e = Math.exp(x);
    return e / (1 + e);
  }

  function scoreTree(tree, feat) {
    var node = tree;
    while (node.f !== undefined) {
      var v = feat[node.f] || 0;
      var goLeft = v <= node.t;
      if (!goLeft && !node.dl) {
        // default_left === false means missing values go right; we have no
        // missing values (features are imputed to 0 upstream), so fall back.
        goLeft = false;
      }
      node = goLeft ? node.l : node.r;
    }
    return node.v;
  }

  function score(model, featureVector) {
    if (!model || !model.trees) return 0.5;
    var raw = model.boost_from_average || 0;
    for (var i = 0; i < model.trees.length; i++) raw += scoreTree(model.trees[i], featureVector);
    return sigmoid(raw);
  }

  global.FurFundTrust = {
    score: score,
    featureNames: function (model) { return (model && model.feature_names) || []; },
    /* Human-readable reason for a high/low score, built from the features
       that the model's own importance list says matter most. */
    explain: function (model, fv) {
      var names = model.feature_names || [];
      var reasons = [];
      var push = function (cond, label) { if (cond) reasons.push(label); };
      var v = function (n) { var i = names.indexOf(n); return i < 0 ? 0 : (fv[i] || 0); };
      push(v("frac_donate_without_view") > 0.6, "donates without viewing any pet");
      push(v("events_per_hour") > 45, "implausible event rate");
      push(v("max_events_per_minute") > 22, "burst of actions inside one minute");
      push(v("frac_round_amount") > 0.75, "almost every gift is a round number");
      push(v("max_accounts_per_ip") > 4, "several accounts share one IP address");
      push(v("frac_tiny_amount") > 0.5, "many micro-donations");
      push(v("views_per_donation") < 0.6, "almost no browsing before donating");
      push(v("amount_cv") < 0.12 && v("n_donations") > 3, "gift amounts are near-identical");
      return reasons;
    }
  };
})(window);
