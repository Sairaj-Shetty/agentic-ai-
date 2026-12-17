"""Isolated document parser. Fixed entry point, no shell, no network or agent input code."""

import json
import sys
from io import BytesIO

from pypdf import PdfReader


def main():
    # Best-effort OS resource caps on Unix; parent wall-clock timeout works on Windows too.
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (384 * 1024 * 1024, 384 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    except ImportError:
        pass
    data = sys.stdin.buffer.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("PDF too large")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise ValueError("Encrypted PDF is unsupported")
    text = []
    for i in range(min(len(reader.pages), 12)):
        text.append((reader.pages[i].extract_text() or "")[:12000])
    sys.stdout.write(json.dumps("\n".join(text)[:60000]))


if __name__ == "__main__":
    main()
