Tierpark - Hai, Mini-Schildkroete, Flamingo und grosse Eidechse
==============================================================

Die vier Tiere erscheinen NICHT beim Laden der Welt und spawnen auch nicht
von selbst. Sie kommen ausschliesslich ueber Spawn-Eier aus dem Inventar in
die Welt: Ei in die Hand nehmen, auf den Boden rechtsklicken, Tier steht da.
Im Ueberlebensmodus wird ein Ei dabei verbraucht, im Kreativmodus nicht.

DIE TIERE
  Hai              schwimmt nur im Wasser, haelt 1-3 Bloecke Tiefe, wird auf
                   dem Trockenen zum gestrandeten Zappler. 14 Herzen.
                   Drops: roher Fisch
  Mini-Schildkroete winzig (etwa ein halber Block), sehr langsam, weidet am
                   Boden, schwimmt notfalls. 4 Herzen. Drops: Sand, Seegras
  Flamingo         Stelzvogel mit S-Kurven-Hals, steht viel herum, watet
                   langsam durchs Flachwasser. 6 Herzen.
                   Drops: Feder, pinker Farbstoff
  Grosse Eidechse  flinker Laeufer mit langem Schwanz, springt ueber
                   Hindernisse, flieht wenn man sie schlaegt. 8 Herzen.
                   Drops: Leder, Sand

EIER HERSTELLEN (je 1 Ei + 1 Zutat, formlos)
  Hai-Ei              Ei + Prismarinscherbe
  Schildkroeten-Ei    Ei + Seegras
  Flamingo-Ei         Ei + pinker Farbstoff
  Eidechsen-Ei        Ei + Sand

BEFEHLE
  /tiere              setzt je ein Tier (alle vier Arten) in deiner Naehe
  /tiere hai 3        nur Haie, drei Stueck
  /tiere clear        entfernt alle Tierpark-Tiere im Umkreis von 80 Bloecken

EINSTELLUNGEN
  tierpark_flip_direction   Modelle um 180 Grad drehen, falls die Tiere
                            rueckwaerts laufen (Standard: aus)

TECHNIK
  Eigene .obj-Modelle im Klotz-Stil der Mineclonia-Mobs: nur achsenparallele
  Cuboide (10 Einheiten = 1 Block, Fuesse auf y=0) und 64x64-Pixelart-Atlas
  mit 16x16-Feldern, keine Abhaengigkeit von der Mobs-API. Der Hai
  braucht Wasser; auf dem Trockenen zappelt er nur. Die Modelle schauen
  nach +z wie alle Entities in diesem Repo.

LIZENZ
  Code: MIT. Modelle und Texturen: CC-BY-SA 4.0 (wie Mineclonia).
