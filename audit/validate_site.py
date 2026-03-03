#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


SITE_ORIGIN = "https://kairos-route.github.io"


@dataclass(frozen=True)
class LinkTag:
  rel: tuple[str, ...]
  href: str | None
  attrs: dict[str, str]


class HeadParser(HTMLParser):
  def __init__(self) -> None:
    super().__init__(convert_charrefs=True)
    self.in_head = False
    self.in_script = False
    self.metas: list[dict[str, str]] = []
    self.links: list[LinkTag] = []
    self.scripts: list[str] = []
    self._script_buf: list[str] = []

  def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
    attrs_dict: dict[str, str] = {k.lower(): (v or "") for k, v in attrs}
    if tag.lower() == "head":
      self.in_head = True
    if not self.in_head:
      return
    if tag.lower() == "meta":
      self.metas.append(attrs_dict)
    if tag.lower() == "link":
      rel_raw = (attrs_dict.get("rel") or "").strip().lower()
      rel = tuple(r for r in rel_raw.split() if r)
      self.links.append(LinkTag(rel=rel, href=attrs_dict.get("href"), attrs=attrs_dict))
    if tag.lower() == "script":
      self.in_script = True
      self._script_buf = []

  def handle_endtag(self, tag: str) -> None:
    if tag.lower() == "head":
      self.in_head = False
    if tag.lower() == "script" and self.in_script:
      self.in_script = False
      self.scripts.append("".join(self._script_buf).strip())
      self._script_buf = []

  def handle_data(self, data: str) -> None:
    if self.in_head and self.in_script:
      self._script_buf.append(data)


def _first_link(links: list[LinkTag], rel: str) -> LinkTag | None:
  for link in links:
    if rel in link.rel:
      return link
  return None


def _find_meta(metas: list[dict[str, str]], *, key: str, value: str) -> dict[str, str] | None:
  key = key.lower()
  value = value.lower()
  for meta in metas:
    if meta.get(key, "").lower() == value:
      return meta
  return None


def _has_meta(metas: list[dict[str, str]], *, key: str, value: str) -> bool:
  return _find_meta(metas, key=key, value=value) is not None


def _has_meta_refresh(html: str) -> bool:
  return bool(re.search(r'http-equiv\s*=\s*["\']refresh["\']', html, flags=re.IGNORECASE))


def _jsonld_blocks(html: str) -> list[dict[str, Any]]:
  blocks: list[dict[str, Any]] = []
  for match in re.finditer(
    r'<script[^>]+type\s*=\s*["\']application/ld\+json["\'][^>]*>(?P<body>.*?)</script>',
    html,
    flags=re.IGNORECASE | re.DOTALL,
  ):
    raw = match.group("body").strip()
    if not raw:
      continue
    try:
      data = json.loads(raw)
    except json.JSONDecodeError:
      continue
    if isinstance(data, dict):
      blocks.append(data)
    elif isinstance(data, list):
      for item in data:
        if isinstance(item, dict):
          blocks.append(item)
  return blocks


def _collect_url_fields(obj: Any, out: list[str]) -> None:
  if isinstance(obj, dict):
    for k, v in obj.items():
      if isinstance(k, str) and k.lower() in {"url", "logo", "image", "item"}:
        if isinstance(v, str):
          out.append(v)
      _collect_url_fields(v, out)
  elif isinstance(obj, list):
    for item in obj:
      _collect_url_fields(item, out)


def _extract_hrefs(html: str) -> set[str]:
  hrefs: set[str] = set()
  for match in re.finditer(r'\bhref\s*=\s*(["\'])(?P<href>.*?)\1', html, flags=re.IGNORECASE | re.DOTALL):
    href = match.group("href").strip()
    if href:
      hrefs.add(href)
  return hrefs


def _check_internal_href_exists(href: str, *, site_root: Path) -> bool:
  href = href.split("#", 1)[0].split("?", 1)[0].strip()
  if not href or href == "#":
    return True
  if href.startswith(("http://", "https://", "mailto:", "tel:")):
    return True
  if href.startswith("#"):
    return True
  if not href.startswith("/"):
    # Relative hrefs are allowed in-body (e.g., "#features") but we enforce absolute internal links elsewhere.
    return True

  if href == "/":
    return (site_root / "index.html").exists()

  # Directory-style routes (GH Pages)
  if href.endswith("/"):
    return (site_root / href.lstrip("/") / "index.html").exists()

  return (site_root / href.lstrip("/")).exists()


def _strip_url_params(path: str) -> str:
  return path.split("#", 1)[0].split("?", 1)[0].strip()


def validate_page(path: Path, *, site_root: Path) -> list[str]:
  issues: list[str] = []
  html = path.read_text(encoding="utf-8", errors="replace")

  # Skip 404: it is intentionally noindex and may omit some social tags.
  is_404 = path.name == "404.html"

  parser = HeadParser()
  parser.feed(html)

  if _has_meta_refresh(html):
    issues.append("Meta refresh detectado (debe eliminarse).")

  canonical = _first_link(parser.links, "canonical")
  if not canonical or not canonical.href:
    issues.append("Falta canonical.")
  else:
    if not canonical.href.startswith(SITE_ORIGIN):
      issues.append(f"Canonical no absoluto o fuera de origin: {canonical.href!r}")

  if not is_404:
    og_url = _find_meta(parser.metas, key="property", value="og:url")
    og_img = _find_meta(parser.metas, key="property", value="og:image")
    if not og_url or not og_url.get("content", "").startswith(SITE_ORIGIN):
      issues.append("OG url ausente o no absoluto.")
    og_img_content = (og_img or {}).get("content", "")
    if not og_img or not og_img_content.startswith(SITE_ORIGIN):
      issues.append("OG image ausente o no absoluto.")
    else:
      og_path = og_img_content.removeprefix(SITE_ORIGIN)
      if og_path.startswith("/") and not (site_root / og_path.lstrip("/")).exists():
        issues.append(f"OG image apunta a un asset inexistente: {og_path!r}")

  # Favicons / manifest / theme-color
  if not any(("icon" in link.rel) and (_strip_url_params(link.href or "") == "/favicon.ico") for link in parser.links):
    issues.append("Falta link a /favicon.ico.")
  if not _first_link(parser.links, "manifest"):
    issues.append("Falta link rel=manifest.")
  if not _has_meta(parser.metas, key="name", value="theme-color"):
    issues.append("Falta meta theme-color.")

  # Assets should be absolute from root for GH Pages robustness.
  stylesheet_hrefs = [l.href for l in parser.links if "stylesheet" in l.rel and l.href]
  for href in stylesheet_hrefs:
    if href.startswith("../") or href.startswith("./"):
      issues.append(f"Stylesheet con ruta relativa: {href!r}")
    href_path = _strip_url_params(href)
    if href_path.startswith("/") and not href_path.startswith("//") and not (site_root / href_path.lstrip("/")).exists():
      issues.append(f"Stylesheet apunta a un asset inexistente: {href!r}")

  # Basic existence check for local icon/manifest references
  for link in parser.links:
    if not link.href:
      continue
    href_path = _strip_url_params(link.href)
    if href_path.startswith("/") and not href_path.startswith("//"):
      if not (site_root / href_path.lstrip("/")).exists():
        # Skip known virtual paths that may not exist locally (none expected)
        issues.append(f"Link href apunta a un asset inexistente: {link.href!r}")
        break

  # JS no-js toggling
  if 'class="no-js"' not in html and "class='no-js'" not in html:
    issues.append("Falta class no-js en <html>.")
  if not any("classList.add('js')" in s or 'classList.add("js")' in s for s in parser.scripts):
    issues.append("Falta script para añadir clase js (progressive enhancement).")

  # Internal links should resolve to real files/directories
  for href in _extract_hrefs(html):
    if href.startswith("/") and not _check_internal_href_exists(href, site_root=site_root):
      issues.append(f"Link interno roto (no existe en repo): {href!r}")
      break

  # JSON-LD absolute URL fields (best-effort)
  for block in _jsonld_blocks(html):
    urls: list[str] = []
    _collect_url_fields(block, urls)
    for u in urls:
      if isinstance(u, str) and (u.startswith("./") or u.startswith("../") or u.startswith("/assets/")):
        issues.append(f"JSON-LD contiene URL no absoluta: {u!r}")
        break

  return issues


def main() -> int:
  site_root = Path(__file__).resolve().parents[1]
  html_files = sorted([p for p in site_root.rglob("*.html") if "audit/evidence" not in str(p)])

  total_issues = 0
  for path in html_files:
    rel = path.relative_to(site_root)
    issues = validate_page(path, site_root=site_root)
    if not issues:
      continue
    total_issues += len(issues)
    print(f"\n[{rel}]")
    for i in issues:
      print(f"- {i}")

  # Sitemap sanity: every loc points to an existing route in the repo
  sitemap_path = site_root / "sitemap.xml"
  if sitemap_path.exists():
    try:
      root = ET.fromstring(sitemap_path.read_text(encoding="utf-8", errors="replace"))
      ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
      locs = [el.text.strip() for el in root.findall(".//sm:loc", ns) if el.text and el.text.strip()]
      for loc in locs:
        if not loc.startswith(SITE_ORIGIN):
          total_issues += 1
          print(f"\n[sitemap.xml]\n- loc fuera de origin: {loc!r}")
          break
        path_part = loc.removeprefix(SITE_ORIGIN)
        if path_part == "/":
          ok = (site_root / "index.html").exists()
        elif path_part.endswith("/"):
          ok = (site_root / path_part.lstrip("/") / "index.html").exists()
        else:
          ok = (site_root / path_part.lstrip("/")).exists()
        if not ok:
          total_issues += 1
          print(f"\n[sitemap.xml]\n- loc apunta a ruta inexistente: {loc!r}")
          break
    except Exception:
      total_issues += 1
      print("\n[sitemap.xml]\n- No se pudo parsear sitemap.xml (XML inválido).")

  if total_issues == 0:
    print("OK: no se detectaron issues estructurales en HTML/head.")
    return 0

  print(f"\nFAIL: {total_issues} issues detectados.")
  return 1


if __name__ == "__main__":
  raise SystemExit(main())
