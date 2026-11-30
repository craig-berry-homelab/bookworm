<p align="center"><img src="frontend/static/images/bookworm_logo.png" alt="Bookworm" width="160"></p>

# Bookworm

**Your audiobook library, organised, complete and up to date.**

Bookworm is a self-hosted audiobook library manager. It keeps track of every audiobook you own and every one you're still waiting for, follows the authors and series you love so new releases never slip past you, and can find missing books through your indexers, send them to your download client and file the finished book into your library, ready for Audiobookshelf or any other player. If you listen on Audible, it brings in the books you own and keeps an eye on your wishlist too.

Bookworm 1.0.0 is a fork of [AuralArchive](https://github.com/AuralArchivist/AuralArchive) 1.0.3 (see [Credits](#credits)). A companion Android app (Bookworm, `net.craigonline.bookworm`) talks to its JSON API.

## What it does

- **Library** – everything you own and want, with covers, series, narrators, runtimes and ratings. Books are filed into `Author/Series/Title` folders with the ASIN written into the audio file. Multiple libraries with routing rules.
- **Discovery** – author and series pages show what you have, what's missing and what's coming; Discover suggestions, a Release Calendar and Audible catalogue search, plus Hardcover lists and shelves.
- **Acquisition** – searches Torznab/Newznab indexers (Prowlarr, NZBHydra2, Jackett), sends the best match to qBittorrent, SABnzbd or NZBGet, and can download the Audible books you own as M4B.
- **Import** – drop folder or browser upload, or adopt an existing organised library in place. M4B, M4A, MP3, FLAC, OGG, Opus and AAC.
- **Audiobookshelf** – listening progress, next-in-series nudges and automatic library scans.

### What Bookworm adds over AuralArchive 1.0.3

- Search results and the search details modal link straight to the book in your library.
- Owned titles on series pages (and in the series list popup) link to the library; the series name in a library book's details links to its series page.
- Duplicate Audible editions of a book (US/UK editions etc.) are shown once in series and author views.
- JSON endpoints for the Android app: `/library/api/books` and `/authors/api/<name>/detail`.
- Fixes: faster Library page with Audiobookshelf linked, Audible "Download all" no longer crashes on a logging key clash, and a clear error when Audible denies a licence.

## Running with Docker Compose

```yaml
services:
  bookworm:
    image: ghcr.io/craig-berry-homelab/bookworm:1.0.0   # or :latest
    container_name: bookworm
    environment:
      - PUID=1000        # the user that owns your media folders (run `id`)
      - PGID=1000
      - UMASK=002
      - TZ=Etc/UTC
    ports:
      - "8765:8765"
    volumes:
      - /path/to/bookworm/config:/config
      - /path/to/audiobooks:/library
      - /path/to/downloads:/downloads
      - /path/to/import:/import
      - /path/to/work:/work
    security_opt:
      - no-new-privileges:true
    restart: unless-stopped
```

The same file is in [`docker-compose.yml`](docker-compose.yml). Start it and open `http://localhost:8765`:

```bash
docker compose up -d
```

| Folder | What's in it |
|---|---|
| `/config` | Settings, database, sign-ins, cache and logs. Back this folder up. |
| `/library` | Your organised audiobook library. Point Audiobookshelf here too. |
| `/downloads` | Where your download client saves downloads (mount the same host folder in both containers). |
| `/import` | A drop folder for books you add by hand |
| `/work` | Scratch space for Audible downloads and conversions |

**Coming from AuralArchive?** Point `/config` at your existing AuralArchive config folder. Bookworm keeps the same database file (`database/auralarchive.db`), config layout, `AURALARCHIVE_*` environment variables and qBittorrent category, so your library loads unchanged.

### Building the image yourself

```bash
docker build -f docker/Dockerfile --build-arg APP_VERSION=$(cat VERSION) -t bookworm:$(cat VERSION) .
```

Pushing a `v*` tag that matches `VERSION` to GitHub runs `.github/workflows/docker-image.yml`, which publishes `ghcr.io/craig-berry-homelab/bookworm:<version>`, `:<major.minor>` and `:latest` for amd64 and arm64.

## Running without Docker

Linux, Python 3.14 (free-threaded `python3.14t` recommended, e.g. `uv python install 3.14t`) and FFmpeg:

```bash
git clone https://github.com/craig-berry-homelab/bookworm.git
cd bookworm
python3.14t -m venv ../venv && source ../venv/bin/activate
pip install -r requirements.txt
python app.py
```

Bookworm refuses to run as root. `python app.py --show-paths` shows where settings, the database and media folders live. More detail is in [`docs/wiki`](docs/wiki/Home.md).

## Credits

**Bookworm is a fork of [AuralArchive](https://github.com/AuralArchivist/AuralArchive) by AuralArchivist.** Nearly all of the application is their work; Bookworm renames it and adds the changes listed above. Source headers keep the original author attribution. Thank you to AuralArchivist for building and open-sourcing it.

AuralArchive in turn credits:
- **[Audible](https://github.com/mkb79/Audible) by mkb79** – the foundation for Audible sign-in and downloads.
- **LazyLibrarian** – inspiration for working with indexers and download clients.
- **Readarr** – an influence on library organisation, queue handling and metadata flow.

## License

Bookworm, like AuralArchive, is licensed under the **GNU General Public License v3.0**. See [LICENSE](LICENSE) for the full text. Modified versions must remain under the GPL-3.0 and make their source available.

## Disclaimer

**This software is intended solely for downloading your own legally owned titles and copyright-free or public domain audio content.**

This software is provided "AS IS," without warranty of any kind, either express or implied, including but not limited to the implied warranties of merchantability, fitness for a particular purpose, or non-infringement. You are solely responsible for how you use it and for complying with all applicable laws, including copyright law. The developer(s) are not liable for any misuse or its consequences.

**USE AT YOUR OWN RISK.**
