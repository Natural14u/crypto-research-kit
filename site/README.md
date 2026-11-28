# Landing page

`index.html` is a standalone, dependency-free landing page for the two products:

- Pre-registered strategy validation — $750 per audit, first three at $500.
- Orca + Hermes agent cockpit — $299 template, $499 setup session, $699 bundle.

Both calls to action open GitHub issue forms defined in
[`../.github/ISSUE_TEMPLATE/`](../.github/ISSUE_TEMPLATE/). Those forms are the current intake path
because no payment provider is configured yet. When a checkout link exists, replace the two `href`
values in `index.html` while keeping the issue forms as a fallback.

## Publish with GitHub Pages

1. In the repository settings, open **Pages**.
2. Set **Source** to **Deploy from a branch**.
3. Choose branch **`master`** and folder **`/site`**, then save.
4. The page will be served at `https://natural14u.github.io/crypto-research-kit/`.

Every link in the page is absolute against
`https://github.com/Natural14u/crypto-research-kit/blob/master/...` so it keeps working from the
Pages subpath.

## Preview locally

```sh
python3 -m http.server 8000 --directory site
```

Then open `http://localhost:8000/`. This reads files only; it makes no network calls to exchanges
and needs no credentials.

## Boundaries

- No trade signals, no keys, no execution, no promised returns.
- No raw Parquet is served or linked for download. `DATA.md` requires a Bybit redistribution check
  before any data is shared.
- All notification targets in the cockpit product remain placeholders; no personal identifiers are
  present on this page.
