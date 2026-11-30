// Advent bei den Gelben – Hörbuch-Adventskalender
// Kleiner Node-Server ohne Abhängigkeiten. Audios, Foto und Einstellungen liegen auf der Disk (DATA_DIR),
// nicht im Git-Repo. Läuft auf Render und genauso auf einem eigenen Server (Docker).
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { spawn } = require('child_process');

const PORT = process.env.PORT || 10000;
const DATA = process.env.DATA_DIR || path.join(__dirname, 'data');
const FAMILY_CODE = process.env.FAMILY_CODE || 'rufus';
const ADMIN_PASSWORD = process.env.ADMIN_PASSWORD || 'eltern';
const YEAR = +(process.env.ADVENT_YEAR || 2026);
const PUB = path.join(__dirname, 'public');
const AUDIO = path.join(DATA, 'audio');
const CFG = path.join(DATA, 'config.json');
const BILDER = path.join(DATA, 'bilder');
fs.mkdirSync(AUDIO, { recursive: true });
fs.mkdirSync(BILDER, { recursive: true });

const hash = s => crypto.createHash('sha256').update('advent:' + s).digest('hex').slice(0, 32);
const FAM_TOKEN = hash('fam:' + FAMILY_CODE);
const ADM_TOKEN = hash('adm:' + ADMIN_PASSWORD);

const DEFAULT_CFG = {
  titel: 'Advent bei den Gelben',
  buch: 'Rufus und die Weihnachtsmänner',
  anrede: 'Für euch, ihr Lieben',
  gruss: 'Jeden Tag bis Heiligabend öffnet sich ein Türchen. Dahinter wartet ein Kapitel, das wir für euch eingelesen haben – mit ganz viel Liebe, am Küchentisch, mit allen Versprechern.',
  unterschrift: 'Mama & Papa',
  foto: false,
  kapitel: Array.from({ length: 24 }, (_, i) => ({ tag: i + 1, titel: 'Kapitel ' + (i + 1), bilder: [] }))
};
function loadCfg() {
  try { const c = JSON.parse(fs.readFileSync(CFG, 'utf8')); return { ...DEFAULT_CFG, ...c, kapitel: DEFAULT_CFG.kapitel.map((k, i) => ({ ...k, ...(c.kapitel || [])[i] })) }; }
  catch { return JSON.parse(JSON.stringify(DEFAULT_CFG)); }
}
function saveCfg(c) { fs.writeFileSync(CFG + '.tmp', JSON.stringify(c, null, 2)); fs.renameSync(CFG + '.tmp', CFG); }

function berlinToday() {
  const p = Object.fromEntries(new Intl.DateTimeFormat('de-DE', { timeZone: 'Europe/Berlin', year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date()).map(x => [x.type, x.value]));
  return +(p.year + p.month + p.day);
}
const unlocked = tag => berlinToday() >= YEAR * 10000 + 1200 + tag;
const audioFile = tag => path.join(AUDIO, String(tag).padStart(2, '0') + '.mp3');

function cookies(req) {
  return Object.fromEntries((req.headers.cookie || '').split(';').map(s => s.trim().split('=')).filter(x => x[0]).map(([k, ...v]) => [k, decodeURIComponent(v.join('='))]));
}
const isAdmin = req => cookies(req).adm === ADM_TOKEN;
const isFamily = req => isAdmin(req) || cookies(req).fam === FAM_TOKEN;
const YEAR_S = 60 * 60 * 24 * 400;
const setCookie = (res, k, v) => res.setHeader('Set-Cookie', `${k}=${v}; Path=/; Max-Age=${YEAR_S}; HttpOnly; SameSite=Lax; Secure`);

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webmanifest': 'application/manifest+json', '.png': 'image/png', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.mp3': 'audio/mpeg' };
function send(res, code, body, type = 'application/json; charset=utf-8', extra = {}) {
  res.writeHead(code, { 'Content-Type': type, 'Cache-Control': 'no-store', ...extra });
  res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}
function sendFile(req, res, file, type, extra = {}) {
  fs.stat(file, (err, st) => {
    if (err) return send(res, 404, { fehler: 'nicht gefunden' });
    const range = /bytes=(\d*)-(\d*)/.exec(req.headers.range || '');
    const head = { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Cache-Control': 'private, max-age=300', ...extra };
    if (range) {
      let start = range[1] ? +range[1] : st.size - +range[2], end = range[1] && range[2] ? +range[2] : st.size - 1;
      if (start < 0) start = 0; if (end >= st.size) end = st.size - 1;
      if (start > end) return send(res, 416, '', 'text/plain', { 'Content-Range': `bytes */${st.size}` });
      res.writeHead(206, { ...head, 'Content-Range': `bytes ${start}-${end}/${st.size}`, 'Content-Length': end - start + 1 });
      return fs.createReadStream(file, { start, end }).pipe(res);
    }
    res.writeHead(200, { ...head, 'Content-Length': st.size });
    fs.createReadStream(file).pipe(res);
  });
}
function readBody(req, max) {
  return new Promise((ok, fail) => {
    const chunks = []; let n = 0;
    req.on('data', c => { n += c.length; if (n > max) { fail(new Error('zu groß')); req.destroy(); } else chunks.push(c); });
    req.on('end', () => ok(Buffer.concat(chunks))); req.on('error', fail);
  });
}
function ffmpeg(args) {
  return new Promise((ok, fail) => {
    const p = spawn('ffmpeg', ['-loglevel', 'error', '-y', ...args]); let err = '';
    p.stderr.on('data', d => err += d); p.on('close', c => c === 0 ? ok() : fail(new Error(err || 'ffmpeg ' + c)));
  });
}

// ---- Verschlüsselter Import aus dem Repo (advent/import) ----
// Inhalte (Audios, Bilder) liegen AES-256-GCM-verschlüsselt im öffentlichen Repo; der Schlüssel nur in IMPORT_KEY.
function decrypt(buf, key) {
  const d = crypto.createDecipheriv('aes-256-gcm', key, buf.subarray(0, 12));
  d.setAuthTag(buf.subarray(12, 28));
  return Buffer.concat([d.update(buf.subarray(28)), d.final()]);
}
function runImport() {
  const hex = process.env.IMPORT_KEY, dir = path.join(__dirname, 'import');
  if (!hex || !fs.existsSync(path.join(dir, 'index.bin'))) return;
  try {
    const key = Buffer.from(hex, 'hex');
    const idx = JSON.parse(decrypt(fs.readFileSync(path.join(dir, 'index.bin')), key).toString());
    const doneFile = path.join(DATA, 'import-done.json');
    let done = {}; try { done = JSON.parse(fs.readFileSync(doneFile, 'utf8')); } catch {}
    let n = 0;
    for (const it of idx.items || []) {
      if (done[it.ziel] === it.hash) continue;
      const ziel = path.normalize(path.join(DATA, it.ziel));
      if (!ziel.startsWith(DATA)) continue;
      fs.mkdirSync(path.dirname(ziel), { recursive: true });
      fs.writeFileSync(ziel, decrypt(fs.readFileSync(path.join(dir, it.src)), key));
      done[it.ziel] = it.hash; n++;
    }
    for (const op of idx.config || []) {
      if (done['cfg:' + op.id]) continue;
      const c = loadCfg();
      if (op.foto !== undefined) c.foto = op.foto;
      for (const f of ['titel', 'buch', 'anrede', 'gruss', 'unterschrift']) if (typeof op[f] === 'string') c[f] = op[f];
      if (Array.isArray(op.familie)) c.familie = op.familie.filter(x => /^[a-z0-9]+$/.test(x));
      for (const [tag, k] of Object.entries(op.kapitel || {})) {
        const kap = c.kapitel[+tag - 1]; if (!kap) continue;
        if (k.titel) kap.titel = k.titel;
        if (k.bilder) kap.bilder = k.bilder;
      }
      saveCfg(c); done['cfg:' + op.id] = true; n++;
    }
    fs.writeFileSync(doneFile, JSON.stringify(done, null, 1));
    console.log('Import: ' + n + ' neue Einträge');
  } catch (e) { console.error('Import fehlgeschlagen', e.message); }
}
runImport();

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  const p = url.pathname;
  try {
    // Familien-Link: /?k=CODE setzt das Cookie und leitet weiter
    if (url.searchParams.has('k')) {
      if (url.searchParams.get('k') === FAMILY_CODE) setCookie(res, 'fam', FAM_TOKEN);
      return send(res, 302, '', 'text/plain', { Location: '/' });
    }
    if (p === '/api/login' && req.method === 'POST') {
      const { code } = JSON.parse((await readBody(req, 2000)).toString() || '{}');
      if (String(code || '').trim().toLowerCase() !== FAMILY_CODE.toLowerCase()) return send(res, 403, { fehler: 'Der Code stimmt leider nicht.' });
      setCookie(res, 'fam', FAM_TOKEN); return send(res, 200, { ok: true });
    }
    if (p === '/api/eltern/login' && req.method === 'POST') {
      const { passwort } = JSON.parse((await readBody(req, 2000)).toString() || '{}');
      if (passwort !== ADMIN_PASSWORD) return send(res, 403, { fehler: 'Falsches Passwort.' });
      setCookie(res, 'adm', ADM_TOKEN); return send(res, 200, { ok: true });
    }
    if (p === '/api/kalender') {
      if (!isFamily(req)) return send(res, 401, { fehler: 'login' });
      const c = loadCfg(), admin = isAdmin(req), heute = berlinToday();
      return send(res, 200, {
        titel: c.titel, buch: c.buch, anrede: c.anrede, gruss: c.gruss, unterschrift: c.unterschrift, foto: c.foto, familie: c.familie || [], heute, jahr: YEAR, eltern: admin,
        kapitel: c.kapitel.map(k => {
          const offen = admin || unlocked(k.tag);
          return { tag: k.tag, offen, titel: offen ? k.titel : null, audio: offen && fs.existsSync(audioFile(k.tag)), bilder: offen ? (k.bilder || []).map(b => ({ id: b.id, ab: b.ab ?? null })) : [] };
        })
      });
    }
    let m;
    if ((m = /^\/audio\/(\d{1,2})\.mp3$/.exec(p))) {
      const tag = +m[1];
      if (!isFamily(req)) return send(res, 401, { fehler: 'login' });
      if (tag < 1 || tag > 24 || !(isAdmin(req) || unlocked(tag))) return send(res, 403, { fehler: 'Noch verschlossen' });
      const extra = url.searchParams.has('download') ? { 'Content-Disposition': `attachment; filename="Rufus Kapitel ${String(tag).padStart(2, '0')}.mp3"` } : {};
      return sendFile(req, res, audioFile(tag), 'audio/mpeg', extra);
    }
    if ((m = /^\/bilder\/(\d{1,2})\/([a-z0-9]+)\.jpg$/.exec(p))) {
      const tag = +m[1];
      if (!isFamily(req)) return send(res, 401, { fehler: 'login' });
      if (tag < 1 || tag > 24 || !(isAdmin(req) || unlocked(tag))) return send(res, 403, { fehler: 'Noch verschlossen' });
      return sendFile(req, res, path.join(BILDER, String(tag), m[2] + '.jpg'), 'image/jpeg');
    }
    if ((m = /^\/familie\/([a-z0-9]+)\.jpg$/.exec(p))) {
      if (!isFamily(req)) return send(res, 401, { fehler: 'login' });
      return sendFile(req, res, path.join(BILDER, 'familie', m[1] + '.jpg'), 'image/jpeg');
    }
    if (p === '/foto.jpg') {
      if (!isFamily(req)) return send(res, 401, { fehler: 'login' });
      return sendFile(req, res, path.join(DATA, 'foto.jpg'), 'image/jpeg');
    }
    // ---- Eltern-Bereich ----
    if (p.startsWith('/api/eltern/')) {
      if (!isAdmin(req)) return send(res, 401, { fehler: 'login' });
      if (p === '/api/eltern/einstellungen' && req.method === 'POST') {
        const b = JSON.parse((await readBody(req, 50000)).toString());
        const c = loadCfg();
        for (const k of ['titel', 'buch', 'anrede', 'gruss', 'unterschrift']) if (typeof b[k] === 'string') c[k] = b[k].slice(0, 1200);
        if (Array.isArray(b.kapitel)) b.kapitel.forEach((t, i) => { if (i < 24 && typeof t === 'string') c.kapitel[i].titel = t.slice(0, 120); });
        saveCfg(c); return send(res, 200, { ok: true });
      }
      if ((m = /^\/api\/eltern\/audio\/(\d{1,2})$/.exec(p))) {
        const tag = +m[1]; if (tag < 1 || tag > 24) return send(res, 400, { fehler: 'Tag' });
        if (req.method === 'DELETE') { fs.rmSync(audioFile(tag), { force: true }); return send(res, 200, { ok: true }); }
        if (req.method === 'POST') {
          const buf = await readBody(req, 150 * 1024 * 1024);
          const tmp = path.join(DATA, 'upload-' + tag + '-' + Date.now());
          fs.writeFileSync(tmp, buf);
          try {
            // Fertig gemischte MP3s (?roh=1) nur kopieren, alles andere umwandeln + Lautstärke angleichen
            if (url.searchParams.get('roh') === '1') await ffmpeg(['-i', tmp, '-vn', '-c:a', 'copy', audioFile(tag) + '.tmp.mp3']);
            else await ffmpeg(['-i', tmp, '-vn', '-af', 'loudnorm=I=-18:TP=-1.5:LRA=11', '-ar', '44100', '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '96k', audioFile(tag) + '.tmp.mp3']);
            fs.renameSync(audioFile(tag) + '.tmp.mp3', audioFile(tag));
          } catch (e) { return send(res, 422, { fehler: 'Die Datei konnte nicht verarbeitet werden.' }); }
          finally { fs.rmSync(tmp, { force: true }); }
          return send(res, 200, { ok: true });
        }
      }
      if ((m = /^\/api\/eltern\/bild\/(\d{1,2})(?:\/([a-z0-9]+))?$/.exec(p))) {
        const tag = +m[1]; if (tag < 1 || tag > 24) return send(res, 400, { fehler: 'Tag' });
        const dir = path.join(BILDER, String(tag)); fs.mkdirSync(dir, { recursive: true });
        const c = loadCfg(), k = c.kapitel[tag - 1]; k.bilder = k.bilder || [];
        if (req.method === 'POST' && !m[2]) {
          const buf = await readBody(req, 40 * 1024 * 1024);
          const id = Date.now().toString(36) + crypto.randomBytes(2).toString('hex');
          const tmp = path.join(DATA, 'bild-upload-' + id); fs.writeFileSync(tmp, buf);
          try { await ffmpeg(['-i', tmp, '-vf', "scale='min(1800,iw)':-2", '-q:v', '4', path.join(dir, id + '.jpg')]); }
          catch { return send(res, 422, { fehler: 'Das Bild konnte nicht verarbeitet werden.' }); }
          finally { fs.rmSync(tmp, { force: true }); }
          k.bilder.push({ id, ab: null }); saveCfg(c); return send(res, 200, { ok: true, id });
        }
        if (req.method === 'DELETE' && m[2]) {
          fs.rmSync(path.join(dir, m[2] + '.jpg'), { force: true });
          k.bilder = k.bilder.filter(b => b.id !== m[2]); saveCfg(c); return send(res, 200, { ok: true });
        }
        if (req.method === 'PUT' && !m[2]) {  // Reihenfolge + Startzeiten: [{id, ab}]
          const liste = JSON.parse((await readBody(req, 20000)).toString());
          if (Array.isArray(liste)) k.bilder = liste.filter(b => k.bilder.some(x => x.id === b.id)).map(b => ({ id: b.id, ab: Number.isFinite(+b.ab) && b.ab !== null && b.ab !== '' ? +b.ab : null }));
          saveCfg(c); return send(res, 200, { ok: true });
        }
      }
      if (p === '/api/eltern/foto' && req.method === 'POST') {
        const buf = await readBody(req, 30 * 1024 * 1024);
        const tmp = path.join(DATA, 'foto-upload-' + Date.now());
        fs.writeFileSync(tmp, buf);
        try { await ffmpeg(['-i', tmp, '-vf', "scale='min(1600,iw)':-2", '-q:v', '4', path.join(DATA, 'foto.jpg')]); }
        catch { return send(res, 422, { fehler: 'Das Foto konnte nicht verarbeitet werden.' }); }
        finally { fs.rmSync(tmp, { force: true }); }
        const c = loadCfg(); c.foto = true; saveCfg(c); return send(res, 200, { ok: true });
      }
      if (p === '/api/eltern/foto' && req.method === 'DELETE') {
        fs.rmSync(path.join(DATA, 'foto.jpg'), { force: true }); const c = loadCfg(); c.foto = false; saveCfg(c); return send(res, 200, { ok: true });
      }
      return send(res, 404, { fehler: 'unbekannt' });
    }
    // ---- statische Dateien ----
    if (p === '/eltern') return sendFile(req, res, path.join(PUB, 'eltern.html'), TYPES['.html']);
    const f = path.normalize(path.join(PUB, p === '/' ? 'index.html' : p));
    if (!f.startsWith(PUB) || p.includes('..')) return send(res, 404, 'nicht gefunden', 'text/plain');
    return sendFile(req, res, f, TYPES[path.extname(f)] || 'application/octet-stream');
  } catch (e) {
    console.error(e); send(res, 500, { fehler: 'Serverfehler' });
  }
});
server.listen(PORT, () => console.log('Advent läuft auf Port ' + PORT));
