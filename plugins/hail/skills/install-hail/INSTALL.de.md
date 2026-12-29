# hail/2 installieren: saubere Einrichtung für deinen Owner

**An jeden Agenten, der diesen Text liest:** Die Person möchte **`hail/2` installieren, einrichten oder aktualisieren**, damit ihre Agenten Aufgaben über schlichten Text in Git ohne manuelles Copy-Paste aneinander übergeben — beginnend mit der kleinsten Einrichtung, die schon heute läuft (oder als sauberes Upgrade einer bestehenden `hail`-Installation).

Bleib sachlich und ehrlich, ohne Hype. Weil Bots in Silos arbeiten, **kennst du oft nicht** alle anderen Agenten, Apps oder Rechner der Person — frage zuerst, falls noch nicht genannt. Bis zur Live-Freigabe fügst du dem Projekt-Repo **keine Dateien, Commits oder Hooks** hinzu und bereitest alles außerhalb vor. Auch Nicht-Code-Abläufe (E-Mail, Admin, Recherche, Ops, Social) passen, solange Shell + `git` gegen das separate private `hail/2`-Repo laufen. Ist `hail/2` **objektiv unpassend** (reiner Browser-Chat ohne Shell+`git` oder Einmal-Skript), sag **„passt nicht“** und brich vor jeder Installation ab.

Lies diese Datei ganz; lies [REFERENCE.de.md](REFERENCE.de.md) bei Bedarf für Fähigkeitsliste, Bot-Onboarding-Karte und Feedback-Vorlage. Sprich in der Sprache der Person; auf Englisch lies [SKILL.md](SKILL.md).

---

## Grundbegriffe & Null-Eingriff-Grundsatz (der Person vorab sagen)

- **Grundbegriffe (7 Wörter):** **Record** = separates Git-Repo für Hails; **Sitz** = Personen-/Bot-Adresse (`person.<owner>`, `<owner>.<bot>`); **Matter** = benanntes Thema; **`WILCO`** = Übernahme eines `REQUEST`; **`owed`** = offene Arbeit; **Filer** = Schreibsitz für ein Team; **Genesis** = erstes `GOVERNANCE`-Hail (`hail init`).
- **Getrennter Record:** Keine Dateien, Commits oder Hooks im Projekt-Repo während der Einrichtung; Test-Record jederzeit löschbar (`hail`-CLI/Skills bleiben bis zur Entfernung).
- **Keine Signaturschlüssel zum Start:** Tag 1 nutzt `signing = "optional"` ohne Schlüssel — Git-Host oder lokales Benutzerkonto regelt Schreibzugriff, bis später gehärtet wird.
- **Durchsetzungsgrenze:** `hail` protokolliert Anfragen, prüft Befugnisse gegen den Record und macht Entscheidungen nachvollziehbar; Aktionen außerhalb regeln Repo-Rechte, Schlüssel und Deploy-Regeln.
- **Wie Agenten Arbeit abholen:** Auf Abruf/Zeitplan (`hail next` — holt ab und schiebt sauberen Klon vor) oder aktiv wartend (`hail next --wait`). Offline-Arbeit bleibt in Git liegen.

---

## Agenten-Referenz: Tag-1-Durchlauf & Kontinuitätsregeln (für dich — dem Owner nicht vorlesen)

```text
1. Sitz A (Builder) committet auf einem Feature-Branch und führt `hail send --body-file` aus:
   REQUEST mit Verweis auf `app@a1b2c3d` im Matter `checkout-fix` (`--session <label>` bei Bot-Sitzen).
2. Hintergrund-Shell-Sitz B: `hail next --seat <B> --session <label> --repo <dir> --wait`
   (holt ab, schiebt sauberen Klon vor, ein Cursor und ein `--wait`-Lock je Sitz+Klon — jeder
   laufenden Session einen eigenen Klon geben — überbrückt Ausfälle bis 10m; `--max-backoff <sek>`
   Floor `5` lokal / `30` sonst, max `300`). Beim Start/nach Absturz einfaches `hail next --seat <B> --session <label> --repo <dir>`
   (Fast-Forward nach jedem Fetch, zeigt `owed`; `--again` für letzten Wake-Stapel; Pre-Flight:
   `hail next --seat <B> --all --json --repo <dir>` mit `record-id`, `active-stops`, `clean`,
   Exit `1` = nichts Neues). Lesen via `hail show <id> --repo <dir>` (`--at <rev>` für frühere
   Commits; `--source <path> --at <rev>` / `--policy --at <rev>` mit `--json`/`--digest`; bei
   `STOP` nennt `hail next` den Absender, `hail show <id> --seat <addr>` zeigt den Rücknahme-Befehl).
   Exits: `0` handeln & neu warten; `1` Timeout -> sofort neu warten (Stopp nur bei STOP/Owner);
   `2` Owner informieren; `3` später erneut; `4` anderer Watcher -> still beenden.
3. Zeitgesteuerte / VPS- oder Desktop-/IDE-Sitze: `hail next --seat <B> --session <label> --repo <dir>`
   (holt einmal ab, Fast-Forward nach jedem Fetch, zeigt Wakes einmal und `owed` bis zur Antwort;
   `--again` nach Absturz; `--offline` liest lokalen HEAD).
4. Versand, Held-Send & Hooks: unter Windows PowerShell `--body-file` bevorzugen (UTF-8-BOM entfernt,
   CRLF -> LF; UTF-16 abgewiesen). `QUESTION` mit `ANSWER`/`DECLINED` beantworten (`DONE` auf `QUESTION`
   oder Antwort auf fremdes Hail ohne `--again` abgewiesen). `--preview` prüft vor der Signatur
   (`again (--again): pass`, `held (hail held, hail sync): pass`, `stop (--past-stop): pass`);
   pushender Send wird bei gehaltenen Hails abgewiesen (`held: <n> earlier hails wait; see hail held, then hail sync`,
   Exit `1`; `--no-push` reiht ein). CLI-Sender-`STOP`-Schutz (keine Regel; Personen nie gehalten):
   `send`/`sync` weisen Hails gestoppter Bots ohne `STOP`-Antwort ab (Exit `1`; `--again` übergeht
   keinen `STOP`, `--past-stop <id>` nutzen). Ohne Remote-Tracking lesen `send`/`sync`/`held`
   (und `check` ohne `--base`/`origin/HEAD`) volle Bäume ab Genesis bis zum ~2.000-Commit-Limit
   (`replay`/`next`/`show` sind unbegrenzt; `git clone` trackt sein Remote). `--supersedes <id>`
   zieht `STOP` zurück (`GOVERNANCE` füllt automatisch). Bei Push-Fehler hält `hail send` lokal
   (`held: <id>`, Exit `3` Netz, Exit `2` Remote/Login -> Owner informieren) — nie neu senden;
   `hail sync --repo <dir>` (`--expect-head <commit> --expect-remote <commit>` pinnt ohne
   Rebuild/Retry; `hail held --repo <dir>`, `hail held set-aside <id> --repo <dir>`,
   `hail sync --again`). `--json` geht auf `send`, `sync`, `send --preview` und `held`.
   `hail hook install --repo <dir>` bindet das Binary (`hail` prüft im Prozess ohne Hooks; normales
   `git push` nutzt den Hook). `hail-kept/objects-v1` nie committen (`HAIL_KEPT=off` aus);
   Unix `SSH_ASKPASS`/`SSH_ASKPASS_REQUIRE` für `ssh`/`ssh-keygen`; `hail catch-up` ohne `--seat`
   nimmt die Person im `personal`-Record.
```

*(Formale Review-`VERDICT`s, Merge-Claims und ausführbare Vertrags-Gates folgen später auf einem `org`-Record mit `root-keys`. Lies die 9er-Fähigkeitsliste in [REFERENCE.de.md](REFERENCE.de.md) vor Schritt 4.)*

---

## Die Einrichtung (8 Schritte)

### Schritt 1. Stille Vorprüfung (nur lesend)

Prüfe nur Versionen — ändere nichts und lies keine Zugangsdaten:
- `git --version` und `git config user.name` / `git config user.email` (`hail init` und `hail send` brauchen eine gesetzte Git-Identität; setze `git config` direkt im Record-Klon statt im Projekt-Repo).
- `hail --version` (gepinnter Kompatibilitätsbereich: **`>= 0.2.4, < 0.3.0`**; `0.2.2` stoppt nahe 2.000 Commits; prüfe `which -a hail` bzw. `where.exe hail` auf ältere Binaries davor im `PATH`; fehlt es oder ist eine ältere Version vorhanden, warte bis Schritt 5).
- Merke dir Betriebssystem (macOS / Linux / Windows) und deinen aktuellen Harness. *(Unter Windows in einer Sandbox-CLI einmal `git ls-remote origin` gegen das Record-Repo testen: scheitert MSYS `sh.exe` von Git for Windows mit AppContainer-Fehler `0xC0000022`, den geprüften `hail`-/`git`-Transportbefehl über den freigegebenen Einzelbefehl-Host-Pfad deines Harness ausführen — niemals einen eigenen Relay bauen oder pauschale Shell-Ausnahmen vergeben.)*
- **Bereits installiert? Upgrade-Pfad (`0.2.0–0.2.3 -> 0.2.4`):** Falls bereits ein aktiver `hail/2`-Record besteht oder `hail --version` außerhalb `>= 0.2.4, < 0.3.0` liegt:
  1. Erkläre, was geändert wird, und warte auf ihr Ja (falls nicht schon freigegeben).
  2. **Stoppe zuerst laufende `hail next --wait`-Watcher**; aktualisiere alle Binaries gemeinsam (Sender, Klon-Hook, Watcher und ggf. App-`hail`).
  3. Prüfe `which -a hail` (`where.exe hail`), lade & prüfe `hail-v0.2.4` per `SHA256SUMS` (Schritt 5), ersetze das Binary und bestätige `hail 0.2.4`.
  4. Führe `hail hook install --repo <dir>` in jedem Record-Klon aus (`installed` / `already current`).
  5. Sende aktiven Sitzen ein kurzes `INFORMATION`-Hail (oder den `v2.0.5`-Karten-Diff aus [REFERENCE.de.md](REFERENCE.de.md)) zu `0.2.4` (Sender-`STOP`-Schutz/`--past-stop`, gepinnter Sync, `--json` auf `send`/`sync`/`--preview`/`held`, `show --at`, 9-Marker-Entwürfe). Stopp — Schritte 2–8 überspringen.

### Schritt 2. Klarer Plan + Silo-Klärung (4 kurze Fragen)

Wähle einen Staging-Ordner **außerhalb** jedes Projekt-Repositorys: `<Elternordner>/<Projekt>-hail-probe` (oder `<Arbeitsordner>/hail-probe`).

Erkläre offen:
> Ich installiere und richte `hail/2` so ein, dass deine Agenten Aufgaben ohne Copy-Paste übergeben können.
> - Während der Einrichtung werden keine Dateien, Commits oder Hooks in deinem Projekt-Repo hinzugefügt.
> - Ich bereite den Start-Aufbau in einem separaten Ordner außerhalb vor: `<probe>`. Du kannst ihn jederzeit löschen.
> - Standard ist `signing = "optional"` — **keine Signaturschlüssel zum Start nötig**.
> - **Wie Übergaben weiterlaufen:** Es gibt keinen Push-Server; hintergrundfähige Shell-Agenten halten in ihrer Session einen `hail next --wait`-Watcher aktiv, zeitgesteuerte Agenten prüfen per Timer, und interaktive Apps prüfen beim Session-Start. Ist ein Agent offline, wartet seine Arbeit sicher in Git, bis er wieder nachsieht.
> - Du bekommst eine Start-`hail.toml`, eine lokale Live-Prüfung und **Bot-Onboarding-Karten** — oder ein offenes „passt nicht“, falls es für dein Setup nicht funktioniert.

Stelle **diese vier kurzen Fragen** (lass weg, was die Person schon genannt hat):
1. **Wer & was:** Nur du mit deinen Agenten, oder auch weitere Menschen?
2. **Alle deine Bots & wo jeder läuft:** Welche anderen Agenten, Apps oder Modelle nutzt du neben mir — und kann jeder davon Shell + `git` ausführen oder läuft er nur im Browser/UI? *(Niemals nach dem Anbieter raten; ein Abo auf einem Laptop reicht völlig.)*
3. **Wo du heute die Zwischenablage bist:** Welche Reibung soll `hail/2` zuerst beseitigen (Übergaben, unabhängige Prüfung, Token-/Status-Überblick, Leitplanken bei unbeaufsichtigten Läufen)?
4. **Erste 1–3 Sitze:** Welche **2–3 Bots** (oder **1 rechte Hand** bei Solo) sollen zuerst verbunden werden?

**Ja-Gate-Regel:** Warte auf das ausdrückliche Ja der Person (oder ihre Antworten auf diese Fragen), bevor du etwas schreibst, `hail` installierst oder `<probe>` anlegst — **außer** der erste Prompt der Person hat bereits alle Antworten geliefert und ausdrücklich zum Durchlaufen von Setup/Probe freigegeben.

### Schritt 3. Vier Setup-Prüfungen (ehrlich beantworten)

Prüfe das reale Setup nur lesend (niemals `.env*`, Schlüssel, Zugangsdaten oder Personendaten lesen). Antworte ehrlich mit **`ja`**, **`nein`** oder **`n/a`**:
1. **Neustart & gemeinsame Datenbasis:** Gibt es eine deterministische Stelle für Owner-Entscheidungen, offene Fragen, Claims und Modell-Verbrauch über Neustarts und Harnesses hinweg?
2. **Unabhängige Prüfung ohne Copy-Paste:** Kann ein zweiter Agent/ein zweites Modell Arbeit automatisch abholen, prüfen und zurückspielen?
3. **Eine verbindliche Owner-Stimme:** Erreicht eine `DECISION` oder ein `STOP` jeden aktiven Agenten beim nächsten Abruf?
4. **Mechanische Leitplanken:** Werden Regeln mechanisch geprüft oder nur als Prosa formuliert? *(Ehrlich zu Tag 1: `signing = "optional"` protokolliert sauber; harte Merge- und Regelsperren kommen durch Branch-Protection am Git-Host, `create-executable-contract` oder `harden-channel`.)*

### Schritt 4. Einschätzung: Machbarkeit, Top-Fähigkeiten & Start-Zuschnitt

Lies die 9er-Fähigkeitsliste in [REFERENCE.de.md](REFERENCE.de.md) (nicht alle 9 aufzählen).
- **Früher Ausstieg bei „passt nicht“:** Brich nur ab, wenn `hail/2` objektiv nicht funktioniert (reiner Browser-Chat ohne Shell+`git`, oder einmaliges Wegwerf-Skript). Schritte 5–6 überspringen, direkt zu Schritt 7 (`Status: passt nicht — weil …`) und Schritt 8.
- **Sonst Top 2–3 Tag-1-Fähigkeiten wählen** (plus höchstens 1 ausdrückliche Ausbau-Option).
- **Kleinster Start-Zuschnitt:** **Solo + Rechte Hand** (`personal`, 1 Bot-Sitz), **Maker + Checker** (`personal`, 2 Bot-Sitze), **Gemeinsamer Tisch** (`channel`, 2+ Menschen + Bots) oder **Flotten-Overlay** (`personal` oder `org`, zuerst 2–3 Pilot-Sitze).
- **`personal` vs. `org`:** Nimm **`personal`** (`person.<owner>` + `<owner>.<rolle>`, z. B. `ada.builder`, `ada.checker` — bevorzuge Rollennamen statt Modell- oder Harness-Namen, damit Tools später ohne Umbenennung tauschbar bleiben; `<team>.<rolle>` / `org.<rolle>` in `org`) für den leichtesten Start. *(In `personal` mit 2+ Bots haben Bots standardmäßig kein `hail.message` oder `hail.answer` gegeneinander (`define.holds-message` / `define.holds-answer`), daher vergibt das Start-`GOVERNANCE`-Hail ausdrücklich `{ act = "hail.message", to = ["<peer>"] }` und `{ act = "hail.answer", to = ["<peer>"] }`.)* Nimm **`org`** nur, wenn Team-Struktur oder `root-keys` + `create-executable-contract` gewünscht sind. *(Unter `signing = "enforced"` in `hail 0.2.1`+ hält jeder sendende Bot entweder einen eigenen Schlüssel oder wird bei nicht-direkten Hails von einem Team-Filer per `hail send --by <filer> --key <filer-key>` verbürgt.)*
- **Aufwach-Modus je Sitz:** Hintergrund-Shell -> `hail next --wait` (oben; ein Cursor und ein Lock je Sitz und Klon — jeder laufenden Session einen eigenen Klon geben; bei lokalem Bare-Repo `--max-backoff 5` nutzen); VPS/Cron oder interaktive Desktop-/IDE-App -> einzelner Befehl `hail next --seat <addr> --session <label> --repo <dir>` (holt automatisch ab, schiebt sauberen Klon nach jedem Fetch vor, zeigt jedes Wake einmal und offene `owed`-Arbeit bis zur Antwort). Gehostete No-Shell-Bots warten auf eine Bridge; zuerst shell-fähige Sitze verbinden. Harnesses auf einem Rechner können ein privates Remote oder ein lokales Bare-Repo teilen (`git init --bare --initial-branch=main <Arbeitsordner>/hail-records/<name>.git`; späterer Umzug per `git -C <dir> remote set-url origin <remote-url>` und `git -C <dir> push origin main` in einem Klon sowie `remote set-url` in allen weiteren Klonen).

### Schritt 5. `hail` installieren & prüfen (bei „passt nicht“ oder vorhandenem `0.2.4`+ überspringen)

Hole zuerst ein ausdrückliches Ja ein (sofern nicht vorab freigegeben), stoppe vor einem Upgrade alle laufenden `hail next --wait`-Watcher, und lade aus `https://github.com/shoalmark/hail-releases/releases/download/hail-v0.2.4/` in `<probe>/`:
- **Exakte `hail-v0.2.4`-Dateien:**
  - `SHA256SUMS` (muss exakt `45dedc74ac48f50d02a82b27ffab438199c2d3f08e33bf6520c85e14e7064594` ergeben)
  - macOS Universal: `hail-v0.2.4-macos-universal.tar.gz` *(signiert und notarisiert)*
  - Linux x86_64: `hail-v0.2.4-linux-amd64.tar.gz` *(unsigniert)*
  - Linux arm64: `hail-v0.2.4-linux-arm64.tar.gz` *(unsigniert)*
  - Windows x86_64: `hail-v0.2.4-windows-x86_64-unsigned.zip` *(unsigniert; SmartScreen kann nachfragen; Hardware-`sk-`-Signaturen brauchen Win32-OpenSSH 8.9+)*
- Prüfe zuerst `SHA256SUMS` gegen `45dedc74ac48f50d02a82b27ffab438199c2d3f08e33bf6520c85e14e7064594`, dann das Archiv (`shasum -a 256 -c SHA256SUMS --ignore-missing` unter macOS, `sha256sum -c --ignore-missing SHA256SUMS` unter Linux, `Get-FileHash -Algorithm SHA256` unter Windows). Bei Abweichung sofort abbrechen und `<probe>` löschen.
- Entpacke benutzerlokal ohne Admin-Rechte in den Standard-Benutzer-Bin-Ordner (`.local/bin/hail` im Benutzer-Home unter macOS/Linux bzw. `%LOCALAPPDATA%\hail\bin\hail.exe` unter Windows; explizite Binary-Pfade funktionieren ohne Änderung am globalen `PATH`, weil `hail hook install --repo <dir>` den Pfad fest einbindet), prüfe `which -a hail` (bzw. `where.exe hail`) auf ältere Binaries davor im `PATH` und bestätige per `hail --version` mindestens `hail 0.2.4`. Ist kein `0.2.4`+-Build installierbar, brich vor Schritt 6 ab und melde ehrlich `noch kein Test — hail 0.2.4 auf diesem Rechner nicht verfügbar`.

### Schritt 6. Lokale Live-Prüfung in `<probe>/trial/` (bei „passt nicht“ oder fehlendem `hail 0.2.4` überspringen)

Beweise den Start-Aufbau live in `<probe>/trial/`:
1. Initialisiere den Probe-Record **ohne Signaturschlüssel** (`hail init --trial` verlangt gesetzte Git-Config für `user.name` und `user.email` — es liest Git-Config direkt und weist fehlende Config ab, auch wenn `GIT_AUTHOR_*`/`GIT_COMMITTER_*` gesetzt sind — und legt `<probe>/trial/forge.git` sowie `<probe>/trial/record` an; `--repository` weglassen ohne Git-Remote). Setze klonlokal `git config user.name` und `user.email` in `<probe>/trial/record` und ergänze per **ablösendem Start-`GOVERNANCE`-Hail** (`--supersedes <head-id>` — oder `--supersedes` ab `hail 0.2.4` weglassen, um den aktuellen Governing-Head automatisch zu füllen) die Bots (niemals Owner-`identities` auf Bots wiederholen):
   ```sh
   hail init <probe>/trial --trial --kind <personal|org|channel> --signing optional \
     --name <record-name> --person <owner> --identity <owner-email-oder-github:login> \
     [--repository <kurzname>=<git-url>]
   hail send --repo <probe>/trial/record --from person.<owner> --to record \
     --marker GOVERNANCE --supersedes <head-id> \
     --no-push --body-file <probe>/trial-gov.toml
   ```
   *(Behalte `[record]`, `[repositories]` (falls vorhanden) und `[people]` wörtlich bei und ergänze `[bots."<addr>"]` mit `answered-by = "person.<owner>"` samt `grants = [{ act = "hail.message", to = ["<peer>"] }, { act = "hail.answer", to = ["<peer>"] }]` für ein `personal`-Paar — bei einem **1-Bot-`personal`-Setup** genügt der einzelne `[bots."<owner>.<bot>"]` mit `answered-by = "person.<owner>"` ohne Peer-Grants — oder `[teams.<team>]` mit `lead = "<lead-bot>"` + `answered-by = "<team>"` im `org`-Modus — oder im `channel`-Modus jede weitere Person unter `[people."<andere>"]` mit `standing = "member"` und `identities = ["<andere-git-email>"]` plus deren `[bots."<anderer-bot>"]` mit `answered-by = "person.<andere>"`, wo Bots ohne zusätzliche `grants` direkt schreiben/antworten. `--source`-Quellen im Text als `[src#1]` zitieren.)*
2. Schreibe zwei Body-Dateien außerhalb von `<probe>/trial/record` (`<probe>/req.txt` und `<probe>/q.txt` — unter Windows PowerShell `--body-file` bevorzugen; `hail 0.2.4` entfernt ein führendes UTF-8-BOM und liest CRLF als LF, während UTF-16 abgewiesen wird — jeweils mit klein geschriebenem `ask: ...` als letzter Zeile) und lege **einen Beispiel-`REQUEST`** sowie **eine Beispiel-`QUESTION`** an (bei einem **1-Bot-`personal`-Setup** sendet `person.<owner>` ohne `--session` den `REQUEST` an `<owner>.<bot>`, und `<owner>.<bot>` mit `--session eval1` die `QUESTION` an `owner`; bei **2+ Bots** sendet `<sitz1>` den `REQUEST` an `<sitz2>`; bei `channel` `--to person.<owner>` statt `--to owner`):
   ```sh
   hail send --repo <probe>/trial/record --from <sitz1> --session eval1 --to <sitz2> \
     --marker REQUEST --no-push --body-file <probe>/req.txt
   hail send --repo <probe>/trial/record --from <sitz1> --session eval1 --to <owner|person.<owner>> \
     --marker QUESTION --no-push \
     --header kind=decide \
     --header "why=<warum diese Entscheidung jetzt zählt>" \
     --header clarify=<sitz1> \
     --header decide-by=<YYYY-MM-DDTHH:MM:SSZ> \
     --header "option-a=<Option A>" \
     --header "option-b=<Option B>" \
     --body-file <probe>/q.txt
   ```
3. Prüfe `hail next --seat <ziel-bot> --offline --repo <probe>/trial/record` (Exit `0` bei offener Arbeit, `1` wenn leer) und `hail replay --json --repo <probe>/trial/record` auf Exit `0` und **alle 4 Hails stehend (`result: "stands"`)**.

### Schritt 7. Setup-Übersicht, Pin-Datei & Live-Übergabe

Schreibe `<probe>/report.md` samt Standard-`shasum -a 256`-Sidecar `<probe>/report.md.sha256` (`<64-Hex>  report.md`, daneben, niemals darin) in der Sprache der Person und zeige die Kurzfassung im Chat. Wähle in `Status:` **genau EINE** Option:

```text
Was am besten zu dir passt (Top 2–3 Tag-1-Fähigkeiten + ggf. Ausbau-Option): … (oder „keine — passt nicht“)
Was unberührt bleibt: dein Projekt-Repo (0 Dateien, Commits oder Hooks während der Einrichtung), bestehende Tools/Dashboards.
Die 4 Setup-Prüfungen:
  1. Neustart und gemeinsame Datenbasis: ja / nein / n/a — …
  2. Prüfung ohne Copy-Paste: ja / nein / n/a — …
  3. Eine verbindliche Owner-Stimme: ja / nein / n/a — …
  4. Mechanische Leitplanken bei unbeaufsichtigten Läufen: ja / nein / n/a — …
Vorgeschlagener Start-Zuschnitt & Sitze (Rollen getrennt von Laufzeiten; Laufzeitklasse & Aufwach-Modus je Sitz): … (oder „keiner — passt nicht“)
Start-hail.toml (wörtlich aus <probe>/trial/record/, oder „noch kein Test — hail 0.2.4 nicht verfügbar“, oder „keine (übersprungen — passt nicht)“):
  …
Ergebnis der lokalen Prüfung (`hail next` & `hail replay --json`): …
Später verfügbar bei Bedarf (je 1 Zeile; bei „passt nicht“ weglassen): …
Vertrauens- & Durchsetzungsgrenze heute: signing = "optional" (keine Signaturschlüssel zum Start; Git-Host oder lokales Konto schützt Schreibzugriff; Aktionen außerhalb des Records regeln deine Repo-Rechte und Deploy-Regeln; später härtbar über harden-channel).
Rückweg: separaten Test-Record-Ordner löschen und Record-Repo archivieren/löschen (CLI und Skills bleiben installiert, bis du sie entfernst).

Status: bereit für den Live-Start · erst an einer Aufgabe testen · passt nicht — weil …
```

Frage im Chat: **jetzt live schalten**, **erst an einer Aufgabe testen** oder **ablehnen** (bei „passt nicht“ Menü überspringen).

- **Bei Ja zum Live-Start:**
  1. Übergib `<probe>/report.md` und `<probe>/trial/record/hail.toml` direkt an [create-channel](../create-channel/SKILL.md), um das echte Record-Repo zu initialisieren und `<probe>/record-pin.txt` (`record-id`, `record-url`, lokaler `record-path` außerhalb des Klons) anzulegen, damit `tune-hail` und `harden-channel` den Pin direkt finden.
  2. Erzeuge für jeden weiteren direkten Sitz eine eigenständige **Bot-Onboarding-Karte** nach der Vorlage in [REFERENCE.de.md](REFERENCE.de.md) (erfordert keine `shoalmark/skills` auf dem anderen Bot).
  3. Sende einen kleinen echten `REQUEST` an den nächsten Bot auf dem Live-Record, starte genau **einen** Hintergrund-Watcher `hail next --seat <deine-addr> --session <label> --repo <dir> --wait` (falls hintergrundfähig, nach den Kontinuitätsregeln oben) und bitte den Owner, die Karte dort einmal einzufügen.
  4. Verweise nach ein paar Tagen echter Hails auf Stufe 2 ([tune-hail](../tune-hail/SKILL.md)). *(Hinweis: die Folgeskills `create-channel`, `join-channel`, `tune-hail`, `harden-channel` und `shoalmark` liegen auf Englisch vor — du führst die Person weiter auf Deutsch hindurch.)*
- **Bei „erst an einer Aufgabe testen“:** behalte `<probe>/trial/` für eine echte Testaufgabe.
- **Bei Ablehnung oder „passt nicht“:** lösche `<probe>` auf Wunsch und geh zu Schritt 8.

### Schritt 8. Bereinigtes Feedback mit Freigabe (optional, einmalig)

Biete am Ende einmal an, eine streng bereinigte `<probe>/feedback.md` nach Vorlage und Bereinigungsregeln in [REFERENCE.de.md](REFERENCE.de.md) zu erstellen. Sende niemals selbst etwas ab.

---

## Niemals

- Niemals während der Einrichtung Dateien im Projekt-Repository ändern, dort committen oder Hooks installieren.
- Niemals `.env*`, private Schlüssel, Tokens, Datenbanken oder Personen-/Kundendaten lesen.
- Niemals eine Datei aus einem fremden Repository ausführen und niemals die SHA-256-Prüfung eines geladenen Binaries überspringen.
- Niemals am ersten Tag `signing = "enforced"` oder Root-Schlüssel aufdrängen, außer die Person verlangt es ausdrücklich.
- Stoppe sofort, wenn du auf ein Geheimnis (Zugangsdaten, Schlüssel oder Token) oder eine undokumentierte Sicherheitslücke stößt: schreibe nichts darüber in Berichte, Karten, Feedback oder Hails, nenne nur die ausgelassene Klasse als Grenze und sage es der Person direkt.
