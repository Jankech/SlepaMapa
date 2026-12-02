# SlepaMapa

## Přidávání cvičení

Cvičení jsou rozdělena do kategorií podle složek v `exercises/`:

```text
exercises/
  Cesko/
  Evropa/
  Afrika/
  Asie/
  Amerika/
  Svet/
```

Každé cvičení je samostatný JSON soubor. Při přidání nebo změně souboru v některé z těchto složek GitHub Actions automaticky znovu vytvoří `exercises/index.json`. Veřejná úvodní stránka z něj vykreslí kategorie a jednotlivá cvičení; není potřeba upravovat HTML.

Minimální metadata cvičení: `title`, `appTitle`, `description`, `region`, `items` a mapový zdroj (`dataSource` / `dataSources`) nebo `fallbackGeometry` u každé položky. URL cvičení se odvozuje od cesty souboru, například `#/Evropa/hlavni-mesta`.

Generátor katalogu lze spustit lokálně příkazem:

```bash
python scripts/build-exercise-catalog.py
```

Veškeré změny v tomto projektu se nyní připravují na větvi `develop`.
