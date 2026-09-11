# Olpheum

A perfume recommendation experience. Takes abstract or precise scent requests and returns
evocative, attributed editorial recommendations.

This repository holds the static site, built with React, TypeScript, Vite and Tailwind CSS,
and published to GitHub Pages.

**Live site:** https://arrchaa.github.io/olpheum/

## Getting started

```bash
npm install
npm run dev
```

## Scripts

| Command                | What it does                               |
| ---------------------- | ------------------------------------------ |
| `npm run dev`          | Start the local dev server with hot reload |
| `npm run build`        | Build the production site into `docs/`     |
| `npm run preview`      | Serve the built site locally to check it   |
| `npm run lint`         | Check code with ESLint                     |
| `npm run format`       | Reformat all files with Prettier           |
| `npm run format:check` | Check formatting without changing files    |
| `npm run typecheck`    | Check TypeScript types                     |

## How publishing works

The built site is committed to `docs/`, and GitHub Pages serves that folder from `main`.
Merging a pull request into `main` triggers a GitHub Action that rebuilds the site and
commits the updated `docs/` automatically — there is nothing to deploy by hand.

Every pull request also runs a lint check that must pass before merging.
