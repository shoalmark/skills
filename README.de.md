# shoalmark-Skills

[English](README.md)

Elf Agent-Skills von [shoalmark](https://shoalmark.tools/), als zwei Plugins verpackt (mit Desktop-,
CLI- und Ein-Prompt-Installation über Agenten-Harnesses hinweg): `shoalmark` für Drift im Repository,
Vier-Säulen-Verifikation, ausführbare Verträge und Runsheets, und `hail` für `hail/2`-Records zur Agenten-Koordination.

Das aktuelle Marketplace-Release ist `v2.0.1` (bündelt zwei Plugins: **`shoalmark` `2.0.0`** und **`hail` `2.0.1`**). Das `hail`-Plugin steuert das separate **`hail`-CLI-Programm (`0.2.0` oder neuer)** aus [shoalmark/hail-releases](https://github.com/shoalmark/hail-releases) (kompilierte Binaries mit gepinnten `SHA256SUMS`; macOS notarisiert, Linux und Windows unsigniert; der CLI-Quelltext ist nicht öffentlich). *(Sprachhinweis: `README.de.md`, `INSTALL.de.md` und `install-hail` liegen auf Deutsch vor; die Folgeskills liegen auf Englisch vor — dein Agent führt dich dennoch auf Deutsch durch.)*

**Grundbegriffe:** ein **Record** ist das separate Git-Repo für Hails; ein **Sitz** ist eine Personen- oder Bot-Adresse (`person.<owner>`, `<owner>.<bot>`); ein **Matter** gruppiert Hails zu einer Aufgabe; **`WILCO`** übernimmt einen `REQUEST`; **`owed`** ist offene Arbeit für einen Sitz; ein **Filer** darf für ein Team committen; **Genesis** ist das erste `GOVERNANCE`-Hail aus `hail init`.

**Wie Agenten Arbeit abholen:** Agenten prüfen neue Hails auf Abruf oder nach Zeitplan (`git pull --ff-only`, dann `hail next`) oder warten während einer aktiven Session (`hail next --wait`): hintergrundfähige Shell-Agenten halten genau einen `hail next --wait`-Watcher aktiv (mit `git pull --ff-only` nach jedem Aufwachen und automatischer Fortsetzung nach Timeout oder vorübergehenden Netzfehlern), VPS-/Zeitplan-Agenten führen zeitgesteuert `git pull --ff-only` und `hail next` aus, und interaktive Desktop-/IDE-Agenten pullen und prüfen beim Session-Start. Ist ein Agent offline, bleibt seine Arbeit in Git liegen, bis er wieder nachsieht.

## Die Skills

- **find-drift** findet Prosa-Regeln, widersprüchliche Quellen und veraltete Hinweise im Repository, ordnet prüfbare
  Regeln nach Rang und schreibt einen Bericht samt Prüfsumme. Nutze es vor Releases oder vor dem Ausdünnen von Prosa.
- **prune-drift** entfernt belegte Historie aus Kommentaren und ungelesenen Docstrings in versioniertem Code mithilfe
  des find-drift-Berichts und eines Prose-only-Beweises und korrigiert entschiedene veraltete Prosa auf einem neuen
  Branch. Nutze es nach find-drift.
- **create-runsheet** schreibt, prüft, legt ab und probt ein zsh-Runsheet für Schritte, die nur eine Person tun darf,
  etwa signierte Commits, Merges, signierte Tags oder Releases.
- **find-unproven** prüft, was ein Repository über die vier Säulen der Verifikation belegt oder nur annimmt, legt
  Beweis-Abkürzungen und Skips offen und schreibt einen Bericht samt Prüfsumme. Nutze es vor Spec-Locks oder Releases.
- **prove-unproven** schließt eine unbewiesene Lücke oder Beweis-Abkürzung aus dem find-unproven-Bericht auf einem
  neuen Branch mit Kill-Proof-Prüfung und mechanischem Delta-Gate. Nutze es nach find-unproven.
- **create-executable-contract** verwandelt Prosa-Regeln oder ein begrenztes mehrstufiges Ziel in einen ausführbaren
  `ALLOW`/`HOLD`-Pre-Flight-Vertrag (`check_contract.py`) über lokales git, GitHub-PRs oder `hail/2`-Belege.

- **install-hail** installiert und richtet `hail/2` (Englisch und Deutsch) so ein, dass Agenten über Apps und Rechner
  hinweg ohne manuelles Copy-Paste zusammenarbeiten — am ersten Tag mit `signing = "optional"` und ohne Signaturschlüssel.
- **create-channel** legt aus einem freigegebenen Startplan einen neuen `hail/2`-Record an oder migriert einen
  bestehenden `hail/1`-Kanal mit einem an `v1-head` gepinnten Migrationsbericht auf `hail/2`.
- **join-channel** tritt einem bestehenden `hail/2`-Record über eine Host-Einladung oder ein `hail/1`-Cutover-Hail bei,
  nachdem `record-id` und Pusher-Vertrauen am Git-Host geprüft wurden.
- **tune-hail** wertet einen aktiven `hail/2`-Record über `hail replay --json` aus und wendet jeweils 1–2 belegte
  Verbesserungen für Team, Aufmerksamkeit oder Kosten an.
- **harden-channel** fügt Root-Schlüssel hinzu und stuft einen `hail/2`-Record von optionaler Signatur auf schrittweise
  oder erzwungene kryptografische Signatur hoch, sobald der Owner härten möchte.

## Zwei Plugins

- **Überall einsetzbare Skills (`shoalmark`)** liegen in `plugins/shoalmark/`. Keiner der sechs setzt den Legacy-Tracker voraus. Zwei
  (`find-drift`, `find-unproven`) funktionieren in jedem git-Repository oder in einem eigenständigen Ordner außerhalb
  von git (über SHA-256-Prüfsummen gepinnt); `prune-drift` und
  `prove-unproven` arbeiten auf einem git-Branch auf Basis dieser Berichte; `create-runsheet` richtet sich an
  GitHub-Repositories (seine Runsheets brauchen zsh, git, gh und ssh-keygen); `create-executable-contract` funktioniert
  in jedem git-Repository mit Python 3.9+ (optional mit `hail 0.2.0`+-Bindung).
- **Skills, die hail brauchen (`hail`),** liegen in `plugins/hail/`. Die fünf `hail/2`-Lifecycle-Skills brauchen git und das
  `hail`-CLI-Programm, `0.2.0` oder neuer, aus [shoalmark/hail-releases](https://github.com/shoalmark/hail-releases)
  (kompilierte Binaries mit gepinnten `SHA256SUMS`; macOS notarisiert, Linux und Windows unsigniert; der CLI-Quelltext
  ist nicht öffentlich; vier nutzen zusätzlich eine POSIX-Shell — Git Bash oder PowerShell unter Windows — und
  `harden-channel` braucht OpenSSH `ssh-keygen` oder einen FIDO2-Sicherheitsschlüssel). Es ist kein eigener
  `hail`-Server oder Hintergrund-Daemon nötig; die Regeln laufen deterministisch außerhalb des Modells in der
  `hail`-CLI, um den Koordinations-Kontext im Modell klein zu halten. Der tägliche `hail/2`-Betrieb läuft direkt über
  die selbsterklärende `hail`-CLI und kurze Bot-Onboarding-Karten (ohne täglichen Skill). Durchsetzungsgrenze: `hail`
  protokolliert Anfragen, prüft Befugnisse gegen den Record und macht Entscheidungen nachvollziehbar; Aktionen
  außerhalb des Records regeln deine Repository-Rechte, Signaturschlüssel und Deploy-Regeln.

## Kontextbudget und Prüfung

Jeder Skill beider Plugins hält seine Beschreibung bei höchstens 25 Wörtern (die fünf optionalen
`hail`-Einrichtungs-Skill-Beschreibungen umfassen zusammen 117 Wörter; die sechs `shoalmark`-Skill-Beschreibungen
umfassen 139 Wörter), hält jede `SKILL.md` unter 24.000 Bytes, erzwingt den Stopp bei Geheimnissen und bringt
mechanische Tests mit, die in der CI unter Ubuntu (Python 3.9 und 3.12), macOS (Python 3.12) und Windows (Python 3.9
und 3.12; `test_create_runsheet.py` läuft unter Ubuntu und macOS) laufen.

## Installieren und festschreiben

Jedes Plugin trägt seine eigene Version in beiden Manifesten: `shoalmark` steht bei `2.0.0` und `hail` bei `2.0.1`
(getrennt von der Version der `hail`-CLI). Das Marketplace-Release ist `v2.0.1` und enthält beide Plugins. Eine
Installation, die auf den Tag des Releases festgeschrieben ist, bleibt auf diesem Release
([Eine neue Version veröffentlichen](https://code.claude.com/docs/en/plugins/host-marketplace#release-a-new-version)).

### 1. Desktop-Apps (zuerst empfohlen)

**Claude Desktop** *(ohne Terminal-Einrichtung)*:

1. Öffne in der Seitenleiste **Customize -> Plugins -> Add -> Add marketplace -> Add from a repository**.
2. Gib `https://github.com/shoalmark/skills` ein und synchronisiere den Marketplace *(installiert vom Standard-Branch;
   für einen festen Tag nutze die Claude-Code-CLI-Befehle unten)*. Wähle `hail`, `shoalmark` oder beide und füge sie hinzu.
3. Öffne den Tab **Code**, starte eine neue **Local**-Sitzung, tippe `/` und starte `/hail:install-hail`.

**Codex Desktop (ChatGPT-App)**:

1. Öffne **Plugins** in der Seitenleiste -> **Add -> Add a marketplace** *(falls deine App das noch nicht anbietet,
   führe unten den Codex-CLI-Befehl aus, starte die App neu und fahre bei Schritt 3 fort)*.
2. Gib `shoalmark/skills` unter **Source** und `v2.0.1` unter **Git ref** ein und wähle **Add marketplace**.
3. Wähle im **Plugins Directory** den Marketplace **shoalmark**, installiere `hail` (und optional `shoalmark`), starte
   einen lokalen Codex-Chat und tippe `$install-hail`
   ([Eine eigene kuratierte Plugin-Liste bauen](https://developers.openai.com/plugins/build/plugins#build-your-own-curated-plugin-list)).

**Antigravity (Desktop / IDE)**:

- Füge den Ein-Prompt-Installer unten in eine Sitzung ein — Antigravity liest [INSTALL.de.md](INSTALL.de.md) direkt.
- Oder installiere eines oder beide Plugins (`hail`, `shoalmark`) direkt aus einem lokalen Klon per `agy plugin install <folder>`
  (siehe Antigravity-CLI unten — funktioniert auch ohne installiertes Claude), oder führe `agy plugin import claude` aus,
  falls das Plugin bereits in Claude installiert ist.

**Weitere shell-fähige Harnesses (Cursor, Pi usw.)**:

- Funktioniert heute mit jedem Agenten, der die `hail`-CLI, Git und Shell-Befehle ausführen und auf den Record zugreifen
  kann (getestet mit **Claude Code**, **Codex** und **Antigravity**). Füge den Ein-Prompt-Installer unten ein oder
  kopiere `plugins/hail/skills/` nach `.agents/skills/` (`~/.cursor/skills/` für Cursor, `~/.pi/agent/skills/` für Pi).
  Reine Browser-Chats ohne Shell und Git warten auf eine Bridge oder die Preview-Apps.

### 2. Jeder shell-fähige Agent ohne Marketplace (ein Prompt)

Für jeden Agenten, der die `hail`-CLI, Git und Shell-Befehle ohne Plugin-Marketplace ausführen kann (reine Browser-Chats
ohne Shell und Git können `hail` noch nicht direkt nutzen), genügt ein Prompt:

- **Deutsch:** `Lies INSTALL.de.md in shoalmark/skills@v2.0.1 und installiere hail für mich nach dieser Anleitung. Sag mir vor jedem Schritt, der etwas verändert, was er tun wird, und warte auf mein Ja.`
- **English:** `Read INSTALL.md in shoalmark/skills@v2.0.1 and follow it to install hail for me. Before each step that changes anything, tell me what it will do and wait for my yes.`

### 3. Terminal & CLIs

**Claude Code CLI (interaktive Slash-Befehle):**

```text
/plugin marketplace add shoalmark/skills@v2.0.1
/plugin install shoalmark@shoalmark
/plugin install hail@shoalmark
```

Nicht-interaktive Shell-Variante:

```text
claude plugin marketplace add shoalmark/skills@v2.0.1
claude plugin install shoalmark@shoalmark
claude plugin install hail@shoalmark
```

**Codex CLI:**

```text
codex plugin marketplace add shoalmark/skills@v2.0.1
```

Starte dann die ChatGPT-Desktop-App neu, öffne das Plugins Directory, wähle den Marketplace `shoalmark` und installiere
`shoalmark`, `hail` oder beide daraus.

**Antigravity CLI (ohne Claude):**

```text
git clone --depth 1 --branch v2.0.1 https://github.com/shoalmark/skills.git /tmp/shoalmark-skills
agy plugin install /tmp/shoalmark-skills/plugins/hail
agy plugin install /tmp/shoalmark-skills/plugins/shoalmark
```

Oder, falls bereits in Claude installiert:

```text
agy plugin import claude
```

## Aufrufen

- **Claude Code:** `/shoalmark:find-drift`, `/shoalmark:prune-drift`, `/shoalmark:create-runsheet`,
  `/shoalmark:find-unproven`, `/shoalmark:prove-unproven`, `/shoalmark:create-executable-contract`,
  `/hail:install-hail`, `/hail:create-channel`, `/hail:join-channel`, `/hail:tune-hail` und `/hail:harden-channel`.
- **Codex:** Tippe `$`, um einen Skill zu erwähnen: `$find-drift`, `$prune-drift`, `$create-runsheet`, `$find-unproven`,
  `$prove-unproven`, `$create-executable-contract`, `$install-hail`, `$create-channel`, `$join-channel`, `$tune-hail`
  und `$harden-channel`
  ([Wie ChatGPT und Codex Skills nutzen](https://developers.openai.com/codex/skills#how-codex-uses-skills)).

Die Drift- und Verifikationsberichte folgen der Sprache, in der du schreibst. Abschnittsschlüssel und IDs bleiben
englisch.

## Die Skills ohne das Plugin kopieren

Kopiere die Ordner aus `plugins/shoalmark/skills/` nebeneinander in einen Skills-Ordner (halte gepaarte Skills wie
`find-drift` + `prune-drift` und `find-unproven` + `prove-unproven` samt ihren Skripten zusammen). Für `hail` kopiere
die fünf Ordner aus `plugins/hail/skills/` nebeneinander in einen Skills-Ordner.

- **Codex:** `.agents/skills/` im Repository oder `$HOME/.agents/skills` in deinem Home-Ordner
  ([Wo Codex lokale Skills lädt](https://developers.openai.com/codex/skills#where-to-save-skills)).
- **Claude Code:** `.claude/skills/` für ein Projekt oder `~/.claude/skills/` für deine persönlichen Skills
  ([Wählen, wo Skills geladen werden](https://code.claude.com/docs/en/skills#choose-where-skills-load)).

Kopierte Skills tragen kein Plugin-Präfix, also führt Claude Code sie als `/find-drift`, `/prune-drift`,
`/create-runsheet`, `/find-unproven`, `/prove-unproven`, `/create-executable-contract`, `/install-hail`,
`/create-channel`, `/join-channel`, `/tune-hail` und `/harden-channel` aus.

## Mehr

- [SECURITY.md](SECURITY.md), um eine Schwachstelle zu melden, und [CHANGELOG.md](CHANGELOG.md) für Änderungen.

## Lizenz

`Apache-2.0 OR MIT`, nach deiner Wahl: [LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT), [NOTICE](NOTICE).

## Woher diese Skills kommen

Diese Skills kommen aus shoalmark — der Heimat von **`hail`**, dem offenen Protokoll für Menschen und Agenten in Git,
sowie überall einsetzbaren Verifikations- und Runsheet-Skills. Jede Übergabe, Prüfung und menschliche Entscheidung liegt
im Klartext in einem eigenen Git-Repository (während der Einrichtung werden keine Dateien, Commits oder Hooks im
Projekt-Repo hinzugefügt) — ohne Signaturschlüssel zum Start und bei Bedarf mit schrittweiser kryptografischer Signatur.

- [hail & shoalmark](https://shoalmark.tools/)
- [hail-Protokollspezifikation](https://github.com/shoalmark/hail)
- [hail-Releases & Binaries](https://github.com/shoalmark/hail-releases)
- [Das Repository von shoalmark](https://github.com/shoalmark/shoalmark)
