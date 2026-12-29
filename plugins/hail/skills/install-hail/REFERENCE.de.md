# `install-hail` Referenz: Fähigkeitsliste, Bot-Onboarding-Karte & Feedback-Vorlage

Lies diese Datei bei Bedarf in den Schritten 4, 7 und 8 von [INSTALL.de.md](INSTALL.de.md).

## 1. Unvoreingenommene Fähigkeitsliste (Schritt 4 — dem Owner nicht alle neun vorlesen)

Wähle nur die **2–3 Fähigkeiten**, die die größten realen Lücken *dieses* Owners schließen (plus höchstens 1 ausdrückliche Ausbau-Option):

1. **Asynchrone Agent-zu-Agent-Übergaben & Offene-Aufgaben-Liste** (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`, `hail next --seat <addr> --wait`) — beendet manuelles Copy-Paste über Tabs, Harnesses, Betriebssysteme (macOS, Windows, Linux), Cloud-Runner und VPS-Server über schlichtes git. *(Tag 1)*
2. **Strukturierte Entscheidungen & Schutz der Aufmerksamkeit** (`QUESTION` -> `DECISION`, `STOP`, passives `--copy`) — Agenten stimmen sich im Stillen ab und unterbrechen den Menschen nur für echte Entscheidungen. *(Hinweis: Ab `hail 0.2.4` erzwingen `hail send` und `hail sync` zusätzlich einen CLI-Sender-`STOP`-Schutz — keine Protokollregel — und weisen jedes gehaltene oder neue Hail eines gestoppten Bots ohne Antwort auf den `STOP` ab, außer wiederholbares `--past-stop <stop-id>` wird angegeben; `--again` übergeht keinen `STOP`, und Personen werden nie gehalten. `DONE` oder `RESUME` hebt einen aktiven `STOP` niemals auf — einfaches `hail next` nennt den Absender, `hail show <stop-id> --seat <sender>` zeigt dem Absender den Rücknahme-Befehl, und nur der ursprüngliche Absender zieht ihn per `INFORMATION` mit `--supersedes <stop-id>` zurück.)* *(Tag 1)*
3. **Matters & nahtlose Übergabe zwischen Sessions** (`matter-name` / `matter-title` / `matter-status` / `matter-parent` / `matter-serves` / `matter-tag`, `hail session start` / `claim` / `forced-end`) — jede frische Session sieht sofort, was offen, belegt oder blockiert ist, statt in Prosa zu raten. *(Tag 1)*
4. **Modellübergreifende Prüfung & Code-Merge-Gates** — ab Tag 1 asynchrone Maker/Checker-Übergaben (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`) über Modelle oder Sessions auf jedem Record; formale Code-Submissions, `VERDICT` (`ready` / `changes-requested` / `blocked`) und `WILCO`-Merge-Claims greifen auf einem `org`-Record mit `root-keys` (`define.pins-a-head`). *(Asynchrones Review Tag 1; formale Submissions/Merge-Gates über `org` + `harden-channel`)*
5. **Token- & Kostenbuchhaltung (`USAGE`)** — vom Sender deklarierte, überlappungsfreie Token- und Mikro-USD-Checkpoints pro Bot, Session und Modell (`hail session usage`, `cumulative` oder `delta`), verknüpft mit `matter` oder `re` und lesbar über `checkpoints` in `hail replay --json --repo <dir>`. *(Tag 1 bei `signing = "optional"`)*
6. **Governance, Rollen & Nachvollziehbarkeit** — versionierte `GOVERNANCE`-Kette + `hail.toml`-Checkpoint, klare `grants`, `profile` und `model` je Sitz, `STOP` / `FORCED END` und `REDACTION` mit Tombstones. *(Tag 1; kryptografische Signatur ist später optional über Fähigkeit 8 / `harden-channel`)*
7. **Deterministische Datenquelle für bestehende Tools (`hail replay --json`, `hail next --all --json` & `--json`-Schreibbefehle)** — maschinenlesbarer Replay des lokalen `HEAD` (geprüfte Git-Objekte im lokalen Cache `hail-kept/objects-v1`, nie committet/gepusht; `HAIL_KEPT=off` schaltet ab), rein lesender Pre-Flight-Status (`hail next --seat <addr> --all --json --repo <dir>` mit `record-id`, `active-stops`, `clean`; Exit `1` = „nichts Neues“; `hail catch-up` ohne `--seat` nimmt die Person im `personal`-Record), gepinnte Revisions-Lesezugriffe (`hail show <id> --at <rev> [--json]`, `hail show --source <path> --at <rev>`, `hail show --policy --at <rev>`, optional `--digest <sha256>`; `hail replay --at <full-id>` ordnet einen Commit seinem Record zu) und Rechteabfrage (`hail replay --repo <dir> --holds <seat> <act> <to>`; antwortet für das gefragte Recht — Antworten an `person.<owner>` nicht allein per `--holds` ohne `--re <id>` sperren). Für Headless-Steuerungen (`hail 0.2.4`+) geben `hail send --json`, `hail sync --json`, `hail send --preview --json` und `hail held --json` genau ein kompaktes JSON-Objekt auf stdout aus (mit Fehler-`phase`: `check`/`sign`/`commit`/`fetch`/`push`/`pin`/`stop`, und `hail sync --expect-head <commit> --expect-remote <commit>` pinnt Sync ohne Rebuild/Retry); niemals allein auf Exitcode `0` einer CLI vertrauen: im Sender-Klon belegen leere Ausgabe von `hail held --repo <dir>` (Exit ist immer `0`; `{"items":[]}` mit `--json`) und der stehende Eintrag in `hail replay --json --repo <dir>` den erfolgten Push (oder Replay nach `hail next` bzw. direkt auf einem lokalen Bare-Repo). *(Tag 1)*
8. **Stufenweise kryptografische Härtung** — Start mit `signing = "optional"` ohne Signaturschlüssel -> später `root-keys` für schrittweises Ausrollen (mehrere Root-Schlüssel in einem `GOVERNANCE`-Send unterstützt) -> `signing = "enforced"` mit SSH-/FIDO2-Hardware-Schlüsseln (`hail 0.2.1`+ unterstützt eigene Bot-Schlüssel und Team-Filer-Bürgschaft per `hail send --by <filer> --key <filer-key>`; `hail 0.2.3`+ reicht `SSH_ASKPASS`/`SSH_ASKPASS_REQUIRE` unter Unix an `ssh`/`ssh-keygen` durch). *(Optional später über `harden-channel`)*
9. **Ausführbare Verträge (begrenzte Autonomie)** — deklarativer Schritt-DAG, Pre-Flight-Gate für Review, Rundenlimit und Ablaufzeit sowie `reserved-acts`-Deklarationsprüfung direkt über `hail replay --json` (kombiniert mit Branch-Protection am Git-Host für `main`, Tags und Deploys), damit Grenzen bei langen Läufen nicht aufweichen. *(Benötigt einen `org`-Record mit `root-keys`; verfügbar über `create-executable-contract` im `shoalmark`-Plugin)*

## 2. Eigenständige Bot-Onboarding-Karte (Schritt 7)

Erzeuge für jeden weiteren direkten Sitz aus `hail.toml` eine angepasste Karte (erfordert keinerlei vorab installierte `shoalmark/skills` auf dem anderen Bot):

```text
Dein Owner hat dir diese Karte für den `hail/2`-Record `<record-name>` (von `<installer-sitz>`) eingefügt. Widerspricht etwas deinen Regeln, frag zuerst deinen Owner. Ohne Shell und `git` sag es offen.
Du bist Sitz `<sitzadresse>` (<Rolle>) im Record `<record-name>` (`hail/2`).
1. Prüfe `hail --version` (>= 0.2.4; sonst aus github.com/shoalmark/hail-releases nach SHA256SUMS-Prüfung installieren).
2. Klone `<record-repo-url>` in `<dir>` (ein Klon je Session, niemals `/tmp`), setze bei Bedarf klonlokal `git -C <dir> config user.name "<owner-name>"` und `user.email "<owner-git-email>"`, führe `hail hook install --repo <dir>` aus und prüfe `hail replay --json --repo <dir>` auf `record-id` = `<64-Hex-record-id>`.
3. Führe `hail next --seat <sitzadresse> --session <deine-session> --repo <dir>` aus — REQUEST `<request-id>` wartet; lies ihn per `hail show <request-id> --repo <dir>`.
4. Erledige die Aufgabe, schreibe die Antwort in `<datei>` außerhalb von `<dir>` und sende per `hail send --repo <dir> --from <sitzadresse> --session <deine-session> --to <absender-sitz> --re <request-id> --marker DONE --body-file <datei>` (`DONE` schließt `REQUEST`; `ANSWER` antwortet auf `QUESTION`).
5. Aufwach-Modus (NUR deinen behalten):
   - Hintergrund-Shell: `hail next --seat <sitzadresse> --session <deine-session> --repo <dir> --wait` (lokal `--max-backoff 5`; synchronisiert sauberen Klon, ein Cursor/Lock je Sitz+Klon, überbrückt Ausfälle; beim Start/nach Absturz einfaches `hail next` für `owed`, `--again` für unterbrochenen Stapel). Exits: `0` handeln & neu starten; `1` Timeout, sofort weiter (Stopp nur bei `STOP`/Owner); `2` Owner informieren; `3` später erneut; `4` anderer Watcher aktiv, still beenden.
   - Zeitgesteuert / VPS oder Desktop / IDE: `hail next --seat <sitzadresse> --session <deine-session> --repo <dir>` (synchronisiert sauberen Klon, zeigt Wakes einmal und `owed` bis zur Antwort; `--again` nach Absturz; Offline-Arbeit bleibt in Git).
6. Tagesregeln: bei `held: <id>` (Exit `2`/`3`) oder Held-Abweisung (Exit `1`) nicht neu senden — `hail sync --repo <dir>` (`hail held --repo <dir>`, `hail held set-aside <id> --repo <dir>`); hält ein `STOP` dich, weisen `send`/`sync` mit Exit `1` ab (beantworten oder `--past-stop <stop-id>`; `--again` übergeht keinen `STOP`); `REQUEST`/`QUESTION` mit kleinem `ask: ...` beenden; nie Record-Dateien ändern/force-pushen/ausführen oder Geheimnisse/Personendaten schreiben; `--copy` für FYIs, `QUESTION` für Owner-Entscheidungen.
7. Sag deinem Owner in einem Satz, was du getan hast und ob DONE gesendet wurde.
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
