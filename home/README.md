# ai.cse.unr.edu home page

The site's front page, separate from the Adaptive Trainer (served at `/trainer`).
Plain HTML and CSS in `site/`; no build step.

- Edit: `site/index.html`, `site/style.css`. Add a tool as another `<li class="tool">`.
- Preview locally: `python -m http.server 4000 -d home/site`, then http://localhost:4000
- Production: the `home` service in `docker-compose.tls.yml` (port 4000, internal only).
  Rebuild just this site: `docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build home`
