"""
download_fonts.py — Cross-platform font downloader (no extra deps beyond stdlib).

Downloads six TTF files required by pdf_export.py into the fonts/ directory:
  Outfit-Light.ttf, Outfit-SemiBold.ttf, Outfit-Bold.ttf,
  Inter-Regular.ttf, Inter-Medium.ttf, JetBrainsMono-Regular.ttf

Run from the project root:
    python scripts/download_fonts.py
"""

import os
import urllib.request
import zipfile
import io

FONTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts"
)

# Direct raw TTF URLs — google-fonts GitHub mirror + JetBrains GitHub
FONT_URLS = [
    (
        "Outfit-Light.ttf",
        "https://raw.githubusercontent.com/Outfitio/Outfit-Fonts/main/fonts/ttf/Outfit-Light.ttf",
    ),
    (
        "Outfit-SemiBold.ttf",
        "https://raw.githubusercontent.com/Outfitio/Outfit-Fonts/main/fonts/ttf/Outfit-SemiBold.ttf",
    ),
    (
        "Outfit-Bold.ttf",
        "https://raw.githubusercontent.com/Outfitio/Outfit-Fonts/main/fonts/ttf/Outfit-Bold.ttf",
    ),
    (
        "JetBrainsMono-Regular.ttf",
        "https://github.com/JetBrains/JetBrainsMono/raw/master/fonts/ttf/JetBrainsMono-Regular.ttf",
    ),
]

INTER_RELEASE_URL = "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip"
INTER_TARGETS = {
    "Inter-Regular.ttf",
    "Inter-Medium.ttf",
}


def _download(url: str, dest: str) -> None:
    filename = os.path.basename(dest)
    print(f"  Downloading {filename}...", end=" ", flush=True)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; font-downloader/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    with open(dest, "wb") as f:
        f.write(data)
    print(f"OK ({len(data):,} bytes)")


def _download_inter() -> None:
    print(f"  Downloading Inter fonts from release...", end=" ", flush=True)
    req = urllib.request.Request(
        INTER_RELEASE_URL,
        headers={"User-Agent": "Mozilla/5.0 (compatible; font-downloader/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    print(f"OK ({len(data):,} bytes)")
    
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for name in zf.namelist():
            base_name = os.path.basename(name)
            if base_name in INTER_TARGETS and name.endswith(".ttf"):
                dest = os.path.join(FONTS_DIR, base_name)
                with zf.open(name) as src_f, open(dest, "wb") as dst_f:
                    dst_f.write(src_f.read())
                print(f"  Extracted {base_name}")


def main() -> None:
    os.makedirs(FONTS_DIR, exist_ok=True)
    print(f"Fonts directory: {FONTS_DIR}\n")

    for filename, url in FONT_URLS:
        dest = os.path.join(FONTS_DIR, filename)
        if os.path.exists(dest) and os.path.getsize(dest) > 1000:
            print(f"  [skip] {filename} already present")
            continue
        _download(url, dest)

    # Check if Inter fonts are present
    missing_inter = [
        f for f in INTER_TARGETS
        if not os.path.exists(os.path.join(FONTS_DIR, f))
        or os.path.getsize(os.path.join(FONTS_DIR, f)) < 1000
    ]
    if missing_inter:
        _download_inter()
    else:
        print("  [skip] Inter fonts already present")

    print("\nAll fonts downloaded.")

    # Verify all present
    all_targets = [f for f, _ in FONT_URLS] + list(INTER_TARGETS)
    missing = [
        f for f in all_targets
        if not os.path.exists(os.path.join(FONTS_DIR, f))
        or os.path.getsize(os.path.join(FONTS_DIR, f)) < 1000
    ]
    if missing:
        print(f"\nWARNING - missing/corrupt fonts: {missing}")
        raise SystemExit(1)
    print("All 6 font files verified OK")


if __name__ == "__main__":
    main()
