# Kairos Route (static) → GitHub Pages

This directory is a ready-to-publish static bundle (HTML/CSS/JS). No build step required.

## What changed vs. the original Netlify bundle

- Added `/index.html` to redirect `./` → `./en/` (GitHub Pages does not read `netlify.toml` redirects).
- Added `/.nojekyll` to disable Jekyll processing on GitHub Pages.
- Added `/en/products/index.html` and `/es/productos/index.html` redirects (so `/en/products/` and `/es/productos/` resolve).
- Removed `sitemap.xml` (a sitemap requires a stable absolute site URL).
- Removed the Plausible script tag (`data-domain` was tied to the custom domain).

## Publish on GitHub Pages (recommended: deploy from branch)

1. Create a GitHub repository and push this folder as the repo root.
2. In GitHub: **Settings → Pages**
3. **Build and deployment → Source:** "Deploy from a branch"
4. Select:
   - Branch: `main`
   - Folder: `/ (root)`
5. Save and wait for the Pages URL to appear.

## Custom domain (optional)

If you want to keep using `kairosroute.com`:

1. In GitHub: **Settings → Pages → Custom domain** set `kairosroute.com`
2. Update your DNS according to GitHub’s instructions.

Note: For GitHub Pages without a custom domain, canonical/OG/hreflang URLs in the HTML were converted to relative paths.

## Notes / limitations

- `netlify.toml` is kept for reference, but GitHub Pages will ignore it (redirects + security/caching headers won’t apply).
