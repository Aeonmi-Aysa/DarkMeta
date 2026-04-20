# Browser Link Validation Notes

## Amazon books share link
- User-provided share link: https://share.google/9oYHzdiedBTpFHh0Z
- Resolved destination URL in browser: `https://www.amazon.com/stores/author/B0F81SVYX4/about`
- The resulting Amazon page displayed a site-side error page, but the destination URL is the canonical `amazon.com/stores/author/...` format requested by the user.

## Aeonmi GitHub repository
- Validated URL: https://github.com/Aeonmi-Aysa/aeonmi
- Repository title shown in browser: `GitHub - Aeonmi-Aysa/aeonmi: Quantum glyph syntax, AI first, security first, AI driven`
- Visible README summary confirms that Aeonmi is presented as an AI-native language with a real Rust VM and a self-hosting compiler path.

## Suno music profile
- Validated URL: https://suno.com/@darkmeta
- Browser title: `Dark Meta | Join me on Suno`
- Visible profile details confirmed a Dark Meta profile with songs, playlists, and a `Dark Meta Radio` playlist visible on the page.

## TikTok social profile
- Validated URL: https://www.tiktok.com/@darkmeta.ai
- Browser title: `Dark Meta (@darkmeta.ai) | TikTok`
- Visible page data confirmed the handle `@darkmeta.ai`; the page partially loaded and showed profile metrics before a TikTok-side `Something went wrong` panel.

## Aeonmi site
- Validated URL: https://aeonmi.ai/
- Browser title: `AEONMI — Aeonmic Intelligence`
- The site is reachable and presents Aeonmi as an AI-native language ecosystem, with visible navigation for Mother, Language, Projects, Tools, Education, and related resources.

## Dark Meta site
- Validated URL redirected to: `https://darkmeta.ai/lander`
- The page loaded with no visible content in the browser capture.
- This supports labeling `darkmeta.ai` as under construction in the bot responses and documentation.
