# Advent bei den Gelben

Hörbuch-Adventskalender („Rufus und die Weihnachtsmänner“), 24 Türchen, 1.–24. Dezember.

- `server.js` – Node-Server ohne Abhängigkeiten (Datumssperre serverseitig, Europe/Berlin)
- `public/` – Kalender (`/`) und Eltern-Bereich (`/eltern`)
- Audios, Foto und Texte liegen **nicht im Repo**, sondern auf der Disk unter `DATA_DIR` (`/data`)

## Umgebungsvariablen
| Variable | Zweck |
|---|---|
| `FAMILY_CODE` | Codewort für die Familie; Link `/?k=CODE` meldet direkt an |
| `ADMIN_PASSWORD` | Passwort für `/eltern` |
| `ADVENT_YEAR` | Jahr (Standard 2026) |
| `DATA_DIR` | Datenordner (Standard `/data`) |

## Umzug auf eigenen Server
`docker build -t advent . && docker run -d -p 10000:10000 -v advent-data:/data -e FAMILY_CODE=… -e ADMIN_PASSWORD=… advent`
Inhalt von `/data` vom Render-Disk mitnehmen.
