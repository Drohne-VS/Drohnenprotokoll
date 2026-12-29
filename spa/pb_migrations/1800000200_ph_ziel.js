/// <reference path="../pb_data/types.d.ts" />
// 29.12.2026: pH-Ziel Cameo auf 7,0–7,4 (stabil mit Alkalinität 60–80), pH-Minus je Gabe 20 g.
migrate((app) => {
  let r;
  try { r = app.findFirstRecordByData("spa_state", "key", "main"); } catch (e) { return; }
  const d = JSON.parse(r.getString("data") || "{}");
  const p = d.pools && d.pools.whirlpool;
  if (!p || !p.cfg) return;
  p.cfg.bs = Object.assign({}, p.cfg.bs || {}, { phMin: 7.0, phMax: 7.4, phCritLow: 6.8, phCrit: 7.8, minusG: 20 });
  p.cfg.ph74 = 1;
  d.savedAt = new Date().toISOString();
  r.set("data", d);
  app.save(r);
}, (app) => {});
