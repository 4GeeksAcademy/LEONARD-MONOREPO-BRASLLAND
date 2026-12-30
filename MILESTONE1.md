# Milestone 1: public website

`index.html` presents Brasaland. `application.html` registers customers in Brasa Points and `validation.js` checks
the form. Content, fields and messages come from the website briefing (`content/contexts/01-web-fundamentals`).

## Run it in Codespaces or locally

```bash
npx --yes serve . -l 4173
```

Open port `4173`. In Codespaces, set the port to **Public** to audit it with PageSpeed Insights.

## Change the styles

Pages use Tailwind utility classes. `assets/site.css` is generated, so rebuild it after changing a class:

```bash
npx --yes -p tailwindcss@4.3.5 -p @tailwindcss/cli@4.3.5 tailwindcss -i assets/site.input.css -o assets/site.css --minify
```

## Decisions

- The base language is English. Spanish is optional in the briefing and is not included.
- The submission is simulated, as the briefing asks: nothing is sent or stored.
- The navigation needs a Menu destination but the briefing gives no menu text, so that section lists the dishes named
  in the company's allergen guide and makes no allergen claims.
