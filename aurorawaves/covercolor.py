"""The dominant colour of a cover image, as an accent for the app.

Covers are mostly photos: the colour that covers the most area is often a dull background (black,
white, grey skin tones). So pixels count by how colourful they are, grouped by hue, and the winning
hue's average is then nudged into a range that reads well as an accent on a dark or light window.
A cover with no real colour (black and white, greys) gives "", and the app keeps its usual accent.
"""
import colorsys
import os
import urllib.request

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImage

UA = "Mozilla/5.0 (X11; Linux x86_64) AuroraWaves"
HUE_BUCKETS = 24
SAMPLE = 40                     # the image is scaled to SAMPLE x SAMPLE before counting


def load(url):
    """A QImage from an http(s) / file URL or a plain path; a null image when it cannot be read."""
    img = QImage()
    if url.startswith(("http://", "https://")):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=8) as r:
            img.loadFromData(r.read(4 * 1024 * 1024))
    else:
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if os.path.isfile(path):
            img.load(path)
    return img


def dominant(img):
    """"#rrggbb" for the most prominent colourful hue of the image, or "" when it has none."""
    if img.isNull():
        return ""
    img = img.scaled(SAMPLE, SAMPLE).convertToFormat(QImage.Format.Format_ARGB32)
    weight = [0.0] * HUE_BUCKETS
    sums = [[0.0, 0.0, 0.0] for _ in range(HUE_BUCKETS)]
    total = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() < 128:
                continue
            total += 1
            r, g, b = c.redF(), c.greenF(), c.blueF()
            h, l, s = colorsys.rgb_to_hls(r, g, b)
            if l < 0.12 or l > 0.92 or s < 0.18:
                continue                       # near black / white / grey: no hue to speak of
            w = s * s * (1 - abs(l - 0.5) * 1.2)  # vivid, mid-light pixels count the most
            i = int(h * HUE_BUCKETS) % HUE_BUCKETS
            weight[i] += w
            sums[i][0] += r * w
            sums[i][1] += g * w
            sums[i][2] += b * w
    if not total:
        return ""
    # neighbouring hues belong together (a red cover spreads over two or three buckets)
    best, best_w = 0, -1.0
    for i in range(HUE_BUCKETS):
        w = weight[i - 1] * 0.5 + weight[i] + weight[(i + 1) % HUE_BUCKETS] * 0.5
        if w > best_w:
            best, best_w = i, w
    if best_w / total < 0.02:                   # only a few specks of colour: treat as grey
        return ""
    idx = [(best - 1) % HUE_BUCKETS, best, (best + 1) % HUE_BUCKETS]
    w = sum(weight[i] for i in idx)
    r, g, b = (sum(sums[i][k] for i in idx) / w for k in range(3))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = min(max(l, 0.42), 0.62)
    s = min(max(s, 0.5), 0.9)
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


_cache = {}


def color_of(url):
    if not url:
        return ""
    if url not in _cache:
        try:
            _cache[url] = dominant(load(url))
        except Exception:
            return ""                          # network hiccup: try again next time
        if len(_cache) > 300:
            _cache.pop(next(iter(_cache)))
    return _cache[url]
