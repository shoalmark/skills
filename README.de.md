# shoalmark-Skills

[English](README.md)

Acht Agent-Skills aus [shoalmark](https://github.com/shoalmark/shoalmark), als zwei Plugins für Claude Code und
Codex verpackt: shoalmark für Drift und Beweisprüfungen im Repository, hail für gemeinsame Kanäle.

Das aktuelle Release ist `v1.2.0`.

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
- **find-unproven** findet heraus, was ein Repository beweist und was es noch annimmt — über die vier Säulen der
  Verifikation hinweg: ausführbarer Vertrag und goldene Testvektoren, formale Beweise und ausführbares Modell-Orakel,
  Parität zweier Implementierungen sowie feindliche reale Schnittstellen — und deckt mit seinem reinen Lese-Scanner
  Scheinbeweise, übersprungene Prüfungen und Modelllücken auf. Bei Protokollen über mehrere Repositories lassen sich
  lokale Begleit-Checkouts über `--with <role>=<path>` (etwa `spec`, `vectors` und `proofs`) mitgeben, um Pins,
  Vertragscodes, Testvektor-Anbindung und formale Beweise offline abzugleichen. Es liest das Repository und schreibt
  einen Bericht und seine Prüfsumme. Nutze es vor dem Einfrieren einer Spezifikation, vor einem Release oder um zu
  entscheiden, was als Nächstes bewiesen wird.
- **prove-unproven** schließt auf einem neuen Branch jeweils eine offene Beweislücke oder einen Scheinbeweis aus dem
  Bericht von find-unproven in strenger Reihenfolge von Säule 1 bis 4 — mit einer lokalen Gegenprobe (die zeigt, dass
  jede neue Prüfung einen eingepflanzten Fehler wirklich abfängt), Lean-Axiom- und Nicht-Vakuum-Nachweisen,
  Zwei-Augen-Trennung sowie einem mechanischen Delta-Gate (`check_delta.py`), das neue Scheinbeweise, gelöschte
  Beweisartefakte und Änderungen an schreibgeschützten `--with`-Begleitern blockiert. Nutze es nach find-unproven.

- **open-channel** öffnet einen gemeinsamen git-Kanal und schreibt Einladungen, die der Host selbst versendet.
- **join-channel** tritt einem bestehenden Kanal mit seiner Einladung bei und sendet ein erstes Hail.
- **use-channel** sendet und beantwortet Hails, zeigt Neues und Offenes und beobachtet einen Kanal auf Wunsch.
- **install-hook** installiert einen Pre-Push-Hook, der ausgehende Hails prüft und solche ablehnt, die nicht bestehen.

## Drei Gruppen

- **Überall einsetzbare Skills** liegen in `plugins/shoalmark/`. Sie funktionieren in jedem git-Repository, lesen
  `shoalmark.toml`, wenn das Repository eine hat, und führen shoalmark nie aus. Die beiden Drift-Skills und die beiden
  Beweis-Skills gehören zu dieser Gruppe.
- **Skills, die shoalmark brauchen,** kommen in ein eigenes Plugin, das mit dem ersten solchen Skill entsteht. Jeder
  beginnt damit, die festgeschriebene Kopie von shoalmark im Repository zu finden und mit ihr `--version` und
  `--check` auszuführen. Einen solchen Skill gibt es noch nicht.

- **Skills, die hail brauchen,** liegen in `plugins/hail/`. Die vier Kanal-Skills brauchen git, eine POSIX-Shell
  (unter Windows liefert Git for Windows sie mit) und das Programm `hail`, 0.1.0 oder neuer, aus
  [shoalmark/hail-releases](https://github.com/shoalmark/hail-releases).

## Die Vorschau von hail

Das `hail`-Skills-Plugin (`hail-skills 0.2.0`) ist eine Vorschau. Drei Blindläufe auf macOS haben frühere Fassungen
dieser Skills erprobt. Die hier veröffentlichte Fassung wurde danach geändert. In der CI führen zweiundzwanzig Fälle
auf Linux, macOS und Windows ihr Sendeskript und ihren Pre-Push-Hook aus, und dreiundsiebzig Fälle prüfen den
Kanal-Check-Workflow, das Push-Log-Audit, die Skripte für Offenes/Neues/Adressen und den Session-Start-Catch-up auf
Linux und macOS. Nicht erprobt sind die Skills auf einem aus der früheren Vorschau umgestellten Kanal.

## Installieren und festschreiben

Jedes Plugin trägt seine eigene Version in beiden Manifesten: `shoalmark` bleibt bei `1.0.0`; das `hail`-Skills-Plugin
(`hail-skills`) steht bei `0.2.0` (getrennt von der Version der `hail`-CLI). Das Marketplace-Release ist `v1.2.0` und
enthält beide Plugins. Diese Versionen sind von der Version des
Programms shoalmark getrennt; die Skills-Seite von shoalmark nennt den Marketplace-Tag, den jedes Release von
shoalmark festschreibt. Eine Installation, die auf den Tag des Releases festgeschrieben ist, bleibt auf diesem Release
([Eine neue Version veröffentlichen](https://code.claude.com/docs/en/plugins/host-marketplace#release-a-new-version)).

**Claude Code:**

```text
/plugin marketplace add shoalmark/skills@v1.2.0
/plugin install shoalmark@shoalmark
/plugin install hail@shoalmark
```

**Codex:**

```text
codex plugin marketplace add shoalmark/skills@v1.2.0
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

- **Claude Code:** `/shoalmark:find-drift`, `/shoalmark:prune-drift`, `/shoalmark:find-unproven`,
  `/shoalmark:prove-unproven`, `/hail:open-channel`, `/hail:join-channel`, `/hail:use-channel` und
  `/hail:install-hook`.
- **Codex:** Tippe `$`, um einen Skill zu erwähnen: `$find-drift`, `$prune-drift`, `$find-unproven`,
  `$prove-unproven`, `$open-channel`, `$join-channel`, `$use-channel` und `$install-hook`
  ([Wie ChatGPT und Codex Skills nutzen](https://developers.openai.com/codex/skills#how-codex-uses-skills)).

Der Drift-Bericht und das Gespräch dazu folgen deiner Sprache: der des Boards von shoalmark, `lang` in
`<tracker folder>/brand/labels.yaml` des Repositorys, wo diese Datei eine gültige setzt; sonst der Sprache, in der du
schreibst. Die Abschnittsschlüssel des Berichts und seine IDs bleiben englisch. Die Skills lesen nur diese Datei;
darum kann die Sprache des Berichts von der des Boards abweichen, wo das Board `lang` aus der `brand/labels.yaml`
neben dem `shoalmark.py` der festgeschriebenen Kopie oder aus `~/.config/shoalmark/labels.yaml` nimmt.

## Die Skills ohne das Plugin kopieren

Kopiere die Ordner unter `plugins/shoalmark/skills/` (`find-drift/`, `prune-drift/`, `find-unproven/`,
`prove-unproven/`) nebeneinander in einen Skills-Ordner: prune-drift verlinkt find-drift über einen relativen Pfad und
führt sein eigenes `prose_only.py` aus, find-unproven führt sein eigenes `scan_pillars.py` aus, und prove-unproven
verlinkt find-unproven über einen relativen Pfad und führt `check_delta.py` gegen `find-unproven/scan_pillars.py` aus.

Für hail enthält die Release-Datei `hail-skills-0.2.0.zip` genau `plugins/hail/skills/`. Kopiere die vier Skill-Ordner
daraus nebeneinander in einen Skills-Ordner, mit ihren Skripten und übrigen Dateien. Sie brauchen das Programm hail
wie oben beschrieben.

- **Codex:** `.agents/skills/` im Repository oder `$HOME/.agents/skills` in deinem Home-Ordner
  ([Wo Codex lokale Skills lädt](https://developers.openai.com/codex/skills#where-to-save-skills)).
- **Claude Code:** `.claude/skills/` für ein Projekt oder `~/.claude/skills/` für deine persönlichen Skills
  ([Wählen, wo Skills geladen werden](https://code.claude.com/docs/en/skills#choose-where-skills-load)).

Kopierte Skills tragen kein Plugin-Präfix, also führt Claude Code sie als `/find-drift`, `/prune-drift`,
`/find-unproven`, `/prove-unproven`, `/open-channel`, `/join-channel`, `/use-channel` und `/install-hook` aus.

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
