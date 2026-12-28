"""Print the encoding, delimiter, line count and first rows of every raw file."""

from pathlib import Path

RAW_DIR = Path(__file__).parent / "raw"


def detect_encoding(content: bytes) -> str:
    if content.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    try:
        content.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1254"


for path in sorted(RAW_DIR.iterdir()):
    if not path.is_file() or path.name.startswith("."):
        continue
    content = path.read_bytes()
    encoding = detect_encoding(content)
    lines = content.decode(encoding, errors="replace").splitlines()
    header = lines[0] if lines else ""
    delimiter = max(";,\t|", key=header.count)

    print(f"\n=== {path.name} ===")
    print(f"size: {len(content) / 1024:,.0f} KB, lines: {len(lines):,}")
    print(f"encoding: {encoding}, delimiter: {delimiter!r}")
    for line in lines[:6]:
        print(f"  {line}")
