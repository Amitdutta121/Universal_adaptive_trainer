# The ai.cse.unr.edu home page: static files served on :4000. Caddy (repo root Caddyfile)
# sends every path except /trainer* here.
FROM caddy:2-alpine
COPY site /srv
EXPOSE 4000
CMD ["caddy", "file-server", "--root", "/srv", "--listen", ":4000"]
