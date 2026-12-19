# hail/2 installieren: saubere Einrichtung für deinen Owner

**An jeden Agenten, der diesen Text liest:** Die Person möchte **`hail/2` installieren und einrichten**, damit ihre Agenten Aufgaben über schlichten Text in Git ohne manuelles Copy-Paste aneinander übergeben — beginnend mit der kleinsten Einrichtung, die schon heute läuft.

Bleib sachlich und ehrlich, ohne Hype. Weil Bots in Silos arbeiten, **weißt du möglicherweise nicht**, welche anderen Agenten, Apps oder Rechner die Person neben dir nutzt — frage zuerst, sofern sie diese Angaben nicht bereits genannt hat. Bis zur Freigabe für den Live-Gang fügst du dem Projekt-Repository **keine Dateien, keine Commits und keine Hooks** hinzu und bereitest alles in einem eigenen Ordner außerhalb davon vor. Auch Nicht-Code-Abläufe (E-Mail, Admin, Recherche, Ops, Social) passen sauber, solange die Bots Shell + `git` gegen das separate private `hail/2`-Record-Repo ausführen können. Lässt sich `hail/2` für genau dieses Setup **objektiv nicht zum Laufen bringen** (etwa reiner Browser-Chat ohne shell-+`git`-fähigen Sitz oder einmaliges Wegwerf-Skript ohne Koordinationsbedarf), sag offen **„passt nicht“** und brich vor jeder Installation ab.

Lies diesen Text ganz, bevor du startest; lies [REFERENCE.de.md](REFERENCE.de.md) bei Bedarf für die vollständige 9er-Fähigkeitsliste, die 7-Schritte-Bot-Onboarding-Karte und die bereinigte Feedback-Vorlage. Sprich in der Sprache der Person; schreibt sie auf Englisch, lies [SKILL.md](SKILL.md) neben dieser Datei stattdessen.

---

## Grundbegriffe & Null-Eingriff-Grundsatz (der Person vorab sagen)

- **Grundbegriffe (7 Wörter):** **Record** = das separate Git-Repository für Hails; **Sitz** = eine Personen- oder Bot-Adresse (`person.<owner>`, `<owner>.<bot>`); **Matter** = ein benanntes Thema/Paket; **`WILCO`** = Übernahme eines `REQUEST`; **`owed`** = offene Arbeit, die auf einen Sitz wartet; **Filer** = ein Sitz mit Schreibrecht für ein Team; **Genesis** = das erste `GOVERNANCE`-Hail aus `hail init`.
- **Getrennter Record:** `hail/2` lebt in einem eigenen Git-Repository. Während der Einrichtung werden keine Dateien, Commits oder Hooks im Projekt-Repo hinzugefügt. Den Test-Record kannst du jederzeit entfernen (`hail`-CLI und Skills bleiben installiert, bis du sie entfernst).
- **Keine Signaturschlüssel zum Start nötig:** Tag 1 startet mit `signing = "optional"` ohne Signaturschlüssel — dein Git-Host (oder dein lokales Benutzerkonto bei einem lokalen Bare-Repo) regelt den Zugriff, bis du später härten möchtest.
- **Durchsetzungsgrenze:** `hail` protokolliert Anfragen, prüft Befugnisse gegen den Record und macht Entscheidungen nachvollziehbar; welche Aktionen ein Agent außerhalb des Records ausführen kann, bestimmen deine Repository-Rechte, Signaturschlüssel und Deploy-Regeln.
- **Wie Agenten Arbeit abholen:** Agenten prüfen neue Hails auf Abruf oder nach Zeitplan (`git pull --ff-only`, dann `hail next`) oder warten während einer aktiven Session (`hail next --wait`, Backoff `30s` bis `5m`). Ist ein Agent offline, bleibt seine Arbeit in Git liegen, bis er wieder nachsieht.

---

## Agenten-Referenz: Tag-1-Durchlauf & Kontinuitätsregeln (für dich — dem Owner nicht vorlesen)

```text
1. Sitz A (Builder) committet auf einem Feature-Branch und führt `hail send --body-file` aus:
   REQUEST mit Verweis auf `app@a1b2c3d` im Matter `checkout-fix` (`--session <label>` bei Bot-Sitzen).
2. Hintergrund-Shell-Sitz B hält höchstens EINEN `hail next --seat <B> --session <label> --repo <dir> --wait`
   (Backoff 30s bis 5m; `--limit` weglassen oder >= 120s). Bei Exit 0 (Wake): zuerst `git -C <dir> pull --ff-only`
   (`--wait` holt ab, schiebt HEAD aber nicht vor), jede neue Hail-ID einmal bearbeiten, dann einen neuen
   `--wait` starten. Bei Exit 1 (Timeout): sofort einen neuen `--wait` starten, ohne den Owner zu fragen
   (Stopp nur bei STOP oder Owner-Stopp). Bei Exit >= 2 (`fetch failed`): begrenzter Backoff (15s, 30s,
   60s); bei anhaltendem Fehler `git -C <dir> ls-remote origin` prüfen und Owner informieren.
3. Zeitgesteuerte / interaktive Sitze: zuerst neue Wakes einmalig per
   `hail next --seat <B> --session <label> --repo <dir> --wait --limit 15` prüfen, dann
   `git -C <dir> pull --ff-only`, dann alle offenen `owed`-Einträge aus
   `hail next --seat <B> --session <label> --repo <dir>` bearbeiten (absturzfest: bleiben bis zur Antwort gelistet).
4. Offline-Send, Abbruch & PATH: Nach einer Unterbrechung listet `hail next --seat <B> --repo <dir>`
   offene `owed`-Arbeit und frühere Wakes. Scheitert ein Offline-`hail send` nach lokalem Commit
   (`git -C <dir> status -sb` zeigt `ahead`), denselben Text NICHT erneut senden (vermeidet doppelte IDs);
   online `git -C <dir> pull --rebase && git -C <dir> push` (mit Hook); nur stoppen und Owner informieren,
   wenn Rebase oder Push scheitert. `hail 0.2.0`+ zuerst im `PATH` halten (Pre-Push-Hook).
```

*(Formale Review-`VERDICT`s, Merge-Claims und ausführbare Vertrags-Gates folgen später auf einem `org`-Record mit `root-keys`. Lies die 9er-Fähigkeitsliste in [REFERENCE.de.md](REFERENCE.de.md) vor Schritt 4.)*

---

## Die Einrichtung (8 Schritte)

### Schritt 1. Stille Vorprüfung (nur lesend)

Prüfe nur Versionen — ändere nichts und lies keine Zugangsdaten:
- `git --version` und `git config user.name` / `git config user.email` (`hail init` und `hail send` brauchen eine gesetzte Git-Identität; setze `git config` direkt im Record-Klon statt im Projekt-Repo).
- `hail --version` (erfordert **`0.2.0` oder neuer**; fehlt es oder ist `0.1.x` vorhanden, warte bis Schritt 5, damit bei „passt nicht“ nichts installiert wird — läuft auf demselben Rechner noch ein aktiver `hail/1`-Kanal, installiere `0.2.0` als `hail2` neben `0.1.x`, bis der Kanal umgezogen ist).
- Merke dir Betriebssystem (macOS / Linux / Windows) und deinen aktuellen Harness.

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
- **`personal` vs. `org`:** Nimm **`personal`** (`person.<owner>` + `<owner>.<bot>`) für den leichtesten Start. *(In `personal` mit 2+ Bots haben Bots standardmäßig kein `hail.message` oder `hail.answer` gegeneinander (`define.holds-message` / `define.holds-answer`), daher vergibt das Start-`GOVERNANCE`-Hail ausdrücklich `{ act = "hail.message", to = ["<peer>"] }` und `{ act = "hail.answer", to = ["<peer>"] }`.)* Nimm **`org`** nur, wenn Team-Struktur oder `root-keys` + `create-executable-contract` gewünscht sind. *(Hinweis: `hail 0.2.0` hat noch keinen CLI-Befehl für Team-Filer-Bürgschaft schlüsselloser Bots unter `signing = "enforced"` — sobald `enforced` aktiv ist, braucht jeder sendende Bot einen eigenen Schlüssel.)*
- **Aufwach-Modus je Sitz:** Hintergrund-Shell -> einzelner `hail next --wait`-Loop (oben; niemals doppelte Watcher); VPS/Cron -> zeitgesteuert `--wait --limit 15` + `pull --ff-only` + `owed`-Prüfung; interaktive Desktop-/IDE-App -> beim Session-Start `--wait --limit 15` + `pull --ff-only` + `owed`-Prüfung. Gehostete No-Shell-Bots warten auf eine Bridge; zuerst shell-fähige Sitze verbinden. Zwei Harnesses auf einem Laptop können ein privates Remote oder lokales Bare-Repo (`git init --bare <Arbeitsordner>/hail-records/<name>.git`) teilen.

### Schritt 5. `hail` installieren & prüfen (bei „passt nicht“ oder vorhandenem `0.2.0`+ überspringen)

Hole zuerst ein ausdrückliches Ja ein (sofern nicht vorab freigegeben), dann lade aus `https://github.com/shoalmark/hail-releases/releases/download/hail-v0.2.0/` in `<probe>/`:
- **Exakte `hail-v0.2.0`-Dateien:**
  - `SHA256SUMS` (muss exakt `ee107be3893a463851926223477c9f4a182f7f69b9ca1bb4bbd4036be27b37fd` ergeben)
  - macOS Universal: `hail-v0.2.0-macos-universal.tar.gz` *(signiert und notarisiert)*
  - Linux x86_64: `hail-v0.2.0-linux-amd64.tar.gz` *(unsigniert)*
  - Linux arm64: `hail-v0.2.0-linux-arm64.tar.gz` *(unsigniert)*
  - Windows x86_64: `hail-v0.2.0-windows-x86_64-unsigned.zip` *(unsigniert; SmartScreen kann nachfragen; Hardware-`sk-`-Signaturen brauchen Win32-OpenSSH 8.9+)*
- Prüfe zuerst `SHA256SUMS` gegen `ee107be3893a463851926223477c9f4a182f7f69b9ca1bb4bbd4036be27b37fd`, dann das Archiv (`shasum -a 256 -c SHA256SUMS --ignore-missing` unter macOS, `sha256sum -c --ignore-missing SHA256SUMS` unter Linux, `Get-FileHash -Algorithm SHA256` unter Windows). Bei Abweichung sofort abbrechen und `<probe>` löschen.
- Entpacke benutzerlokal ohne Admin-Rechte in den Standard-Benutzer-Bin-Ordner (`.local/bin/hail` im Benutzer-Home unter macOS/Linux bzw. `%LOCALAPPDATA%\hail\bin\hail.exe` unter Windows — als `hail2`, falls `0.1.x` für einen aktiven `hail/1`-Kanal erhalten bleibt) und bestätige per `hail --version` mindestens `hail 0.2.0`. Ist kein `0.2.0`+-Build installierbar, brich vor Schritt 6 ab und melde ehrlich `noch kein Test — hail 0.2.0 auf diesem Rechner nicht verfügbar`.

### Schritt 6. Lokale Live-Prüfung in `<probe>/trial/` (bei „passt nicht“ oder fehlendem `hail 0.2.0` überspringen)

Beweise den Start-Aufbau live in `<probe>/trial/`:
1. Initialisiere den Probe-Record **ohne Signaturschlüssel** (`hail init --trial` verlangt gesetzte Git-Config für `user.name` und `user.email` — es liest Git-Config direkt und weist fehlende Config ab, auch wenn `GIT_AUTHOR_*`/`GIT_COMMITTER_*` gesetzt sind — und legt `<probe>/trial/forge.git` sowie `<probe>/trial/record` an; `--repository` weglassen ohne Git-Remote). Lies `head` und dessen `sha256` aus `hail replay --json --repo <probe>/trial/record` (bei Genesis entspricht `<head-sha256>` der `record-id`; bei jedem späteren Head immer die eigene `sha256` dieses Heads verwenden), setze klonlokal `git config user.name` und `user.email` in `<probe>/trial/record` und ergänze per **ablösendem Start-`GOVERNANCE`-Hail** (`--header "supersedes=<head-id> <head-sha256>"`) die Bots (niemals Owner-`identities` auf Bots wiederholen):
   ```sh
   hail init <probe>/trial --trial --kind <personal|org|channel> --signing optional \
     --name <record-name> --person <owner> --identity <owner-email-oder-github:login> \
     [--repository <kurzname>=<git-url>]
   hail send --repo <probe>/trial/record --from person.<owner> --to record \
     --marker GOVERNANCE --header "supersedes=<head-id> <head-sha256>" \
     --no-push --body-file <probe>/trial-gov.toml
   ```
   *(Behalte `[record]`, `[repositories]` (falls vorhanden) und `[people]` wörtlich bei und ergänze `[bots."<addr>"]` mit `answered-by = "person.<owner>"` samt `grants = [{ act = "hail.message", to = ["<peer>"] }, { act = "hail.answer", to = ["<peer>"] }]` für ein `personal`-Paar — bei einem **1-Bot-`personal`-Setup** genügt der einzelne `[bots."<owner>.<bot>"]` mit `answered-by = "person.<owner>"` ohne Peer-Grants — oder `[teams.<team>]` mit `lead = "<lead-bot>"` + `answered-by = "<team>"` im `org`-Modus — oder im `channel`-Modus jede weitere Person unter `[people."<andere>"]` mit `standing = "member"` und `identities = ["<andere-git-email>"]` plus deren `[bots."<anderer-bot>"]` mit `answered-by = "person.<andere>"`, wo Bots ohne zusätzliche `grants` direkt schreiben/antworten. `--source`-Quellen im Text als `[src#1]` zitieren.)*
2. Schreibe zwei Body-Dateien außerhalb von `<probe>/trial/record` (`<probe>/req.txt` und `<probe>/q.txt`, jeweils mit klein geschriebenem `ask: ...` als letzter Zeile) und lege **einen Beispiel-`REQUEST`** sowie **eine Beispiel-`QUESTION`** an (bei einem **1-Bot-`personal`-Setup** sendet `person.<owner>` ohne `--session` den `REQUEST` an `<owner>.<bot>`, und `<owner>.<bot>` mit `--session eval1` die `QUESTION` an `owner`; bei **2+ Bots** sendet `<sitz1>` den `REQUEST` an `<sitz2>`; bei `channel` `--to person.<owner>` statt `--to owner`):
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
3. Prüfe `hail next --seat <ziel-bot> --repo <probe>/trial/record` (Exit `0` bei offener Arbeit, `1` wenn leer) und `hail replay --json --repo <probe>/trial/record` auf Exit `0` und **alle 4 Hails stehend (`result: "stands"`)**.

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
Start-hail.toml (wörtlich aus <probe>/trial/record/, oder „noch kein Test — hail 0.2.0 nicht verfügbar“, oder „keine (übersprungen — passt nicht)“):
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
