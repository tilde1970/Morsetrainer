"""Englische Texte zu i18n.tr(): deutscher Text -> englischer Text.

Nach Dateien gegliedert. Platzhalter ({name}) und Datumsformate (%d …)
müssen erhalten bleiben; tests/test_i18n.py prüft das und dass zu jedem
markierten Text ein Eintrag existiert."""

EN = {}

# --- app.py ---
EN.update({
    "Zeichen": "Characters",
    "Farnsworth, effektiv": "Farnsworth, effective",
    "Koch-Tempo {wpm}/{effective}": "Koch speed {wpm}/{effective}",
    "Schwache Zeichen bevorzugen (ab dem nächsten Durchgang)": "Favour weak characters (from the next run)",
    "Tonhöhe und Tempo leicht variieren (gegen Gewöhnung an einen Klang)":
        "Vary pitch and speed slightly (so you don't get used to one sound)",
    "wirkt nach Neustart des Programms": "takes effect after restarting the program",
    "Daten": "Data",
    "Einstellungen … ({key})": "Settings … ({key})",
    "Strg": "Ctrl",
    "Umschalt": "Shift",
    "Üben": "Practice",
    "{n} Minuten": "{n} minutes",
    "Jetzt neu starten": "Restart now",
    "Station": "Station",
    "Wiedereinsteiger: Tagesübung steigt schneller auf (drei Lektionen bei 95 %)":
        "Returning to CW: the daily practice moves up faster (three lessons at 95 %)",
    "Wiedereinsteiger": "returning to CW",
    "Neu hier? Los geht es mit ▶ Tagesübung.": "New here? Start with ▶ Daily practice.",
    "Tagesübung ab Lektion": "Daily practice from lesson",
    "Setzen": "Set",
    "Sterne und Verlauf bleiben; 42 = nach Koch": "Stars and history stay; 42 = after Koch",
    "Nicht während einer Übung. Danach noch einmal versuchen.": "Not during an exercise. Try again afterwards.",
    "Die Tagesübung beginnt schon mit Lektion {lesson}.": "The daily practice already starts with lesson {lesson}.",
    "Die Tagesübung beginnt jetzt mit Lektion {lesson}.": "The daily practice now starts with lesson {lesson}.",
    "Wiedereinsteiger: {known} von {total} Zeichen wiedererlangt": "Returning: {known} of {total} characters regained",
    "Locator": "Locator",
    "Maidenhead, z. B. JO41: bestimmt, woher die erzeugten Stationen kommen":
        "Maidenhead, e.g. JO41: decides where the generated stations come from",
    "Locator gilt: die erzeugten Stationen kommen aus deiner Weltgegend":
        "Locator in use: the generated stations come from your part of the world",
    "Kein gültiger Locator (4 oder 6 Zeichen, z. B. JO41); es zählt das Land des Rufzeichens":
        "Not a valid locator (4 or 6 characters, e.g. JO41); the country of the call sign is used",
    "Sprache / Language": "Sprache / Language",  # zweisprachig, damit man zurückfindet
    "Barrierefreiheit": "Accessibility",
    "Schriftgröße": "Font size",
    "Schriftgröße {percent} %.": "Font size {percent} %.",
    "Schriftgröße {percent} %, größte Stufe.": "Font size {percent} %, largest step.",
    "Schriftgröße {percent} %, kleinste Stufe.": "Font size {percent} %, smallest step.",
    "Rückmeldung ansagen (F9)": "Announce feedback (F9)",
    # Sprachansage (widgets/announcer.py), gesprochen mit der Stimme der Oberflächensprache
    "Knopf": "button",
    "Antwort": "Answer",
    "MP3 gespeichert, {minutes:.0f} Minuten.": "MP3 saved, {minutes:.0f} minutes.",
    "{done} von {total}": "{done} of {total}",
    "{wpm} WPM, effektiv {effective}": "{wpm} WPM, effective {effective}",
    "1 Stern": "1 star",
    "{n} von {total} Tagen geübt": "practised on {n} of {total} days",
    "heute noch offen": "today still open",
    "Diese Woche": "This week",
    "Diese Woche: {days}; {goal}": "This week: {days}; {goal}",
    "{n} Sterne": "{n} stars",
    "Rauschabstand": "signal to noise",
    "plus": "plus",
    "minus": "minus",
    "Komma": "comma",
    "Drucken: {seal}": "Print: {seal}",
    "{seal}. {condition}. Erreicht am {date}": "{seal}. {condition}. Achieved on {date}",
    "Mit Tab: Drucken, Rufzeichen und Name auf dem Diplom. Escape schließt.":
        "With Tab: print, callsign and name on the award. Escape closes.",
    "Diplom im Browser geöffnet.": "Award opened in the browser.",
    " auf ": " to ",
    " und ": " and ",
    "etwa ": "about ",
    " plus minus ": " plus minus ",
    "richtig": "right",
    "falsch": "wrong",
    " Stern ": " star ",
    " Prozent": " percent",
    "mindestens": "at least",
    "höchstens": "at most",
    "{count} von {total} Sternen: {names}": "{count} of {total} stars: {names}",
    "Heute noch kein Stern": "No star yet today",
    "Wochenziel erreicht: {stars} Sterne": "Weekly goal reached: {stars} stars",
    "1 Stern diese Woche, Ziel {goal}": "1 star this week, goal {goal}",
    "{stars} Sterne diese Woche, Ziel {goal}": "{stars} stars this week, goal {goal}",
    "Besser geworden: ": "Improved: ",
    "Neues Siegel: ": "New seal: ",
    "Neue Siegel: ": "New seals: ",
    "Enter: Fertig.": "Enter: Done.",
    "Mit Tab: {label}.": "With Tab: {label}.",
    "Gruppen bei {wpm} WPM von {before} auf {now} Prozent beim ersten Versuch":
        "Groups at {wpm} WPM from {before} to {now} percent at the first attempt",
    "{char} kommt schneller, von {before} auf {now} Sekunden": "{char} comes faster, from {before} to {now} seconds",
    "{correct} von {total} Gruppen richtig, {percent} Prozent der Zeichen.":
        "{correct} of {total} groups right, {percent} percent of the characters.",
    "Tonhöhe ±": "Pitch ±",
    "Tonhöhe": "Pitch",
    "Tempo": "Speed",
    "Schalter": "check box",
    "Optionsfeld": "option",
    "Auswahl": "list",
    "Zahlenfeld": "number field",
    "Eingabefeld": "text field",
    "Regler": "slider",
    "Textfeld": "text area",
    "Reiter": "tab",
    "nicht verfügbar": "not available",
    "an": "on",
    "ausgewählt": "selected",
    "nicht ausgewählt": "not selected",
    "leer": "empty",
    "Pfeiltasten wählen eine Zeile": "arrow keys choose a row",
    "{n} Zeilen, ": "{n} rows, ",
    "Zeilen {first} bis {last} von {total}, weitere mit Pfeil abwärts":
        "Rows {first} to {last} of {total}, more with arrow down",
    "Zeichen nach Fehlerquote sortiert": "Characters sorted by error rate",
    "und {n} weitere": "and {n} more",
    ", Pfeil links und rechts zeigen weitere Spalten": ", left and right arrow show more columns",
    "bei hohem Kontrast ausgeblendet": "hidden with high contrast",
    "bei sehr großer Schrift oder wenig Platz ausgeblendet": "hidden at very large text or little space",
    "Dunkles Design": "Dark theme",
    "gilt vor „Dunkles Design“": "takes precedence over “Dark theme”",
    "bei hohem Kontrast ohne Wirkung": "no effect with high contrast",
    "gedämpft und augenschonend; für starke Kontraste „Hoher Kontrast“": "muted and easy on the eyes; for strong contrast use “High contrast”",
    "Bei hohem Kontrast ohne Wirkung": "No effect with high contrast",
    "Wirkt nach Neustart": "Takes effect after restart",
    "Hören. Verstehen. Funken.": "Listen. Understand. Operate.",
    "Kopfband mit Morsemotiv zeigen": "Show header banner with Morse motif",
    "Ansage an.": "Announcements on.",
    "Ansage aus.": "Announcements off.",
    "Insgesamt {correct} von {total} Zeichen richtig, {percent} Prozent": "Overall {correct} of {total} characters right, {percent} percent",
    "einmal": "once",
    "keine": "none",
    "in Sekunden": "in seconds",
    "{count} mal": "{count} times",
    "Noch keine Durchgänge": "No runs yet",
    "Häufigste Verwechslungen: ": "Most frequent confusions: ",
    "{sent} als {typed} getippt, {times}": "{sent} typed as {typed}, {times}",
    "Heute in der Lernkartei fällig: ": "Due in the review box today: ",
    "In der Lernkartei ist heute nichts fällig": "Nothing is due in the review box today",
    "F11 liest die Übersicht vor.": "F11 reads the overview.",
    "Reiter {name}.": "Tab {name}.",
    "nichts": "nothing",
    "Richtig.": "Right.",
    "Falsch. Richtig wäre: {value}.": "Wrong. It should be: {value}.",
    "{correct} von {total} richtig.": "{correct} of {total} right.",
    "Richtig wäre:": "It should be:",
    "Durchgang beendet. {correct} von {total} Zeichen richtig.": "Run finished. {correct} of {total} characters right.",
    "Ausgewertet. {percent} Prozent der Zeichen richtig.": "Evaluated. {percent} percent of the characters right.",
    "Ausgewertet.": "Evaluated.",
    "QSO zu Ende. Beantworte die Fragen; Tab springt in die Felder, F8 prüft.": "QSO over. Answer the questions; Tab moves into the fields, F8 checks.",
    "QSO zu Ende.": "QSO over.",
    "{n} Fragen.": "{n} questions.",
    "{n} Felder im Log.": "{n} fields in the log.",
    "Erstes Feld: {field}": "First field: {field}",
    "Tab: nächstes Feld, F8 prüft.": "Tab: next field, F8 checks.",
    "QSO zu Ende. Trag ins Log ein, was du gehört hast; Tab springt in die Felder, F8 prüft.": "QSO over. Log what you heard; Tab moves into the fields, F8 checks.",
    "Contest beendet. {correct} von {total} QSOs richtig geloggt.": "Contest finished. {correct} of {total} QSOs logged correctly.",
    "nicht im Log": "not in log",
    "Nicht im Log. Keine Station hat dir einen Austausch gegeben.": "Not in log. No station gave you an exchange.",
    "Busted. Richtig: {call}.": "Busted. Correct: {call}.",
    "Austausch falsch. Richtig: {exchange}.": "Wrong exchange. Correct: {exchange}.",
    "Zu langsam. Es war {char}.": "Too slow. It was {char}.",
    "Angehalten: {n} Zeichen ohne Eingabe. Diese zählen nicht. Hörst du den Ton? Sonst Lautstärke und "
    "Ausgabegerät prüfen (Hilfe F1, „Kein Ton?“). Mit F5 geht es weiter.":
        "Stopped: {n} characters without input. They do not count. Can you hear the tone? If not, check the "
        "volume and output device (Help F1, “No sound?”). Press F5 to continue.",
    "Erst nach Wiederholung: {char}.": "Only after repeating: {char}.",
    "Falsch. {char}, nicht {typed}.": "Wrong. {char}, not {typed}.",
    "Lösung: {text}. Gewusst? J oder N.": "Solution: {text}. Did you know it? J or N.",
    "Richtig, aber zu langsam.": "Right, but too slow.",
    "Falsch. Gesendet: {sent}. Getippt: {typed}.": "Wrong. Sent: {sent}. Typed: {typed}.",
    "Falsch. Hör noch einmal hin.": "Wrong. Listen again.",
    "Hoher Kontrast (Schwarz, Weiß, Gelb)": "High contrast (black, white, yellow)",
    "F11 liest vor, wo du bist": "F11 reads out where you are",
    "Strg+Plus größer, Strg+Minus kleiner, Strg+0 normal": "Ctrl+Plus larger, Ctrl+Minus smaller, Ctrl+0 normal",
    "Sichern …": "Back up …",
    "Einlesen …": "Restore …",
    "Datenordner öffnen": "Open data folder",
    "Zuletzt abgeglichen: {when}.": "Last synced: {when}.",
    "Noch nicht abgeglichen.": "Not synced yet.",
    "Stattdessen den Stand im Ordner beim Beenden mit dem Stand dieses Geräts ersetzen? Der Stand aus dem Ordner wird "
    "vorher im Datenordner gesichert.":
        "Instead, replace the data in the folder with this device's data on exit? The data from the folder is backed up "
        "in the data folder first.",
    "Die Einrichtung des Abgleichs war beschädigt, der Abgleich ist ausgeschaltet. Richte ihn unter „Einstellungen → "
    "Daten“ neu ein.":
        "The sync setup was damaged, syncing is off. Set it up again under “Settings → Data”.",
    "Im Abgleichordner liegt kein Stand mehr, obwohl dieses Gerät schon abgeglichen hat. Ist der Ordner noch nicht "
    "fertig übertragen, antworte mit Abbrechen.\n\nDen Stand beim Beenden neu anlegen?":
        "The sync folder no longer holds any data although this device has synced before. If the folder has not "
        "finished transferring, answer Cancel.\n\nCreate the data anew on exit?",
    "Neu anlegen": "Create anew",
    "Im Abgleichordner liegt ein neuerer Stand vom {when} von {device}.\n\nÜbernehmen? Bei Abbrechen wird in dieser "
    "Sitzung nichts in den Ordner geschrieben.":
        "The sync folder holds newer data from {when} written by {device}.\n\nTake it over? If you cancel, nothing "
        "is written to the folder in this session.",
    "Der Stand dieses Geräts und der im Abgleichordner passen nicht zueinander: Es wurde unabhängig voneinander geübt, "
    "oder die Daten wurden hier oder dort ersetzt. Der Stand im Ordner ist vom {when} von {device}. Zusammenführen "
    "lassen sich beide nicht.\n\nDen Stand aus dem Ordner übernehmen? Der Stand dieses Geräts wird vorher im "
    "Datenordner gesichert.":
        "This device's data and the data in the sync folder do not match: they were practised on independently, or "
        "data was replaced here or there. The data in the folder is from {when}, written by {device}. The two cannot "
        "be merged.\n\nTake over the data from the folder? This device's data is backed up in the data folder first.",
    "Das Programm startet jetzt neu.": "The program now restarts.",
    "Das Programm beendet sich jetzt; bitte neu starten.": "The program now closes; please start it again.",
    "Die Daten wurden ersetzt, danach ist ein Fehler aufgetreten:\n{error}\n\nDer bisherige Stand liegt im "
    "Datenordner {folder}.":
        "The data was replaced, then an error occurred:\n{error}\n\nThe previous data is in the data folder {folder}.",
    "Stand übernommen.": "Data taken over.",
    "Noch nicht abgeglichen: Es ist ein weiteres Morsetrainer-Fenster geöffnet, das zuletzt geschlossene schreibt. "
    "Läuft keines mehr, lösche den Ordner „.fenster“ im Datenordner {folder}.":
        "Not synced yet: another Morsetrainer window is open, and the last one to close writes. If none is running, "
        "delete the folder “.fenster” in the data folder {folder}.",
    "Dein Stand wurde nicht in den Abgleichordner geschrieben: Der Stand dort passt nicht zu diesem Gerät, fehlt oder "
    "ist nicht lesbar. Beim nächsten Start kannst du wählen. Auf diesem Gerät ist deiner gespeichert.":
        "Your data was not written to the sync folder: the data there does not match this device, is missing or cannot "
        "be read. You can choose at the next start. Yours is saved on this device.",
    "Abgleich": "Sync",
    "Abgleichordner …": "Sync folder …",
    "Abgleich beenden": "Stop syncing",
    "Beim Abgleich auch die Einstellungen übernehmen": "Take over settings too when syncing",
    "Abgleich über {folder}": "Syncing via {folder}",
    "Üben auf mehreren Geräten, z. B. über einen Nextcloud-Ordner":
        "Practise on several devices, e.g. via a Nextcloud folder",
    "Abgleich beendet. Die Dateien im Ordner bleiben liegen.": "Syncing stopped. The files in the folder are kept.",
    "Abgleichordner wählen": "Choose sync folder",
    "Ordnernamen eingeben. Enter: wählen. Escape: abbrechen.": "Enter a folder name. Enter: choose. Escape: cancel.",
    "Der Abgleichordner darf nicht im Datenordner liegen.": "The sync folder must not be inside the data folder.",
    "Abgleich eingerichtet. Beim Beenden schreibt der Morsetrainer deinen Stand in diesen Ordner.":
        "Syncing is set up. On exit, Morsetrainer writes your data to this folder.",
    "Im Ordner liegt ein Stand vom {when} von {device}.\n\nDiesen Stand übernehmen? Er ersetzt die Übungsdaten auf "
    "diesem Gerät; der bisherige Stand wird vorher im Datenordner gesichert.":
        "The folder holds data from {when} written by {device}.\n\nTake it over? It replaces the practice data on "
        "this device; the current data is backed up in the data folder first.",
    "Stand übernehmen": "Take over data",
    "Ordner ersetzen": "Replace folder data",
    "Der Abgleich ist gescheitert:\n{error}": "Syncing failed:\n{error}",
    "Die Datei {name} im Ordner {folder} lässt sich nicht lesen. Ist sie noch nicht fertig übertragen, starte den "
    "Morsetrainer später neu. Ist sie beschädigt, benenne sie um; sie wird nicht überschrieben.":
        "The file {name} in the folder {folder} cannot be read. If it has not finished transferring, restart "
        "Morsetrainer later. If it is damaged, rename it; it will not be overwritten.",
    "Im Abgleichordner liegen weitere Stände, etwa Konfliktkopien:\n{names}\n\nSie werden nicht gelesen. Brauchst "
    "du einen davon, lies ihn unter „Einstellungen → Daten → Einlesen …“ ein.":
        "The sync folder holds further data files, such as conflicted copies:\n{names}\n\nThey are not read. If you "
        "need one of them, load it under “Settings → Data → Restore …”.",
    "Der Abgleichordner {folder} ist nicht erreichbar.": "The sync folder {folder} cannot be reached.",
    "Der Stand im Abgleichordner stammt von einer neueren Programmfassung. Bitte aktualisiere den Morsetrainer. Bis "
    "dahin wird nichts in den Ordner geschrieben.":
        "The data in the sync folder comes from a newer program version. Please update Morsetrainer. Until then "
        "nothing is written to the folder.",
    "Es ist noch ein anderes Morsetrainer-Fenster geöffnet. Bitte alle Fenster schließen und neu starten.":
        "Another Morsetrainer window is still open. Please close all windows and start again.",
    "Dein Stand ließ sich nicht in den Abgleichordner schreiben:\n{error}\n\nAuf diesem Gerät ist er gespeichert.":
        "Your data could not be written to the sync folder:\n{error}\n\nIt is saved on this device.",
    "Datenordner": "Data folder",
    "Der Datenordner lässt sich nicht öffnen ({error}). Er liegt hier:\n{folder}":
        "The data folder cannot be opened ({error}). It is here:\n{folder}",
    "Datenordner wird geöffnet.": "Opening data folder.",
    "Sichern und Einlesen: alle Einstellungen und Statistiken, z. B. für einen neuen Rechner":
        "Back up and restore: all settings and statistics, e.g. for a new computer",
    "Daten sichern": "Back up data",
    "Daten von neuerer Version": "Data from a newer version",
    "Automatisch sichern (wöchentlich, beim Beenden)": "Back up automatically (weekly, on exit)",
    "Automatische Sicherung gescheitert": "Automatic backup failed",
    "Die automatische Sicherung beim letzten Beenden ist nicht gelungen: {error}. Bitte "
    "prüfe den Platz im Datenordner oder sichere von Hand: Einstellungen, Daten, Sichern.":
        "The automatic backup at the last exit did not work: {error}. Please check the free space in "
        "the data folder or back up by hand: Settings, Data, Back up.",
    "Die Sicherung stammt von einer neueren Programmfassung; bitte erst das Programm aktualisieren.":
        "The backup comes from a newer version of the program; please update the program first.",
    "Daten nicht aktualisiert": "Data not updated",
    "Daten beiseitegelegt": "Data set aside",
    "Daten nicht verfügbar": "Data not available",
    "Es ist noch ein anderes Morsetrainer-Fenster geöffnet. Bitte zuerst alle anderen Fenster "
    "schließen: Sie würden sonst in die eingelesenen Daten schreiben. Läuft keines mehr, lösche den "
    "Ordner „.fenster“ im Datenordner {folder}.":
        "Another Morsetrainer window is still open. Please close all other windows first: they would "
        "otherwise write into the imported data. If none is running any more, delete the folder “.fenster” "
        "in the data folder {folder}.",
    "Uhr geht vor": "Clock is ahead",
    "Die letzte gespeicherte Übung beginnt am {date}, also in der Zukunft. Entweder geht die "
    "Uhr dieses Rechners falsch oder ging es bei einer früheren Übung. Bitte stelle die Uhr "
    "richtig. Tagesziel, Wochenstreifen und Diplome rechnen mit dem Datum der Übung.":
        "The last saved practice starts on {date}, which is in the future. Either this computer's "
        "clock is wrong or it was wrong during an earlier practice. Please set the clock correctly. "
        "Daily goal, week strip and diplomas use the date of the practice.",
    "Die Datei mit deinen Daten lässt sich nicht öffnen (gesperrt, schreibgeschützt oder "
    "vom Virenscanner blockiert). Neue Ergebnisse werden nicht gespeichert, Statistik, Diplome "
    "und Tagesübung bleiben leer; die Daten selbst bleiben unverändert. Bitte schließe andere "
    "Morsetrainer-Fenster oder prüfe den Datenordner und starte neu.":
        "The file with your data cannot be opened (locked, read-only or blocked by a virus scanner). "
        "New results are not saved; statistics, diplomas and the daily practice stay empty; the data "
        "itself stays unchanged. Please close other Morsetrainer windows or check the data folder and "
        "restart.",
    "Die Daten stammen von einer neueren Version. Neue Ergebnisse werden nicht gespeichert, "
    "Statistik, Diplome und Tagesübung bleiben leer. Bitte den Morsetrainer aktualisieren: "
    "Hilfe, F1.":
        "The data comes from a newer version. New results are not saved; statistics, diplomas and the "
        "daily practice stay empty. Please update Morsetrainer: Help, F1.",
    "Die Daten ließen sich nicht auf diese Version aktualisieren. Neue Ergebnisse werden nicht "
    "gespeichert, die Daten bleiben unverändert. Bitte den Morsetrainer aktualisieren: Hilfe, F1.":
        "The data could not be updated to this version. New results are not saved; the data stays "
        "unchanged. Please update Morsetrainer: Help, F1.",
    "Die Datei mit deinen Daten war beschädigt und wurde beiseitegelegt. Statistik, Diplome und "
    "Tagesübung beginnen leer. Ältere Sicherungen bleiben im Ordner auto-sicherung erhalten. Wie du "
    "sie zurückholst, steht in der Anleitung unter Hilfe, F1.":
        "The file with your data was damaged and has been set aside. Statistics, diplomas and the daily "
        "practice start empty. Older backups are kept in the auto-sicherung folder. How to get them back "
        "is in the manual under Help, F1.",
    "Morsetrainer-Sicherung-{date}.zip": "Morsetrainer-backup-{date}.zip",
    "Die Sicherung konnte nicht geschrieben werden:\n{error}": "The backup could not be written:\n{error}",
    "{count} Dateien gesichert in\n{path}\n\nAuf dem neuen Rechner unter „Einstellungen → Daten → "
    "Einlesen …“ wieder einlesen.":
        "{count} files backed up to\n{path}\n\nOn the new computer, restore them under “Settings → Data → "
        "Restore …”.",
    "Daten einlesen": "Restore data",
    "Bitte zuerst die laufende Übung beenden.": "Please finish the running exercise first.",
    "Alle Dateien": "All files",
    "Das ist keine Sicherung des Morsetrainers.": "This is not a Morse trainer backup.",
    "Sicherung vom {created} (Version {version}) einlesen?\n\nAlle bisherigen Einstellungen und "
    "Statistiken auf diesem Rechner werden ersetzt; der bisherige Stand wird vorher als Datei "
    "vor-import-….zip im Datenordner {folder} gesichert. Danach beendet sich das Programm, bitte neu "
    "starten.":
        "Restore the backup from {created} (version {version})?\n\nAll current settings and statistics on "
        "this computer will be replaced; the current state is first backed up as the file vor-import-….zip "
        "in the data folder {folder}. The program then quits, please start it again.",
    "Einlesen fehlgeschlagen:\n{error}": "Restore failed:\n{error}",
    "Daten eingelesen. Das Programm beendet sich jetzt; beim nächsten Start gelten die eingelesenen "
    "Einstellungen.":
        "Data restored. The program quits now; the restored settings apply from the next start.",
    "{wpm} WPM ≈ {cpm} ZpM": "{wpm} WPM ≈ {cpm} CPM",
    "WPM ≈ {cpm} ZpM": "WPM ≈ {cpm} CPM",
    "{wpm} (nicht bei einzelnen Zeichen)": "{wpm} (not for single characters)",
    "▾ Weitere Optionen": "▾ More options",
    "▸ Weitere Optionen": "▸ More options",
    "Farnsworth {wpm}": "Farnsworth {wpm}",
    "schwache bevorzugt": "favour weak characters",
    "variiert": "varied",
    "Koch-Lektion": "Koch lesson",
    "▶ anhören": "▶ listen",
    "(eigene Zeichen)": "(own characters)",
    "↩ Lektion {lesson}": "↩ Lesson {lesson}",
    "neu: {char}": "new: {char}",
    "Abschnitt {name}.": "Section {name}.",
    "Sprungzeile.": "Jump row.",
    "Nach oben zur Sprungzeile": "Back to the jump row",
    "Betriebszeichen": "Prosigns",
    "Lektion 42 einstellen": "Set lesson 42",
    "Lektion {lesson} eingestellt, neu: {char}.": "Lesson {lesson} set, new: {char}.",
    ("Ohne die Betriebszeichen gibt es in der Tagesübung noch kein Kopfhör-QSO. Mit „Lektion 42 einstellen“ geht es los."):
        "Without the operating signals there is no listening QSO in the daily practice yet. “Set lesson 42” gets you started.",
    ("Für QSOs fehlen noch die Betriebszeichen AR, KN, SK und BK. Sie kommen in den "
     "Lektionen 42 bis 45 dazu; du kannst sie jetzt oder später oben bei der Lektion einstellen."):
        ("For QSOs you still need the prosigns AR, KN, SK and BK. Lessons 42 to 45 add them; "
         "you can set them now or later at the top next to the lesson."),
    "Tonausgabe": "Audio output",
    "Nächste Koch-Lektion": "Next Koch lesson",
    "Lektion {lesson} geschafft: {correct} von {total} Zeichen richtig ({share:.0%}).":
        "Lesson {lesson} passed: {correct} of {total} characters correct ({share:.0%}).",
    "Mit Lektion {next} weitermachen? Neu dazu kommt „{char}“.":
        "Continue with lesson {next}? New character: “{char}”.",
    "Du kennst jetzt alle Zeichen. Mit der Abschlusslektion {next} weitermachen? Dort ist kein Zeichen mehr "
    "neu, alle kommen gleichmäßig (schwache weiter öfter). Die Betriebszeichen AR, KN, SK und BK kannst du "
    "danach in den Lektionen {first}–{last} dazunehmen.":
        "You now know all characters. Continue with the final lesson {next}? No character is new there, all "
        "come evenly (weak ones still more often). You can add the prosigns AR, KN, SK and BK afterwards in "
        "lessons {first}–{last}.",
    "Auswertungen": "Insights",
    "verwechselt": "mixed up",
    "Erstes Drittel": "First third",
    "Mittleres Drittel": "Middle third",
    "Letztes Drittel": "Last third",
    "Zum Ende lässt es nach: kürzere Durchgänge oder eine Pause in der Mitte könnten sich lohnen.": "You fade towards the end: shorter runs or a break in the middle might pay off.",
    "früher": "earlier",
    "seltener": "less often",
    "Woche ab {day}": "Week from {day}",
    "häufiger": "more often",
    "unverändert": "unchanged",
    "Rückstand beim Mitschreiben": "Lag when copying",
    "Noch keine Messung: übe im Reiter Am Stück.": "No measurement yet: practise in the Non-stop tab.",
    "Achtung: Ein anderes Programm hat den Fokus, deine Eingaben kommen im Morsetrainer nicht an.": "Attention: Another program has the focus; your input does not reach Morsetrainer.",
    "Angehalten: Ein anderes Programm hatte den Fokus, deine Eingaben kamen dort an, nicht im Morsetrainer. Zum Weitermachen den Durchgang neu starten.": "Stopped: Another program had the focus, so your input went there, not to Morsetrainer. To carry on, start the run again.",
    "Fehlerarten je Woche (letzte {weeks} Wochen)": "Error types per week (last {weeks} weeks)",
    "Noch keine Fehler in den letzten Wochen.": "No errors in the last weeks yet.",
    "Ermüdung im Durchgang": "Fatigue within a run",
    "Verwechslungspaare im Verlauf": "Confusion pairs over time",
    "Noch keine Verwechslungen zum Vergleichen.": "No confusions to compare yet.",
    "letzte {days} Tage": "last {days} days",
    "Fehlerrate je Woche (letzte {weeks} Wochen)": "Error rate per week (last {weeks} weeks)",
    "Weniger ist besser. Die Rate hängt auch von Tempo, Zeichensatz und Übungsart ab; die erste Woche ist oft unvollständig. Rückstand, Fehlerarten, Ermüdung, Verwechslungspaare und wackelige Zeichen stehen in den Einzelheiten.": "Less is better. The rate also depends on tempo, character set and type of exercise; the first week is often incomplete. Lag, error types, fatigue, confusion pairs and shaky characters are in the details.",
    "Einzelheiten …": "Details …",
    "Einzelheiten zu den Auswertungen öffnen": "Open the details of the insights",
    "Auswertungen – Einzelheiten": "Insights – details",
    "Einzelheiten zu den Auswertungen. F11 liest sie vor, Escape schließt.": "Details of the insights. F11 reads them aloud, Escape closes.",
    "(unvollständig)": "(incomplete)",
    "{n} Fehler": "{n} errors",
    "{rate} Fehler je 100 Zeichen ({n} Fehler bei {chars} Zeichen)": "{rate} errors per 100 characters ({n} errors in {chars} characters)",
    "{label}: {n} Zeichen": "{label}: {n} characters",
    "{n} Fehler (zu wenige für eine Aufteilung)": "{n} errors (too few to break down)",
    "{n}-mal verwechselt, für den Vergleich zu wenig Daten": "mixed up {n} times, too little data to compare",
    "nicht erkannt": "not recognised",
    "neu dabei, zuletzt {recent} %": "new, lately {recent} %",
    "neu dabei, {n}-mal verwechselt": "new, mixed up {n} times",
    "{rate} Fehler je 100 Zeichen, davon {shares} ({n} Fehler)": "{rate} errors per 100 characters, of which {shares} ({n} errors)",
    "früher {before} % ({k_before} von {n_before}), zuletzt {recent} % ({k_recent} von {n_recent})": "earlier {before} % ({k_before} of {n_before}), lately {recent} % ({k_recent} of {n_recent})",
    "Die Auswertungen füllen sich mit dem Üben; was noch fehlt, steht jeweils dabei.": "The insights fill up as you practise; what is still missing is stated in each one.",
    "Noch zu wenige lange Durchgänge (ab {n} Durchgängen in einem Modus mit je mindestens {chars} Zeichen).": "Not enough long runs yet (from {n} runs of at least {chars} characters each in one mode).",
    "Übung mit {chars}, Gewichtung an.": "Practice with {chars}, weighting on.",
    "Übung mit {chars}, dazu {filler} zum Auseinanderhalten, Gewichtung an.": "Practice with {chars}, plus {filler} to tell them apart, weighting on.",
    "kein sicherer Unterschied": "no reliable difference",
    "Nicht auswertbar, Einzelheiten im Fehlerprotokoll.": "Cannot be evaluated, details in the error log.",
    "(läuft noch)": "(still running)",
    "Diese Zeichen gezielt üben: {chars}": "Practise these characters: {chars}",
    "Nicht erkannte Zeichen gezielt üben: {chars}": "Practise unrecognised characters: {chars}",
    "Noch zu wenige nicht erkannte Zeichen zum gezielten Üben.": "Not enough unrecognised characters to practise yet.",
    "{sent} als {typed} getippt": "{sent} typed as {typed}",
    "Wieder wackelig": "Shaky again",
    "Zeichen, die in der Lernkartei schon in Fach 3 oder höher lagen und um mindestens zwei Fächer zurückgestuft wurden, und zwar an mindestens zwei verschiedenen Tagen nicht sicher waren (ein einzelner schlechter Tag kann Zufall sein). Sie sind keine Anfänger-Fehler, sondern Zeichen, die einmal saßen; ein paar Wiederholungen bringen sie meist zurück. Ein Rückfall um nur ein Fach zählt nicht, er ist normal.": "Characters that were already in box 3 or higher of the review box and were moved back by at least two boxes, and were not secure on at least two different days (a single bad day can be chance). They are not beginner errors but characters that once sat; a few repetitions usually bring them back. A fall of just one box does not count, it is normal.",
    "Kein Zeichen ist aus Fach 3 oder höher um zwei Fächer zurückgefallen.": "No character has fallen back two boxes from box 3 or higher.",
    "nicht erkannt vor allem: {chars}": "not recognised mostly: {chars}",
    "{char} (Fach {best} → {box})": "{char} (box {best} → {box})",
    "Wieder wackelig: ": "Shaky again: ",
    "Auswertungen vorlesen": "Read the insights aloud",
    "Wie oft du ein Zeichen für ein anderes getippt hast. „6 als B getippt“ mit „zuletzt 14 %“ heißt: Von 100 gesendeten 6 hast du 14-mal B getippt. In Klammern steht, wie oft das war und von wie vielen. „Zuletzt“ sind die letzten {days} Tage, „früher“ die Zeit davor (bis {total} Tage zurück). Seltener ist besser. Ein Unterschied zählt erst, wenn er sich vom Zufall abhebt; sonst steht „kein sicherer Unterschied“. Andere Fehler (nichts getippt, vertauscht) zählen hier nicht, sie zeigt „Zeichen im Verlauf“. Ein Tempowechsel dazwischen verfälscht den Vergleich, und ein Zeichen, das gerade neu geübt wird, sieht kurz schlechter aus. Zeichen, die früher nicht vorkamen, sind „neu dabei“.": "How often you typed one character for another. “6 typed as B” with “lately 14 %” means: of 100 sent 6s, you typed B 14 times. In brackets: how many times that was and out of how many. “Lately” is the last {days} days, “earlier” the time before (up to {total} days back). Less often is better. A difference only counts once it stands out from chance; otherwise it says “no reliable difference”. Other errors (nothing typed, swapped) do not count here; “Characters over time” shows them. A change of tempo in between distorts the comparison, and a character you have just started practising looks worse for a while. Characters that did not occur earlier are “new”.",
    "Noch keine Auswertungen.": "No insights yet.",
    "{char} von Fach {best} auf {box}": "{char} from box {best} to {box}",
    "weniger Fehler": "fewer errors",
    "mehr Fehler": "more errors",
    "Rückstand am Stück (Median der Durchgänge): {parts}.": "Lag in Non-stop (median of the runs): {parts}.",
    "(unvollständig, Daten erst ab Wochenmitte)": "(incomplete, data only from mid-week)",
    "Erstes minus letztes Drittel: {mean} Prozentpunkte (zwischen {low} und {high})": "First minus last third: {mean} percentage points (between {low} and {high})",
    "Erklärungen zu den Auswertungen": "Explanations of the analyses",
    "▸ Was die Zahlen bedeuten": "▸ What the numbers mean",
    "▾ Was die Zahlen bedeuten": "▾ What the numbers mean",
    "Erklärungen aufgeklappt.": "Explanations expanded.",
    "Erklärungen zugeklappt.": "Explanations collapsed.",
    "Für ein Urteil zum Nachlassen sind es noch zu wenige Durchgänge (ab {n}).": "Too few runs yet for a verdict on fading (from {n}).",
    "Gegen Ende klappt es besser, kein Nachlassen.": "It goes better towards the end, no fading.",
    "Kein sicheres Nachlassen erkennbar.": "No reliable fading to be seen.",
    "Verwechselt: ein anderes Zeichen getippt. Vertauscht: zwei Zeichen in falscher Reihenfolge. Nicht erkannt: nichts getippt, zu spät oder erst nach Wiederholung. Viel „nicht erkannt“ ist am Anfang normal; sinkt die Rate je 100 Zeichen, erkennst du mehr. Ein Wechsel der Übungsart (freie Übung, Tagesübung mit schwachen Zeichen), der Modi, des Tempos oder der Lektion verändert die Rate. Die erste Woche ist oft unvollständig. Wenn aus Aussetzern Verwechslungen werden, hörst du die Zeichen schon, trennst sie aber noch nicht sicher.": "Mixed up: typed a different character. Swapped: two characters in the wrong order. Not recognised: typed nothing, too late or only after a repeat. A lot of “not recognised” is normal at the start; when the rate per 100 characters falls, you recognise more. A change of practice type (free practice, daily practice with weak characters), of mode, tempo or lesson changes the rate. The first week is often incomplete. When misses turn into mix-ups, you already hear the characters but do not yet tell them apart reliably.",
    "Zeichen im Verlauf": "Characters over time",
    "Noch kein Zeichen hat auf beiden Seiten genug Antworten zum Vergleichen.": "No character has enough answers on both sides to compare yet.",
    "Noch kein Zeichen hat Fach 3 erreicht (Wiederholung nach 4 Tagen), deshalb kann noch keines zurückfallen.": "No character has reached box 3 yet (repeated after 4 days), so none can have fallen back.",
    "früher {before} % falsch ({k_before} von {n_before}), zuletzt {recent} % ({k_recent} von {n_recent})": "earlier {before} % wrong ({k_before} of {n_before}), lately {recent} % ({k_recent} of {n_recent})",
    "So viele Zeichen hängst du im Reiter Am Stück hinter dem Ton her. Mehr Rückstand heißt, dass du mit Abstand mitschreibst wie beim Kopf-Hören; entscheidend ist, dass die Trefferquote dabei hält. Gezählt werden nur Durchgänge, die den Rückstand aufgezeichnet haben, auch zu späte Tasten; jeder Durchgang zählt einmal (Median seiner Zeichen), ein Vergleich braucht {n} Durchgänge je Seite. Zeichen ohne Taste fehlen im Median; ihr Anteil steht dabei.": "This is how many characters you trail behind the tone in the Non-stop tab. More lag means you copy with a gap, as in head copy; what matters is that your accuracy holds. Only runs that have recorded the lag are counted, including keys that came too late; each run counts once (the median of its characters), and a comparison needs {n} runs on each side. Characters without a key are missing from the median; their share is shown alongside.",
    "Alle Durchgänge ab {n} Zeichen, jeder in drei Teile geteilt, je Übungsmodus zusammengezählt. Das erste Drittel fällt oft besser aus (Aufwärmen, bekannte Zeichen). Die Reaktion stammt nur aus Einzelzeichen. Die Spanne in Klammern ist das 95-%-Intervall über die Durchgänge; ein Urteil gibt es erst ab {verdict} Durchgängen und nur, wenn die Spanne die Null nicht einschließt. Tempo und Zeichensatz passen sich beim Üben an, der Vergleich ist ein Anhaltspunkt.": "All runs of {n} characters or more, each split into three parts and added up per exercise mode. The first third is often better (warm-up, familiar characters). The reaction comes from single characters only. The range in brackets is the 95 % interval over the runs; there is a verdict only from {verdict} runs and only if the range does not include zero. Tempo and character set adapt while you practise, so the comparison is only a guide.",
    "Wie oft ein Zeichen falsch war, gleich welche Fehlerart (verwechselt, vertauscht, nichts getippt). Bei der 6 heißt „zuletzt 39 % (91 von 235)“: Von 235 gesendeten 6 war die Antwort 91-mal falsch. Verglichen werden die letzten {days} Tage mit der Zeit davor. Gezeigt werden Zeichen mit mindestens {n} Antworten in beiden Zeiträumen, die schwächsten zuerst, höchstens {shown}. Je Übungsmodus gerechnet, denn dasselbe Zeichen ist einzeln, in Gruppen und am Stück verschieden schwer. Ein Unterschied zählt erst, wenn er sich über die Durchgänge hinweg vom Zufall abhebt, dafür braucht es mindestens {sessions} Durchgänge je Zeitraum.": "How often a character was wrong, whatever the kind of error (mixed up, swapped, nothing typed). For the 6, “lately 39 % (91 of 235)” means: of 235 sent 6s, the answer was wrong 91 times. The last {days} days are compared with the time before. Characters are shown if they have at least {n} answers in both periods, the weakest first, at most {shown}. Calculated per exercise mode, because the same character is of different difficulty single, in groups and non-stop. A difference only counts once it stands out from chance across the runs; that needs at least {sessions} runs in each period.",
    "{pct} % nicht getippt": "{pct} % not typed",
    "unter 1 % nicht getippt": "under 1 % not typed",
    "(aus {n} Durchgängen)": "(from {n} runs)",
    "Nach Modus: ": "By mode: ",
    "Nach Modus (die Gesamtzahl hängt davon ab, welche Modi du geübt hast): ": "By mode (the overall figure depends on which modes you practised): ",
    "{mode} von {before} auf {recent} Prozent": "{mode} from {before} to {recent} percent",
    "{mode} {before} % → {recent} %": "{mode} {before} % → {recent} %",
    "Im Reiter Statistik gibt es den neuen Abschnitt „Auswertungen“ (Knopf in der Sprungzeile, vorlesbar mit F11): Rückstand beim Mitschreiben, Fehlerarten, Ermüdung, Verwechslungspaare und Fehlerquote je Zeichen. Die Vergleichszeile nennt die Trefferquote jetzt auch je Modus, die Tageszeit-Zeile aus 2.66 ist wieder weg. Alles Weitere steht unter Hilfe, Änderungen.":
        "The Statistics tab has a new section “Insights” (button in the jump row, can be read aloud with F11): lag when copying, error types, fading, confusion pairs and error rate per character. The comparison line now also gives accuracy per mode, and the time-of-day line from 2.66 is gone. Everything else is under Help, Changes.",
    "Im Reiter Statistik stehen die Erklärungen zu den Auswertungen jetzt zugeklappt hinter „Was die Zahlen bedeuten“. Im Wochenstreifen der Tagesübung zeigt „○“ den heutigen Tag, solange du noch nicht geübt hast („–“ ist ein verpasster Tag). Nach mindestens 14 Tagen Pause beginnt die Tagesübung etwas langsamer. Alles Weitere steht unter Hilfe, Änderungen.":
        "In the Statistics tab the explanations of the evaluations are now collapsed behind “What the numbers mean”. In the week strip of the daily practice “○” marks today as long as you have not practised yet (“–” is a missed day). After a break of at least 14 days the daily practice starts a little slower. Everything else is under Help, Changes.",
    "In den Übungsreitern steht der Verlauf jetzt über der Statistik, und beim Öffnen des Antwortfelds rollt die Ansicht so, dass Antwortfeld, Rückmeldung und Verlauf zusammen zu sehen sind. Im Reiter Statistik steht „Nach oben“ jetzt oben in jedem Abschnitt. Alles Weitere steht unter Hilfe, Änderungen.":
        "In the practice tabs the history now sits above the statistics, and when the answer field opens the view scrolls so that the answer field, the feedback and the history are visible together. In the Statistics tab, “Back to top” is now at the top of every section. Everything else is under Help, Changes.",
    "alle Zeichen, keins bevorzugt": "all characters, none favoured",
    "alle Zeichen · Betriebszeichen ab Lektion {next}": "all characters · prosigns from lesson {next}",
    "Es gibt nur {n} Reiter.": "There are only {n} tabs.",
    "Update verfügbar": "Update available",
    "Neu in Version {version}:": "New in version {version}:",
    "Geladen wird von GitHub und mit der Prüfsumme geprüft. Danach startet der Morsetrainer neu; "
    "deine Übungsdaten und Einstellungen bleiben erhalten.":
        "It is downloaded from GitHub and checked against its checksum. Then the Morsetrainer restarts; "
        "your practice data and settings are kept.",
    "Später": "Later",
    "Jetzt aktualisieren": "Update now",
    "Neu: {titles}.": "New: {titles}.",
    "Enter: jetzt aktualisieren. Escape: später.": "Enter: update now. Escape: later.",
    "Lade Version {version}.": "Downloading version {version}.",
    "Aktualisieren …": "Update …",
    " pro Stunde": " per hour",
    "Stern": "asterisk",
    "Klammer auf": "left parenthesis",
    "Raute": "hash",
    "Plus": "plus",
    "Gleichheitszeichen": "equals sign",
    "Erst den Durchgang beenden, dann aktualisieren.": "Finish the run first, then update.",
    "„{needle}“ nicht gefunden, dafür „{shown}“: ": "“{needle}” not found, showing “{shown}”: ",
    "im Reiter {title}: {n} Treffer": "in the {title} tab: {n} matches",
    "Neu in Version {version}": "New in version {version}",
    "Zeichen, Gruppen, Wörter und Rufzeichen stehen jetzt gemeinsam im Reiter „Einzeln“; den "
    "Inhalt wählst du dort oben unter „Inhalt“ (oder Alt+1 noch einmal drücken). „Kontinuierlich“ "
    "heißt jetzt „Am Stück“. Alles Weitere steht unter Hilfe, Änderungen.":
        "Characters, Groups, Words and Callsigns now share the “One by one” tab; choose the content at the "
        "top under “Content” (or press Alt+1 again). “Continuous” is now “Non-stop”. Everything else is under "
        "Help, Changes.",
    "Einstellungen nicht gespeichert": "Settings not saved",
    "Die Einstellungen ließen sich nicht speichern: {error}": "The settings could not be saved: {error}",
    "Ø Reaktion: Zeit vom letzten Punkt oder Strich bis zu deiner Taste, Ø WPM: Tempo ab Beginn des "
    "Zeichens (beides nur richtige Antworten). „–“: nicht gemessen, etwa beim Kopfhören.":
        "Ø reaction: time from the last dot or dash to your key, Ø WPM: speed from the start of the character "
        "(both correct answers only). “–”: not measured, e.g. with head copy.",
    "Keine Tonausgabe möglich. {hint} ({error})": "No sound output possible. {hint} ({error})",
    "Das Audiogerät ist belegt. Gibt ein anderes Programm (etwa SDR- oder Audio-Software im "
    "Exklusivmodus) es frei, geht es weiter.":
        "The audio device is busy. Once another program (such as SDR or audio software in exclusive mode) "
        "releases it, it works again.",
    "Kein Audiogerät gefunden. Kopfhörer oder Lautsprecher anschließen, im System als "
    "Standardausgabe wählen und noch einmal starten.":
        "No audio device found. Connect headphones or speakers, choose them as the default output in the "
        "system and start again.",
    "Das Audiogerät kann die Abtastrate von 48 kHz nicht. Im System ein anderes Gerät als "
    "Standardausgabe wählen.":
        "The audio device does not support the 48 kHz sample rate. Choose another default output device in "
        "the system.",
    "Das Audiogerät ist nicht mehr verfügbar (abgezogen?). Wieder anschließen oder im System ein "
    "anderes wählen und noch einmal starten.":
        "The audio device is no longer available (unplugged?). Plug it in again or choose another one in the "
        "system and start again.",
    "Einzelheiten stehen in {path}": "Details are in {path}",
    "Der Morsetrainer kann kein Fenster öffnen: {error}": "The Morsetrainer cannot open a window: {error}",
    "Der Morsetrainer konnte nicht starten: {error}": "The Morsetrainer could not start: {error}",
    "Neustart nicht möglich: {error}. Bitte den Morsetrainer selbst starten.":
        "Restart not possible: {error}. Please start the Morsetrainer yourself.",
    "Inhalt {name}": "Content {name}",
    "Inhalt": "Content",
    "Inhalt {name}.": "Content {name}.",
    "Weiter mit Gruppen": "Continue with groups",
    "Die Zeichen von Lektion {lesson} sitzen: {correct} von {total} richtig ({share:.0%}), "
    "mit Zeitlimit.\n\n"
    "Bei den Gruppen (Reiter Einzeln) hörst du mehrere Zeichen direkt hintereinander, wie im Funkbetrieb, "
    "und tippst sie dann. "
    "Dort wird dir auch die nächste Lektion angeboten.\n\n"
    "Zu den Gruppen wechseln?":
        "You know the characters of lesson {lesson}: {correct} of {total} correct ({share:.0%}), "
        "with time limit.\n\n"
        "In the groups (One by one tab) you hear several characters back to back, as on the air, "
        "and then type them. "
        "That is also where the next lesson is offered.\n\n"
        "Switch to groups?",
    "Hilfe (F1)": "Help (F1)",
    "Morsetrainer {version} · entwickelt von {author} · 73!": "Morsetrainer {version} · developed by {author} · 73!",
    "Morsetrainer {version} · {author} · 73!": "Morsetrainer {version} · {author} · 73!",
    "Heute {minutes} von {goal} Min": "Today {minutes} of {goal} min",
    "Heute {minutes} Min": "Today {minutes} min",
    "Statistik": "Statistics",
    "Gesamtstatistik (alle Durchgänge)": "Overall statistics (all sessions)",
    "Tagesziel": "Daily goal",
    "Min. pro Tag": "min per day",
    "0 = ohne Ziel. Lieber täglich kurz als selten lang.": "0 = no goal. Short and daily beats long and rare.",
    "Wiederholung über Tage (Lernkartei)": "Review over days (spaced repetition)",
    "Sicher und flüssig erkannte Zeichen kommen nach 1, 2, 4, 8, 16 und 32 Tagen wieder, "
    "unsichere schon am nächsten Tag. Mit „schwache bevorzugt“ kommen fällige Zeichen öfter "
    "dran. Hochgestuft wird nur aus Zufallszeichen (Zeichen und Gruppen im Reiter Einzeln, Am Stück, Netzwerk) ab 8 verschiedenen Zeichen, "
    "entschieden ab 20 Versuchen, auch über mehrere Tage gesammelt; hoch geht es nur, wenn auch "
    "8 Versuche ab dem Termin zu 85 % sitzen; zwischen 70 und 85 % bleibt "
    "ein Zeichen, wo es ist. Rufzeichen und Wörter zählen nicht.":
        "Characters recognised reliably and quickly come back after 1, 2, 4, 8, 16 and 32 days, "
        "uncertain ones the next day. With “favour weak characters” due characters come up more often. "
        "Only random characters promote a character (characters and groups in the One by one tab, Non-stop, Network) with at least 8 different characters; "
        "decided from 20 attempts, also collected over several days; it only moves up if 8 attempts "
        "from the due date on are also 85 % fluent; between 70 and 85 % a character "
        "stays where it is. Callsigns and words do not count.",
    "Fällige gezielt üben": "Practise due characters",
    "Häufigste Verwechslungen (letzte {days} Tage)": "Most frequent confusions (last {days} days)",
    "Gesendet → getippt. Paare, die in beide Richtungen auftauchen (↔), sind "
    "typische Klangverwandte – am besten gezielt zusammen üben.":
        "Sent → typed. Pairs that occur in both directions (↔) are typical "
        "sound-alikes – best practised together.",
    "Die {n} häufigsten gezielt üben": "Practise the {n} most frequent",
    "Gesamtstatistik zurücksetzen": "Reset overall statistics",
    "Heute fällig ({n}): ": "Due today ({n}): ",
    "Noch nichts in der Lernkartei – sie füllt sich mit jedem Durchgang.":
        "Nothing in the review box yet – it fills up with every session.",
    "morgen": "tomorrow",
    "am {date}": "on {date}",
    "%d.%m.": "%b %d",
    "Heute ist nichts fällig. Als Nächstes {when}: ": "Nothing due today. Next {when}: ",
    "Keine Verwechslungen in den letzten {days} Tagen.": "No confusions in the last {days} days.",
    "{sent} {arrow} {typed}   {count:>3}×   ({share:.0%} der {sent})":
        "{sent} {arrow} {typed}   {count:>3}×   ({share:.0%} of {sent})",
    "Noch zu wenige Verwechslungen zum gezielten Üben.": "Not enough confusions yet for targeted practice.",
    "Gesamtstatistik wirklich zurücksetzen?\n\n"
    "Gelöscht werden die Statistik je Zeichen, die Lernkartei (alle Zeichen fangen "
    "wieder in Fach 1 an) und die bisherigen Verwechslungen.\n\n"
    "Erhalten bleiben die einzelnen Durchgänge, Koch-Lektion, Tagesübung, "
    "Lebenslinie, erreichte Diplome und Einstellungen.\n\n"
    "Das kann nicht rückgängig gemacht werden – vorher am besten unter "
    "„Einstellungen → Daten“ sichern.":
        "Really reset the overall statistics?\n\n"
        "This deletes the statistics per character, the review box (all characters start "
        "again in box 1) and the confusions so far.\n\n"
        "Kept are the individual runs, Koch lesson, daily practice, lifeline, awards "
        "achieved and settings.\n\n"
        "This cannot be undone – best back up first under “Settings → Data”.",
    "Einzelzeichen": "Characters",  # Reitername, kurz wie die übrigen
    "Gruppen": "Groups",
    "Wörter": "Words",
    "Abkürzungen": "Abbreviations",
    "Klartext": "Plain words",
    "Rufzeichen": "Callsigns",
    "Kontinuierlich": "Continuous",
    "Am Stück": "Non-stop",
    "Einzeln": "One by one",
    "Eins nach dem anderen: hören, antworten, das nächste. Ohne Pause fortlaufend mitschreiben: "
    "Reiter „Am Stück“.":
        "One at a time: listen, answer, the next one. To copy continuously without pauses: "
        "“Non-stop” tab.",
    "Mehrere Zeichen hintereinander hören und als Gruppe beantworten, wie unter „Eingabe“ "
    "gewählt. Ohne Pause fortlaufend mitschreiben: Reiter „Am Stück“.":
        "Listen to several characters in a row and answer them as a group, the way chosen under "
        "“Input”. To copy continuously without pauses: “Non-stop” tab.",
    "Schon während des Tons tippen; mit so vielen Zeichen wie gesendet ist die Antwort fertig. "
    "Die Rücktaste korrigiert, solange noch ein Zeichen fehlt.":
        "Type while the tone plays; with as many characters as were sent, the answer is complete. "
        "Backspace corrects as long as a character is still missing.",
    "Erst zu Ende hören, danach tippen; mit so vielen Zeichen wie gesendet oder mit Enter ist die "
    "Antwort fertig. Die Rücktaste korrigiert, solange noch ein Zeichen fehlt.":
        "Listen to the end first, then type; with as many characters as were sent, or with Enter, the answer "
        "is complete. Backspace corrects as long as a character is still missing.",
    "Nichts tippen, im Kopf mitlesen, dann mit Enter auflösen und selbst bewerten (J / N).":
        "Type nothing, read along in your head, then reveal with Enter and rate yourself (J / N).",
    "Sprechen": "Speak",
    "QSO": "QSO",
    "Contest": "Contest",
})

# --- core/ ---
EN.update({
    "Keine Tonausgabe möglich: {error}": "No audio output possible: {error}",
    "Mehr dazu in der Hilfe (F1) unter „Kein Ton?“.": "More in Help (F1) under “No sound?”.",
    "Durchgang abgebrochen, unerwarteter Fehler: {error}": "Run stopped, unexpected error: {error}",
    "<{prosign}> · Taste {key}": "<{prosign}> · key {key}",
    "MP3-Export nicht verfügbar: lameenc ist nicht installiert (pip install lameenc).":
        "MP3 export not available: lameenc is not installed (pip install lameenc).",
    "{path} lässt sich nicht schreiben: {error}": "Cannot write {path}: {error}",
    "Sprachausgabe nicht verfügbar: Piper ist nicht installiert (pip install piper-tts).":
        "Speech output not available: Piper is not installed (pip install piper-tts).",
    "Sprachausgabe nicht verfügbar: Stimme {voice} fehlt (packaging/get_voice.sh lädt sie nach {folder}).":
        "Speech output not available: voice {voice} is missing (packaging/get_voice.sh downloads it to {folder}).",
    "Sprachausgabe nicht verfügbar: Stimme {voice} fehlt im Programm. Bitte das Programm neu herunterladen.":
        "Speech output not available: voice {voice} is missing from the program. Please download the program again.",
    "Sprachausgabe nicht verfügbar: {error}": "Speech output not available: {error}",
    "Rufz-Durchgang": "RufZ run",
    "QSO mittippen": "QSO typing along",
    "QSO-Abfrage": "QSO log check",
    "QSO-Kopfhören": "QSO head copy",
    "Contest (aktiv)": "Contest (running)",
    # QSO-Arten und Abfrage (qso_text.py)
    "Normales QSO": "Normal QSO",
    "Contest: CQ WW (Zone)": "Contest: CQ WW (zone)",
    "Contest: CQ WPX (Nummer)": "Contest: CQ WPX (serial)",
    "Contest: WAG (DOK)": "Contest: WAG (DOK)",
    "Contest: ARRL DX (Staat/Leistung)": "Contest: ARRL DX (state/power)",
    "Contest: IARU HF (ITU-Zone/HQ)": "Contest: IARU HF (ITU zone/HQ)",
    "CQ WW (Zone)": "CQ WW (zone)",
    "CQ WPX (Nummer)": "CQ WPX (serial)",
    "WAG (DOK)": "WAG (DOK)",
    "ARRL DX (Staat/Leistung)": "ARRL DX (state/power)",
    "IARU HF (ITU-Zone/HQ)": "IARU HF (ITU zone/HQ)",
    "der CQ-Station": "of the CQ station",
    "die CQ-Station": "the CQ station",
    "der antwortenden Station": "of the answering station",
    "die antwortende Station": "the answering station",
    "Rufzeichen {of}": "Callsign {of}",
    "Name {of}": "Name {of}",
    "QTH {of}": "QTH {of}",
    "Rapport, den {subject} gab": "Report given by {subject}",
    "Rig {of}": "Rig {of}",
    "Leistung {of}": "Power {of}",
    "Wetter {of}": "Weather {of}",
    "Antenne {of}": "Antenna {of}",
    "Alter des OPs {of}": "Age of the operator {of}",
    "Lizenzjahr des OPs {of}": "Year licensed, operator {of}",
    "Station 1 (CQ)": "Station 1 (CQ)",
    "Station 2": "Station 2",
    "Name": "Name",
    "QTH": "QTH",
    "Rapport (gibt)": "Report (gives)",
    "Run-Station": "Run station",
    "Rufzeichen der Run-Station": "Callsign of the run station",
    "Wie viele QSOs hat die Run-Station geloggt?": "How many QSOs did the run station log?",
    "Welche Station hat noch einmal gerufen und „DUP“ bekommen?": "Which station called again and was told “DUP”?",
    "Austausch von {call}": "Exchange of {call}",
    "Austausch": "Exchange",
    "Call": "Call",
})

# --- daily_runner.py, widgets/daily_panel.py (Tagesübung) ---
EN.update({
    "▶ Tagesübung ({minutes} Min, {key})": "▶ Daily practice ({minutes} min, {key})",
    "Start-Lektion und „Wiedereinsteiger“ stehen in der Kopfleiste unter „▸ Weitere Optionen“.": "Start lesson and “Returning to CW” are in the header under “▸ More options”.",
    "Nach {days} Tagen Pause startest du etwas langsamer: {now} statt {before} WPM (effektiv). Es wächst wieder mit.": "After {days} days off you start a little slower: {now} instead of {before} WPM (effective). It grows again as you go.",
    "Tagesübung nicht begonnen.": "Daily practice not started.",
    "Tagesübung beenden (zweimal Esc)": "End daily practice (Esc twice)",
    "Block überspringen ({key})": "Skip block ({key})",
    "QSO übersprungen. Stattdessen Rufzeichen.": "QSO skipped. Callsigns instead.",
    "Überspringen mit {key}.": "Skip with {key}.",
    "QSO oder Contest-Run im Ausklang der Tagesübung": "QSO or contest run in the daily practice outro",
    ("Mit Haken kommt im Ausklang nach Koch an manchen Tagen ein QSO oder Contest-Run mit Log. "
     "Ohne Haken üben die Ausklänge Rufzeichen und Bandbedingungen. Gilt ab der nächsten Tagesübung."):
        "With the tick, the outro after Koch brings a QSO or contest run with a log on some days. Without it, "
        "the outros practise callsigns and band conditions. Applies from the next daily practice.",
    "Weiter mit Enter": "Continue with Enter",
    "Einzeln, {mode}": "One by one, {mode}",
    "Gleich geht es los": "Starting in a moment",
    "Tagesübung, {block}: {mode}, Block {n} von {total}, {elapsed} von {minutes} Minuten, {stars}.":
        "Daily practice, {block}: {mode}, block {n} of {total}, {elapsed} of {minutes} minutes, {stars}.",
    "noch kein Stern": "no star yet",
    "Morsetrainer. Die Sprachansage ist eingeschaltet, weil ein Screenreader läuft. "
    "{announce} schaltet sie aus. {where} sagt, wo du bist. {daily} startet die Tagesübung. "
    "Stell den Screenreader beim Üben stumm; die Anleitung sagt wie.":
        "Morsetrainer. Spoken feedback is on because a screen reader is running. "
        "{announce} turns it off. {where} tells you where you are. {daily} starts the daily practice. "
        "Mute the screen reader while practising; the guide explains how.",
    "Morsetrainer. {announce} schaltet die Sprachansage ein. {where} sagt, wo du bist. "
    "{daily} startet die Tagesübung.":
        "Morsetrainer. {announce} turns on spoken feedback. {where} tells you where you are. "
        "{daily} starts the daily practice.",
    "Tagesübung, {block}: {mode}, {minutes} Minuten.": "Daily practice, {block}: {mode}, {minutes} minutes.",
    "Noch einmal {key} beendet die Tagesübung.": "Press {key} again to end the daily practice.",
    "Noch einmal {key} beendet die Tagesübung und das Programm.":
        "Press {key} again to end the daily practice and quit the program.",
    "{star} Stern, ✓ frei geübt, – nicht geübt, dick umrandet: heute":
        "{star} star, ✓ practised freely, – not practised, thick border: today",
    "heute": "today",
    "Mo": "Mon", "Di": "Tue", "Mi": "Wed", "Do": "Thu", "Fr": "Fri", "Sa": "Sat", "So": "Sun",
    "Wochenziel erreicht: {stars} {star}": "Weekly goal reached: {stars} {star}",
    "{stars} {star} diese Woche, Ziel {goal}": "{stars} {star} this week, goal {goal}",
    "1 Tag": "1 day",
    "{n} Tage": "{n} days",
    "Letzte Woche: {days}, {stars} {star}": "Last week: {days}, {stars} {star}",
    "Lektion {a} → {b}": "lesson {a} → {b}",
    "Lektion {a} → Koch geschafft": "lesson {a} → Koch completed",
    "Tagesübung": "Daily practice",
    "alle Blöcke zu Ende und {minutes} Minuten geübt": "all blocks finished and {minutes} minutes practised",
    "im Hauptteil mindestens {n} Zeichen, davon {pct} % beim ersten Versuch richtig": "at least {n} characters in the main part, {pct} % of them right on the first try",
    "ein Schritt nach vorn: neue Lektion, ein Zeichen erstmals in Fach 3 oder höher, ein neues Tagestempo oder erstmals ein stärkeres Band": "a step forward: new lesson, a character in box 3 or higher for the first time, a new daily tempo or a stronger band for the first time",
    "{chars} erstmals in Fach {box}": "{chars} in box {box} for the first time",
    "{chars} erstmals in Fach 3 oder höher": "{chars} in box 3 or higher for the first time",
    "neue Lektion {n}": "new lesson {n}",
    "neue Lektion": "new lesson",
    "neues Tagestempo {wpm} WPM": "new daily tempo {wpm} WPM",
    "neues Tagestempo": "new daily tempo",
    "erstmals Band „{band}“": "band “{band}” for the first time",
    "erstmals ein stärkeres Band": "a stronger band for the first time",
    "Noch offen:": "Still open:",
    "{elapsed} von {total} Min": "{elapsed} of {total} min",
    "Aufwärmen": "Warm-up",
    "Hauptteil": "Main part",
    "Ausklang": "Wind-down",
    "Tagesübung geschafft.": "Daily practice done.",
    "Tagesübung abgebrochen – deine Sterne bleiben.": "Daily practice stopped – you keep your stars.",
    "Zugabe": "Encore",
    "Dabei": "Showed up",
    "Sauber": "Clean",
    "{n} fällige Zeichen geübt, {sure} davon heute sicher": "{n} due characters practised, {sure} of them solid today",
    "{mode}: {correct} von {total} Zeichen beim ersten Versuch ({share} %)":
        "{mode}: {correct} of {total} characters on the first try ({share} %)",
    "{correct} von {total} Zeichen richtig ({share} %)": "{correct} of {total} characters right ({share} %)",
    "Beste Serie: {n} Zeichen in Folge beim ersten Hören": "Best streak: {n} characters in a row on first hearing",
    "Beste Serie: {n} in Folge fehlerfrei": "Best streak: {n} in a row without a mistake",
    "{char} sitzt jetzt: {now} s (letzte Woche {before} s)": "{char} is sinking in: {now} s (last week {before} s)",
    "alle Zeichen": "all characters",
    "Lektion {lesson}": "lesson {lesson}",
    "Jetzt: {mode}, {what}, {tempo}": "Next: {mode}, {what}, {tempo}",
    "Jetzt: {mode}, {tempo}": "Next: {mode}, {tempo}",
    "Zweimal 90 % geschafft – nächster Band-Ausklang: {band}.":
        "90 % twice – next band conditions wind-down: {band}.",
    "Zweimal hintereinander unter 80 % – nächster Band-Ausklang wieder {band}.":
        "Twice in a row below 80 % – next band conditions wind-down back to {band}.",
    "{mode} mit Band {band}": "{mode}, conditions {band}",
    "{mode}, Contest {contest}": "{mode}, contest {contest}",
    "CW-Filter für den Ausklang in der Grundeinstellung, danach wieder deins.":
        "CW filter at the default setting for the wind-down, yours again afterwards.",
    "Gesetzt von der Tagesübung: Stufe {name} für den Band-Ausklang, Filter in der Grundeinstellung. Danach gilt wieder deine eigene Einstellung.":
        "Set by the daily practice: level {name} for the band conditions wind-down, filter at the default setting. Afterwards your own setting applies again.",
    "Störlautstärke {gain} %, zählt nicht für das Diplom QRN-fest.":
        "Noise volume {gain} %, does not count for the QRN-proof award.",
    "Gruppen bei {wpm} WPM: {before} % → {now} % beim ersten Versuch":
        "Groups at {wpm} WPM: {before} % → {now} % on the first try",
    "{char} kommt schneller: {before} s → {now} s": "{char} comes faster: {before} s → {now} s",
    "Ab morgen Lektion {lesson} – geschafft!": "Lesson {lesson} from tomorrow – well done!",
    "Koch geschafft – ab morgen übst du mit allen Zeichen weiter!":
        "Koch completed – from tomorrow you go on practising with all characters!",
    "Noch {missing} % beim ersten Versuch bis zum Koch-Abschluss":
        "{missing} % more on the first try to complete Koch",
    "Noch {missing} % beim ersten Versuch bis Lektion {lesson}":
        "{missing} % more on the first try to reach lesson {lesson}",
    "Verwechslungen {chars}": "confusions {chars}",
    "Noch {minutes} Min: {what}": "{minutes} more min: {what}",
    "Noch ein QSO, etwa {minutes} Min": "One more QSO, about {minutes} min",
    "Noch ein QSO, etwa {minutes} Minuten. Freiwillig, du hörst es einmal, „Nochmal“ gibt es dabei nicht. "
    "Zweimal Esc beendet.":
        "One more QSO, about {minutes} minutes. Optional, you hear it once, there is no “Again”. "
        "Esc twice ends it.",
    "Zugabe, freiwillig: {mode}, etwa {minutes} Minuten. Du hörst es einmal, „Nochmal“ gibt es hier nicht. "
    "Zweimal Esc beendet.":
        "Bonus, optional: {mode}, about {minutes} minutes. You hear it once, there is no “Again” here. "
        "Esc twice ends it.",
    "Zusatz-QSO läuft. Du hörst es einmal. Zweimal Esc beendet.":
        "Extra QSO running. You hear it once. Esc twice ends it.",
    "Zusatz-QSO": "Extra QSO",
    "Zusatz-QSO beendet. Beim nächsten Üben wird es wieder angeboten.":
        "Extra QSO ended. It will be offered again next time you practice.",
    "Zusatz-QSO fertig: {correct} von {total} Fragen richtig. Das zählt für das Kopfhörer-Diplom.":
        "Extra QSO done: {correct} of {total} questions right. This counts for the Headphones award.",
    "Zusatz-QSO fertig: {correct} von {total} Fragen richtig. Für das Diplom zählt ein QSO ohne Fehler; "
    "die Folge beginnt wieder bei null.":
        "Extra QSO done: {correct} of {total} questions right. For the award a QSO without mistakes counts; "
        "the run starts again at zero.",

    "Weiter ▶": "Continue ▶",
    "Enter geht weiter, zweimal Esc beendet die Tagesübung": "Enter continues, Esc twice ends the daily practice",
    "Besser geworden (gegenüber der Vorwoche)": "Improved (compared with the week before)",
    "Keine deutliche Änderung gegenüber der Vorwoche.": "No clear change compared with last week.",
    "Etwas schwächer als in der Vorwoche: {chars}. Schwankungen sind normal.":
        "A little weaker than last week: {chars}. Ups and downs are normal.",
    "Für einen Vergleich mit der Vorwoche fehlen noch Daten.": "Not enough data yet to compare with last week.",
    "Fast geschafft": "Almost there",
    "Fertig": "Done",
    "Neues Zeichen: {char}": "New character: {char}",
    "Neue Zeichen: {char}": "New characters: {char}",
    "Bei {n} waren es heute zu wenige Versuche für ein Urteil.":
        "For {n} there were too few attempts today to judge.",
    "Zu knapp? Unter Einstellungen ({key}) gibt es die „Entspannte Tagesübung“: das Aufwärmen ohne Zeitlimit.":
        "Too tight? Under Settings ({key}) you will find \"Relaxed daily practice\": the warm-up without a time limit.",
    "Morgen: {tempo} – unverändert ({share} % beim ersten Versuch richtig).":
        "Tomorrow: {tempo} – unchanged ({share} % right on the first try).",
    "zweimal": "twice",
    "dreimal": "three times",
    "{n}-mal": "{n} times",
    "{n} Verwechslung": "{n} mix-up",
    "{n} Verwechslungen": "{n} mix-ups",
    "{sent} für {typed} {times}": "{sent} for {typed} {times}",
    "{n} zu langsam": "{n} too slow",
    "{n} verpasst": "{n} missed",
    "{n} erst nach Wiederholung": "{n} only after a replay",
    "{n} vertauscht": "{n} swapped",
    "{n} andere": "{n} others",
    "Woran es lag: Von {total} Fehlern waren {parts}.": "What happened: of {total} mistakes, {parts}.",
    "Tipp: Diese Verwechslungen kannst du im Reiter Statistik gezielt üben.":
        "Tip: you can practise these mix-ups in the Statistics tab.",
    "Tipp: Die entspannte Tagesübung ({key}) übt ohne Zeitlimit.":
        "Tip: Relaxed daily practice ({key}) trains without a time limit.",
    "Tipp: Bei vielen verpassten Zeichen hilft ein etwas langsameres Tempo.":
        "Tip: a slightly slower speed helps when many characters are missed.",
    "Nach der Pause: alle {tried} früher sicheren Zeichen saßen gleich wieder.":
        "After the break: all {tried} characters that used to be solid were right back.",
    "Nach der Pause: von {tried} früher sicheren Zeichen saßen {back} gleich wieder. Der Rest kommt in den nächsten Tagen zurück.":
        "After the break: of {tried} characters that used to be solid, {back} were right back. The rest will return over the next days.",
    "Das kommt vor – morgen läuft es etwas langsamer, bis es wieder sitzt.":
        "It happens – tomorrow runs a little slower until it sits again.",
    "Schön, dass du wieder da bist. Nach einer Pause sind die ersten Tage schwerer – das Tempo gleicht sich an.":
        "Good to have you back. The first days after a break are harder – the speed adjusts.",
    "Seit etwa zehn Übungstagen bleibt das Tempo gleich. Das ist normal: Beim Hören kommen Plateaus, dann geht es "
    "wieder voran.":
        "The tempo has stayed the same for about ten practice days. That is normal: listening skills come in "
        "plateaus, then progress resumes.",
    "Oft hilft ein Tag Pause.": "A day off often helps.",
    "Oft helfen ein Tag Pause oder Wörter statt Gruppen.": "A day off, or words instead of groups, often helps.",
    "Oft helfen ein Tag Pause oder Wörter und Rufzeichen statt Gruppen.":
        "A day off, or words and call signs instead of groups, often helps.",
    "Morgen: {tempo} – einen Schritt schneller, weil {share} % beim ersten Versuch richtig waren.":
        "Tomorrow: {tempo} – one step faster, because {share} % were right on the first try.",
    "Morgen: {tempo} – einen Schritt langsamer, damit es wieder sitzt ({share} % beim ersten Versuch richtig).":
        "Tomorrow: {tempo} – one step slower so that it sits again ({share} % right on the first try).",
    "Ab {up} % geht es schneller.": "From {up} % it gets faster.",
    "Kein Ton: Die Tagesübung wurde nicht gestartet, es zählt nichts.":
        "No sound: the daily practice was not started, nothing counts.",
    "Tagesübung beendet – für heute kein Stern. Morgen fängt es neu an.":
        "Daily practice ended – no star for today. Tomorrow starts fresh.",
    "{n} Zeichen gehört": "{n} characters heard",
    "beste Serie {n}": "best run {n}",
    "{n} Zeichen schon in Fach 2 oder höher": "{n} characters already in box 2 or higher",
    "Heute: {parts}.": "Today: {parts}.",
    "Sicher sitzen: {chars}": "Solid: {chars}",
    "Zeichen, nach Fehlerquote sortiert – oben steht, was noch Übung braucht":
        "Characters, sorted by error rate – the top ones still need practice",
    "Neu: {stars}": "New: {stars}",
    "{block} geschafft": "{block} done",
    "Die Zugabe von {minutes} Minuten gibt es ab {min} % beim ersten Versuch im Hauptteil, heute waren es "
    "{share} %.": "The {minutes}-minute encore needs {min} % first-try accuracy in the main part; today it was {share} %.",
    "Zugabe geschafft.": "Encore done.",
    "Zugabe beendet.": "Encore stopped.",
})

# --- widgets/ ---
EN.update({
    "Ja": "Yes",
    "Nein": "No",
    "OK": "OK",
    "Enter: ja. Escape: nein.": "Enter: yes. Escape: no.",
    "Enter: abbrechen. Escape: abbrechen. Tab geht zu „{action}“.":
        "Enter: cancel. Escape: cancel. Tab goes to “{action}”.",
    "Statistik löschen": "Delete statistics",
    "Das Zurücksetzen ist nicht gelungen, die Statistik ist unverändert:\n{error}":
        "Resetting failed, the statistics are unchanged:\n{error}",
    "Daten ersetzen": "Replace data",
    "Entspannte Tagesübung (kein Zeitlimit im Aufwärmen)": "Relaxed daily practice (no time limit in the warm-up)",
    "Das Aufwärmen läuft ohne Zeitlimit. Diese Blöcke zählen nicht für die Lernkartei und die Diplome, die an ihr hängen "
    "(Worked All Letters, Alle Ziffern), damit deren Zahlen ehrlich bleiben.":
        "The warm-up runs without a time limit. These blocks do not count for the review box and the "
        "awards that depend on it (Worked All Letters, All digits), so their numbers stay honest.",
    "{name} auf {value} gesetzt.": "{name} set to {value}.",
    "Effektives Tempo": "Effective speed",
    "Lektion {lesson} gesetzt, {count} Zeichen.": "Lesson {lesson} set, {count} characters.",
    "Während der Übung gesperrt. Zum Wechseln erst stoppen.": "Locked during the exercise. Stop first to switch.",
    "Eingabe {name}": "Input {name}",
    "Enter: schließen.": "Enter: close.",
    "{item}, {n} von {total}.": "{item}, {n} of {total}.",
    "Liste offen.": "List open.",
    "Vorschau im Browser geöffnet.": "Preview opened in the browser.",
    "Werte eines Tages: mit der Maus darüber, oder mit Tab hinein und Pfeil links/rechts; "
    "Bild auf/ab springt eine Woche.":
        "Values of a day: hover with the mouse, or Tab into it and use the left/right arrows; "
        "Page Up/Down jumps a week.",
    "100 % ist normal.": "100 % is normal.",
    "QSB und Flatterfading werden mit dem Regler stetig schwerer, bei 100 % wie Rayleigh-Fading. Durchgänge mit "
    "Bandbedingungen zählen für Übungszeit und Diplome, aber nicht für deine Zeichenstatistik: Ein "
    "Zeichen im Fading-Loch sagt nichts darüber, ob du es kannst.":
        "QSB and flutter get steadily harder with the slider, at 100 % like Rayleigh fading. Runs with band conditions count for practice "
        "time and awards, but not for your character statistics: a character lost in a fading dip says "
        "nothing about whether you know it.",
    "Hilfetext": "Help text",
    "Liste zu.": "List closed.",
    "Mit Bandbedingungen zählt ein Durchgang nicht für die Zeichenstatistik.":
        "With band conditions a run does not count for the character statistics.",
    "{value} bleibt.": "{value} stays.",
    "Pfeil links und rechts gehen durch die Tage, Bild auf und ab springt eine Woche.":
        "Left and right arrows go through the days, Page Up and Page Down jump a week.",
    "Fortschritt {mode}: {info}": "Progress {mode}: {info}",
    "Lebenslinie: {info}": "Lifeline: {info}",
    "Sprechtempo": "Speaking rate",
    "Weitere Optionen aufgeklappt.": "More options expanded.",
    "Kopfleiste": "Header",
    "Kopfleiste aufgeklappt.": "Header expanded.",
    "Kopfleiste zugeklappt.": "Header collapsed.",
    "aufgeklappt": "expanded",
    "zugeklappt": "collapsed",
    "eigene Zeichen": "own characters",
    "Koch-Lektion {n}": "Koch lesson {n}",
    "{wpm} WPM, effektiv {effective}": "{wpm} WPM, effective {effective}",
    "Weitere Optionen zugeklappt.": "More options collapsed.",
    "Lautstärke der Ansage": "Announcement volume",
    "Stufe {name}": "Level {name}",
    "Stufe {name} eingestellt.": "Level {name} set.",
    "Dateiauswahl {title}.": "File selection {title}.",
    "Enter: unter dem vorgeschlagenen Namen speichern. Escape: abbrechen.":
        "Enter: save under the suggested name. Escape: cancel.",
    "Dateinamen eingeben. Enter: öffnen. Escape: abbrechen.": "Type the file name. Enter: open. Escape: cancel.",
    "Änderungen": "Changes",
    "Anleitung": "Manual",
    "Morsetrainer – Hilfe": "Morsetrainer – Help",
    "Schließen": "Close",
    "Online im Browser öffnen": "Open online in browser",
    "Im Browser geöffnet; braucht Internet.": "Opened in the browser; needs internet.",
    "Kein Browser gefunden. Online steht die Anleitung unter {url}": "No browser found. The manual is online at {url}",
    "Kein Browser gefunden.": "No browser found.",
    "Pfeil runter liest weiter, Pfeil hoch zurück. {key} sucht.": "Down arrow reads on, up arrow goes back. {key} searches.",
    "Ende der Hilfe.": "End of help.",
    "Anfang der Hilfe.": "Start of help.",
    "Überschrift: {line}": "Heading: {line}",
    "{name} wurde nicht gefunden.": "{name} was not found.",
    "Fortschritt": "Progress",
    "Springe zu:": "Jump to:",
    "▲ Nach oben": "▲ Back to top",
    "Woche": "Week",
    "Lernkartei": "Review box",
    "Verwechslungen": "Confusions",
    "Lebenslinie": "Lifeline",
    "Sterne gesamt": "Total stars",
    "Tagestempo effektiv (WPM)": "Daily speed, effective (WPM)",
    "Sterne gibt es in der Tagesübung.": "Stars are earned in daily practice.",
    "Noch keine Koch-Lektion geübt.": "No Koch lesson practised yet.",
    "Das Tagestempo kommt mit der ersten Tagesübung.": "The daily speed starts with your first daily practice.",
    "Die Lebenslinie beginnt mit dem ersten Üben.": "The lifeline starts with your first practice.",
    "Seit {date}: {parts}": "Since {date}: {parts}",
    "Lektion {n}": "lesson {n}",
    "Koch geschafft": "Koch completed",
    "1 Siegel": "1 seal",
    "{n} Siegel": "{n} seals",
    "Jan": "Jan",
    "Feb": "Feb",
    "Mär": "Mar",
    "Apr": "Apr",
    "Mai": "May",
    "Jun": "Jun",
    "Jul": "Jul",
    "Aug": "Aug",
    "Sep": "Sep",
    "Okt": "Oct",
    "Nov": "Nov",
    "Dez": "Dec",
    "Modus:": "Mode:",
    "Tabelle": "Table",
    "Diagramm": "Chart",
    "Trefferquote (%)": "Accuracy (%)",
    "Tempo effektiv (WPM)": "Effective speed (WPM)",
    "Zeitpunkt": "Time",
    "Trefferquote": "Accuracy",
    "Tempo eff. (WPM)": "Eff. speed (WPM)",
    "Umfang": "Count",
    "Noch keine Daten für diesen Modus.": "No data for this mode yet.",
    "Noch keine abgeschlossenen Durchgänge.": "No completed sessions yet.",
    "%d.%m. %H:%M": "%b %d %H:%M",
    "%d.%m.%Y": "%Y-%m-%d",
    "%d.%m.%Y %H:%M": "%Y-%m-%d %H:%M",
    "1 Durchgang am {date}": "1 session on {date}",
    "{n} Durchgänge am {date}": "{n} sessions on {date}",
    "{n} Durchgänge vom {first} bis {last} an {days} Tagen": "{n} sessions from {first} to {last} on {days} days",
    " · Trefferquote {first} % → {last} %, Tempo {wpm_first} → {wpm_last} WPM":
        " · accuracy {first} % → {last} %, speed {wpm_first} → {wpm_last} WPM",
    " · Punkte zuletzt {last}, bester {best}": " · score last {last}, best {best}",
    "Statistik (aktueller Durchgang)": "Statistics (current session)",
    "Ø effektive Geschwindigkeit: –": "Ø effective speed: –",
    "Ø effektive Geschwindigkeit: {wpm} WPM": "Ø effective speed: {wpm} WPM",
    " · {cpm:.0f} ZpM gemessen": " · {cpm:.0f} CPM measured",
    "zu langsam": "too slow",
    "erst nach Wiederholung": "only after repeating",
    "verpasst": "missed",
    "vertauscht": "swapped",
    "ohne Eingabe": "no input",
    "Bisher nur einzelne Verwechslungen – noch kein Muster.": "So far only isolated confusions – no pattern yet.",
    "   klingt verschieden: Tippfehler?": "   sounds different: typo?",
    "Zuletzt am schwächsten: ": "Weakest lately: ",
    "{char} {percent} Prozent falsch": "{char} {percent} percent wrong",
    ", vermutlich Tippfehler": ", probably a typo",
    "Spalte|Zeichen": "Char.",
    "Richtig": "Correct",
    "Falsch": "Wrong",
    "Ø Reaktion (s)": "Ø reaction (s)",
    "davor → jetzt (s)": "before → now (s)",
    "Reaktion {s} s": "reaction {s} s",
    "{pct} % richtig": "{pct} % correct",
    "Letzte {days} Tage": "Last {days} days",
    "nicht geübt": "not practised",
    "Davor ({days} Tage)": "Before ({days} days)",
    "(aus {n} Zeichen)": "(from {n} characters)",
    "zu wenig Zeichen ({n} von {min})": "too few characters ({n} of {min})",
    "heute geübt": "practised today",
    "Reaktion: kleiner ist schneller.": "Reaction: smaller is faster.",
    "Neu dabei: {chars}. Neue Zeichen machen den Schnitt anfangs langsamer.":
        "New: {chars}. New characters slow the average down at first.",
    "Neue Zeichen machen den Schnitt anfangs langsamer.": "New characters slow the average down at first.",
    ("Reaktion in der Vergleichszeile und in „davor → jetzt“ nur aus Einzelzeichen; kleiner ist "
     "schneller. Davor: die {before} Tage vor den letzten {days}, jetzt: die letzten {days}. Die Spalte zeigt den Median, erst "
     "ab {count} Messungen auf jeder Seite (sonst „–“); kleine Unterschiede sind dort oft Zufall. „Fehlerquote“ "
     "vergleicht die Durchgänge der beiden Zeiträume und nennt einen Unterschied erst, wenn er sich vom "
     "Zufall abhebt. Neue Zeichen machen den Schnitt anfangs langsamer; "
     "das ist normal."):
        ("Reaction in the comparison line and in “before → now” only from Characters; smaller is "
         "faster. Before: the {before} days before the last {days}, now: the last {days}. The column shows the median, only "
         "from {count} measurements on each side (otherwise “–”); small differences there are often chance. "
         "“Error rate” compares the sessions of the two periods and names a difference only when it stands out "
         "from chance. New characters make the average slower at "
         "first; that is normal."),
    "Fehlerquote: {word}.": "Error rate: {word}.",
    "Ø WPM": "Ø WPM",
    "Verwechselt mit": "Confused with",
    "Protokoll nicht gespeichert: {error}": "Log not saved: {error}",
    "Gespeichert: {path}": "Saved: {path}",
    "Gespeichert (Durchgang {number})": "Saved (session {number})",
    "Bandbedingungen": "Band conditions",
    "Bandrauschen": "Band noise",
    "Gewitter (QRN in Schüben)": "Thunderstorm (QRN in bursts)",
    "AGC-Pumpen nach Knackern": "AGC pumping after crashes",
    "Flatterfading (Aurora)": "Flutter (aurora)",
    "Träger (jemand stimmt ab)": "Carrier (someone tuning up)",
    "Gewitter": "Thunderstorm",
    "AGC-Pumpen": "AGC pumping",
    "Flattern": "Flutter",
    "Träger": "Carrier",
    "Schaltnetzteil (Brumm, Pfeifton)": "Switching power supply (buzz, whistle)",
    "PLC (Datenrauschen aus der Steckdose)": "PLC (powerline data noise)",
    "Weidezaun (Ticken)": "Electric fence (ticking)",
    "Tastklicks (Nachbar tastet hart)": "Key clicks (neighbour with hard keying)",
    "Netzteil": "Power supply",
    "Weidezaun": "Fence",
    "Tastklicks": "Key clicks",
    "Weitere Störungen": "More interference",
    "Probehören ({key})": "Preview ({key})",
    "Probehören beenden ({key})": "Stop preview ({key})",
    "CQ mit diesen Bedingungen, bis du stoppst; Änderungen sind gleich zu hören.":
        "CQ under these conditions until you stop; changes can be heard at once.",
    "Probehören zählt nicht für Statistik, Übungszeit und Diplome.":
        "A preview does not count for statistics, practice time or awards.",
    "Probehören erst nach dem Durchgang.": "Preview only after the run.",
    "Probehören nicht während einer Netzwerk-Sitzung; dort bestimmt der Trainer die Bedingungen.":
        "No preview during a network session; there the trainer sets the conditions.",
    "Gehören zu keiner Stufe und zählen nicht für das Diplom QRN-fest; „Alle an“ schaltet sie nicht mit "
    "ein. Tastklicks: Klicks eines hart tastenden Nachbarn, auch wenn sein Ton aus ist; der "
    "CW-QRM-Abstand gilt für sie.":
        "Not part of any level and do not count for the QRN-proof award; “All on” does not switch them on. "
        "Key clicks: clicks of a neighbour keying hard, even when its tone is off; the CW QRM offset "
        "applies to them.",
    "Alle an, ohne die weiteren Störungen": "All on, without the extra interference",
    "Klicks eines hart tastenden Nachbarn, auch wenn sein Ton aus ist; der CW-QRM-Abstand gilt für sie.":
        "Clicks of a neighbour keying hard, even when its tone is off; the CW QRM offset applies to them.",
    "Band in der Antwortpause": "Band in the answer pause",
    "In Gruppen, Wörtern und Rufzeichen läuft das Band beim Tippen unverändert weiter; "
    "mit der nächsten Gruppe kommt wieder ein Signal. Aus: Stille zwischen den Gruppen; "
    "zählt für Stufe und Diplom gleich.":
        "In Groups, Words and Callsigns the band keeps running unchanged while you type; "
        "the next group brings a signal again. Off: silence between the groups; "
        "counts the same for level and award.",
    "Abstand {name}": "offset {name}",
    "Kilohertz": "kilohertz",
    "Fenster {title}.": "Window {title}.",
    "Neues Fenster.": "New window.",
    "Zurück im Hauptfenster.": "Back in the main window.",
    "Zurück im Fenster {title}.": "Back in the window {title}.",
    "Leerzeichen": "space",
    "oder": "or",
    "IP-Adresse": "IP address",
    "Punkt": "dot",
    "Port": "port",
    "PIN-Nummer": "PIN",
    "Sitzung offen.": "Session open.",
    "{char} gleich {times}": "{char} {times}",
    "{chars} gelöscht": "{chars} deleted",
    "Hertz": "hertz",
    "eine Minute": "one minute",
    "Minuten": "minutes",
    "eine Sekunde": "one second",
    "Sekunden": "seconds",
    "CW-QRM-Abstand": "CW QRM offset",
    "Knackstörungen (QRN)": "Static crashes (QRN)",
    "QSB (Fading)": "QSB (fading)",
    "Chirp (zwitschernder Sender)": "Chirp (chirpy transmitter)",
    "SSB-QRM (verstimmte Sprache)": "SSB QRM (detuned speech)",
    "CW-QRM (Nachbar-Run)": "CW QRM (adjacent run)",
    "2,4 kHz": "2.4 kHz",
    "Störgeräusche bei mir leiser:": "Interference quieter for me:",
    "Zum Schonen des Gehörs (Tinnitus, Hörgerät): Rauschen und Störungen nur bei dir leiser, die "
    "Zeichen bleiben. Der Trainer sieht das als ↓ in der Tabelle, damit die Ergebnisse vergleichbar "
    "bleiben. Gilt nicht, wenn der Lautsprecher des Trainers spielt.":
        "To protect your hearing (tinnitus, hearing aid): noise and interference quieter only for you, the "
        "signals stay the same. The trainer sees this as ↓ in the table so results stay comparable. Does not "
        "apply when the trainer's loudspeaker plays.",
    "↓ hört die Störgeräusche leiser": "↓ hears the interference quieter",
    "Stärkeunterschiede (QSO, Contest)": "Strength differences (QSO, contest)",
    "Stärke": "Strength",
    "500 Hz": "500 Hz",
    "250 Hz": "250 Hz",
    "weit (300–500 Hz)": "far (300–500 Hz)",
    "nah (50–200 Hz)": "close (50–200 Hz)",
    "Zero-Beat": "zero beat",
    "weit": "far",
    "nah": "close",
    "Filter {width}": "Filter {width}",
    "CW-QRM-Abstand:": "CW QRM offset:",
    "CW-Filter": "CW filter",
    "Um deine Tonhöhe; Zeichen, Rauschen und Störungen laufen hindurch. Ein schmales Filter nimmt "
    "Rauschen und weiter entferntes QRM weg, klingelt aber leicht; Stationen neben deiner Tonhöhe "
    "werden leiser. Gegen QRM nah oder Zero-Beat hilft es nicht – dann hilft nur das Ohr.":
        "Centred on your pitch; signals, noise and interference all pass through it. A narrow filter removes "
        "noise and more distant QRM but rings slightly; stations off your pitch get quieter. It does not help "
        "against close or zero-beat QRM – then only your ear helps.",
    "im Filter S/N {db}": "in the filter S/N {db}",
    "Mit schmalem Filter zählt der Rauschabstand im Filter.":
        "With a narrow filter, the S/N inside the filter counts.",
    "Alle aus": "All off",
    "Alle an": "All on",
})

# --- modes/qso_mode.py, modes/qso_quiz.py ---
EN.update({
    "Notizen + Abfrage": "Notes + log check",
    "Hilfe ({key})": "Help ({key})",
    "Fortlaufend mittippen": "Type along",
    "Kopfhören + Fragen": "Head copy + questions",
    "Nur hören": "Listen only",
    "aus": "off",
    "selten": "rare",
    "oft": "often",
    "Kurz": "Short",
    "Normal": "Normal",
    "Lang": "Long",
    "Hör einem kompletten CW-QSO oder einem Contest-Run zu. Jede Station hat eine eigene Tonhöhe. "
    "„=“ ist BT (Trennung), „+“ ist AR (Spruchende); <SK>, <KN> und <BK> werden "
    "zusammengezogen gesendet und beim Mittippen nicht gezählt. Der Zeichensatz oben gilt hier nicht.":
        "Listen to a complete CW QSO or a contest run. Each station has its own pitch. "
        "“=” is BT (separator), “+” is AR (end of message); <SK>, <KN> and <BK> are sent "
        "run together and not counted when typing along. The character set above does not apply here.",
    "Neues QSO (F5)": "New QSO (F5)",
    "Nochmal (F6)": "Again (F6)",
    "Text zeigen (F7)": "Show text (F7)",
    "Text verbergen (F7)": "Hide text (F7)",
    "Bereit. „Neues QSO“ mit F5.": "Ready. “New QSO” with F5.",
    "Notizen (frei, werden nicht ausgewertet)": "Notes (free, not evaluated)",
    "Deine Eingabe (letzte {n} Zeichen)": "Your input (last {n} characters)",
    "Deine Eingabe (letzte Zeichen)": "Your input (last characters)",
    "QSO-Text": "QSO text",
    "Art:": "Type:",
    "Auswertung:": "Evaluation:",
    "Länge:": "Length:",
    "(im Contest rufen weitere Stationen gleichzeitig)": "(in contests, more stations call at the same time)",
    "Tempo automatisch anpassen (nach Abfrage/Mittippen, ändert das Tempo oben)":
        "Adjust speed automatically (after log check/typing along, changes the speed above)",
    "ca. {minutes} Min. bei {tempo}": "about {minutes} min at {tempo}",
    "Ungültige Geschwindigkeit oder Tonhöhe!": "Invalid speed or pitch!",
    "Antwort (wie gesendet)": "Answer (as sent)",
    "Erst die Fragen beantworten und prüfen – dann „Nochmal“.": "Answer and check the questions first – then “Again”.",
    "In der Tagesübung zählt das erste Hören – kein „Nochmal“.": "In the daily practice the first listen counts – no “Again”.",
    "Eingetragen: {value}.": "Entered: {value}.",
    "Lizenzen": "Licenses",
    "Der Quelltext steht unter der MIT-Lizenz (LICENSE). Die Lizenzen der Bestandteile liegen den fertigen Programmdateien bei; aus dem Quelltext erzeugt sie python packaging/third_party_licenses.py.":
        "The source code is licensed under the MIT license (LICENSE). The licenses of the components come with the ready-made program files; from source, python packaging/third_party_licenses.py creates them.",
    "Leer.": "Empty.",
    "Stop (F5)": "Stop (F5)",
    "Wiederholung – ": "Replay – ",
    "Sendung {n} von {total}": "Transmission {n} of {total}",
    "QSO zu Ende – tippe die letzten Zeichen noch ein…": "QSO finished – type the last characters…",
    "Ausgewertet – rot markiert: falsch oder verpasst.": "Evaluated – marked red: wrong or missed.",
    "Beantworte die Fragen und drück „Prüfen“ (F8).": "Answer the questions and press “Check” (F8).",
    "Ergänze dein Log und drück „Prüfen“ (F8).": "Complete your log and press “Check” (F8).",
    "Trag ein, was du gehört hast, und drück „Prüfen“ (F8).": "Enter what you heard and press “Check” (F8).",
    "QSO beendet.": "QSO finished.",
    "Gestoppt. ": "Stopped. ",
    "   (gleichzeitig: {calls})": "   (at the same time: {calls})",
    " (vorher einmal „Nochmal“ – Tempo bleibt)": " (“Again” used once before – speed unchanged)",
    " (vorher {n}× „Nochmal“ – Tempo bleibt)": " (“Again” used {n}× before – speed unchanged)",
    "Abfrage ausgewertet.": "Log checked.",
    " Tempo bleibt bei {tempo}.": " Speed stays at {tempo}.",
    " Tempo: {before} → {after}.": " Speed: {before} → {after}.",
    "Abfrage – was hast du mitbekommen?": "Check – what did you copy?",
    "Prüfen (F8)": "Check (F8)",
    "{correct} / {total} richtig": "{correct} / {total} correct",
    "{correct} / {total} richtig ({pct} %)": "{correct} / {total} correct ({pct} %)",
    "Richtig wäre: ": "Correct would be: ",
})

# Bedeutungen der eingebauten Wörter und Wendungen (core/words.py), nach
# dem Wort statt nach der deutschen Bedeutung: dieselbe deutsche Bedeutung
# kann je Wort anders heißen. Angezeigt über words.shown_meaning().
MEANINGS = {
    # Q-Gruppen
    "QRG": "frequency", "QRL": "busy / is the frequency in use?", "QRM": "interference from other stations",
    "QRN": "atmospheric noise", "QRO": "high power", "QRP": "low power",
    "QRS": "send slower", "QRT": "closing down",
    "QRU": "nothing more for you", "QRV": "ready", "QRX": "please wait",
    "QSB": "fading", "QSK": "full break-in (listening between characters)",
    "QSL": "confirmation", "QSO": "contact", "QSY": "change of frequency",
    "QTH": "location", "QTR": "time",
    "QSP": "relay (pass a message on to a third station)",
    "QTC": "messages (in the WAE contest: a reported QSO)",
    # Abkürzungen
    "ABT": "about", "AGN": "again", "ANT": "antenna",
    "BK": "break – over to you", "CFM": "confirm", "CL": "closing the station",
    "CPY": "copy", "CQ": "general call", "CUAGN": "see you again",
    "CUL": "see you later", "DE": "from", "DR": "dear",
    "ES": "and", "FB": "fine business – great", "FER": "for", "GA": "good afternoon / go ahead",
    "GB": "goodbye", "GD": "good, good day (also in GD DX: good luck with DX)", "GE": "good evening", "GL": "good luck",
    "GM": "good morning", "GN": "good night", "HI": "laughter", "HR": "here",
    "HW": "how (copy)?", "MNI": "many", "NR": "number / near",
    "NW": "now", "OM": "old man – fellow ham", "OP": "operator",
    "PSE": "please", "PWR": "power", "RIG": "radio",
    "RPT": "repeat/report", "RST": "report (readability, strength, tone)",
    "SIG": "signal", "SRI": "sorry", "TEMP": "temperature",
    "TKS": "thanks", "TNX": "thanks", "TU": "thank you",
    "UR": "your/you are", "VY": "very", "WX": "weather",
    "XYL": "wife", "YL": "young lady – female operator", "73": "best regards",
    "88": "love and kisses", "5NN": "report 599 (cut numbers)", "599": "best report",
    "TEST": "contest call", "UP": "listening higher up in frequency (split); for antennas also: height above ground, e.g. UP 12M (not the 12 m band)", "NIL": "nothing / not in log (in a contest)",
    "RR": "roger – received", "RE": "regarding",
    # Wörter aus typischen QSOs
    "VERT": "vertical antenna",
    "KEY": "straight key", "BUG": "semi-automatic key", "PADDLE": "paddle",
    "MTR": "meter", "MTRS": "meters",
    "BURO": "QSL bureau", "LOTW": "Logbook of the World",
    "SWL": "shortwave listener", "RX": "receiver", "TX": "transmitter",
    "TRX": "transceiver",
    "PSED": "pleased", "QRPP": "very low power",
    "TMW": "tomorrow", "TDY": "today", "YR": "year",
    "BCNU": "be seeing you", "ENUF": "enough", "WKD": "worked",
    "WL": "well/will", "WPM": "words per minute",
    "DX": "long distance – distant station", "CU": "see you", "RPRT": "report",
    "GUD": "good", "HPE": "hope", "CONDX": "propagation conditions",
    "SKED": "schedule – arranged contact", "OT": "old timer", "OB": "old boy – fellow ham (like OM)",
    "UFB": "ultra fine business – excellent", "DOK": "German district/local club code",
    "SIGS": "signals", "HVY": "heavy (e.g. HVY QRM)", "WID": "with", "FM": "from (also the mode FM)",
    "HV": "have", "BTW": "by the way",
    "SN": "soon", "BN": "been", "OPR": "operator", "HNY": "happy new year",
    "WKG": "working", "CONDS": "propagation conditions",
    "BTU": "back to you", "MW": "milliwatt (also megawatt, medium wave)",
    "KW": "kilowatt (in German also shortwave)",
    "R": "roger – received", "K": "over – go ahead",
    "(": "KN – only the called station may reply", "*": "SK – end of contact",
    # Wendungen
    "CQ CQ DE": "general call from …", "PSE K": "please go ahead", "PSE (": "please go ahead, only you",
    "TNX FER CALL": "thanks for the call", "TNX FER QSO": "thanks for the contact",
    "TNX FER RPRT": "thanks for the report", "UR RST 599": "your report 599", "UR RST IS 579": "your report is 579",
    "UR 5NN": "your report 599", "NAME HR IS": "my name is", "MY NAME IS": "my name is",
    "QTH HR IS": "my location is", "MY QTH IS": "my location is", "HW CPY": "how do you copy?",
    "HW CPY OM": "how do you copy, OM?", "SOLID CPY": "copied everything", "FB OM": "great, OM",
    "R R TNX": "received, thanks", "ALL OK": "copied everything", "PSE AGN": "please repeat",
    "PSE RPT UR NAME": "please repeat your name", "QRZ": "who is calling?", "AGN PSE": "again please",
    "RIG HR IS": "my radio is", "PWR IS 100W": "power 100 watts", "ANT IS DIPOLE": "the antenna is a dipole",
    "WX HR SUNNY": "sunny here", "WX IS CLOUDY": "weather cloudy", "TEMP IS 20C": "temperature 20 degrees",
    "GUD DX": "good luck with DX", "73 ES GL": "best regards and good luck",
    "73 ES CUAGN": "best regards, see you again", "CUL 73": "see you later, best regards", "TU 73": "thanks, best regards",
    "GM OM": "good morning, OM", "GA OM": "good afternoon, OM", "GE OM": "good evening, OM",
    "GL ES 73": "good luck and best regards", "HPE CUAGN": "hope to see you again", "VY 73": "very best regards",
    "QSL VIA BURO": "QSL via the bureau", "QSL VIA LOTW": "QSL via LoTW", "# TU": "over, thanks",
    "TNX ES 73": "thanks and best regards", "5NN TU": "599, thanks", "TU UP": "thanks, listening up",
    "QRL?": "is the frequency in use?", "QSY UP": "moving up", "QRS PSE": "please send slower", "QRQ": "faster",
    "UR SIGS FB": "your signals are great", "HVY QRM": "heavy interference", "HVY QSB": "heavy fading",
    "CONDX NOT GUD": "conditions not good", "TNX FER NICE QSO": "thanks for the nice QSO",
    "SRI QRM": "sorry, interference", "DR OM": "dear OM", "HR QRU": "nothing more here",
    "RR TU": "received, thanks", "TNX QSO": "thanks for the contact", "GM ES TNX": "good morning and thanks",
    "73 TU EE": "best regards, thanks (dit dit)", "TU 73 *": "thanks, best regards, end", "OP HR IS": "operator here is",
    "UR NAME?": "your name?", "PSE QSL": "please confirm",
    "QSP?": "will you relay to …?", "PSE QSP": "please relay", "TNX QSP": "thanks for relaying",
    "QTC?": "how many messages do you have?", "QTC 3/7": "WAE contest: third series of seven reported QSOs",
    "GD DX": "good luck with DX",
}

# --- modes/sequence_mode.py (Gruppen, Wörter, Rufzeichen) ---
EN.update({
    "Einstellungen": "Settings",
    "Eingabe:": "Input:",
    "Mitschreiben": "Copy while listening",
    "Erst merken": "Listen first",
    "Kopfhören": "Head copy",
    "Lösung zeigen nach": "Show solution after",
    "Fehlversuchen": "failed attempts",
    "einem Fehlversuch": "one failed attempt",
    "ein Zeichen": "one character",
    "„Tempo wächst mit“ rechnet neu: richtig +1 WPM, falsch −3, mit Wiederholen oder zu spät −1. "
    "Die Zeichen werden nie langsamer als eingestellt, und in der Statistik zählt der Median statt "
    "der schnellsten Sequenz. Alles Weitere steht unter Hilfe, Änderungen.":
        "“Speed adapts” has new rules: correct +1 WPM, wrong −3, with a repeat or too late −1. The characters "
        "never get slower than the speed you set, and the statistics use the median instead of the fastest "
        "sequence. Everything else is under Help, Changes.",
    "Tempo wächst mit (richtig +{up}, falsch −{down}, zu spät −{late} WPM)":
        "Speed adapts (correct +{up}, wrong −{down}, late −{late} WPM)",
    "leicht": "light",
    "mittel": "medium",
    "stark": "heavy",
    "leiser": "quieter",
    "lauter": "louder",
    "Dauer:": "Duration:",
    "Min.": "min",
    "(0 = ohne Limit)": "(0 = no limit)",
    "Quittungston": "Feedback beep",
    "Start (F5)": "Start (F5)",
    "Stop (F5)": "Stop (F5)",
    "Start (F10)": "Start (F10)",
    "Stop (F10)": "Stop (F10)",
    "Im Contest startet F10; F1 bis F8 senden erst im Durchgang.":
        "In the contest F10 starts; F1 to F8 only send during a run.",
    "Optionen dieser Übung": "Options for this exercise",
    "jeden Tag": "every day",
    "alle {days} Tage": "every {days} days",
    "Fach {n}": "Box {n}",
    "Fach {n}: {chars}": "box {n}: {chars}",
    "In der Lernkartei liegen ": "In the review box: ",
    ("Das Tagesziel stellst du jetzt unter „Einstellungen …“ ein (Karte „Üben“). Die Tagesübung "
     "beendet Esc oder F5 erst beim zweiten Druck; dafür gibt es den Knopf „Tagesübung beenden“. "
     "Alles Weitere steht unter Hilfe, Änderungen."):
        "You now set the daily goal under “Settings …” (“Practice” box). Esc or F5 only end the daily "
        "practice on the second press; there is an “End daily practice” button for that. Everything else "
        "is under Help, Changes.",
    ("Die Bandbedingungen klingen jetzt echter: Das Fading hat ab und zu tiefe Löcher, und zwischen "
     "den Zeichen wird das Rauschen lauter wie bei einem echten Empfänger. „leicht“ und „mittel“ sind "
     "dadurch etwas schwerer. Sind deine Werte mit Band schlechter als vorher, liegt das am Band, nicht "
     "an dir; für die Zeichenstatistik zählen Durchgänge mit Band weiterhin nicht. Alles Weitere steht "
     "unter Hilfe, Änderungen."):
        "Band conditions now sound more real: fading occasionally has deep holes, and between characters "
        "the noise gets louder, as with a real receiver. This makes “light” and “medium” a little harder. "
        "If your scores with band conditions are lower than before, that is the band, not you; runs with "
        "band conditions still don't count for the character statistics. Everything else is under Help, "
        "Changes.",
    ("Die bisherige Auswahl „Wörter“ heißt jetzt „Abkürzungen“; neu daneben steht „Klartext“ mit "
     "ausgeschriebenen englischen QSO-Wörtern (Wörter, Am Stück, Sprechen, Netzwerk). Nach Koch "
     "wechselt der Ausklang der Tagesübung zwischen Rufzeichen, einem QSO zum Kopfhören, einem "
     "Contest-Run und Bandbedingungen. Alles Weitere steht unter Hilfe, Änderungen."):
        "The former choice “Words” is now called “Abbreviations”; next to it is the new “Plain words” "
        "with English QSO words written out (Words, Non-stop, Speak, network). After Koch the daily "
        "practice wind-down changes between callsigns, a QSO for head copy, a contest run and band "
        "conditions. Everything else is under Help, Changes.",
    ("Die englische Ansage spricht jetzt mit einer neuen Stimme (LJ Speech). In der Hilfe steht ein "
     "neuer Reiter „Lizenzen“. Beim Band-Ausklang der Tagesübung zählt je Tag nur der erste ganze "
     "Durchgang. Alles Weitere steht unter Hilfe, Änderungen."):
        "English announcements now use a new voice (LJ Speech). The help has a new “Licenses” tab. In "
        "the band conditions wind-down of the daily practice only the first complete run of a day "
        "counts. Everything else is under Help, Changes.",
    ("Die Ansage ist verlässlicher: F11 wartet auf den Morseton, buchstabiert Satzzeichen in der "
     "Rückmeldung und hilft in aufgeklappten Listen. Die Hilfe ist mit Tab wieder erreichbar, Fenster "
     "nennen beim Öffnen den Fokus, und markierter Text ist besser lesbar. Alles Weitere steht unter "
     "Hilfe, Änderungen."):
        "Announcements are more reliable: F11 waits for the Morse tone, spells punctuation in the feedback "
        "and helps in open drop-down lists. The help can be reached with Tab again, windows announce the "
        "focus when they open, and selected text is easier to read. Everything else is under Help, Changes.",
    ("Die Rufzeichenliste lässt sich jetzt per Knopf laden (Reiter Einzeln, Rufzeichen). F11 kostet im "
     "Zeitlimit keine Antwortzeit mehr und buchstabiert im Contest das Call-Feld. Bei 200 % Schrift ist die "
     "Kopfleiste zugeklappt, damit die Übung ins Fenster passt. Neu im Reiter Statistik: die letzten 7 Tage "
     "im Vergleich zu den 30 davor, damit du siehst, ob du besser wirst. Alles Weitere steht unter Hilfe, "
     "Änderungen."):
        "The callsign list can now be loaded with a button (One by one tab, Callsigns). During the time limit "
        "F11 no longer costs answer time, and in Contest it spells the Call field. At 200 % font size the header "
        "is collapsed so the exercise fits in the window. New in the Statistics tab: the last 7 days compared "
        "with the 30 before, so you see whether you are getting better. Everything else is under Help, Changes.",
    ("Die erzeugten Stationen in QSO und Contest kommen jetzt von dort, wo du sitzt: Trag in den "
     "Einstellungen unter „Station“ deinen Locator ein (zum Beispiel JO41), sonst zählt das Land deines "
     "Rufzeichens. Die Länderliste ist von 19 auf 78 Länder gewachsen. Alles Weitere steht unter Hilfe, "
     "Änderungen."):
        "The stations generated in QSO and Contest now come from where you sit: enter your locator under "
        "“Station” in the settings (for example JO41), otherwise the country of your callsign counts. The "
        "country list has grown from 19 to 78 countries. Everything else is under Help, Changes.",
    ("Neu in den weiteren Optionen: der Haken „Wiedereinsteiger“ für alle, die CW früher konnten (die "
     "Tagesübung steigt schneller auf). Im Reiter Am Stück gibt es den Inhalt „Zahlen“, und neu ist "
     "das Diplom „High-Speed“. Alles Weitere steht unter Hilfe, Änderungen."):
        "New in the more options: the “Returning to CW” tick box for everyone who used to know CW (the daily "
        "practice moves up faster). The Non-stop tab has the content “Numbers”, and there is a new “High-Speed” "
        "award. Everything else is under Help, Changes.",
    ("Die Statistik nennt jetzt bei jedem Vergleich, aus wie vielen Zeichen er stammt, und F11 liest sie "
     "kürzer vor. Auf niedrigen Bildschirmen klappt die Kopfleiste von selbst zu, und das Fenster ist nie "
     "größer als der Bildschirm. Alles Weitere steht unter Hilfe, Änderungen."):
        "The statistics now say how many characters each comparison is based on, and F11 reads them out more "
        "briefly. On low screens the header collapses by itself, and the window is never larger than the "
        "screen. Everything else is under Help, Changes.",
    ("Unter einer gekürzten Tabelle steht bei großer Schrift, welche Zeilen zu sehen sind, und die Ansage "
     "nennt beim Tab in eine Tabelle die Zeilenzahl. Fehlermeldungen lesen den ganzen Pfad vor. Alles "
     "Weitere steht unter Hilfe, Änderungen."):
        "Below a shortened table, at large font sizes, a line says which rows are visible, and when you Tab "
        "into a table the announcement gives the number of rows. Error messages read the whole path. "
        "Everything else is under Help, Changes.",
    ("Die Vergleichszeile im Reiter Statistik nennt neue Zeichen. Tabellen sind bei großer Schrift "
     "niedriger, und die Ansage nennt beim Tab in eine Tabelle Name und erste Zeile zusammen. Die "
     "Rufzeichen-Auswahl bleibt im Durchgang fest. Alles Weitere steht unter Hilfe, Änderungen."):
        "The comparison line in the Statistics tab names new characters. Tables are shorter at large font "
        "sizes, and when you Tab into a table the announcement gives name and first row together. The "
        "callsign choice stays fixed during a run. Everything else is under Help, Changes.",
    ("Der Morsetrainer sichert deine Daten jetzt von selbst, höchstens einmal pro Woche beim Beenden "
     "(Einstellungen, Daten). Meldungen beim Start sind klarer, und das Rauschen in der Antwortpause "
     "bleibt gleich laut. Alles Weitere steht unter Hilfe, Änderungen."):
        "Morsetrainer now backs up your data by itself, at most once a week on exit (Settings, Data). "
        "Notices at start are clearer, and the noise in the answer pause stays equally loud. "
        "Everything else is under Help, Changes.",
    ("Die Sprungzeile im Reiter Statistik setzt jetzt den Fokus in den Abschnitt und sagt ihn an, auch mit "
     "Tastatur und Screenreader. Im Reiter Üben zeigt und spielt Lektion 1 beide neuen Zeichen, K und M. "
     "Alles Weitere steht unter Hilfe, Änderungen."):
        "The jump row in the Statistics tab now moves the focus into the section and announces it, also with "
        "keyboard and screen reader. In the Practice tab, lesson 1 shows and plays both new characters, K and M. "
        "Everything else is under Help, Changes.",
    ("Der Reiter Statistik hat oben eine Zeile „Springe zu“, jeder Abschnitt unten einen Knopf „Nach oben“. "
     "Der Beenden-Knopf der Tagesübung heißt im Reiter wie in der Leiste, und nach einer längeren Pause "
     "sagt die Zwischenkarte, wie viele früher sichere Zeichen gleich wieder saßen. Alles Weitere steht "
     "unter Hilfe, Änderungen."):
        "The Statistics tab has a “Jump to” row at the top, and every section a “Back to top” button at the "
        "bottom. The button that ends the daily practice has the same label in the tab as in the bar, and after "
        "a longer break the card says how many characters that used to be solid were right back. Everything "
        "else is under Help, Changes.",
    ("Neu unter „Einstellungen …“: der Haken „Entspannte Tagesübung“ (Aufwärmen ohne Zeitlimit). Das "
     "Wochenziel sind jetzt 8 Sterne, die Zeichentabelle der Statistik ist nach Fehlerquote sortiert, "
     "und die Lernkartei entscheidet erst ab 8 Versuchen. Strg+Q beendet das Programm, in der "
     "Tagesübung erst beim zweiten Druck. Alles Weitere steht unter Hilfe, Änderungen."):
        "New under “Settings …”: the tick box “Relaxed daily practice” (warm-up without a time limit). The "
        "weekly goal is now 8 stars, the character table in the statistics is sorted by error rate, and the "
        "review box decides only from 8 attempts. Ctrl+Q quits the program, in the daily practice only on "
        "the second press. Everything else is under Help, Changes.",
    ("Die Datenbank ist sicherer: Ein Hinweis meldet Daten von einer neueren Version, vor einem "
     "Format-Wechsel bleibt eine Kopie liegen, und ein beschädigtes Journal geht nicht mehr verloren. "
     "Alles Weitere steht unter Hilfe, Änderungen."):
        "The database is safer: a notice reports data from a newer version, a copy is left behind before a "
        "format change, and a damaged journal is no longer lost. Everything else is under Help, Changes.",
    "Durchgang beendet: {correct} von {total} Zeichen richtig ({share} %).":
        "Run finished: {correct} of {total} characters correct ({share} %).",
    "{n} von {need} Zeichen, Ziel {pct} %, dann Gruppen": "{n} of {need} characters, goal {pct} %, then Groups",
    "{n} Zeichen, {share} % richtig (Ziel {pct} %), dann Gruppen": "{n} characters, {share} % correct (goal {pct} %), then Groups",
    "≈ {cpm} ZpM effektiv": "≈ {cpm} CPM effective",
    "Wiederholen (Leertaste)": "Repeat (space bar)",
    "Bereit. Start mit F10.": "Ready. Start with F10.",
    "Bereit. Start mit F5.": "Ready. Start with F5.",
    "Enter bestätigt": "Enter confirms",
    "Nach dem letzten Zeichen automatisch fertig, sonst Enter":
        "Done automatically after the last character, otherwise Enter",
    "Auflösen (Enter)": "Reveal (Enter)",
    "Gewusst (J)": "Knew it (J)",
    "Nicht gewusst (N)": "Didn't know (N)",
    "Ungültige Dauer, Geschwindigkeit oder Tonhöhe!": "Invalid duration, speed or pitch!",
    "Ungültige Dauer!": "Invalid duration!",
    "Achtung: {text}": "Attention: {text}",
    "Gestoppt.": "Stopped.",
    "{wpm} WPM effektiv": "{wpm} WPM effective",
    "Bestwert {best}, zuletzt {tempo}": "best {best}, last {tempo}",
    "Mittel {best}, zuletzt {tempo}": "median {best}, last {tempo}",
    "aktuell {tempo}": "now {tempo}",
    "Restzeit {time}": "Time left {time}",
    "Zeit abgelaufen – letzte Eingabe noch": "Time is up – last answer still counts",
    " – selbst bewertet, zählt nicht für Gesamtstatistik und Lektion":
        " – self-assessed, does not count for overall statistics and lesson",
    "Zeit abgelaufen – Durchgang ausgewertet.": "Time is up – session evaluated.",
    "Höre zu…": "Listen…",
    "Höre zu… (Wiederholung)": "Listen… (repeat)",
    "Gewusst? J oder N": "Knew it? J or N",
    "Erkannt? Enter löst auf.": "Recognised? Enter reveals.",
    "Deine Eingabe? (für die Lektion zügig: {limit} s)": "Your answer? (quick for the lesson: {limit} s)",
    "Deine Eingabe? ({limit})": "Your answer? ({limit})",
    "zügig: {limit} s": "quick: {limit} s",
    "zügig: in {first} s anfangen, dann {typing} s zum Tippen": "quick: start within {first} s, then {typing} s to type",
    "Zügig heißt hier: in {first} Sekunden anfangen, dann {typing} Sekunden je Zeichen zum Tippen.":
        "Quick means here: start within {first} seconds, then {typing} seconds per character to type.",
    "Art": "Type",
    "Mit dem aktuellen Zeichensatz: {count} von {total} Wendungen":
        "With the current character set: {count} of {total} phrases",
    "Nur {count} Wendungen mit diesen Zeichen": "Only {count} phrases with these characters",
    "Übe bis dahin mit Wörtern.": "Practise with words until then.",
    "Deine Eingabe?": "Your answer?",
    "Wird nach dem Ton ausgewertet…": "Evaluated after the tone…",
    "(zu langsam – keine Punkte)": "(too slow – no points)",
    "(zu langsam – Tempo sinkt)": "(too slow – speed goes down)",
    "(mit Wiederholen – Tempo sinkt)": "(with repeat – speed goes down)",
    "(zu langsam)": "(too slow)",
    "(zu langsam – zählt nicht für die Lektion)": "(too slow – does not count for the lesson)",
    "(mit Wiederholen – zählt nicht für die Lektion)": "(with repeat – does not count for the lesson)",
    "Richtig: {text}": "Correct: {text}",
    "Lösung: {text}": "Solution: {text}",
    "Leider falsch – hör noch einmal hin.": "Wrong – listen again.",
    "gesendet": "sent",
    "getippt": "typed",
    "– fehlt/zu viel, ^ falsch": "– missing/extra, ^ wrong",
    "Hör dir die Lösung noch einmal an…": "Listen to the solution again…",
})

# --- modes/group_mode.py ---
EN.update({
    "Gruppenlänge von": "Group length from",
    "bis": "to",
    "Länge wächst mit ({longer}× richtig: länger, {shorter} Fehler: kürzer)":
        "Length adapts ({longer}× correct: longer, {shorter} errors: shorter)",
    "Kein gültiges Zeichen im Zeichensatz!": "No valid character in the character set!",
    "Ungültige Gruppenlänge!": "Invalid group length!",
    "Die Gruppenlänge muss zwischen 1 und 10 liegen!": "The group length must be between 1 and 10!",
    "Gruppenlänge „von“ darf nicht größer als „bis“ sein!": "Group length “from” must not be greater than “to”!",
    " – länger, weiter so!": " – longer, keep it up!",
    " – etwas kürzer": " – a bit shorter",
    "Aktuelle Gruppenlänge: {length}": "Current group length: {length}",
})

# --- modes/word_mode.py ---
EN.update({
    "Es kommen CW-Abkürzungen, Q-Gruppen und Wörter aus QSOs, unter „Art“ auch ganze "
    "Wendungen und Zahlen – nur, was aus den Zeichen oben besteht. Mit jeder Koch-Lektion werden es mehr.":
        "You get CW abbreviations, Q codes and words from QSOs, under “Type” also whole "
        "phrases and numbers – only what is made of the characters above. Every Koch lesson adds more.",
    "Eigene Wörter bearbeiten": "Edit own words",
    "Mit dem aktuellen Zeichensatz: {count} von {total} Wörtern": "With the current character set: {count} of {total} words",
    " (davon {n} eigene)": " ({n} of them your own)",
    "Übersprungen in {file}: ": "Skipped in {file}: ",
    " und {n} weitere": " and {n} more",
    "{file} lässt sich nicht öffnen: {error}": "Cannot open {file}: {error}",
    " – genug gibt es ab Koch-Lektion {lesson}": " – there are enough from Koch lesson {lesson}",
    "Nur {count} Wörter mit diesen Zeichen": "Only {count} words with these characters",
    "Übe bis dahin mit Gruppen.": "Until then, practise with groups.",
    "Neu: Wörter jetzt mit „Erst merken“ – erst das ganze Wort hören, "
    "dann tippen. Umstellbar unter Eingabe.":
        "New: words now use “Listen first” – hear the whole word first, "
        "then type. You can change this under Input.",
    "# Eigene Wörter für „Wörter“ (Reiter Einzeln) und „Am Stück“ im Morsetrainer.\n"
    "#\n"
    "# Ein Wort pro Zeile, optional mit Bedeutung nach dem ersten „=“, die nach\n"
    "# der Antwort angezeigt wird. Zeilen mit # sind Kommentare. Groß- und\n"
    "# Kleinschreibung ist egal, Ä/Ö/Ü/ß werden zu AE/OE/UE/SS. Wörter mit\n"
    "# Leerzeichen oder Zeichen, die es nicht im Morsecode gibt, werden\n"
    "# übersprungen. Die Wörter kommen zu den eingebauten dazu; steht hier ein\n"
    "# eingebautes Wort mit Bedeutung, gilt deine Bedeutung.\n"
    "#\n"
    "# Nach dem Speichern den Durchgang neu starten.\n"
    "#\n"
    "# Beispiele:\n"
    "# DARC = Deutscher Amateur-Radio-Club\n"
    "# OV = Ortsverband\n"
    "# SOTA = Summits on the Air\n":
        "# Your own words for “Words” (One by one tab) and “Non-stop” in Morsetrainer.\n"
        "#\n"
        "# One word per line, optionally with a meaning after the first “=”, which\n"
        "# is shown after the answer. Lines starting with # are comments. Upper and\n"
        "# lower case do not matter, Ä/Ö/Ü/ß become AE/OE/UE/SS. Words with spaces\n"
        "# or characters that do not exist in Morse code are skipped. The words are\n"
        "# added to the built-in ones; if a built-in word with a meaning appears\n"
        "# here, your meaning is used.\n"
        "#\n"
        "# After saving, restart the session.\n"
        "#\n"
        "# Examples:\n"
        "# ARRL = American Radio Relay League\n"
        "# POTA = Parks on the Air\n"
        "# SOTA = Summits on the Air\n",
})

# --- modes/callsign_mode.py ---
EN.update({
    "Präfix-Filter:": "Prefix filter:",
    "(leer = alle)": "(empty = all)",
    "Nur gelernte Zeichen (Zeichensatz oben)": "Only learned characters (character set above)",
    "Anhänge und Gast-Präfixe (/P, /M, OE/…, gelegentlich)": "Suffixes and guest prefixes (/P, /M, OE/…, occasionally)",
    "▶ Verpasste nachhören (F6)": "▶ Replay missed (F6)",
    "▶ Verpasste nachhören ({n}, F6)": "▶ Replay missed ({n}, F6)",
    "Liste: {n} Rufzeichen": "List: {n} callsigns",
    "Noch keine Rufzeichenliste – die Rufzeichen werden nach Muster erfunden.":
        "No callsign list yet – callsigns are made up from patterns.",
    "Zu wenige echte Rufzeichen aus deinen Zeichen – es werden passende erfunden.":
        "Too few real callsigns from your characters – matching ones are made up.",
    "Rufzeichenliste aktualisieren": "Update callsign list",
    "Liste aktualisieren": "Update list",
    "Rufzeichenliste laden (supercheckpartial.com)": "Load callsign list (supercheckpartial.com)",
    "Die Rufzeichenliste lässt sich nach der Übung laden.":
        "The callsign list can be loaded after the exercise.",
    "Rufzeichenliste wird geladen …": "Loading callsign list …",
    "Rufzeichenliste nicht geladen.": "Callsign list not loaded.",
    "Technisch: {detail}": "Technical: {detail}",
    "Keine Verbindung zu supercheckpartial.com (Internet oder Proxy).":
        "No connection to supercheckpartial.com (internet or proxy).",
    "supercheckpartial.com antwortet nicht.": "supercheckpartial.com does not respond.",
    "Keine sichere Verbindung zu supercheckpartial.com möglich (Zertifikate fehlen).":
        "No secure connection to supercheckpartial.com possible (certificates missing).",
    "supercheckpartial.com meldet Fehler {code}.": "supercheckpartial.com reports error {code}.",
    "Die Übertragung ist abgebrochen.": "The transfer was interrupted.",
    "Die geladene Datei ist viel zu groß für eine Rufzeichenliste.":
        "The downloaded file is far too large for a callsign list.",
    "Statt der Rufzeichenliste kam etwas anderes, etwa die Anmeldeseite eines WLANs.":
        "Something other than the callsign list arrived, such as a Wi-Fi login page.",
    "Die Liste lässt sich nicht speichern: kein Schreibrecht, oder ein anderes Programm hat die Datei geöffnet.":
        "The list cannot be saved: no write permission, or another program has the file open.",
    "Die Liste lässt sich nicht speichern (Datenträger voll?).": "The list cannot be saved (disk full?).",
    "Unerwarteter Fehler beim Laden.": "Unexpected error while loading.",
    "Die bisherige Liste bleibt. Später noch einmal versuchen, oder MASTER.SCP von supercheckpartial.com im "
    "Browser laden und als callsigns.scp in den Datenordner legen (Einstellungen … → Daten → Datenordner öffnen).":
        "The previous list stays. Try again later, or download MASTER.SCP from supercheckpartial.com in the "
        "browser and save it as callsigns.scp in the data folder (Settings … → Data → Open data folder).",
    "Rufzeichenliste geladen: {n} Rufzeichen.": "Callsign list loaded: {n} callsigns.",
    "Bestwert {score} Punkte": "Best score {score} points",
    " (Start {tempo})": " (start {tempo})",
    "Nachhören beendet. F6 fängt von vorn an.": "Replay finished. F6 starts again.",
    "Nachhören angehalten. F6 fängt von vorn an.": "Replay stopped. F6 starts again.",
    " · ohne QRM/QRN": " · without QRM/QRN",
    "Verpasst {n}/{total} – hör hin…": "Missed {n}/{total} – listen…",
    "Verpasst {n}/{total}: {call}": "Missed {n}/{total}: {call}",
    " (zu langsam)": " (too slow)",
    " (du: {typed})": " (you: {typed})",
    " (nichts getippt)": " (nothing typed)",
    " · F6 nochmal, F7 von vorn, Esc Stopp": " · F6 again, F7 from the start, Esc stop",
    "Rufzeichen {n}/{total} · {score} Punkte": "Callsign {n}/{total} · {score} points",
    "Rufz: {score} Punkte, {correct} von {total} richtig": "RufZ: {score} points, {correct} of {total} correct",
    " – neuer Bestwert!": " – new best!",
    "Rufz abgebrochen nach {n} Rufzeichen ({score} Punkte, nicht gewertet).":
        "RufZ aborted after {n} callsigns ({score} points, not counted).",
    " · passend: {n}": " · matching: {n}",
    "Der Rufz-Durchgang braucht eine Eingabe – Mitschreiben oder Erst merken.":
        "The RufZ run needs typed input – Copy while listening or Listen first.",
    "Für Rufzeichen braucht der Zeichensatz Buchstaben und eine Ziffer.":
        "Callsigns need letters and a digit in the character set.",
    "Die erste Ziffer kommt mit Koch-Lektion {lesson}.": "The first digit comes with Koch lesson {lesson}.",
    "Weitere Lektionen lernen oder „Nur gelernte Zeichen“ ausschalten.":
        "Learn more lessons or switch off “Only learned characters”.",
    "Präfix-Filter erweitern.": "Widen the prefix filter.",
    "Nur {n} passende Rufzeichen.": "Only {n} matching callsigns.",
})

# --- modes/content.py, modes/continuous_mode.py ---
EN.update({
    "Zahlen": "Numbers",
    "Zahl": "Number",
    "Rapport": "Signal report",
    "CQ-Zone": "CQ zone",
    "Seriennummer": "Serial number",
    "Kurzzahl (5NN = 599, T = 0)": "Short number (5NN = 599, T = 0)",
    "Frequenz in kHz": "Frequency in kHz",
    "Frequenz in MHz": "Frequency in MHz",
    "Leistung in Watt": "Power in watts",
    "Uhrzeit in UTC": "Time in UTC",
    "Jahr": "Year",
    "Bedeutung:": "Meaning:",
    "Zahlen brauchen mindestens vier Ziffern im Zeichensatz": "Numbers need at least four digits in the character set",
    "Zu wenige Wörter mit diesen Zeichen – erst mit Gruppen üben.":
        "Too few words with these characters – practise with groups first.",
    "Zu wenige Wendungen mit diesen Zeichen": "Too few phrases with these characters",
    "Rufzeichen brauchen eine Ziffer im Zeichensatz (ab Koch-Lektion 23).":
        "Callsigns need a digit in the character set (from Koch lesson 23).",
    "Zu wenige Rufzeichen mit diesen Zeichen (callsigns.scp fehlt oder Zeichensatz zu klein).":
        "Too few callsigns with these characters (callsigns.scp missing or character set too small).",
    "QSO-Klartext braucht alle Buchstaben und Ziffern, es fehlen noch: {missing}":
        "QSO plain text needs all letters and digits, still missing: {missing}",
    "Zufallszeichen": "Random characters",
    "Wendungen": "Phrases",
    "gemischt": "mixed",
    "Dazu jede dritte Sequenz eine von {n} Wendungen": "Plus every third sequence one of {n} phrases",
    "Für Wendungen reichen die Zeichen noch nicht.": "Not enough characters for phrases yet.",
    "QSO-Klartext": "QSO plain text",
    "Anzahl QSOs:": "Number of QSOs:",
    "Am Stück (ohne Pause, feste Dauer)": "Non-stop (no pauses, fixed duration)",
    "Die Gruppen kommen ohne Pause wie im Reiter „Am Stück“, alle tippen fortlaufend mit, ohne "
    "Enter. Ausgewertet wird am Ende; eine Taste zählt nur, wenn sie zeitlich zum Zeichen passt. Die "
    "Lösungen stehen danach nummeriert unter „Auflösung“.":
        "The groups come without pauses as in the “Non-stop” tab, everyone types along continuously, "
        "without Enter. Scoring happens at the end; a key only counts if it fits the character in time. "
        "Afterwards the solutions are listed by number under “Solutions”.",
    "Am Stück geht nicht mit eigenem Text – Gruppen wählen.":
        "Non-stop does not work with own text – choose groups.",
    "Am Stück – noch {time}": "Non-stop – {time} left",
    "Nachtippen…": "Finishing typing…",
    "Läuft – höre zu und tippe mit, ohne Enter…": "Running – listen and type along, without Enter…",
    "{correct} von {total} Gruppen richtig, {share:.0%} der Zeichen":
        "{correct} of {total} groups correct, {share:.0%} of the characters",
    "Der Ton läuft durch, ohne auf dich zu warten. Tippe mit, was du erkennst "
    "– auch wenn du mal hinterherhinkst. Jede Taste zählt sofort, Korrigieren geht nicht: "
    "Unklares auslassen und beim nächsten Zeichen weitermachen. Leerzeichen und Enter "
    "braucht es nicht. Auswertung erfolgt beim Stoppen. F5 startet und stoppt, Esc stoppt.":
        "The audio keeps running without waiting for you. Type what you recognise "
        "– even if you fall behind. Every key counts at once, there is no correcting: skip what "
        "was unclear and go on with the next character. No space or Enter needed. "
        "Evaluation happens when you stop. "
        "F5 starts and stops, Esc stops.",
    "Inhalt:": "Content:",
    "Gruppen zu": "Groups of",
    "Einheit|Zeichen": "characters",
    "(mit Wortpause dazwischen; 0 = durchgehend)": "(with a word gap in between; 0 = continuous)",
    "Auswertung (letzte {n} Zeichen)": "Evaluation (last {n} characters)",
    "Alles in eigenem Fenster": "Everything in a separate window",
    "Am Stück – ganze Auswertung": "Non-stop – full evaluation",
    "Nur gesendeter Text": "Sent text only",
    "Erscheint nach dem Stoppen.": "Appears after stopping.",
    "Gesendet: {n} Zeichen": "Sent: {n} characters",
    "Läuft – höre zu und tippe mit…": "Running – listen and type along…",
    " · vorläufige Trefferquote (letzte {n}): {pct:.0f}%": " · provisional accuracy (last {n}): {pct:.0f}%",
    " · vorläufige Trefferquote: {pct:.0f}%": " · provisional accuracy: {pct:.0f}%",
    "Zeit abgelaufen – tippe die letzten Zeichen noch ein…": "Time is up – type the last characters…",
    "Werte aus…": "Evaluating…",
    "– fehlt/zu viel, ^ falsch oder nicht rechtzeitig": "– missing/extra, ^ wrong or not in time",
})

# --- modes/single_mode.py ---
EN.update({
    "Zeitlimit (richtet sich nach deinem Tempo)": "Time limit (follows your speed)",
    "Verlauf (letzte {n})": "History (last {n})",
    "So klingt {char} – und so {typed} (dein Tipp):": "This is {char} – and this is {typed} (your answer):",
    "So klingt {char}:": "This is {char}:",
    "Zeitlimit angehalten: Dieses Zeichen zählt jetzt nicht und kommt später wieder.":
        "Time limit paused: this character does not count now and will come again later.",
    "Zu langsam: war {char}": "Too slow: it was {char}",
    "(Limit {limit} s)": "(limit {limit} s)",
    "{char} – erst nach Wiederholung, kommt gleich noch mal": "{char} – only after a repeat, it will come again soon",
    ", Limit {limit} s": ", limit {limit} s",
    "Falsch: war {char}, du: {typed}": "Wrong: it was {char}, you: {typed}",
})

# --- modes/listen_mode.py ---
EN.update({
    "Ohne Tastatur üben: Du hörst das Morsezeichen und sagst in der Pause laut, was du "
    "erkannt hast. Dann sagt eine Stimme die Lösung an. Sprechen statt tippen trainiert "
    "das Klangbild – und geht auch beim Spazierengehen. Als MP3 gespeichert läuft die "
    "Übung auf Handy oder im Auto. F5 startet und stoppt, Leertaste wiederholt.":
        "Practise without a keyboard: you hear the Morse code and say out loud during the pause "
        "what you recognised. Then a voice announces the solution. Speaking instead of typing trains "
        "the sound pattern – and also works on a walk. Saved as MP3, the exercise runs on your phone "
        "or in the car. F5 starts and stops, space bar repeats. The voice is German.",
    "Anzahl:": "Count:",
    "Denkpause:": "Thinking pause:",
    "s (+0,3 s je Zeichen)": "s (+0.3 s per character)",
    "Wörter und Wendungen als Ganzes ansagen": "Announce words and phrases as a whole",
    "Beim Buchstabieren mit Bedeutung": "Add the meaning when spelling",
    "Danach noch einmal morsen": "Send the Morse code again afterwards",
    "Als MP3 speichern…": "Save as MP3…",
    "Ungültige Anzahl, Pause, Geschwindigkeit oder Tonhöhe!": "Invalid count, pause, speed or pitch!",
    "Stimme wird geladen…": "Loading voice…",
    "Fertig: {n} Einträge.": "Done: {n} items.",
    "Hör zu …": "Listen …",
    "Sag es laut …": "Say it out loud …",
    "Lösung:": "Solution:",
    "Übung als MP3 speichern": "Save exercise as MP3",
    "Abbrechen": "Cancel",
    "MP3 wird erstellt …": "Creating MP3 …",
    "MP3 abgebrochen.": "MP3 cancelled.",
    "Gespeichert: {path} ({minutes:.0f} Min.)": "Saved: {path} ({minutes:.0f} min)",
})

# --- modes/run_mode.py ---
EN.update({
    "Mein Call": "My call",
    "Sein Call": "Their call",
    "Du bist die Run-Station: F1 ruft CQ, nimm ein Rufzeichen auf, gib mit Enter den "
    "Austausch, trag seinen Austausch ein und logge mit Enter (TU). "
    "Am Ende wird dein Log mit dem verglichen, was wirklich gesendet wurde.":
        "You are the running station: F1 calls CQ, copy a callsign, send the exchange with Enter, "
        "enter the caller's exchange and log with Enter (TU). "
        "At the end your log is compared with what was actually sent.",
    "Contest:": "Contest:",
    "Mein Rufzeichen:": "My callsign:",
    "Mein Austausch:": "My exchange:",
    "Aktivität:": "Activity:",
    "Anrufer gleichzeitig (ca.)": "simultaneous callers (approx.)",
    "Anrufer:": "Callers:",
    "Tempo ±": "Speed ±",
    "WPM, Tonhöhe ±": "WPM, pitch ±",
    "Wenig Tonhöhen-Streuung = dichtes Pile-up nahe deiner Frequenz. "
    "F10 startet und beendet den Contest.":
        "Little pitch spread = dense pile-up close to your frequency. "
        "F10 starts and ends the contest.",
    "Eingabe": "Entry",
    "Enter sendet die passende nächste Nachricht (leer: CQ, mit Call: Austausch, mit "
    "Austausch: TU + loggen). Call nach dem Austausch korrigiert: Enter sendet „Call TU“ "
    "und loggt. Call mit „?“ (z. B. DL1? oder DL?ABC) fragt nur nach. "
    "Achtung: Anrufer antworten manchmal auch auf ein fast richtiges Call. "
    "Esc stoppt deine Sendung, F10 beendet den Contest, Leertaste wechselt das Feld. "
    "Ins Feld „Austausch“ gehört nur sein Austausch, ohne 5NN (z. B. 14).":
        "Enter sends the next appropriate message (empty: CQ, with call: exchange, with "
        "exchange: TU + log). Call corrected after the exchange: Enter sends “Call TU” "
        "and logs. A call with “?” (e.g. DL1? or DL?ABC) only asks. "
        "Note: callers sometimes answer to an almost correct call too. "
        "Esc stops your transmission, F10 ends the contest, space bar switches the field. "
        "The “Exchange” field takes only their exchange, without 5NN (e.g. 14).",
    "Nr": "No.",
    "Ergebnis": "Result",
    "laufende Nummer (automatisch)": "serial number (automatic)",
    "CQ-Zone": "CQ zone",
    "ITU-Zone oder Verband": "ITU zone or society",
    "dein DOK": "your DOK",
    "Bundesstaat": "state",
    "Leistung (z. B. 100, KW)": "power (e.g. 100, KW)",
    "Bitte ein gültiges eigenes Rufzeichen eintragen.": "Please enter a valid callsign of your own.",
    "Bitte deinen Austausch eintragen.": "Please enter your exchange.",
    "Ungültige Einstellung (WPM, Tonhöhe, Aktivität, Dauer oder Anrufer).":
        "Invalid setting (WPM, pitch, activity, duration or callers).",
    "Läuft – F1 oder Enter ruft CQ.": "Running – F1 or Enter calls CQ.",
    "Austausch falsch": "exchange wrong",
    "Beendet: {correct} von {total} QSOs richtig geloggt": "Finished: {correct} of {total} QSOs logged correctly",
    "Beendet.": "Finished.",
    "Zeit abgelaufen. ": "Time is up. ",
    "QSOs: {total} · richtig: {correct} · Rate: {rate:.0f}/h": "QSOs: {total} · correct: {correct} · rate: {rate:.0f}/h",
    " · Rest {time}": " · left {time}",
    "Erst ein Rufzeichen ins Call-Feld eintragen.": "Enter a callsign in the call field first.",
    "Sende: {text} – nicht geloggt ({missing} fehlt)": "Sending: {text} – not logged ({missing} missing)",
    "Sende: {text}": "Sending: {text}",
    "Abgebrochen.": "Aborted.",
    "NIL – keine Station hat dir einen Austausch gegeben": "NIL – no station gave you an exchange",
    " (ähnlich ruft: {call})": " (similar call: {call})",
    "Busted – richtig: {call}": "Busted – correct: {call}",
    "Austausch falsch – richtig: {exchange}": "Exchange wrong – correct: {exchange}",
})

# --- modes/network_mode.py ---
EN.update({
    "Netzwerk": "Network",
    "Eigener Text": "Own text",
    "Abgelehnt: Der Trainer nutzt eine andere Programmversion.":
        "Rejected: the trainer is using a different program version.",
    "Abgelehnt: PIN falsch.": "Rejected: wrong PIN.",
    "Abgelehnt: Name fehlt oder ist schon vergeben.": "Rejected: name missing or already taken.",
    "Üben in der Gruppe im lokalen Netz (Kursraum, Clubheim): Der Trainer gibt vor, alle hören "
    "dieselbe Sequenz über den eigenen Kopfhörer und tippen mit. Übertragen wird nur Text, der "
    "Ton entsteht auf jedem Rechner selbst.":
        "Practise as a group on the local network (classroom, club station): the trainer sets the pace, "
        "everyone hears the same sequence on their own headphones and copies it. Only text is sent; the "
        "sound is generated on each computer.",
    "Ich bin:": "I am:",
    "Teilnehmer": "Participant",
    "Mehrzahl|Teilnehmer": "Participants",
    "Trainer": "Trainer",
    "Sitzung": "Session",
    "Name der Sitzung:": "Session name:",
    "Morsekurs": "Morse class",
    "Port:": "Port:",
    "Sitzung öffnen": "Open session",
    "Sitzung schließen": "Close session",
    "Die Teilnehmer finden die Sitzung über „Suchen“ oder geben die Adresse ein. Beim ersten "
    "Öffnen fragt unter Windows eventuell die Firewall – für private Netzwerke zulassen.":
        "Participants find the session with “Search” or enter the address. The first time, the Windows "
        "firewall may ask – allow it for private networks.",
    "Übung": "Exercise",
    "Anzahl Sequenzen:": "Number of sequences:",
    "(0 = bis Stop)": "(0 = until Stop)",
    "Antwortzeit:": "Answer time:",
    "s nach dem Ton": "s after the tone",
    "Automatisch weiter, sobald alle geantwortet haben oder die Zeit um ist":
        "Continue automatically once everyone has answered or time is up",
    "Auch an diesem Rechner abspielen": "Also play on this computer",
    "Ton für alle nur über diesen Rechner (Lautsprecher)": "Sound for everyone only from this computer (speakers)",
    "Anfangs- und Schlusszeichen senden (VVV = und +)": "Send start and end signs (VVV = and +)",
    "Alle hören denselben Lautsprecher, die Teilnehmer-Rechner bleiben stumm und dienen nur zum Eintippen – "
    "ohne Kopfhörer und ohne Versatz zwischen den Rechnern. Die Lösung kommt dann einmal für alle, wenn jemand "
    "sie nicht flüssig hatte.":
        "Everyone hears the same speakers; the participants' computers stay silent and are only used for "
        "typing – no headphones and no offset between computers. The solution is then played once for "
        "everyone if someone did not have it fluently.",
    "(Lautsprecher)": "(speakers)",
    "Eine Zeile je Sequenz, in dieser Reihenfolge; Leerzeichen werden als Wortabstand gesendet, "
    "aber nicht gewertet. Betriebszeichen: + für AR, ( für KN, * für SK, # für BK – "
    "so tippen es auch die Teilnehmer.":
        "One line per sequence, in this order; spaces are sent as word gaps but not scored. Prosigns: "
        "+ for AR, ( for KN, * for SK, # for BK – participants type them the same way.",
    "Die Antwortzeit ist die harte Grenze. Als flüssig zählt eine richtige Antwort nur beim ersten "
    "Hören und innerhalb von 1,5 s plus 0,6 s je Zeichen nach dem Ton – wer länger braucht, zählt "
    "vermutlich mit.":
        "The answer time is the hard limit. A correct answer only counts as fluent on the first hearing "
        "and within 1.5 s plus 0.6 s per character after the tone – anyone taking longer is probably "
        "counting dits and dahs.",
    "Lösung vorspielen, wenn sie nicht flüssig richtig war": "Play the solution if it was not fluently correct",
    "Zeichentempo {wpm} WPM: So langsame Zeichen lassen sich mitzählen. Besser schnelle Zeichen "
    "mit längeren Pausen (Farnsworth).":
        "Character speed {wpm} WPM: characters this slow can be counted. Better use fast characters "
        "with longer gaps (Farnsworth).",
    "Flüssig": "Fluent",
    "Hinweis: Die Zeichen kamen mit {wpm} WPM, so langsam lassen sie sich mitzählen. Besser mit "
    "Koch-Tempo {rec}/{eff} weiterüben, damit sich das Klangbild einprägt. Für das Koch-Diplom "
    "zählen Läufe erst ab {min} WPM Zeichentempo.":
        "Note: the characters were sent at {wpm} WPM – that slow, they can be counted. Better keep "
        "practising at Koch speed {rec}/{eff} so the sound pattern sticks. For the Koch award, runs "
        "count only from {min} WPM character speed.",
    "(wiederholt)": "(repeated)",
    "(langsam)": "(slow)",
    "(mit Wiederholung – zählt nicht als flüssig)": "(after a repeat – does not count as fluent)",
    "(zu langsam – zählt nicht als flüssig)": "(too slow – does not count as fluent)",
    "Sequenzen flüssig": "Sequences fluent",
    "Weiter (F7)": "Next (F7)",
    "Für alle wiederholen (F6)": "Repeat for everyone (F6)",
    "Häufigste Fehler": "Most common errors",
    "In eigenem Fenster": "In a separate window",
    "Die Tabelle ist in einem eigenen Fenster.": "The table is in a separate window.",
    "Zurückholen": "Bring back",
    "Teilnehmer – {session}": "Participants – {session}",
    "Schwächste Zeichen": "Weakest characters",
    "Einen Teilnehmer anklicken, um seine Fehler zu sehen.": "Click a participant to see their errors.",
    "{name}: Fehler {confusions} · schwächste Zeichen {weak}": "{name}: errors {confusions} · weakest characters {weak}",
    "{tempo}: {share:.0%} der Sequenzen flüssig": "{tempo}: {share:.0%} of sequences fluent",
    "Tempo kann steigen.": "speed can go up.",
    "Tempo lieber senken.": "better lower the speed.",
    "Tempo passt.": "speed is right.",
    "+1 WPM effektiv": "+1 WPM effective",
    "−1 WPM effektiv": "−1 WPM effective",
    "Tempo {before} → {after}, ab der nächsten Sequenz.": "Speed {before} → {after}, from the next sequence.",
    "Öffne eine Sitzung, damit sich Teilnehmer anmelden können.": "Open a session so participants can join.",
    "Status": "Status",
    "Aktuelle Antwort": "Current answer",
    "Zeit (s)": "Time (s)",
    "Als CSV speichern": "Save as CSV",
    "Verbinden": "Connect",
    "Name/Rufzeichen:": "Name/callsign:",
    "PIN:": "PIN:",
    "Trainer:": "Trainer:",
    "Suchen": "Search",
    "Suchen:": "Search:",
    "Suchen in der Hilfe": "Search the help",
    "Strg+F, Enter: nächster Treffer": "Ctrl+F, Enter: next match",
    "nicht gefunden": "not found",
    "Treffer {n} von {total}": "Match {n} of {total}",
    "Adresse wie beim Trainer angezeigt, z. B. 192.168.1.20 (anderer Port: 192.168.1.20:7400).":
        "Address as shown on the trainer's screen, e.g. 192.168.1.20 (other port: 192.168.1.20:7400).",
    "Suche den Trainer oder gib seine Adresse ein.": "Search for the trainer or enter their address.",
    "Ungültiger Port (1024–65535).": "Invalid port (1024–65535).",
    "Port {port} lässt sich nicht öffnen: {error}": "Cannot open port {port}: {error}",
    "Adresse {address} · PIN {pin}": "Address {address} · PIN {pin}",
    "Warte auf Teilnehmer…": "Waiting for participants…",
    "Sitzung geschlossen.": "Session closed.",
    "Zu oft falsche PIN von {host} – 1 Minute gesperrt.": "Wrong PIN from {host} too often – locked for 1 minute.",
    "Entfernen": "Remove",
    "Teilnehmer entfernen": "Remove participant",
    "{name} entfernen? Dieser Rechner kann sich bis zum Schließen der Sitzung nicht wieder anmelden.":
        "Remove {name}? This computer cannot log in again until the session is closed.",
    "{name} entfernt.": "{name} removed.",
    "Ungültige Anzahl, Antwortzeit, Schreibpause oder Gruppenlänge!":
        "Invalid count, answer time, writing pause or group length!",
    "Ablauf:": "Flow:",
    "Warten auf Antworten": "Wait for answers",
    "Fester Takt (Mitschreiben auf Papier)": "Fixed pace (copying on paper)",
    "Schreibpause:": "Writing pause:",
    "s nach dem Ton, gleich für jede Sequenz": "s after the tone, the same for every sequence",
    "Die nächste Sequenz kommt nach Ton und Schreibpause, egal wer geantwortet hat. Lösungen gibt es erst am "
    "Ende unter „Auflösung“ – dort lassen sie sich auch anhören. Besser Blöcke von 20–25 Sequenzen mit "
    "Auflösung dazwischen als „bis Stop“. Wer ohne Rechner mitschreibt, hört den Ton über die Lautsprecher "
    "dieses Rechners. Die Mitschrift lässt sich danach abtippen: am eigenen Rechner oder hier unter "
    "„Papierbogen eintragen“ – gewertet ohne Zeit.":
        "The next sequence comes after the tone and the writing pause, whoever has answered. Solutions are "
        "shown only at the end under “Solutions” – you can listen to them there, too. Blocks of 20–25 "
        "sequences with solutions in between work better than “until Stop”. Anyone copying without a computer "
        "hears the tone from this computer's speakers. The copy can be typed in afterwards: on one's own "
        "computer or here under “Enter paper sheet” – scored without timing.",
    "Antwortbogen drucken": "Print answer sheet",
    "Papierbogen eintragen": "Enter paper sheet",
    "Papier": "Paper",
    "Papierbogen eintragen – {session}": "Enter paper sheet – {session}",
    "Übernehmen": "Apply",
    "Je Nummer die Zeile vom Zettel, leer = verpasst. Enter springt zur nächsten Nummer. Gewertet wird "
    "richtig oder falsch, ohne Zeit – nicht als flüssig und nicht für die Tempo-Empfehlung.":
        "For each number the line from the sheet, empty = missed. Enter jumps to the next number. Scored as "
        "right or wrong without timing – not as fluent and not for the speed advice.",
    "„{name}“ hat schon am Rechner geantwortet – anderen Namen wählen.":
        "“{name}” has already answered on a computer – choose another name.",
    "Bogen von {name}: {correct} von {total} richtig. Nächster Bogen?":
        "Sheet from {name}: {correct} of {total} right. Next sheet?",
    "Datum": "Date",
    "Im Browser geöffnet, dort drucken: {path}": "Opened in the browser, print from there: {path}",
    "Im festen Takt auf Papier mitschreiben und am Ende abtippen":
        "With fixed pace, copy on paper and type it in at the end",
    "Mitschrift abtippen": "Type in your copy",
    "Je Nummer die Zeile vom Zettel, leer = verpasst. Enter springt zur nächsten Nummer. Gewertet wird "
    "ohne Zeit, also nicht als flüssig.":
        "For each number the line from your sheet, empty = missed. Enter jumps to the next number. Scored "
        "without timing, so not as fluent.",
    "Auswerten": "Evaluate",
    "Durchgang beendet. Tippe jetzt deine Mitschrift ab und dann „Auswerten“.":
        "Run finished. Now type in your copy, then “Evaluate”.",
    "Neuer Block: Die Mitschrift des vorigen Durchgangs wurde mit {count} abgetippten Sequenzen gewertet.":
        "New block: your copy of the previous run was scored with {count} typed sequences.",
    "Neuer Block: Die nicht abgetippte Mitschrift des vorigen Durchgangs verfällt.":
        "New block: the untyped copy of the previous run is dropped.",
    "Nr. {n} – schreib mit…": "No. {n} – write it down…",
    "Nr. {n} – auf Papier": "No. {n} – on paper",
    "Auflösung": "Solutions",
    "Auflösung – {session}": "Solutions – {session}",
    "Kopieren": "Copy",
    "In die Zwischenablage kopiert.": "Copied to the clipboard.",
    "Noch keine Sequenzen.": "No sequences yet.",
    "Klick oder Leertaste: anhören · ↻ = für alle wiederholt": "Click or space: listen · ↻ = repeated for all",
    "Verpasst? Lücke lassen und bei der nächsten Nummer weiterschreiben.":
        "Missed one? Leave a gap and carry on with the next number.",
    "Nr. {n}{of}": "No. {n}{of}",
    "Die Lösungen stehen unter „Auflösung“.": "The solutions are under “Solutions”.",
    "Auswertung nach dem Durchgang (fester Takt).": "Results after the run (fixed pace).",
    "eingegangen": "received",
    "Nr.": "No.",
    "Nr. {n} notiert": "No. {n} noted",
    "Warte auf die nächste Sequenz…": "Waiting for the next sequence…",
    "Doppelklick oder Leertaste: noch einmal anhören": "Double-click or space: listen again",
    "Kein eigener Text – eine Zeile je Sequenz eintragen.": "No text of your own – enter one line per sequence.",
    "Durchgang beendet: {n} Sequenzen.": "Run finished: {n} sequences.",
    "{n} Teilnehmer verbunden. Start, wenn alle da sind.": "{n} participant(s) connected. Start when everyone is here.",
    " von {total}": " of {total}",
    "Nr. {n}{of}: {text}": "No. {n}{of}: {text}",
    "{done} von {total} haben geantwortet": "{done} of {total} have answered",
    "weiter mit „Weiter“": "continue with “Next”",
    "verbunden": "connected",
    "getrennt": "disconnected",
    "keine Antwort": "no answer",
    "Gruppe: {share:.0%} der Zeichen richtig, {fluent:.0%} der Sequenzen flüssig":
        "Group: {share:.0%} of characters correct, {fluent:.0%} of sequences fluent",
    "Häufigste Fehler: ": "Most common errors: ",
    "Schwächste Zeichen: ": "Weakest characters: ",
    "Zeichen richtig (%)": "Characters correct (%)",
    "Sequenzen richtig": "Sequences correct",
    "Median Zeit (s)": "Median time (s)",
    "Nicht gespeichert: {error}": "Not saved: {error}",
    "Suche Trainer im Netz…": "Searching the network for a trainer…",
    "Kein Trainer gefunden. Adresse von Hand eingeben?": "No trainer found. Enter the address by hand?",
    "Gefunden: {names}": "Found: {names}",
    "Bitte Name oder Rufzeichen eingeben.": "Please enter a name or callsign.",
    "Bitte die Adresse des Trainers eingeben oder suchen.": "Please enter the trainer's address or search for it.",
    "Verbinde…": "Connecting…",
    "Trennen": "Disconnect",
    "Getrennt.": "Disconnected.",
    "Verbunden mit „{session}“. Warte auf den Trainer…": "Connected to “{session}”. Waiting for the trainer…",
    "Keine Verbindung zum Trainer: {error}": "No connection to the trainer: {error}",
    "Der Trainer nimmt keine Verbindung an. Läuft er, und stimmen Adresse und Port?": "The trainer is not accepting connections. Is it running, and are the address and port right?",
    "Der Trainer antwortet nicht. Stimmen Adresse und Netzwerk?": "The trainer is not answering. Are the address and the network right?",
    "Die Adresse ist nicht auffindbar. Ist sie richtig geschrieben?": "The address cannot be found. Is it spelled correctly?",
    "Der Trainer ist im Netzwerk nicht erreichbar.": "The trainer cannot be reached on the network.",
    "Der Trainer hat die Verbindung sofort wieder beendet.": "The trainer ended the connection right away.",
    "Der Trainer antwortet unverständlich. Nutzen beide dieselbe Programmversion?": "The trainer's answer is not understood. Are both using the same program version?",
    "Verbindung zum Trainer beendet.": "Connection to the trainer closed.",
    "Durchgang beendet.": "Run finished.",
    "Durchgang beendet: {correct} von {total} Sequenzen richtig.": "Run finished: {correct} of {total} sequences correct.",
    "Warte auf den Trainer…": "Waiting for the trainer…",

    # Updates (widgets/updater.py, app.py, Netzwerk-Reiter)
    "Version {version} verfügbar": "Version {version} available",
    "Version {theirs} ist erschienen, du hast {mine}.": "Version {theirs} has been released, you have {mine}.",
    "Der Trainer nutzt Version {theirs}, du hast {mine}.": "The trainer uses version {theirs}, you have {mine}.",
    "Lade Version {version}… {progress}": "Downloading version {version}… {progress}",
    "Update fehlgeschlagen: {error}. Von Hand laden: {url}": "Update failed: {error}. Download manually: {url}",
    "Version {version} installiert – starte neu…": "Version {version} installed – restarting…",
    "Bitte aktualisieren: {url}": "Please update: {url}",
    # Unerwartete Fehler (app.py, core/errorlog.py)
    "Unerwarteter Fehler": "Unexpected error",
    "Im Programm ist ein unerwarteter Fehler aufgetreten. Einzelheiten stehen in\n{path}\n\n"
    "Bitte schick diese Datei mit, wenn du den Fehler meldest.":
        "An unexpected error occurred in the program. Details are in\n{path}\n\n"
        "Please include this file when you report the error.",
    "Im Programm ist ein unerwarteter Fehler aufgetreten. Er ließ sich nicht in die Datei {path} schreiben:\n{error}\n\n"
    "Bitte nenne diesen Text, wenn du den Fehler meldest.":
        "An unexpected error occurred in the program. It could not be written to the file {path}:\n{error}\n\n"
        "Please include this text when you report the error.",
    "MP3 nicht erstellt: {error}": "MP3 not created: {error}",
})

# Diplome (core/awards.py)
EN.update({
    "Bronze": "Bronze", "Silber": "Silver", "Gold": "Gold", "Platin": "Platinum",
    "Koch": "Koch",
    "Bestandener Aufstiegslauf (≥ 50 Zeichen, ≥ 90 % beim ersten Versuch, Zeichen ≥ 18 WPM)":
        "Passed lesson run (≥ 50 characters, ≥ 90 % at the first attempt, characters ≥ 18 WPM)",
    "Lektionen": "lessons",
    "Worked All Letters": "Worked All Letters",
    "Fächer der Lernkartei, erreicht mit Zeichen ≥ 18 WPM": "Review boxes, reached with characters ≥ 18 WPM",
    "10 Buchstaben haben schon einmal Fach 3 erreicht": "10 letters have reached box 3 at least once",
    "alle 26 Buchstaben haben schon einmal Fach 3 erreicht":
        "all 26 letters have reached box 3 at least once",
    "alle Buchstaben haben schon einmal Fach 6 und alle Ziffern Fach 4 erreicht":
        "all letters have reached box 6 and all digits box 4 at least once",
    "Mitschreiben im Fluss": "Copying in flow",
    "High-Speed": "High speed",
    ("Am Stück mit Wendungen oder QSO-Klartext ohne eigene Wörter, voller Zeichensatz, ohne Farnsworth, voller "
     "3-Min.-Lauf, ≥ 90 % abzüglich überzähliger Tasten"):
        ("Non-stop with phrases or QSO plain text without own words, full character set, no Farnsworth, full "
         "3-minute run, ≥ 90 % minus extra keys"),
    "Am Stück mit Klartext ohne eigene Wörter, Zeichensatz mindestens Lektion 15, voller 3-Min.-Lauf, "
    "≥ 90 % abzüglich überzähliger Tasten, Zeichen ≥ 18 WPM; Gold nur mit Wendungen oder QSO":
        "Non-stop with plain text without your own words, character set at least lesson 15, full 3-min run, "
        "≥ 90 % minus extra keys, characters ≥ 18 WPM; Gold only with phrases or QSO",
    "WPM eff.": "WPM eff.",
    "Am Stück mit Zufallsgruppen (≥ 5 Zeichen), voller Zeichensatz, ohne Farnsworth, voller "
    "3-Min.-Lauf, ≥ 90 % abzüglich überzähliger Tasten":
        "Non-stop with random groups (≥ 5 characters), full character set, no Farnsworth, full 3-min "
        "run, ≥ 90 % minus extra keys",
    "QRN-fest": "QRN-proof",
    "Gruppen oder Am Stück mit Zufallszeichen, ≥ 200 Zeichen, Bandbedingungen den ganzen Lauf an und "
    "nicht leichter gestellt, Störlautstärke ≥ 100 %, Zeichen ≥ 20 WPM, effektiv ≥ 12 WPM, bei Gruppen der "
    "rechtzeitige erste Versuch":
        "Groups or non-stop with random characters, ≥ 200 characters, band conditions on for the whole run "
        "and not made easier, noise volume ≥ 100 %, characters ≥ 20 WPM, effective ≥ 12 WPM, in groups the "
        "first attempt in time",
    "Band leicht, ≥ 90 %": "conditions light, ≥ 90 %",
    "Band mittel, ≥ 90 %": "conditions medium, ≥ 90 %",
    "Band stark, ≥ 85 %": "conditions heavy, ≥ 85 %",
    "Rufz": "Rufz",
    "Voller Rufz-Durchgang mit 50 Rufzeichen, ohne Präfix-Filter, Zeichentempo beim Start ≥ 20 WPM":
        "Full Rufz run with 50 calls, no prefix filter, character speed at the start ≥ 20 WPM",
    "Punkte": "points",
    "Punkten": "points",
    "Contest-Durchgang ≥ 10 Min.": "Contest run ≥ 10 min",
    "≥ 20 WPM, 10 QSOs in 10 Min., ≤ 10 % Fehler": "≥ 20 WPM, 10 QSOs in 10 min, ≤ 10 % errors",
    "≥ 25 WPM, Aktivität ≥ 2, 20 QSOs in 10 Min., ≤ 5 % Fehler":
        "≥ 25 WPM, activity ≥ 2, 20 QSOs in 10 min, ≤ 5 % errors",
    "≥ 30 WPM, Aktivität ≥ 3, 25 QSOs in 10 Min., höchstens 1 Fehler":
        "≥ 30 WPM, activity ≥ 3, 25 QSOs in 10 min, at most 1 error",
    "WPX": "WPX", "QRQ": "QRQ", "WPM": "WPM",
    "Verschiedene WPX-Präfixe, beim ersten Versuch richtig (Rufzeichen und Contest, dort ohne Rückfrage nach "
    "dem Call), Zeichen ≥ 18 WPM":
        "Different WPX prefixes, right at the first attempt (callsigns and contest, there without asking for "
        "the call again), characters ≥ 18 WPM",
    "Präfixe": "prefixes",
    "Präfixen": "prefixes",
    "Kopfhörer": "Headphones",
    "Noch kein Lauf ab Band {band}, der die übrigen Bedingungen erfüllt":
        "No run yet from conditions {band} that meets the other conditions",
    "Bester Lauf ab Band {band}: {share} % (nötig {need} %)":
        "Best run from conditions {band}: {share} % (needed {need} %)",
    "Noch kein Durchgang mit ≥ {wpm} WPM und Aktivität ≥ {activity}":
        "No run yet with ≥ {wpm} WPM and activity ≥ {activity}",
    "Bester Durchgang mit ≥ {wpm} WPM: {rate} QSOs in 10 Min. (nötig {need}), {errors} Fehler ({share} %)":
        "Best run with ≥ {wpm} WPM: {rate} QSOs in 10 min (needed {need}), {errors} errors ({share} %)",
    "Noch kein Paar unter deinen häufigsten Verwechslungen": "No pair among your most frequent confusions yet",
    "Nächstes Paar {pair}: noch {days} Tage ohne Verwechslung, {tries} / {need} Versuche je Zeichen":
        "Next pair {pair}: {days} more days without confusion, {tries} / {need} attempts per character",
    "3 normale QSOs in Folge mit „Kopfhören + Fragen“, alle Fragen richtig, ohne „Nochmal“, Zeichen ≥ 18 WPM; "
    "Silber und Gold mit der Länge Normal oder Lang":
        "3 normal QSOs in a row with “Head copy + questions”, all questions right, without “Again”, characters "
        "≥ 18 WPM; Silver and Gold with the length Normal or Long",
    "Silber und Gold: {n} von {need} normalen QSOs in Folge; kurze zählen hier nicht":
        "Silver and Gold: {n} of {need} normal QSOs in a row; short ones do not count here",
    "Verwechslung überwunden": "Confusion overcome",
    "Ein häufig verwechseltes Paar 28 Tage lang mit je ≥ 40 Versuchen höchstens einmal verwechselt":
        "A frequently confused pair confused at most once in 28 days with ≥ 40 attempts each",
    "Paare": "pairs",
    "Paaren": "pairs",
    "Paar": "pair",
    "Ausdauer": "Endurance",
    "Tage mit ≥ 10 Min. Übung, nicht in Folge": "Days with ≥ 10 min practice, not in a row",
    "Sternstunden": "Finest hours",
    "Sterne der Tagesübung insgesamt": "Daily practice stars in total",
    "Sterne": "stars",
    "Sternen": "stars",
    "Tage": "days",
    "Tagen": "days",
    "Zeichen gehört": "Characters heard",
    "Richtig erkannte Zufallszeichen, Zeichen ≥ 18 WPM": "Correctly recognised random characters, characters ≥ 18 WPM",
    "Erstes QSO verstanden": "First QSO understood",
    "Normales QSO mit Abfrage, alles richtig, ohne „Nochmal“, ≥ 15 WPM effektiv, Zeichen ≥ 18 WPM":
        "Normal QSO with questions, all right, without “Again”, ≥ 15 WPM effective, characters ≥ 18 WPM",
    "Worked All Contests": "Worked All Contests",
    "Alle 5 Contest-Arten mit je ≥ 30 QSOs und ≤ 10 % Fehlern":
        "All 5 contest types with ≥ 30 QSOs each and ≤ 10 % errors",
    "Contests": "contests",
    "Clubabend": "Club night",
    "Tage mit zusammen ≥ 10 Min. Netzwerk-Übung, mitgemacht oder als Trainer geleitet":
        "Days with ≥ 10 min of network sessions in total, taken part in or led as trainer",
    "Abende": "evenings",
    "Abenden": "evenings",
    "Abend": "evening",
    "Q-Gruppen-Kenner": "Q-code expert",
    "Jede der 20 Q-Gruppen 3× beim ersten Hören richtig, an mindestens 2 Tagen, Zeichen ≥ 18 WPM":
        "Each of the 20 Q codes right 3× at the first hearing, on at least 2 days, characters ≥ 18 WPM",
    "Q-Gruppen": "Q codes",
    "Blitzmerker": "Quick ear",
    "Jeder Buchstabe und jede Ziffer 10× sofort richtig erkannt, an mindestens 2 Tagen (Einzelzeichen, Zeichensatz ab 20 Zeichen, Zeichen ≥ 18 WPM)":
        "Each letter and digit recognised right away 10×, on at least 2 days (Single characters, character set "
        "of 20 or more, characters ≥ 18 WPM)",
    "Antwort in höchstens 1,0 s": "answer within 1.0 s",
    "Antwort in höchstens 0,8 s": "answer within 0.8 s",
    "Antwort in höchstens 0,7 s": "answer within 0.7 s",
    "Weltenbummler": "Globetrotter",
    "Echte Rufzeichen aus der Rufzeichenliste aus verschiedenen Ländern, beim ersten Versuch richtig (Rufzeichen und Contest, dort ohne Rückfrage nach dem Call), Zeichen ≥ 18 WPM":
        "Real call signs from the call sign list from different countries, right at the first attempt "
        "(Callsigns and Contest, there without asking for the call again), characters ≥ 18 WPM",
    "Dafür die Rufzeichenliste laden (Reiter Rufzeichen).": "Load the call sign list for this (Callsigns tab).",
    "Länder": "countries",
    "Ländern": "countries",
    "Funkerdeutsch": "Ham Speak",
    "Gängige Abkürzungen und Betriebszeichen je 3× beim ersten Hören richtig, an mindestens 2 Tagen, Zeichen ≥ 18 WPM":
        "Common abbreviations and procedure signals each right 3× at the first hearing, on at least 2 days, "
        "characters ≥ 18 WPM",
    "Noch offen: {words}": "Still open: {words}",
    "Alle Ziffern": "All digits",
    "Alle 10 Ziffern haben schon einmal mindestens Fach 3 erreicht, mit Zeichen ≥ 18 WPM":
        "All 10 digits have reached at least box 3 once, with characters ≥ 18 WPM",
    "Ziffern": "digits",
    "Diplome": "Awards", "Diplom": "Award", "Siegel": "Seals", "Nächstes Ziel": "Next goal",
    "ab Lektion": "from lesson", "erreicht": "achieved",
    "an einem zweiten Tag wiederholen": "repeat on a second day",
    "gemeinsam im Netzwerk": "together in the network",
    "{have} / {need} {unit}": "{have} / {need} {unit}",
    "{level}: {progress}": "{level}: {progress}",
    "Silber und höher: an zwei verschiedenen Tagen.": "Silver and above: on two different days.",
    "erreicht am {date}": "achieved on {date}",
    "noch offen": "not yet",
    "{have} / {need}": "{have} / {need}",
    "{condition} – {state}": "{condition} – {state}",
    "Erreicht am {date}": "Achieved on {date}",
    "{seals} Siegel in {awards} von {total} Diplomen": "{seals} seals in {awards} of {total} awards",
    "Noch keine Siegel": "No seals yet",
    "{award} – {level}": "{award} – {level}",
    "{level} ab {target} {unit}": "{level} from {target} {unit}",
    "verliehen an": "awarded to",
    "Datum:": "Date:",
    "Morsetrainer · entwickelt von DL4YM": "Morsetrainer · developed by DL4YM",
    "Neues Siegel": "New seal", "Neue Siegel": "New seals",
    "Drucken": "Print",
    "Auf dem Diplom:": "On the award:",
    "eigenes|Rufzeichen": "Callsign",
    "falls vorhanden; für Diplome, Contest und Netzwerk": "if you have one; for awards, contest and network",
    "ohne eigenes Rufzeichen: ein ausgedachtes eintragen": "no callsign of your own: enter a made-up one",
    "Diplom ansehen und drucken": "View and print award",
    "Vorschau: nächstes Ziel": "Preview: next goal",
    "VORSCHAU": "PREVIEW",
    "Vorschau im Browser geöffnet: {path}": "Preview opened in the browser: {path}",
    "Nr.": "No.",
    "Aus deinem bisherigen Üben wurden {n} Diplome nachgetragen. Du findest sie im Reiter Statistik unter "
    "„Diplome“ und kannst sie dort ansehen und drucken.":
        "{n} awards were filled in from your practice so far. You will find them in the Statistics tab under "
        "“Awards”, where you can view and print them.",
    "Eine Zeile wählen, um die Bedingung zu sehen. Erreichte Siegel bleiben, auch wenn die Gesamtstatistik "
    "zurückgesetzt wird.":
        "Select a row to see the condition. Seals you have achieved stay, even when the overall statistics "
        "are reset.",
    # Zentrale Bandbedingungen (widgets/band_settings.py)
    "Einstellen … ({key})": "Adjust … ({key})",
    "keine Störung eingeschaltet": "no interference switched on",
    "Störungen": "Interference",
    "Lautstärke der Störgeräusche": "Noise volume",
    "Lautstärke {gain} %": "Volume {gain} %",
    "Stufe {name}": "Level {name}",
    "Stufe:": "Level:",
    "Neue Zeichen ohne Störungen lernen. Zuschalten, wenn der Zeichensatz ohne Störungen sicher sitzt "
    "(90 % und mehr), und mit „leicht“ beginnen. Geübt wird am besten bei leicht bis mittel; „stark“ "
    "ist für den Feinschliff.":
        "Learn new characters without interference. Switch it on once the character set is solid without "
        "interference (90 % or more), and start with “light”. Practice works best at light to medium; "
        "“heavy” is for polishing.",
    "an/aus erst nach dem Durchgang": "on/off only after the run",
    "Entspricht mindestens Stufe {name}.": "Matches at least level {name}.",
    "Gilt für alle Reiter; dort schaltest du die Bandbedingungen nur an oder aus. Änderungen wirken sofort, "
    "auch im laufenden Durchgang. Im Netzwerk hören alle die Einstellung des Trainers.":
        "Applies to all tabs; there you only switch the band conditions on or off. Changes take effect "
        "immediately, even during a run. On the network everyone hears the trainer's setting.",
    "Alle Störgeräusche gemeinsam gegenüber den Zeichen; verschiebt auch den Rauschabstand. 100 % ist die "
    "normale Mischung, für das Diplom QRN-fest müssen es mindestens 100 % sein.":
        "All interference together, relative to the signals; also shifts the signal-to-noise ratio. 100 % is "
        "the normal mix; the QRN-proof award needs at least 100 %.",
    "S/N {db}": "S/N {db}",
    "kein Rauschen": "no noise",
    "bis {hz} Hz": "up to {hz} Hz",
    "Keiner Stufe zugeordnet: Stufe leicht braucht mindestens Rauschen {snr} und QSB {qsb} %.":
        "No level reached: level light needs at least noise {snr} and QSB {qsb} %.",
    ("S/N: Rauschabstand im Empfängerfilter (300–2700 Hz) gegenüber dem ungeschwächten Signal; im "
     "Ohr, das CW wie ein Filter von etwa 50 Hz hört, sind es rund 16 dB mehr. Unter 400 Hz Tonhöhe "
     "ist das Signal etwas leiser; die Stufenknöpfe stellen dann weniger Rauschen ein, damit die Stufe "
     "gleich schwer bleibt. Nach einem Wechsel der Tonhöhe die Stufe neu wählen."):
        "S/N: signal-to-noise ratio in the receiver filter (300–2700 Hz) relative to the unfaded signal; in "
        "the ear, which hears CW like a filter of about 50 Hz, it is roughly 16 dB more. Below 400 Hz pitch "
        "the signal is a little quieter; the level buttons then set less noise so the level stays equally "
        "hard. After changing the pitch, choose the level again.",
})

# --- Eigener Text, Nur zuhören, Wortpause ---
EN.update({
    "Die Übungsreiter sind neu geordnet: Start, Eingabe und Ergebnis stehen oben, die Optionen klappen beim Start ein, und jede Übung sagt, wofür sie zählt. Neu in „Am Stück“: nur zuhören, eigener Text und längere Wortpausen. Alles Weitere steht unter Hilfe, Änderungen.":
        "The practice tabs have a new order: start, input and result are at the top, the options collapse when a run starts, and every exercise says what it counts for. New in “Non-stop”: listen only, your own text and longer word gaps. More under Help, Changes.",
    "Eigener Text": "Own text",
    "Wortpause:": "Word gap:",
    "▸ Optionen einblenden": "▸ Show options",
    "▾ Optionen ausblenden": "▾ Hide options",
    "Optionen eingeklappt.": "Options collapsed.",
    "Optionen aufgeklappt.": "Options expanded.",
    "Der Text wird einmal der Reihe nach gesendet, dann ist Schluss, spätestens nach der eingestellten Dauer.":
        "The text is sent once from start to end, then it stops, at the latest after the set duration.",
    "Tippe genau, was du hörst, auch 5NN, T und Punkt.": "Type exactly what you hear, including 5NN, T and the period.",
    "Tempo und Zeichen stellst du oben in der Kopfleiste ein.": "Set speed and characters in the header above.",
    "Der Trainer startet, du hörst mit und tippst. Bei „Am Stück“ tippst du ohne Enter durch. Flüssig ist eine Antwort, wenn sie beim ersten Hören innerhalb von 1,5 s plus 0,6 s je Zeichen nach dem Ton richtig ist.":
        "The instructor starts, you listen and type. With “Non-stop” you type on without Enter. An answer is fluent if it is correct at the first hearing within 1.5 s plus 0.6 s per character after the audio.",
    "Du hörst Rufzeichen. Ist die Contest-Liste geladen (Knopf unten), sind es echte, sonst erfundene. Mit dem Präfix-Filter beschränkst du sie auf Länder, z. B. „DL DK“.":
        "You hear callsigns. With the contest list loaded (button below) they are real, otherwise made up. The prefix filter limits them to countries, e.g. “DL DK”.",
    "Weiter geht es von selbst. F5 oder Esc beendet und zeigt das Ergebnis.":
        "It carries on by itself. F5 or Esc ends it and shows the result.",
    "Mitschreiben, was du hörst. Nach dem QSO die Felder ausfüllen (Tab) und mit F8 prüfen.":
        "Note down what you hear. After the QSO fill in the fields (Tab) and check with F8.",
    "Jedes Zeichen sofort tippen, auch = und +. Leerzeichen und Enter braucht es nicht. Ausgewertet wird am Ende.":
        "Type every character at once, including = and +. No space or Enter needed. The result comes at the end.",
    "Nur zuhören. Danach Fragen zum Inhalt beantworten und mit F8 prüfen.":
        "Just listen. Then answer questions about the content and check with F8.",
    "Zuhören. F7 zeigt den Text.": "Listen. F7 shows the text.",
    "Rufzeichen und Austausch schon während des Hörens ins Log eintragen, mit F8 prüfen.":
        "Enter callsigns and exchanges into the log while listening, check with F8.",
    "Nächste Lektion: ab 50 Zeichen mit 90 % richtig, auf Anhieb und zügig.":
        "Next lesson: from 50 characters with 90 % correct, at the first attempt and fast enough.",
    "Nächste Lektion: ab 50 Zeichen mit 90 % richtig.": "Next lesson: from 50 characters with 90 % correct.",
    "Mehrere Zeichen hintereinander hören und im Kopf behalten.":
        "Listen to several characters in a row and keep them in your head.",
    "Eigener Text:": "Own text:",
    "Zurücklehnen und zuhören. F7 zeigt den Text, F5 startet und stoppt, Esc stoppt.":
        "Sit back and listen. F7 shows the text, F5 starts and stops, Esc stops.",
    "Rufz-Durchgang: {n} Rufzeichen, je ein Versuch, Tempo wächst mit, Punkte":
        "Rufz run: {n} callsigns, one attempt each, speed adapts, points",
    "Zählt für: Diplom Clubabend (ab 10 Minuten am Tag)": "Counts for: club night award (from 10 minutes a day)",
    "Zählt für: Diplome und Übungszeit; Einzelzeichen und Gruppen am Bildschirm ohne Bandbedingungen auch für die Lernkartei":
        "Counts for: awards and practice time; single characters and groups on screen without band conditions also for the review cards",
    "Zählt für: Lernkartei, Diplome und Übungszeit": "Counts for: review cards, awards and practice time",
    "Zählt für: Übungszeit": "Counts for: practice time",
    "Zählt für: Diplome und Übungszeit": "Counts for: awards and practice time",
    "Zählt für: Lektion, Diplome und Übungszeit": "Counts for: lesson, awards and practice time",
    "Zählt für: Lektion, Lernkartei, Diplome und Übungszeit":
        "Counts for: lesson, review cards, awards and practice time",
    "Nur Ziffern": "Digits only",
    "Zahlen wie Rapport, Zone oder Frequenz aus den gelernten Ziffern":
        "Numbers such as report, zone or frequency from the digits you have learned",
    "Zufallsziffern in Gruppen statt üblicher Zahlen": "Random digits in groups instead of common numbers",
    "Wortpause": "Word gap",
    "Nur zuhören (nichts tippen, keine Wertung)": "Listen only (nothing to type, no scoring)",
    "Jedes Wort zweimal (nur beim Zuhören)": "Every word twice (listen only)",
    "Gehörter Text": "Text you heard",
    "Datei laden…": "Load file…",
    "Umlaute und ß werden als AE, OE, UE und SS gesendet; nicht morsbare Zeichen fallen weg.":
        "Umlauts and ß are sent as AE, OE, UE and SS; characters without a Morse code are left out.",
    "Datei lässt sich nicht lesen: {error}": "Cannot read the file: {error}",
    "Geladen: {n} Wörter": "Loaded: {n} words",
    "Läuft – höre zu…": "Running – listen…",
    "Noch nicht gelernt: {chars}": "Not learned yet: {chars}",
    "Text zu Ende – Durchgang ausgewertet.": "End of text – run evaluated.",
    "Text zu Ende – tippe die letzten Zeichen noch ein…": "End of text – type the last characters…",
    "Nur zuhören: keine Auswertung.": "Listen only: no evaluation.",
    "Fertig. F7 zeigt den Text.": "Done. F7 shows the text.",
    "Kein eigener Text – eintragen oder aus einer Datei laden.": "No text of your own – type it in or load a file.",
    "Nicht morsbar, bitte entfernen: {chars}": "No Morse code, please remove: {chars}",
})
