# ACME Plumbing — Website

A fast, responsive, single-page website for a plumbing business. Built with
plain HTML, CSS, and JavaScript so it can be hosted anywhere (GitHub Pages,
Netlify, Vercel, S3, or a traditional web host) with zero build step.

## Preview locally

No dependencies are required. Just open `index.html` in a browser, or serve
the folder with any static server:

```bash
# Python 3
python3 -m http.server 8000

# or Node (npx)
npx serve .
```

Then visit http://localhost:8000.

## Project structure

```
.
├── index.html   # Page content and structure
├── styles.css   # Design system + responsive layout
├── script.js    # Mobile nav, FAQ accordion, form handling
└── README.md
```

## Customizing for your business

All business-specific text uses clearly-marked placeholders. Search and
replace these in `index.html`:

| Placeholder | Where it appears |
|---|---|
| `ACME Plumbing` | Brand name — header, footer, page title, meta |
| `(555) 123-4567` | Phone number — top bar, hero CTA, contact section |
| `hello@acmeplumbing.example` | Contact email |
| `123 Main St, Suite 4, Your City, ST 00000` | Business address |
| `Lic #00000000` | License number in the footer |
| `Downtown`, `Northside`, etc. | Cities in the Service Area section |
| Review quotes and names | Testimonials section |
| Prices (`$89`, `$19`) | Pricing plans |

### Color palette

Defined as CSS variables at the top of `styles.css`:

- `--navy-900` / `--navy-800` — primary brand color
- `--amber-500` — CTA / accent color
- `--blue-500` — link and highlight color

Swap the hex values to rebrand the entire site.

### Wiring up the contact form

`script.js` currently validates the form client-side and shows a success
message — it does not send anything. To actually receive submissions, point
the `<form>` at a service like:

- [Formspree](https://formspree.io/) — add `action="https://formspree.io/f/XXXX" method="POST"`
- [Netlify Forms](https://docs.netlify.com/forms/setup/) — add `data-netlify="true"` and deploy to Netlify
- Your own backend endpoint

Then remove the `e.preventDefault()` / fake-submit logic in `script.js`.

## Deploying

### GitHub Pages

1. Push this branch to GitHub.
2. In the repo, go to **Settings → Pages**.
3. Under "Build and deployment", set Source to **Deploy from a branch**, and
   pick the branch + `/ (root)`.
4. Save. Your site will be live at
   `https://<user>.github.io/<repo>/` within a minute.

### Netlify / Vercel

Drag-and-drop the folder in the Netlify dashboard, or import the repo on
Vercel — no build settings required (it's a static site).

## License

MIT — see `LICENSE`.
