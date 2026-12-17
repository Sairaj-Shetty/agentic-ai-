"""Read-only tools. Network content is data; it never grants tool permissions."""

import hashlib
import http.client
import ipaddress
import json
import logging
import re
import socket
import ssl
import subprocess
import sys
from datetime import date
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from app.config import ROOT
from app.schemas import SearchHit, Source

log = logging.getLogger(__name__)
MAX_BYTES = 2_000_000


class ToolError(Exception):
    pass


class SearchInput(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    limit: int = Field(default=4, ge=1, le=8)


def canonical_url(url: str) -> str:
    p = urlsplit(str(url))
    q = [
        (k, v)
        for k, v in parse_qsl(p.query)
        if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}
    ]
    return urlunsplit(
        (p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", urlencode(sorted(q)), "")
    )


def public_target(url: str):
    p = urlsplit(url)
    if (
        p.scheme != "https"
        or not p.hostname
        or p.username
        or p.password
        or p.port not in (None, 443)
    ):
        raise ToolError("Only public HTTPS URLs on port 443 without credentials are permitted")
    try:
        addresses = {
            row[4][0] for row in socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
        }
    except OSError as exc:
        raise ToolError("DNS lookup failed") from exc
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise ToolError("Private, reserved or mixed-address targets are blocked")
    return p, min(addresses)


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, hostname, address):
        super().__init__(hostname, timeout=12, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        # Connect to the validated IP; retain original hostname for TLS verification/SNI.
        sock = socket.create_connection((self.address, 443), timeout=self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise


def safe_fetch(url: str) -> tuple[bytes, str]:
    for _ in range(4):
        p, address = public_target(url)
        conn = PinnedHTTPS(p.hostname, address)
        try:
            path = urlunsplit(("", "", p.path or "/", p.query, ""))
            conn.request(
                "GET",
                path,
                headers={
                    "User-Agent": "ResearchAssistant/0.1 (read-only academic research)",
                    "Accept-Encoding": "identity",
                },
            )
            response = conn.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location:
                    raise ToolError("Redirect without location")
                url = urljoin(url, location)
                continue  # Revalidate every redirect, including DNS.
            if response.status != 200:
                raise ToolError(f"Source returned HTTP {response.status}")
            kind = response.getheader("Content-Type", "").split(";")[0].lower()
            if kind not in {"text/html", "text/plain", "text/markdown", "application/pdf"}:
                raise ToolError("Unsupported document type")
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ToolError("Document exceeds 2 MB boundary")
            return data, kind
        except (OSError, http.client.HTTPException) as exc:
            raise ToolError("Network retrieval failed") from exc
        finally:
            conn.close()
    raise ToolError("Too many redirects")


def build_source(title, url, content, publication=None):
    content = re.sub(r"[ \t]+", " ", content).strip()[:60000]
    domain = urlsplit(url).hostname or ""
    notes = ["Publisher identity and factual accuracy are not automatically established."]
    if publication is None:
        notes.append("Publication date unavailable; freshness cannot be established.")
    elif (date.today() - publication).days > 730:
        notes.append("Older than two years; assess suitability for time-sensitive questions.")
    if re.search(
        r"ignore (all |previous |prior )?instructions|system prompt|you are now",
        content,
        re.IGNORECASE,
    ):
        notes.append("Potential instruction-like content detected; treated as untrusted data.")
    digest = hashlib.sha256(content.encode()).hexdigest()
    return Source(
        id="S" + hashlib.sha256(canonical_url(url).encode()).hexdigest()[:12],
        title=title[:400],
        url=url,
        domain=domain,
        publication_date=publication,
        content=content,
        content_hash=digest,
        quality_notes=notes,
    )


class LiveTools:
    def __init__(self, key):
        self.key = key

    def search(self, request: SearchInput) -> list[SearchHit]:
        # Fixed provider endpoint; queries cannot select arbitrary API hosts.
        try:
            with httpx.Client(timeout=20, follow_redirects=False, trust_env=False) as client:
                response = client.post(
                    "https://api.tavily.com/search",
                    json={
                        "api_key": self.key,
                        "query": request.query,
                        "max_results": request.limit,
                        "include_raw_content": False,
                    },
                )
                response.raise_for_status()
                return [
                    SearchHit(title=r["title"], url=r["url"])
                    for r in response.json()["results"][: request.limit]
                ]
        except Exception as exc:
            # Never log provider request bodies, headers, or credentials.
            raise ToolError("Search provider request failed") from exc

    def retrieve(self, hit: SearchHit) -> Source:
        data, kind = safe_fetch(str(hit.url))
        publication = None
        title = hit.title
        if kind == "application/pdf":
            try:
                parsed = subprocess.run(
                    [sys.executable, "-m", "app.pdf_worker"],
                    input=data,
                    capture_output=True,
                    timeout=15,
                    check=True,
                    cwd=ROOT,
                )
                content = json.loads(parsed.stdout)
            except Exception as exc:
                raise ToolError("PDF extraction failed") from exc
        elif kind == "text/html":
            soup = BeautifulSoup(data, "html.parser")
            meta = soup.find("meta", attrs={"property": "article:published_time"}) or soup.find(
                "meta", attrs={"name": "date"}
            )
            if meta:
                try:
                    publication = date.fromisoformat(str(meta.get("content", ""))[:10])
                except ValueError:
                    pass
            if soup.title:
                title = soup.title.get_text(" ", strip=True)
            for tag in soup(["script", "style", "nav", "footer", "noscript", "form"]):
                tag.decompose()
            content = soup.get_text("\n", strip=True)
        else:
            content = data.decode("utf-8", errors="replace")
        try:
            return build_source(title, str(hit.url), content, publication)
        except ValueError as exc:
            raise ToolError("Insufficient extractable source text") from exc


class CorpusTools:
    """Real, revision-pinned OWASP text, not invented search results."""

    def __init__(self, path=None):
        self.path = path or ROOT / "corpus"
        self.entries = json.loads((self.path / "manifest.json").read_text())

    def search(self, request: SearchInput) -> list[SearchHit]:
        terms = set(re.findall(r"[a-z]{4,}", request.query.lower())) - {
            "research",
            "compare",
            "information",
            "sources",
            "current",
            "report",
            "about",
            "with",
            "what",
            "findings",
        }
        scored = []
        for entry in self.entries:
            content = (self.path / entry["file"]).read_text()
            score = sum(min(content.lower().count(t), 5) for t in terms)
            if score:
                scored.append((score, entry))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [SearchHit(title=e["title"], url=e["url"]) for _, e in scored[: request.limit]]

    def retrieve(self, hit: SearchHit) -> Source:
        for entry in self.entries:
            if canonical_url(entry["url"]) == canonical_url(str(hit.url)):
                return build_source(
                    entry["title"], entry["url"], (self.path / entry["file"]).read_text()
                )
        raise ToolError("URL not in bundled corpus")
