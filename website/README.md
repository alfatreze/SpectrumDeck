# SpectrumDeck Website

Static marketing site, hardware FX showcase, direct browser Analogue Pocket SD card installer, and categorized GitHub issue builder for **SpectrumDeck**.

## Local Preview

Run the lightweight local development server from the repository root:

```sh
node website/server.mjs
```

Then open the URL printed by `server.mjs` (or serve `website/` with any static HTTP server, e.g. `python3 -m http.server -d website 8080`).

> **Note:** The direct browser SD card installer uses the File System Access API (`showDirectoryPicker`), which requires `localhost` or HTTPS in a Chromium-based browser (Chrome, Edge, Brave).

## Structure

- `index.html` — Single-page semantic HTML with accessible tabs, declarative `<dialog>` lightbox, `#install` hub, `#sync` guide, and `#feedback` form.
- `css/styles.css` — Self-hosted `DepartureMono` styling, Sinclair ZX Spectrum dark palette, `@starting-style` dialog transitions, and progressive scroll-driven reveals.
- `js/main.js` — Tabs keyboard navigation, `<dialog>` lightbox + conditional `invokers-polyfill`, Pocket UI preview switcher, `prefers-reduced-motion` video controller, and module bootstrap for `installer.js` / `feedback.js`.
- `config.js`, `js/card.js`, `js/installer.js`, `js/feedback.js`, `server.mjs` — Shared release/SD-card/issue logic and local dev server.
- `assets/fonts/` — Self-hosted `DepartureMono-Regular.otf` (`LICENSE` included).
- `assets/media/` — 50fps Screen FX MP4 demos & poster frames in `fx/` (`01-off`..`16-handheld-lcd`), comparison stills, `sd_shared_fx_pipeline_diagram.png`, and `ui/` Pocket `320×240` previews.
- `assets/images/` — Hero and Dock hardware renders (`hero-pocket-spectrum-edition.png`, `dock-spectrum-edition.png`).

## Deployment

`website/` is self-contained static HTML/CSS/JS/media with no build step required. Publish `website/` directly to GitHub Pages, Cloudflare Pages, or any static host.

## License

Website source code is licensed under **MIT**. `DepartureMono-Regular.otf` is bundled with its upstream `LICENSE` in `assets/fonts/LICENSE`.
