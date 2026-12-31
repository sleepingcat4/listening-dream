# Listening Dream

Music discovery for the **Lyria-281K** collection, by Sleeping AI.

Website: **https://listening-dream.sleeping-ai.com/**. Code: https://github.com/sleepingcat4/listening-dream.

Search titles, source sound prompts and available lyrics; filter by duration and source-reported vocal labels; sort by relevance, date or reported favorites. Listen in a single in-page player with seeking, previous/next controls and a responsive phone layout. The visual palette matches Sleeping AI: light gray, white, charcoal, ocean-blue controls, and blue/red/gold ambient gradients. Decorative waveforms are illustrations, not measured audio waveforms.

## Search and data

- **SQLite FTS5 with BM25** ranks literal metadata matches. Earlier words are exact tokens; the final word supports prefix matching. Title/prompt/lyric weights are 6/3/0.5. Tokens are Unicode-aware, with accent folding in FTS5. This is metadata search, not semantic or acoustic understanding.
- A memory-mapped **MARISA RecordTrie** stores the vocabulary and document frequency for bounded prefix suggestions.
- Only files listed in **uploaded checksum receipts** are indexed. The 281,037 source records include 858 excluded audio records; the published index joins receipts to source metadata and audio assignments, yielding **280,179 uploaded tracks**.
- The index is pinned to HF revision `176376de07f450726cad6839880fbc62a7d872de`. Metadata archive SHA-256 values are checked before building. Status/value wrappers are handled explicitly; unavailable values remain unknown. Unknown vocal labels do not imply instrumental music, and the presence of lyrics is not a verified vocal label.
- Search results are bounded to 10,000 candidates and eight query tokens, with a 160-character query limit and bounded pagination. `limited` reports when the candidate count is capped. Results expose opaque IDs and metadata, not upstream audio paths, creator usernames or original-source links. Titles are capped at 300 characters, prompts at 4,000, and lyrics at 30,000 per record. Lyrics are searchable within that limit but are not returned in the public API.

## Local setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Requires your existing authorized HF login for this manually gated dataset.
# Downloads metadata and receipts only, never audio.
.venv/bin/python scripts/build_index.py --output data/index \
  --revision 176376de07f450726cad6839880fbc62a7d872de

LISTENING_DREAM_INDEX_DIR=data/index .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 18921
```

Use a new output directory for each index build. Existing indexes and original data are never deleted or overwritten by the builder. `--snapshot` can use an already downloaded metadata/receipt snapshot. The expected published membership is checked; a changed dataset release needs deliberate review and a new pinned index.

## Audio delivery and credentials

The website hosts only code and metadata indexes. Audio is streamed on demand from HF through `/media/<opaque-id>`, with HTTP ranges capped at 8 MiB per response, bounded concurrent transfers and no audio disk cache. Nginx disables buffering and temporary media files. The browser requests the website's own origin; upstream URLs and provider headers are not forwarded.

The dataset remains manually gated on HF. The owner-authorized website uses an **isolated credential resolver**: a separate unprivileged systemd service receives the existing HF token using `LoadCredential`, maps only known IDs in a fixed root-managed Lyria catalog, and returns short-lived HF CDN URLs over a private Unix socket. The public web process and GitHub Actions never receive the token. The resolver is restricted to this repository, revision and audio path pattern; credentials are sent only to `huggingface.co`, never forwarded to CDN hosts. Neither gating nor HF repository settings are changed.

The UI omits download buttons, uses `controlslist=nodownload`, and responses request inline, uncached viewing. **These are casual deterrents, not DRM:** the browser receives audio bytes, so recording or saving cannot be prevented. Requests cannot be made invisible in developer tools. Original provider details remain documented in this open-source repository.

## Production and automatic deployment

`deploy/` contains reviewed root-managed deployment, resolver, systemd and Nginx templates. The production web service runs unprivileged on `127.0.0.1:18921`, with a 512 MiB memory limit and CPU quota. An independent resolver has its own user and 128 MiB memory limit. Existing websites and collectors are not part of this deployment.

Pushes to **`main`** run `.github/workflows/deploy.yml`: Python tests and JavaScript syntax validation, followed by deployment over a dedicated SSH key. Required GitHub Actions secrets:

- `LISTENING_DREAM_DEPLOY_HOST`
- `LISTENING_DREAM_DEPLOY_KEY`
- `LISTENING_DREAM_KNOWN_HOSTS`

The server's dedicated deployment account is restricted to one forced command accepting the current public `main` commit SHA. It cannot open an interactive session, forward ports, or restart other services. The root-owned deployment script checks the SHA against `origin/main`, serializes deployments, creates an isolated release, reruns tests, atomically switches the current symlink and rolls back if health checks fail. Indexes and previous releases are retained. GitHub never receives a root SSH key or HF token. Root-managed service/resolver templates require an administrative apply; ordinary web-code pushes deploy automatically.

TLS is provided by Let's Encrypt with automatic renewal. DNS A record: `listening-dream` → the existing website host. Deploy with `deploy/bootstrap.sh` only after reviewing its new users, dedicated SSH restrictions, service templates and domain configuration.

## Tests and limitations

```bash
.venv/bin/python -m pytest tests -q
node --check web/app.js
```

Tests cover normalization and missing wrappers, lexical/prefix/lyric matching, Unicode accent handling, filters, sorting, pagination, path validation, opaque public records, streamed range/HEAD behavior, private-origin headers, resolver credential scoping and disallowed redirects. Production checks additionally verify indexed counts and real audio range requests. Browser visual checks depend on an available connected browser; static/API tests do not establish device-specific playback behavior.

The **code** is MIT licensed; see [LICENSE](LICENSE). That license does not apply to audio, lyrics or third-party metadata. The collection's source labels, rights flags, popularity counts and model attribution are retained as source claims, not independently verified. Dataset availability does not establish a license to reuse its contents. This project is not affiliated with Google, Flow Music or Hugging Face.

Lyria, AI-Cover and Mureka now share one search. AI-Cover joins verified uploaded
song metadata with its HF audio; Mureka links open externally. The refresh joins the published URL index by song ID, validates the host and format, and labels missing links “Audio not found.” A collection selector keeps their results separate.
Source song IDs are namespaced before hashing, so overlapping identifiers cannot
collide. Source snapshots are pinned to HF commits.

`python scripts/refresh_collections.py --base data/index --output data/index-new --cache data/hf-cache`
builds a new immutable catalog from the existing receipt-verified Lyria index and
metadata-only downloads. Install `pyarrow` in the separate refresh environment.
The root-managed refresh timer runs every six hours with CPU/IO/memory limits,
retains rollback generations, and never downloads audio. HF credentials remain
outside the app and GitHub Actions. Apply resolver/service templates separately
when provisioning; normal pushes deploy application code only.

Collection and track pages are server-rendered, have their own canonical URLs,
and are reachable through HTML links. `/robots.txt` advertises `/sitemap.xml`.
Search variants and raw media endpoints are excluded from indexing; playable
media responses point to their corresponding track page with an HTTP canonical.
