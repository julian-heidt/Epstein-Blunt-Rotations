# Evil Blunts 🔥💨

Smoke seshes from the Epstein files.

Ever wondered who you'd be stuck in a blunt rotation with if the guest list came straight from the Epstein files? No? Well, now you can find out anyway.

**Live Demo** https://evilblunts.org

**Evil Blunts** generates random round-table seating arrangements featuring people named in the Epstein files. Pick your table size (3–7 seats), hit randomize, and see who fate — and public court documents — has seated beside Epstein.

## What It Does

- Pulls real names, photos, and descriptions from [Wikipedia](https://en.wikipedia.org/wiki/List_of_people_named_in_the_Epstein_files)
- Cross-references email counts from [jmail.world](https://jmail.world/person)
- Presents them in a round-table UI with Jeffrey Epstein at the head — because he's always hosting
- Click any seat to see the full bio, email activity, and source links

## Data Sources

All data is sourced from publicly available sites:

- **Wikipedia** — biographical info, photos, and article links for 150+ people
- **jmail.world** — email counts from the Epstein email corpus

## Running It

To run the app locally, see the [Development Guide](docs/development.md). To deploy it, use the Docker Swarm stack file in this repo.

## Deployment

GitHub Actions builds both images on every push to `main` that touches `backend/`, `frontend/` or the workflow itself (`.github/workflows/build.yml`), and pushes them to the GitHub Container Registry:

- `ghcr.io/julian-heidt/evilblunts-backend:latest` (also tagged `sha-<short commit>`)
- `ghcr.io/julian-heidt/evilblunts-frontend:latest` (also tagged `sha-<short commit>`)

A change under those paths, or to the workflow file, rebuilds and pushes both images, not only the one that changed. Pull requests build the image whose path they touch, without pushing. A pull request that changes the workflow file builds both. Docs-only commits do not trigger a build.

Builds queued on `main` can be superseded by a newer build, so a commit may have no `sha-` tag. Check that the tag exists in the registry before you pin a deployment to it. The `sha-` tags let you pin a deployment to a known-good build.

The images are private. A Swarm that pulls them needs a registry login with a token that has the `read:packages` scope.

`docker-compose.yml` is a Swarm stack file. It runs MongoDB, the backend and the frontend. It needs these environment variables: `MONGO_ROOT_USERNAME`, `MONGO_ROOT_PASSWORD` and `ALLOWED_ORIGINS`. The steps are in [docs/development.md](docs/development.md#deploying-to-docker-swarm).

## Monitoring

The backend sends OpenTelemetry traces and metrics over OTLP HTTP when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. Without it, they go to the console. It writes JSON logs to stdout with the trace and span ids on each record. Its service name is `evil-blunts-backend`. It has no `/metrics` endpoint.

## Technical Docs

For developers and contributors:

- [Architecture & API](docs/architecture.md)
- [Scrapers & Troubleshooting](docs/scrapers.md)
- [Development Guide](docs/development.md)

## License & Attribution

[![CC BY-SA 4.0](https://licensebuttons.net/l/by-sa/4.0/88x31.png)](https://creativecommons.org/licenses/by-sa/4.0/)

The code is licensed under the [MIT License](LICENSE). The site's own text and the biographical text from Wikipedia are licensed under the [Creative Commons Attribution-ShareAlike 4.0 International License](LICENSE-CONTENT). Photos keep their own licences. [NOTICE](NOTICE) says which paths are which and lists the sources.

The fonts Syne and DM Sans are self-hosted under the SIL Open Font License 1.1. Their license texts are in `frontend/public/font-licenses/`.

Biographical content and descriptions are sourced from [Wikipedia](https://en.wikipedia.org/wiki/List_of_people_named_in_the_Epstein_files) (CC BY-SA 4.0, Wikipedia contributors). Photos of people come from [Wikimedia Commons](https://commons.wikimedia.org/) and each has its own author and license, shown on its Commons file page. Email corpus data is sourced from [jmail.world](https://jmail.world/person).
