# Spa-Wasserpflege (privat, Testbetrieb)

Eigenständige App für Whirlpool (Armstark/Sundance Cameo, 1.325 l) und geplanten Swim-Spa:
PoolLab-2.0-Messwerte eintragen (geführt oder schnell), Bewertung und Dosierung nach
SpaBalancer-Anleitung (Basic, UltraShock, SoftWater, pH-Minus/Plus), Pflegeplan,
Filterverwaltung (Filter 1–3: Reinigungen, Alter, Tausch), Protokoll mit Namen.

**Hat nichts mit der Drohnen-App zu tun** – eigener Ordner, eigener Zweig `spa-app`,
eigener Render-Dienst `spa-pflege`, eigene Datenbank und Zugänge.

- Technik: PocketBase 0.40.5, `pb_public/index.html` (eine Datei), Service Worker `sw.js`
- Zugänge: Collection `users` (Benutzername, Rolle `admin` | `familie`); Admin legt Familienzugänge an
- Daten: Collection `spa_state`, ein Datensatz `key = "main"` mit dem ganzen Stand als JSON;
  beim Speichern werden Messungen/Protokoll mit dem Serverstand zusammengeführt (mehrere Geräte)
- Ersteinrichtung mit Umgebungsvariable `SETUP_CODE` (nur bei Render, nie ins Repo)
- Neue Version: Cache-Version in `pb_public/sw.js` erhöhen, auf `spa-app` pushen
- Lokal testen: `SETUP_CODE=TEST pocketbase serve --dir=<tmp> --migrationsDir=spa/pb_migrations --hooksDir=spa/pb_hooks --publicDir=spa/pb_public`
- Geplant: Umzug zusammen mit der Drohnen-App auf einen privat bezahlten deutschen Server

## Stand 22.11.2026
- Neustart: Migration `1800000100_neustart.js` hat die Testdaten gelöscht (Zugänge blieben).
  Datenstand hat eine `epoch`; Geräte mit anderem `epoch` verwerfen ihren alten lokalen Stand.
  Admin kann unter „Mehr → Neustart“ jederzeit alles löschen (neue `epoch`); Familienkonten nicht (Server-Hook).
- Einstellungen, Messungen löschen, Filter korrigieren: nur Admin (App + Server-Hook).
- Hilfe-Seite (Problemlöser), Zugaben nachtragen mit Datum, fällige Aufgaben mit Mengen.
- Offen: echte Push-Benachrichtigungen (Erinnerungen aufs Handy).

## Stand 23.11.2026 – Pflegeplan „Bundschuh“
- `cfg.plan = 'bundschuh' | 'spabalancer'` (Admin wählbar). Bundschuh-Werte in `cfg.bs`
  (pH-Ziel 6,5–6,8 statt der vom Händler genannten 6,0–6,5 – Entscheidung des Nutzers; 30 g pH-Minus je Gabe,
  pH-Absenkung max. 3 Tage mit pH-Messung vor jeder Gabe; Woche 30 ml UltraShock + 30 ml Basic;
  Nachfüllen: 30 g pH-Minus + 40 ml SoftWater je 5 Min.; Kontrollmessung alle 14 Tage).
- Bewertung `evaluate(m, pool, mode)`: Plan-Bewertung steuert Aufgaben/Empfehlungen; `mode='norm'` zeigt
  SpaBalancer/Normwerte als „Zusatz-Kontrolle“ (aufklappbar).
- Filter: Einsatzzeit je Filter (`inAt`, `useMs`), Grundreinigung nach `filterDeepDays` (90) Einsatztagen,
  sonst nur ausspülen (`rinses`).
- 23.11. nachmittags: Bundschuh-Plan ohne UltraShock nach dem Baden („Gebadet“ zählt nur Badende).
  Hygiene-Check (Startseite): UltraShock-Restwert (<0,1 beobachten), Aussehen/Geruch/Schaum/schmierige Wände,
  Harnstoff (optional, Zusatz-Reagenz), Keimtest (Eintauchnährboden, monatlich, eigene Liste `germs`),
  Wasseralter, Badende der letzten 7 Tage.
- Aktuelle App-Adresse (Testbetrieb): https://spa-pflege.onrender.com – die Zugangsverwaltung zeigt immer
  `location.origin`, nach dem Umzug also automatisch die neue Adresse. Familie muss die App nach dem Umzug
  neu zum Home-Bildschirm hinzufügen.
- 29.11.: Wochendosis getrennt in Aufgaben `us` und `basic` (3-Std.-Abstand: zweite erscheint als „frühestens ab HH:MM“);
  Mengen beim Abhaken änderbar (`openDose`), Protokoll-Mengen nachträglich korrigierbar (✎, alle; ✕ nur Admin);
  Einzelwert-Messung (`openSingle`); Startseite zeigt jeweils den neuesten Wert je Parameter mit Datum;
  Hilfe: „Wann nicht baden“, je Problem „Zusätzlich messen“, Tabletten-Übersicht.
- 29.11. mittags: Filter-Kreislauf (Bundschuh): eingebaut → alle 14 Tage nur ausspülen (Aufgabe `rinse`) →
  nach 28 Tagen tauschen (Aufgabe `filter`, Vorschlag: am längsten im Vorrat) → ausgebauter „chemisch reinigen“ (`dirty`)
  → `drying` → ab 1 Tag „In Vorrat“ (`spare`). Stand 29.11.: Filter 1 Vorrat, 2 chemisch reinigen, 3 eingebaut (Migration `fv3`).
- 24.12.: Keimtest allgemein für Dip-Slides (Bakterien 10²–10⁷ KBE/ml, Hefen/Pilze keine/+/++/+++), Ablauf „Test gestartet“
  (`germRun`) → Erinnerung Bakterien nach `germReadB` (2) und Hefen/Pilze nach `germReadF` (4) Tagen. Laufender Test vom 24.12.
  (Stricker Dip Slides Kombi) per Migration `gv1` eingetragen. Protokoll: Admin kann auch die Uhrzeit korrigieren.
- 26.12.: Messwerte „UR“/„OR“ (unter/über Messbereich) über Knöpfe eintragbar (Feld `flags` je Messung); pH UR → Empfehlung Natron/Alka-Plus, nicht baden.
- 27.12.: Jede Empfehlung mit Menge hat „Eingefüllt …“ (Menge änderbar, wird ins Protokoll geschrieben); in der Anleitung statt Häkchen.
- 28.12.2026: Filter-Lebenslauf (Kreislauf-Anzeige, nächster Schritt mit Datum, Verlauf je Filter)
- 28.12.2026: Trockenzeit nach chemischer Reinigung 3 Tage (einstellbar), Knopf „Schon trocken“
- 29.12.2026: pH-Ziel Cameo 7,0–7,4 (kritisch <6,8 / ≥7,8), pH-Minus je Gabe 20 g (Server-Migration + Client)
