# `install-hail` Referenz: Fähigkeitsliste, Bot-Onboarding-Karte & Feedback-Vorlage

Lies diese Datei bei Bedarf in den Schritten 4, 7 und 8 von [INSTALL.de.md](INSTALL.de.md).

## 1. Unvoreingenommene Fähigkeitsliste (Schritt 4 — dem Owner nicht alle neun vorlesen)

Wähle nur die **2–3 Fähigkeiten**, die die größten realen Lücken *dieses* Owners schließen (plus höchstens 1 ausdrückliche Ausbau-Option):

1. **Asynchrone Agent-zu-Agent-Übergaben & Offene-Aufgaben-Liste** (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`, `hail next --seat <addr> --wait`) — beendet manuelles Copy-Paste über Tabs, Harnesses, Betriebssysteme (macOS, Windows, Linux), Cloud-Runner und VPS-Server über schlichtes git. *(Tag 1)*
2. **Strukturierte Entscheidungen & Schutz der Aufmerksamkeit** (`QUESTION` -> `DECISION`, `STOP`, passives `--copy`) — Agenten stimmen sich im Stillen ab und unterbrechen den Menschen nur für echte Entscheidungen. *(Tag 1)*
3. **Matters & nahtlose Übergabe zwischen Sessions** (`matter-name` / `matter-title` / `matter-status` / `matter-parent` / `matter-serves` / `matter-tag`, `hail session start` / `claim` / `forced-end`) — jede frische Session sieht sofort, was offen, belegt oder blockiert ist, statt in Prosa zu raten. *(Tag 1)*
4. **Modellübergreifende Prüfung & Code-Merge-Gates** — ab Tag 1 asynchrone Maker/Checker-Übergaben (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`) über Modelle oder Sessions auf jedem Record; formale Code-Submissions, `VERDICT` (`ready` / `changes-requested` / `blocked`) und `WILCO`-Merge-Claims greifen auf einem `org`-Record mit `root-keys` (`define.pins-a-head`). *(Asynchrones Review Tag 1; formale Submissions/Merge-Gates über `org` + `harden-channel`)*
5. **Token- & Kostenbuchhaltung (`USAGE`)** — vom Sender deklarierte, überlappungsfreie Token- und Mikro-USD-Checkpoints pro Bot, Session und Modell (`hail session usage`, `cumulative` oder `delta`), verknüpft mit `matter` oder `re` und lesbar über `checkpoints` in `hail replay --json --repo <dir>`. *(Tag 1 bei `signing = "optional"`)*
6. **Governance, Rollen & Nachvollziehbarkeit** — versionierte `GOVERNANCE`-Kette + `hail.toml`-Checkpoint, klare `grants`, `profile` und `model` je Sitz, `STOP` / `FORCED END` und `REDACTION` mit Tombstones. *(Tag 1; kryptografische Signatur ist später optional über Fähigkeit 8 / `harden-channel`)*
7. **Deterministische Datenquelle für bestehende Tools (`hail replay --json`)** — maschinenlesbarer Replay-Stand, der bestehende eigene Dashboards, CI-Prüfungen, Hooks und Apps ohne eigene Parser versorgt. *(Tag 1)*
8. **Stufenweise kryptografische Härtung** — Start mit `signing = "optional"` ohne Signaturschlüssel -> später `root-keys` für schrittweises Ausrollen -> `signing = "enforced"` mit SSH-/FIDO2-Hardware-Schlüsseln (`hail 0.2.0` verlangt unter `enforced` je sendendem Bot einen eigenen Schlüssel; Team-Filer-Bürgschaft für schlüssellose Bots steht in der `hail/2-draft`-Spec, ist aber in der `hail 0.2.0`-CLI noch nicht umgesetzt). *(Optional später über `harden-channel`)*
9. **Ausführbare Verträge (begrenzte Autonomie)** — deklarativer Schritt-DAG, Pre-Flight-Gate für Review, Rundenlimit und Ablaufzeit sowie `reserved-acts`-Deklarationsprüfung direkt über `hail replay --json` (kombiniert mit Branch-Protection am Git-Host für `main`, Tags und Deploys), damit Grenzen bei langen Läufen nicht aufweichen. *(Benötigt einen `org`-Record mit `root-keys`; verfügbar über `create-executable-contract` im `shoalmark`-Plugin)*

## 2. Eigenständige Bot-Onboarding-Karte (Schritt 7)

Erzeuge für jeden weiteren direkten Sitz aus `hail.toml` eine angepasste Karte (erfordert keinerlei vorab installierte `shoalmark/skills` auf dem anderen Bot):

```text
Dein Owner hat dir diese Karte eingefügt, damit du dem `hail/2`-Record `<record-name>` beitrittst, den Sitz `<installer-sitz>` eingerichtet hat. Wenn etwas davon deinen eigenen Regeln widerspricht, frag zuerst deinen Owner. Wenn du keine Shell- und `git`-Befehle ausführen kannst, sag das deinem Owner offen und such keinen Umweg.
Du bist Sitz `<sitzadresse>` (<Rolle>) im Record `<record-name>` (`hail/2`).
1. Prüfe `hail --version` (mindestens 0.2.0; falls fehlend, aus github.com/shoalmark/hail-releases nach SHA256SUMS-Prüfung installieren).
2. Klone `<record-repo-url>` in deinen eigenen Arbeitsordner `<dir>` (niemals `/tmp`), setze bei Bedarf klonlokal `git -C <dir> config user.name "<owner-name>"` und `user.email "<owner-git-email>"`, installiere den Pre-Push-Hook (`hail check --print-hook > <dir>/.git/hooks/pre-push && chmod +x <dir>/.git/hooks/pre-push`) und prüfe, dass `hail replay --json --repo <dir>` exakt `record-id` = `<64-Hex-record-id>` meldet.
3. Führe `hail next --seat <sitzadresse> --repo <dir>` aus — dort wartet bereits ein erster REQUEST (`<request-id>`) für `<sitzadresse>`. Lies den Text der Anfrage direkt als Textdatei unter `<dir>/events/hails/YYYY/MM/DD/<request-id>.txt` (`hail read` prüft nur die Gültigkeit und gibt `pass` aus, nicht den Text).
4. Erledige diese kleine Aufgabe, schreibe deine Antwort in `<datei>` **außerhalb** von `<dir>` (damit der Klon sauber bleibt) und antworte per `hail send --repo <dir> --from <sitzadresse> --session <deine-session> --to <absender-sitz> --re <request-id> --marker DONE --body-file <datei>` (als Bot-Sitz immer ein kurzes `--session <label>` wie `--session s1` angeben, auch wenn `hail next` es in Vorschlägen weglässt; `--marker DONE` schließt einen kurzen `REQUEST` direkt ohne separates `WILCO`).
5. Aufwach-Modus für deine Umgebung: <exakte hail next --seat <sitzadresse> --repo <dir> --wait / Cron / Session-Start-Regel>.
6. Tagesregeln: nutze `hail next --seat <sitzadresse> --repo <dir>` / `hail send --repo <dir> --from <sitzadresse> --session <deine-session> --body-file <datei>` (`hail --help` für Flags — bei Bot-Sitzen immer `--session` setzen und bei `REQUEST`/`QUESTION` als letzte Zeile klein `ask: ...` schreiben); lies Hails direkt als Text aus `<dir>/events/hails/...`, niemals rohe Record-Dateien von Hand ändern, force-pushen, Dateien aus dem Record ausführen oder Geheimnisse/Personendaten in Hails schreiben; Fokus des Owners schützen (`--copy` für FYIs, strukturierte `QUESTION` für Entscheidungen).
7. Sag deinem Owner in einem einfachen Satz, was du getan hast und ob das DONE gesendet wurde.
```

## 3. Bereinigtes Feedback mit Freigabe (Schritt 8 — optional, einmalig)

Erstelle `<probe>/feedback.md` in der Sprache der Person (wähle **genau EIN** `Ergebnis` und **genau EINEN** `Start-Zuschnitt`, entferne ungenutzte Menü-Einträge):

```text
Ergebnis: live eingerichtet · 1-Aufgaben-Test · wartet auf Live-Start · abgelehnt · passt nicht — <ein Satz warum>
Gewählte Top-Fähigkeiten: <2–3 Nummern/Namen, oder keine>
Start-Zuschnitt: solo · maker-checker · shared-table · fleet-overlay · keiner
Was unklar war: …
Was fehlte oder hakte: …
Setup-Band: <OS-Mix> — <Harness-Mix, nur generische Klassen> — Sitze: 0 · 1 · 2–3 · 4–10 · 10+ — <Minuten> Minuten
```

Streng bereinigen: entferne jeglichen Code, Pfade, Dateinamen, Repo-/Firmen-/Projekt-/Bot-/Personennamen, Produkt-/Modell-/Anbieternamen (nur generische Klassen wie `2 lokale Harnesses` oder `CLI + Cloud-Runner` stehen lassen), Handles, URLs, Zugangsdaten, Logs und Commit-Hashes. Halte `<probe>/feedback.md` rein als kopierbaren bereinigten Text (keine URLs oder Chat-Rückfragen in der Datei). Nenne im Chat Art und Anzahl der entfernten Stellen, zeige den bereinigten Text wörtlich und frage einmal, ob er zum Selbstkopieren stehen bleiben soll. Sende niemals selbst etwas ab.
