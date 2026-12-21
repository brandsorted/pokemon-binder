# Pokémon binder tracker

A live page showing which cards we have and which we still need, set by set.

## Using the page

- **Grid / Binder pages:** Binder pages lays the set out 9 cards a page, in set order, like the real binder.
- **Sections:** tap a section heading to open or close it; the page remembers.
- **Price links:** every card links to its eBay Australia sold listings and a PriceCharting search.
- **Tick off cards:** on the live page, tap "Tick off cards", tap cards to switch Have / Need, then Save.
  Saving commits `data.js` to this repo. Each device needs a GitHub fine-grained token, made once,
  limited to this repository with Contents: Read and write. It's kept in that browser only.

## Updating the list

Everything lives in `data.js`. Each card is a line like:

    ["Umbreon ex", 1]

`1` means we have it, `0` means we still need it. The optional third value is the card number, e.g. `["Umbreon ex", 1, "092"]`, which shows the card photo from [pokemontcg.io](https://pokemontcg.io). Cards without a photo yet show their name instead. Change the number, save, and push to GitHub. The page updates within a minute or two.

## Adding a new set

Copy the whole `{ "id": ..., "name": ..., "sections": [...] }` block for 30th Anniversary inside `"sets"`, paste it after a comma, and change the id (lowercase, hyphens, e.g. `"prismatic-evolutions"`), the name and the cards. A new tab appears at the top of the page. Each set has its own link: `.../#prismatic-evolutions`.

## Hosting on GitHub Pages

1. Put `index.html`, `data.js` and this README in a GitHub repository.
2. In the repository, go to Settings > Pages, choose "Deploy from a branch", pick `main` and `/ (root)`, and save.
3. The live link will be `https://<your-username>.github.io/<repo-name>/`.

## Prices

`prices.js` holds the typical delivered price on eBay Australia (card + postage, median of the last 7 days; accepted Best Offers are left out because eBay hides what was paid) and the last sale for the cards worth roughly A$5 or more
(the special illustration and futuristic rares, and the MEP 101–110 promos), with an arrow
comparing the median sold price over the last 7 days with the 7 days before
(▲ up, ▼ down, → steady when the move is under 3%; no arrow until each week has 3 or more sales).

- Every Monday morning (Adelaide) the GitHub Action `.github/workflows/prices.yml` runs
  `prices/update_prices.py`, which pulls 8 days of eBay.com.au sold listings from Australian sellers
  through Apify, keeps only raw English copies of the exact card from sellers in Australia (no graded slabs, lots,
  proxies, Jumbo cards, foreign-language cards, overseas sellers or accepted Best Offers), prices each sale as card + postage, adds them to `prices/sales.json` and rewrites `prices.js`.
- It needs the repository secret `APIFY_TOKEN` (Settings > Secrets and variables > Actions).
- Cost: about US$0.0035 per listing found, roughly US$2 a week. Each run is capped at US$2.50.
- To price another card, add it to `prices/cards.json` (key = image id, e.g. `me55-130`).
- To run it now: Actions tab > Weekly eBay AU prices > Run workflow.
