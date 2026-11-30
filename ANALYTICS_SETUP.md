# Anonymní statistiky SlepéMapy

Aplikace neposílá jméno ani surovou IP adresu. Worker vytvoří měsíčně rotovaný HMAC otisk IP a uloží pouze otisk u relace. Jedna relace se aktualizuje po změně počítadel; jednotlivé odpovědi se samostatně neukládají.

## Nasazení
1. V Cloudflare vytvoř Worker a KV namespace.
2. V worker/wrangler.toml nastav skutečné KV namespace ID a přesnou URL veřejného webu v ALLOWED_ORIGIN.
3. Nastav tajný klíč příkazem: npx wrangler secret put IP_HASH_SECRET. Použij dlouhý náhodný klíč, neukládej ho do repozitáře.
4. Z adresáře worker nasaď: npx wrangler deploy.
5. Do analytics-config.js vlož URL Workeru do SLEPAMAPA_ANALYTICS_URL.
6. Otestuj na preview větvi usage-analytics. Produkční main se nemění.

## Soukromí a uchování
- KV uchovává relace 180 dní.
- Surová IP se do KV neukládá; Worker ji použije pouze v paměti k výpočtu HMAC.
- Otisk se mění každý měsíc; unikátní návštěvnost lze počítat jen v rámci měsíce.
- Neukládají se jména, e-maily ani jednotlivé odpovědi.
- HMAC otisk IP je pseudonymní údaj, ne automaticky anonymní údaj. Před veřejným nasazením doplň na web informaci o analytice, účelu a době uchování.
- Panel statistik zůstává veřejný stejně jako současný panel Přehled cvičení. Pro neveřejný přístup je potřeba autentizace, například Cloudflare Access.

## Omezení
Počítadla se posílají při změně hodnot. Nedokončené relace zůstávají in_progress. Dokončení se automaticky rozpozná u režimu Najdi položku na mapě. Režim Klikni a pojmenuj zatím nemá jednoznačný signál dokončení, proto se eviduje jako probíhající.
