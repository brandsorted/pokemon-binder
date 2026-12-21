# Pokémon binder tracker

A live page showing which cards we have and which we still need, set by set.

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
