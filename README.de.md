# shoalmark-Skills

[English](README.md)

Sieben Agent-Skills aus [shoalmark](https://github.com/shoalmark/shoalmark), als zwei Plugins für Claude Code und
Codex verpackt: shoalmark für Drift im Repository und Runsheets, hail für gemeinsame Kanäle.

Das aktuelle Release ist `v1.4.0`.

## Die Skills

- **find-drift** findet jede Stelle in einem Repository, an der ein Agent vom Kurs abkommen könnte: Regeln, die nur
  als Prosa festgehalten sind, Quellen, die einander widersprechen, und veralteter Text, der sich noch liest, als
  gälte er. Es ordnet nach Rang, was zu einer Prüfung werden kann. Es liest das Repository und schreibt einen Bericht
  und seine Prüfsumme. Nutze es vor einem Release oder bevor du Prosa ausdünnst.
- **prune-drift** entfernt schon belegte Historie aus Kommentaren und ungelesenen Docstrings in versioniertem Code,
  gestützt auf den Bericht von find-drift und einen Beweis, dass der Code gleich bleibt. Es hält zuerst fehlende
  Begründungen fest, listet Regeln auf, die zu Prüfungen werden könnten, und korrigiert veraltete oder
  widersprüchliche Prosa nur dort, wo eine Quelle, die sie ablöst, es entscheidet. Es arbeitet auf einem neuen
  Branch. Nutze es nach find-drift.
- **create-runsheet** schreibt ein Runsheet: ein zsh-Skript, das eine Person für die Schritte ausführt, die nur ihr
  zustehen, etwa einen signierten Commit, einen Merge, einen signierten Tag oder ein Release. Es prüft das Skript mit
  einem Lint und probt es auf jedem Pfad, bevor die Person es ausführt. Nutze es, wenn eine Aufgabe einen Schritt
  braucht, den nur eine Person tun darf.

- **open-channel** öffnet einen gemeinsamen git-Kanal und schreibt Einladungen, die der Host selbst versendet.
- **join-channel** tritt einem bestehenden Kanal mit seiner Einladung bei und sendet ein erstes Hail.
- **use-channel** sendet und beantwortet Hails, zeigt Neues und Offenes und beobachtet einen Kanal auf Wunsch.
- **install-hook** installiert einen Pre-Push-Hook, der ausgehende Hails prüft und solche ablehnt, die nicht bestehen.

## Drei Gruppen

- **Überall einsetzbare Skills** liegen in `plugins/shoalmark/`. Sie funktionieren in jedem git-Repository, lesen
  `shoalmark.toml`, wenn das Repository eine hat, und führen shoalmark nie aus. Die beiden Drift-Skills und
  create-runsheet gehören zu dieser Gruppe; die Runsheets von create-runsheet brauchen zsh, git, gh und ssh-keygen.
- **Skills, die shoalmark brauchen,** kommen in ein eigenes Plugin, das mit dem ersten solchen Skill entsteht. Jeder
  beginnt damit, die festgeschriebene Kopie von shoalmark im Repository zu finden und mit ihr `--version` und
  `--check` auszuführen. Einen solchen Skill gibt es noch nicht.

- **Skills, die hail brauchen,** liegen in `plugins/hail/`. Die vier Kanal-Skills brauchen git, eine POSIX-Shell
  (unter Windows liefert Git for Windows sie mit) und das Programm `hail`, 0.1.0 oder neuer, aus
  [shoalmark/hail-releases](https://github.com/shoalmark/hail-releases).

## Die Vorschau von hail

Das `hail`-Skills-Plugin (`hail-skills 0.3.1`) ist eine Vorschau. Drei Blindläufe auf macOS haben frühere Fassungen
dieser Skills erprobt. Die hier veröffentlichte Fassung wurde danach geändert. In der CI führen zweiundzwanzig Fälle
auf Linux, macOS und Windows ihr Sendeskript und ihren Pre-Push-Hook aus, fünfundsiebzig Fälle prüfen den
Kanal-Check-Workflow, das Push-Log-Audit, die Skripte für Offenes/Neues/Adressen und den Session-Start-Catch-up auf
Linux und macOS, und achtundachtzig Fälle prüfen den Watcher auf Linux und macOS. Nicht erprobt sind die Skills auf einem aus der früheren Vorschau umgestellten Kanal.

## Installieren und festschreiben

Jedes Plugin trägt seine eigene Version in beiden Manifesten: `shoalmark` steht bei `1.1.0`; das `hail`-Skills-Plugin
(`hail-skills`) steht bei `0.3.1` (getrennt von der Version der `hail`-CLI). Das Marketplace-Release ist `v1.4.0` und
enthält beide Plugins. Diese Versionen sind von der Version des
Programms shoalmark getrennt; die Skills-Seite von shoalmark nennt den Marketplace-Tag, den jedes Release von
shoalmark festschreibt. Eine Installation, die auf den Tag des Releases festgeschrieben ist, bleibt auf diesem Release
([Eine neue Version veröffentlichen](https://code.claude.com/docs/en/plugins/host-marketplace#release-a-new-version)).

**Claude Code:**

```text
/plugin marketplace add shoalmark/skills@v1.4.0
/plugin install shoalmark@shoalmark
/plugin install hail@shoalmark
```

**Codex:**

```text
codex plugin marketplace add shoalmark/skills@v1.4.0
```

Starte dann die ChatGPT-Desktop-App neu, öffne das Plugins Directory, wähle den Marketplace shoalmark und installiere
shoalmark, hail oder beide daraus
([Eine eigene kuratierte Plugin-Liste bauen](https://developers.openai.com/plugins/build/plugins#build-your-own-curated-plugin-list)).

Wenn du das Plugin aus shoalmark 0.20.2 installiert hast, heißt sein Marketplace ebenfalls shoalmark. In Claude Code
ersetzt ihn der Befehl zum Hinzufügen oben an Ort und Stelle. In Codex entferne ihn zuerst mit dem Befehl unten und
füge dann den Marketplace wie oben hinzu.

```text
codex plugin marketplace remove shoalmark
```

## Aufrufen

- **Claude Code:** `/shoalmark:find-drift`, `/shoalmark:prune-drift`, `/hail:open-channel`,
  `/hail:join-channel`, `/hail:use-channel` und `/hail:install-hook`.
- **Codex:** Tippe `$`, um einen Skill zu erwähnen: `$find-drift`, `$prune-drift`, `$open-channel`,
  `$join-channel`, `$use-channel` und `$install-hook`
  ([Wie ChatGPT und Codex Skills nutzen](https://developers.openai.com/codex/skills#how-codex-uses-skills)).

Der Drift-Bericht und das Gespräch dazu folgen deiner Sprache: der des Boards von shoalmark, `lang` in
`<tracker folder>/brand/labels.yaml` des Repositorys, wo diese Datei eine gültige setzt; sonst der Sprache, in der du
schreibst. Die Abschnittsschlüssel des Berichts und seine IDs bleiben englisch. Die Skills lesen nur diese Datei;
darum kann die Sprache des Berichts von der des Boards abweichen, wo das Board `lang` aus der `brand/labels.yaml`
neben dem `shoalmark.py` der festgeschriebenen Kopie oder aus `~/.config/shoalmark/labels.yaml` nimmt.

## Die Skills ohne das Plugin kopieren

Kopiere beide Ordner, `plugins/shoalmark/skills/find-drift/` und `plugins/shoalmark/skills/prune-drift/`,
nebeneinander in einen Skills-Ordner: prune-drift verlinkt find-drift über einen relativen Pfad und führt sein
eigenes `prose_only.py` aus. `plugins/shoalmark/skills/create-runsheet/` steht für sich, mit seinem Ordner
`scripts`.

Für hail enthält die Release-Datei `hail-skills-0.3.1.zip` genau `plugins/hail/skills/`. Kopiere die vier Skill-Ordner
daraus nebeneinander in einen Skills-Ordner, mit ihren Skripten und übrigen Dateien. Sie brauchen das Programm hail
wie oben beschrieben.

- **Codex:** `.agents/skills/` im Repository oder `$HOME/.agents/skills` in deinem Home-Ordner
  ([Wo Codex lokale Skills lädt](https://developers.openai.com/codex/skills#where-to-save-skills)).
- **Claude Code:** `.claude/skills/` für ein Projekt oder `~/.claude/skills/` für deine persönlichen Skills
  ([Wählen, wo Skills geladen werden](https://code.claude.com/docs/en/skills#choose-where-skills-load)).

Kopierte Skills tragen kein Plugin-Präfix, also führt Claude Code sie als `/find-drift`, `/prune-drift`,
`/open-channel`, `/join-channel`, `/use-channel` und `/install-hook` aus.

## Mehr

- [SECURITY.md](SECURITY.md), um eine Schwachstelle zu melden, und [CHANGELOG.md](CHANGELOG.md) für Änderungen.

## Lizenz

`Apache-2.0 OR MIT`, nach deiner Wahl: [LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT), [NOTICE](NOTICE).

## Woher diese Skills kommen

Diese Skills kommen aus shoalmark. *Eine Werkbank für deine Agenten. Deine Entscheidungen belegt.* Für eine Person,
die das Sagen hat, und ihre Agentenflotte. Sieh, wo die Arbeit steht, was auf dein Wort wartet und was die nächste
Session aufgreift. Deine Agenten halten das in deinem Repository fest; deine Entscheidungen kommen als deine eigenen
Commits hinzu, neben den Belegen für die Arbeit.

- [Warum shoalmark?](https://shoalmark.tools/de/warum-shoalmark.html)
- [In zehn Minuten eingerichtet](https://shoalmark.tools/de/setup.html)
- [Das Repository von shoalmark](https://github.com/shoalmark/shoalmark)
- [Feedback senden](https://shoalmark.tools/feedback)
