# Installatiehandleiding

## 1. GitHub: bestanden uploaden
1. Open https://github.com/ps2list/AddFinder
2. Kies **Add file → Upload files**.
3. Pak `AddFinder.zip` uit op je computer en upload de volledige inhoud (inclusief verborgen map `.github`).
4. Commit naar `main`.

Controleer dat `.github/workflows/search.yml` zichtbaar is. GitHub kan verborgen mappen in sommige bestandskiezers verbergen; maak die map zo nodig handmatig aan via **Add file → Create new file**.

## 2. GitHub Secrets
Open **Settings → Secrets and variables → Actions → New repository secret** en voeg toe:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Gebruik de bestaande waarden van Kubota Radar. Zet ze niet in bestanden of in de webpagina.

## 3. GitHub Pages
Open **Settings → Pages**:
- Source: Deploy from a branch
- Branch: `main`
- Folder: `/web`
Sla op. De dashboard-URL wordt normaal `https://ps2list.github.io/AddFinder/`.

## 4. Cloudflare Worker
1. Maak in Cloudflare een Worker aan met naam `addfinder-api`.
2. Plak de inhoud van `cloudflare/worker.js` in de Worker editor (of deploy met Wrangler).
3. Stel de Worker secrets in:
   - `DASHBOARD_PASSWORD`: een sterk, uniek dashboardwachtwoord
   - `SESSION_SECRET`: een lange willekeurige geheime waarde (minstens 32 bytes)
   - `GITHUB_TOKEN`: fine-grained GitHub token
4. Geef de fine-grained token alleen toegang tot repository `ps2list/AddFinder`, met **Contents: Read and write** en **Actions: Read and write**.
5. In Worker variables zet `ALLOWED_ORIGIN` op de exacte GitHub Pages-origin, normaal `https://ps2list.github.io` (zonder `/AddFinder`).
6. Deploy de Worker en noteer de `workers.dev` URL.

## 5. Koppel dashboard aan Worker
Open `web/config.js` en vervang de voorbeeld-URL door de Worker-URL. Commit de wijziging.
Daarna open je `https://ps2list.github.io/AddFinder/` en meld je aan met `DASHBOARD_PASSWORD`.

## 6. Eerste test
- Controleer eerst of de drie profielen zichtbaar zijn.
- Test login en het opslaan van een kleine wijziging.
- Gebruik **Zoekronde starten** en controleer GitHub Actions.
- Voeg pas daarna Telegram-secrets toe als je meldingen wilt activeren.

## Belangrijke aandachtspunten
- De zoekadapter gebruikt het 2dehands LRP endpoint. Dit is geen officiële publieke API en kan veranderen. Bij een API-fout stopt de run zonder `seen.json` of `results.json` te overschrijven.
- Een straalfilter wordt alleen toegepast als de advertentie expliciete coördinaten bevat én het profiel `center_coordinates` heeft. De postcode wordt in deze eerste versie niet automatisch geocodeerd. De PS5-straal van 25 km is dus nog niet actief totdat het middelpunt expliciet is ingesteld en de advertentiecoördinaten beschikbaar zijn. Er worden geen ontbrekende locatiegegevens gegokt.
- De huidige PS5-uitsluitingen zijn streng en kunnen ook advertenties van bundels met accessoires uitsluiten; pas die in het dashboard aan als nodig.
- GitHub Actions kan geplande workflows soms vertraagd starten. Vijf minuten is de gewenste frequentie, geen realtime garantie.
- De dashboardlogin gebruikt een beveiligde HttpOnly-cookie; gebruik HTTPS en bewaar de Worker secrets privé.
