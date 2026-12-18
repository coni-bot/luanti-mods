Elementdrachen - vier Drachen der Elemente fuer Luanti / Mineclonia

FEUERDRACHE (rot/schwarz, gluehende Augen, grosser Flieger)
  Groesster und schnellster der vier. Fliegt 3-7 Bloecke ueber dem Boden,
  verfolgt Spieler bis 15 Bloecke Entfernung und speit auf 9 Bloecke Feuer:
  5 Schaden plus 4 Sekunden Brand. Brennt selbst nicht.
  Drops: Kohle, Feuerstein, Holzkohle

WASSERDRACHE (tuerkis/blau, langgestreckter Serpent mit Flossen)
  Lebt im Wasser, schwimmt 2,6 Bloecke/s und haelt sich knapp unter der
  Oberflaeche. An Land nur langsames Kriechen. Auf 10 Bloecke spritzt er
  einen Wasserstrahl: 3 Schaden, Rueckstoss und alles offene Feuer im
  Umkreis von 3 Bloecken wird geloescht. Brennt selbst nicht.
  Drops: Prismarinscherbe, Prismarinkristall, Ton

ERDRACHE (braun/grau/gruen, massiv, fluegellos)
  Langsam, aber 60 Herzen und starke Ruestung (nimmt nur 60 % Schaden).
  Stampft mit dem Boden: Druckwelle auf 4,5 Bloecke, 4 Schaden und alle
  Spieler werden hochgeschleudert. Stampft auch sofort zurueck, wenn man
  ihn schlaegt. Klettert einen Block hoch.
  Drops: Eisennugget, Ton, Smaragd (selten)

LUFTDRACHE (weiss/hellblau, schlank, sehr grosse Fluegel)
  Schnellster Flieger, haelt sich 9-16 Bloecke hoch. Greift nicht an,
  sondern erzeugt einen Windstoss: Spieler werden weg- und hochgeschleudert,
  danach flieht er. 24 Herzen, leicht zu erlegen.
  Drops: weisser Farbstoff, Schneeblock, Eis

BEFEHLE
  /drachen            spawnt je Art Tiere in deiner Naehe
  /drachen feuer      nur diese Art (auch wasser, erde, luft)
  /drachen clear      entfernt alle Elementdrachen im Umkreis von 80 Bloecken

EINSTELLUNGEN (Hauptmenue -> Einstellungen -> Elementdrachen)
  elementdrachen_spawn_on_join   beim Betreten spawnen (Standard: an)
  elementdrachen_natural_spawn   natuerliches Spawnen (Standard: an)
  elementdrachen_peaceful        keine Angriffe, nur Anschauen (Standard: aus)
  elementdrachen_flip_direction  falls die Drachen rueckwaerts laufen

TECHNIK
  Eigene .obj-Modelle (10 Einheiten = 1 Block), aus verjuengenden Rohren
  entlang einer Wirbelsaeule gebaut - kein Klotz-Stack, keine Schuppen:
  256x256-Hautatlas mit Ledernarben, Falten und hellem Bauch, Membran-
  fluegel mit Adern, Horner mit Wachstumsringen. Keine Abhaengigkeit von
  der Mobs-API. Feuer wird nie in die Welt gesetzt -
  der Feuerdrache entzuendet nur Lebewesen, damit nichts abbrennt.
  Abhaengigkeiten sind optional: mcl_core, mcl_ocean, mcl_dye, mcl_fire,
  mcl_burning. Fehlt ein Mod, faellt der passende Drop weg.

LIZENZ
  Code: MIT. Modelle, Texturen und Partikel: CC-BY-SA 4.0 (wie Mineclonia).
