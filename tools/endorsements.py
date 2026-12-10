"""Hero video endorsements: typed manifest validation, first-party media copy, and HTML rendering.

Inputs:
  * endorsements/endorsements.json   typed manifest (EndorsementsFile)
  * endorsements/media/*             self-hosted MP4, WebP poster, and WebVTT captions

Fails closed if any media file's byte size or SHA-256 differs from endorsements.json, if stray files sit
under endorsements/media/, or if no featured endorsement is present.
"""

from __future__ import annotations

import hashlib
import html
import shutil
from pathlib import Path

from models import EndorsementItem, EndorsementMedia, EndorsementsFile, HeroEndorsement

esc = html.escape
MEDIA_DIR = "endorsements/media"


PORTRAIT_MEDIA_QUERY = "(max-width: 680px), (max-width: 900px) and (orientation: portrait)"


def item_media(item: EndorsementItem) -> list[EndorsementMedia]:
    files = [item.video, item.poster, item.captions]
    if item.video_landscape is not None:
        files.append(item.video_landscape)
    if item.poster_landscape is not None:
        files.append(item.poster_landscape)
    return files


def all_media(data: EndorsementsFile) -> list[EndorsementMedia]:
    return [m for item in data.endorsements for m in item_media(item)]


def check_media(data: EndorsementsFile, root: Path) -> list[str]:
    """Every mismatch between endorsements.json and endorsements/media/; empty when valid."""
    errs: list[str] = []
    ids = [item.id for item in data.endorsements]
    if len(ids) != len(set(ids)):
        errs.append(f"endorsements.json: duplicate ids {ids}")
    featured = [item for item in data.endorsements if item.featured]
    if len(featured) != 1:
        errs.append(f"endorsements.json: want exactly 1 featured endorsement, found {len(featured)}")
    media = all_media(data)
    listed = {m.file for m in media}
    src_dir = root / MEDIA_DIR
    on_disk = {p.name for p in src_dir.iterdir() if p.is_file()} if src_dir.is_dir() else set[str]()
    if stray := sorted(on_disk - listed):
        errs.append(f"{MEDIA_DIR}: files not in endorsements.json: {stray}")
    for m in media:
        f = src_dir / m.file
        if not f.is_file():
            errs.append(f"endorsements.json: missing file {MEDIA_DIR}/{m.file}")
            continue
        body = f.read_bytes()
        if len(body) != m.size:
            errs.append(f"{MEDIA_DIR}/{m.file}: size is {len(body)}, endorsements.json says {m.size}")
        got = hashlib.sha256(body).hexdigest()
        if got != m.sha256:
            errs.append(f"{MEDIA_DIR}/{m.file}: sha256 is {got[:12]}…, endorsements.json says {m.sha256[:12]}…")
    return errs


def render_quote(item: EndorsementItem) -> str:
    chips = "".join(
        f'<a class="pr-chip" href="{esc(r.url)}" title="{esc(r.title)}">{esc(r.label)}</a>'
        for r in item.receipts
    )
    return (
        '<div class="plate hero-quote">'
        f"<p>“{esc(item.quote)}”</p>"
        '<div class="meta">'
        f'<span>{esc(item.creator)} (<a href="{esc(item.source_url)}">{esc(item.handle)} ↗</a>)</span>'
        f'<span class="pr-chips">{chips}</span>'
        "</div>"
        "</div>"
    )


def render_video(item: EndorsementItem) -> str:
    base = f"/{MEDIA_DIR}"
    has_dual = item.video_landscape is not None and item.poster_landscape is not None
    vmon_cls = "vmon vmon-dual" if has_dual else "vmon"
    if has_dual:
        assert item.video_landscape is not None and item.poster_landscape is not None
        land_vid = f"{base}/{esc(item.video_landscape.file)}"
        land_poster = f"{base}/{esc(item.poster_landscape.file)}"
        port_vid = f"{base}/{esc(item.video.file)}"
        port_poster = f"{base}/{esc(item.poster.file)}"
        video_attrs = (
            f'playsinline preload="none" poster="{land_poster}" '
            f'data-src-landscape="{land_vid}" data-poster-landscape="{land_poster}" '
            f'data-src-portrait="{port_vid}" data-poster-portrait="{port_poster}"'
        )
        source_src = land_vid
        poster_picture = (
            '<picture class="vposter" aria-hidden="true">'
            f'<source media="{PORTRAIT_MEDIA_QUERY}" srcset="{port_poster}">'
            f'<img src="{land_poster}" alt="" width="1280" height="720" decoding="async">'
            "</picture>"
        )
    else:
        video_attrs = f'playsinline preload="none" poster="{base}/{esc(item.poster.file)}"'
        source_src = f"{base}/{esc(item.video.file)}"
        poster_picture = ""
    return (
        f'<figure class="{vmon_cls}">'
        f'<div class="bar"><span class="tally" aria-hidden="true"></span><span>{esc(item.monitor_title)}</span>'
        f'<span class="dur">{esc(item.duration)}</span></div>'
        '<div class="vframe" data-video-box>'
        f"<video {video_attrs}>"
        f'<source src="{source_src}" type="video/mp4">'
        f'<track kind="captions" src="{base}/{esc(item.captions.file)}" srclang="en" label="English">'
        "</video>"
        f"{poster_picture}"
        f'<button type="button" class="vplay" aria-label="Play {esc(item.creator)} endorsement video ({esc(item.duration)})">'
        '<span class="pbtn"><i aria-hidden="true">▶</i>Watch</span>'
        "</button>"
        "</div>"
        f'<div class="lower"><b>{esc(item.handle)}</b><span>{esc(item.lower_label)}</span></div>'
        "</figure>"
    )


def render_highlights(item: EndorsementItem, n_tools: int) -> str:
    cells = "".join(
        f"<div><b>{esc(h.heading)}</b><span>{esc(h.detail.replace('{n_tools}', str(n_tools)))}</span></div>"
        for h in item.highlights
    )
    return f'<div class="plate desk-points" aria-label="Highlights from {esc(item.creator)}">{cells}</div>'


def build(data: EndorsementsFile, root: Path, out: Path, n_tools: int) -> HeroEndorsement:
    """Validate and copy self-hosted endorsement media into _site/endorsements/media/, then render fragments."""
    if errs := check_media(data, root):
        raise SystemExit("endorsements:\n  " + "\n  ".join(errs))
    dest = out / MEDIA_DIR
    dest.mkdir(parents=True, exist_ok=True)
    for m in all_media(data):
        shutil.copyfile(root / MEDIA_DIR / m.file, dest / m.file)
    item = next(x for x in data.endorsements if x.featured)
    return HeroEndorsement(
        endorsement_quote=render_quote(item),
        endorsement_video=render_video(item),
        endorsement_highlights=render_highlights(item, n_tools),
    )
