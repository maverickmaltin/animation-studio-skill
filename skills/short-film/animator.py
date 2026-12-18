#!/usr/bin/env python3
"""The Animation Studio tool, for the animation-studio skills.

Plain Python 3.9 or newer, with nothing to install. The cut uses ffmpeg (free).

  animator.py doctor                            what this computer has: ffmpeg, fonts, free draft voices
  animator.py cartoon PHOTO [--style 3d]        one photo, ready to become a scene from an animated movie
  animator.py new "Lunch Quest" --style 3d      a folder for a short film (it becomes the one you're on)
  animator.py styles [3d]                       the styles: the look, the music, the narrator
  animator.py cast                              checks and copies the photos in cast.json; the cast sheet
  animator.py script                            the film shot by shot from film.json; the storyboard
  animator.py shots                             every character, picture, clip, line and song to make
  animator.py check                             what's made and what's missing; a contact sheet
  animator.py voice [--say]                     the lines and the narration; --say makes free drafts
  animator.py add [FILE] --clip 3               brings in a file made in another app (default: the newest download)
  animator.py cut                               the film: every shot, the cards, the voices and the music
  animator.py status                            the film you're on, and what's next

Add --film FOLDER to any command to work on another film.
"""

import argparse
import difflib
import glob
import html
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
FPS = 24
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920), "4:3": (1440, 1080), "3:4": (1080, 1440), "1:1": (1080, 1080)}
FORMAT_WORDS = {"16:9": "wide 16:9", "9:16": "tall 9:16 vertical", "4:3": "4:3", "3:4": "tall 3:4",
                "1:1": "square 1:1"}
FORMATS_SAID = ('"16:9" (YouTube, a TV), "9:16" (Reels, TikTok, Shorts), "1:1" (square), "4:3" or "3:4" '
                "(the shape of most photos)")
TYPES = ("logo", "card", "shot", "title", "end")
DEFAULT_SEC = {"logo": 3.0, "card": 2.0, "shot": 5.0, "title": 3.5, "end": 6.0}
LIMITS = {"logo": (1.5, 6.0), "card": (1.0, 6.0), "shot": (1.0, 15.0), "title": (2.0, 8.0), "end": (3.0, 12.0)}
RESOLUTIONS = ("480p", "720p", "1080p")
WPS = 2.5          # narration: words a second
TALK_WPS = 2.7     # a character's line: words a second
VO_AT = 0.3        # narration starts this long into its scene
LINE_AT = 0.4      # a line that isn't lip-synced starts this long into its shot
CLIP_MIN, CLIP_MAX = 4, 15
AUDIO_EXT = (".wav", ".mp3", ".m4a", ".aac", ".aiff", ".aif", ".caf", ".ogg", ".opus", ".flac")
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
STILL_EXT = (".png", ".jpg", ".jpeg", ".webp")
PHOTO_EXT = STILL_EXT + (".heic", ".heif", ".gif", ".bmp", ".tif", ".tiff", ".avif")
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS)]
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
PHOTO_ACTION = ("Everyone in it comes to life: they smile, blink, breathe and move a little, hair and clothes "
                "stir, and the camera drifts slowly in.")
PICK = "PICK ONE WITH list_voices"

NO_FFMPEG = ("The cut needs ffmpeg, a free video tool, and it isn't on this computer. "
             "Mac with Homebrew: brew install ffmpeg. Windows: winget install --id Gyan.FFmpeg. "
             "Linux: sudo apt install ffmpeg. Then run doctor again.")


# ---------------------------------------------------------------- small helpers

def out(tag, msg=""):
    print(f"{tag:<10} {msg}".rstrip())


def die(msg):
    print(f"STOP       {msg}")
    sys.exit(1)


def read_json(path):
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        die(f"There's no {path.name} in {path.parent}.")
    except json.JSONDecodeError as e:
        die(f"{path.name} isn't valid JSON (line {e.lineno}, column {e.colno}): {e.msg}.")


def dumps(o, ind=0):
    """JSON with two-space indents that keeps short lists like ["ava", "ben"] on one line."""
    sp = "  " * ind
    if isinstance(o, dict):
        if not o:
            return "{}"
        return "{\n" + ",\n".join(f"{sp}  {json.dumps(str(k), ensure_ascii=False)}: {dumps(v, ind + 1)}"
                                  for k, v in o.items()) + "\n" + sp + "}"
    if isinstance(o, list):
        if not o:
            return "[]"
        flat = json.dumps(o, ensure_ascii=False)
        if all(not isinstance(x, (dict, list)) for x in o) and len(flat) <= 72:
            return flat
        return "[\n" + ",\n".join(f"{sp}  {dumps(x, ind + 1)}" for x in o) + "\n" + sp + "]"
    return json.dumps(o, ensure_ascii=False)


def write_json(path, data):
    Path(path).write_text(dumps(data) + "\n", encoding="utf-8")


def ascii_id(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def slugify(s):
    return ascii_id(s)[:48].strip("-") or "film"


def mmss(t):
    m, s = divmod(int(round(max(0.0, t))), 60)
    return f"{m}:{s:02d}"


def mmss_f(t):
    """Like mmss, with the half second kept (0:08.5) when the music needs to hit it."""
    t = max(0.0, t)
    if abs(t - round(t)) < 0.05:
        return mmss(t)
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:04.1f}"


def sentence(s):
    s = str(s or "").strip()
    if s and s[-1] not in ".!?\"'":
        s += "."
    return s


def cap(s):
    s = str(s or "").strip()
    return s[:1].upper() + s[1:]


def an(word):
    return ("an " if word[:1].lower() in "aeiou" else "a ") + word


def a_kind(G):
    """'a 3D animated', 'an anime': the style as it reads in a prompt, before "film"."""
    k = G.get("kind") or G["name"].lower()
    return ("an " if k[:1].lower() in "aeiou" else "a ") + k


def words(s):
    return len(re.findall(r"[A-Za-z0-9']+", str(s or "")))


def col(c, alpha=None):
    c = str(c or "#FFFFFF").strip()
    v = "0x" + c.lstrip("#").upper() if c.startswith("#") else c
    return f"{v}@{alpha}" if alpha is not None else v


def q(expr):
    s = str(expr)
    return f"'{s}'" if any(ch in s for ch in ",;[]") else s


def rel(movie, p):
    try:
        return Path(p).resolve().relative_to(movie.resolve()).as_posix()
    except ValueError:
        return str(p)


def resolve_path(movie, p):
    pp = Path(str(p)).expanduser()
    if pp.is_absolute():
        return pp
    a = movie / pp
    return a if a.exists() else (Path.cwd() / pp)


def newest(folder, stem, exts):
    """The newest file called stem.<any of exts> in folder: the last one you made wins."""
    best = None
    for p in Path(folder).glob(stem + ".*"):
        if p.suffix.lower() in exts and p.is_file():
            if best is None or p.stat().st_mtime > best.stat().st_mtime:
                best = p
    return best


_STYLES = None


def styles():
    global _STYLES
    if _STYLES is None:
        _STYLES = read_json(HERE / "styles.json")
    return _STYLES


# ---------------------------------------------------------------- where films live

def studio_home():
    env = os.environ.get("ANIMATION_HOME")
    if env:
        return Path(env).expanduser()
    for d in ("Movies", "Videos"):
        if (Path.home() / d).is_dir():
            return Path.home() / d / "Animation Studio"
    return Path.home() / "Animation Studio"


def set_current(folder):
    h = studio_home()
    h.mkdir(parents=True, exist_ok=True)
    (h / ".current").write_text(str(Path(folder).resolve()), encoding="utf-8")


def resolve_movie(args, must=True):
    if getattr(args, "movie", None):
        p = Path(args.movie).expanduser().resolve()
        if p.is_file():
            p = p.parent
        if not p.is_dir():
            die(f"There's no folder {p}.")
        return p
    cwd = Path.cwd()
    if (cwd / "film.json").exists() or (cwd / "cast.json").exists():
        return cwd
    cur = studio_home() / ".current"
    if cur.exists():
        p = Path(cur.read_text(encoding="utf-8").strip())
        if p.is_dir():
            return p
    if must:
        die('There\'s no film yet. Start one: animator.py cartoon photo.jpg, or animator.py new "Your Title" --style 3d')
    return None


def unique_folder(base):
    """base, or base-2, base-3... if a film is already there."""
    if not (base / "film.json").exists():
        return base
    n = 2
    while (base.parent / f"{base.name}-{n}" / "film.json").exists():
        n += 1
    return base.parent / f"{base.name}-{n}"


def fresh_work(movie, name=".anim-work"):
    w = movie / name
    if w.exists():
        shutil.rmtree(w, ignore_errors=True)
    w.mkdir(parents=True)
    return w


# ---------------------------------------------------------------- ffmpeg

_FF = None


def ffmpeg(required=True):
    global _FF
    if _FF:
        return _FF
    cands = [os.environ.get("ANIMATION_FFMPEG"), shutil.which("ffmpeg")]
    try:
        import imageio_ffmpeg  # optional: pip install imageio-ffmpeg
        cands.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    cands += ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"]
    cands += sorted(glob.glob(str(Path.home() / ".nvm/versions/node/*/bin/ffmpeg")), reverse=True)
    for c in cands:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            _FF = c
            return c
    if required:
        die(NO_FFMPEG)
    return None


def run_ff(args, what, cwd=None):
    cmd = [ffmpeg(), "-hide_banner", "-loglevel", "error", "-y"] + [str(a) for a in args]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        tail = "\n".join(r.stderr.strip().splitlines()[-6:])
        die(f"ffmpeg couldn't {what}.\n{tail}")
    return r


_PROBES = {}


def probe(path):
    key = (str(path), Path(path).stat().st_mtime if Path(path).exists() else 0)
    if key in _PROBES:
        return _PROBES[key]
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(path)], capture_output=True, text=True, errors="replace")
    s = r.stderr
    info = {"duration": 0.0, "width": 0, "height": 0, "video": False, "audio": False}
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", s)
    if m:
        info["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    for line in s.splitlines():
        if "Stream #" not in line:
            continue
        if "Video:" in line and not info["video"] and "attached pic" not in line:
            m2 = re.search(r"[ ,](\d{2,5})x(\d{2,5})(?=[ ,\[]|$)", line)
            if m2:
                info["width"], info["height"] = int(m2.group(1)), int(m2.group(2))
                info["video"] = True
        elif "Audio:" in line:
            info["audio"] = True
    rot = re.search(r"rotation of (-?\d+(?:\.\d+)?) degrees", s)
    if rot and round(abs(float(rot.group(1)))) % 180 == 90:
        info["width"], info["height"] = info["height"], info["width"]
    _PROBES[key] = info
    return info


_SILENCES = {}


def silences(path):
    """A voice file's length and its quiet stretches (under -45 dB for 0.12 s or more), in seconds."""
    key = (str(path), Path(path).stat().st_mtime if Path(path).exists() else 0)
    if key in _SILENCES:
        return _SILENCES[key]
    d = probe(path)["duration"]
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(path), "-af", "silencedetect=n=-45dB:d=0.12",
                        "-f", "null", "-"], capture_output=True, text=True, errors="replace")
    gaps, start = [], None
    for m in re.finditer(r"silence_(start|end): (-?\d+(?:\.\d+)?)", r.stderr):
        if m.group(1) == "start":
            start = max(0.0, float(m.group(2)))
        elif start is not None:
            gaps.append((start, min(d, float(m.group(2)))))
            start = None
    if start is not None:
        gaps.append((start, d))
    _SILENCES[key] = (d, gaps)
    return d, gaps


def talk_seconds(path):
    """How long the words in a voice file take, the pauses between them not counted."""
    d, gaps = silences(path)
    return max(0.0, d - sum(max(0.0, e - s) for s, e in gaps))


def speech_span(path):
    """Where the talking starts and stops in a voice file, in seconds. AI voices and voice memos often come
    with silence before and after the words (Higgsfield's voice lines do): that silence doesn't count."""
    d, gaps = silences(path)
    lead, last = 0.0, d
    if gaps and gaps[0][0] <= 0.1:
        lead = gaps[0][1]
    if gaps and gaps[-1][1] >= d - 0.3 and gaps[-1][0] > lead:
        last = gaps[-1][0]
    return (lead, last) if last - lead >= 0.2 else (0.0, d)


def voice_event(path):
    """A voice line for the mix, from just before its first word to just after its last, so it starts on
    its cue whatever silence the file starts with."""
    lead, last = speech_span(path)
    ss = max(0.0, lead - 0.05)
    return {"path": path, "vol": 1.0, "kind": "voice", "ss": ss, "dur": last - ss + 0.15}


_LOUD = {}


def loudness(path, ss=None, dur=None):
    """Integrated loudness (LUFS) of a sound, or of the part of a clip that's used. None if it's silent."""
    p = Path(path)
    key = (str(p), p.stat().st_mtime if p.exists() else 0, ss, dur)
    if key in _LOUD:
        return _LOUD[key]
    cmd = [ffmpeg(), "-hide_banner", "-nostats"]
    if ss is not None:
        cmd += ["-ss", f"{ss:.3f}"]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-i", str(p), "-vn", "-af", "ebur128=framelog=quiet", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    m = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    v = float(m[-1]) if m and m[-1] != "-inf" else None
    if v is not None and v < -60:
        v = None
    _LOUD[key] = v
    return v


def level_to(path, target, ss=None, dur=None):
    """The gain in dB that brings a sound to the target loudness (never more than 20 dB either way)."""
    v = loudness(path, ss, dur)
    if v is None:
        return 0.0
    return max(-20.0, min(20.0, target - v))


def ff_features():
    ff = ffmpeg(required=False)
    if not ff:
        return None
    v = subprocess.run([ff, "-hide_banner", "-version"], capture_output=True, text=True, errors="replace").stdout
    f = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, errors="replace").stdout
    e = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, errors="replace").stdout
    m = re.search(r"ffmpeg version (\S+)", v)
    ver = m.group(1) if m else "?"
    major = re.match(r"n?(\d+)", ver)
    return {
        "path": ff, "version": ver, "major": int(major.group(1)) if major else 0,
        "drawtext": " drawtext " in f, "sidechain": " sidechaincompress " in f, "loudnorm": " loudnorm " in f,
        "gradients": " gradients " in f, "x264": "libx264" in e, "aac": re.search(r"\baac\b", e) is not None,
    }


# ---------------------------------------------------------------- pictures

def image_size(path):
    """Width and height of a PNG, JPEG, GIF or WebP, read from the file itself."""
    try:
        with open(path, "rb") as f:
            d = f.read(4 * 1024 * 1024)
    except OSError:
        return None
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", d[16:24])
    if d[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", d[6:10])
    if d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        kind = d[12:16]
        if kind == b"VP8X":
            return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
        if kind == b"VP8 ":
            w, h = struct.unpack("<HH", d[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if kind == b"VP8L":
            b = int.from_bytes(d[21:25], "little")
            return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
        return None
    if d[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(d):
            if d[i] != 0xFF:
                i += 1
                continue
            mk = d[i + 1]
            if mk in (0xD8, 0x01) or 0xD0 <= mk <= 0xD7 or mk == 0xFF:
                i += 1 if mk == 0xFF else 2
                continue
            seg = struct.unpack(">H", d[i + 2:i + 4])[0]
            if 0xC0 <= mk <= 0xCF and mk not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", d[i + 5:i + 9])
                return w, h
            i += 2 + seg
    return None


def any_image_size(path):
    s = image_size(path)
    if s:
        return s
    if shutil.which("sips"):
        r = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], capture_output=True, text=True)
        w = re.search(r"pixelWidth: (\d+)", r.stdout)
        h = re.search(r"pixelHeight: (\d+)", r.stdout)
        if w and h:
            return int(w.group(1)), int(h.group(1))
    if ffmpeg(required=False):
        i = probe(path)
        if i["width"]:
            return i["width"], i["height"]
    return None


def convert_photo(src, dst, max_side=2048):
    """Copies a photo to dst as a JPEG no bigger than max_side (HEIC from an iPhone too, on a Mac)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()
    size = any_image_size(src)
    big = (max(size) > max_side) if size else True
    if ext in (".jpg", ".jpeg") and size and not big:
        shutil.copyfile(src, dst)
        return
    if shutil.which("sips"):
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "90"]
        if big:
            cmd += ["-Z", str(max_side)]
        r = subprocess.run(cmd + [str(src), "--out", str(dst)], capture_output=True, text=True)
        if r.returncode == 0 and dst.exists() and dst.stat().st_size > 0:
            return
    if ffmpeg(required=False):
        r = subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-frames:v", "1",
                            "-vf", f"scale='min({max_side},iw)':'min({max_side},ih)':force_original_aspect_ratio=decrease",
                            "-q:v", "3", str(dst)], capture_output=True, text=True, errors="replace")
        if r.returncode == 0 and dst.exists() and dst.stat().st_size > 0:
            return
    die(f"Couldn't read the photo {src.name}. Save it as a JPG or PNG and try again.")


# ---------------------------------------------------------------- fonts

_WIN = os.environ.get("WINDIR", "C:/Windows").replace("\\", "/") + "/Fonts/"
_MAC = "/System/Library/Fonts/Supplemental/"
FONT_FILES = {
    "round": [_MAC + "Arial Rounded Bold.ttf", "/Library/Fonts/Arial Rounded Bold.ttf", _WIN + "ARLRDBD.TTF",
              _WIN + "arlrdbd.ttf"],
    "hand": [_MAC + "Bradley Hand Bold.ttf", _WIN + "segoeprb.ttf"],
    "impact": [_MAC + "Impact.ttf", _WIN + "impact.ttf"],
    "condensed": [_MAC + "DIN Condensed Bold.ttf", _MAC + "Arial Narrow Bold.ttf", _WIN + "ARIALNB.TTF", _WIN + "arialnb.ttf"],
    "narrow": [_MAC + "Arial Narrow.ttf", _WIN + "ARIALN.TTF", _WIN + "arialn.ttf"],
    "serif": [_MAC + "Georgia Bold.ttf", _MAC + "Times New Roman Bold.ttf", _WIN + "georgiab.ttf", _WIN + "timesbd.ttf"],
    "sans": [_MAC + "Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf", _WIN + "arialbd.ttf"],
    "black": [_MAC + "Arial Black.ttf", _WIN + "ariblk.ttf"],
    "light": [_MAC + "Arial.ttf", "/Library/Fonts/Arial.ttf", _WIN + "arial.ttf"],
}
FONT_NAMES = {  # looked for anywhere in the usual font folders (Linux, and fonts you've installed)
    "round": ["Nunito-Black.ttf", "Nunito-Bold.ttf", "Fredoka-Bold.ttf", "Quicksand-Bold.ttf"],
    "hand": ["Caveat-Bold.ttf", "PatrickHand-Regular.ttf"],
    "impact": ["Impact.ttf", "Anton-Regular.ttf", "LiberationSansNarrow-Bold.ttf", "DejaVuSansCondensed-Bold.ttf"],
    "condensed": ["LiberationSansNarrow-Bold.ttf", "DejaVuSansCondensed-Bold.ttf"],
    "narrow": ["LiberationSansNarrow-Regular.ttf", "DejaVuSansCondensed.ttf"],
    "serif": ["LiberationSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"],
    "sans": ["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
    "black": ["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
    "light": ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
}
FONT_NEXT = {"round": "sans", "hand": "serif", "impact": "condensed", "condensed": "sans", "narrow": "light",
             "serif": "sans", "black": "sans", "light": "sans", "sans": None}


_FONT_INDEX = None
_FONT_FOUND = {}


def _font_index():
    global _FONT_INDEX
    if _FONT_INDEX is None:
        _FONT_INDEX = {}
        roots = ["/usr/share/fonts", "/usr/local/share/fonts", str(Path.home() / ".fonts"),
                 str(Path.home() / ".local/share/fonts"), str(Path.home() / "Library/Fonts"), "/Library/Fonts"]
        for root in roots:
            for dp, _dn, fn in os.walk(root):
                for f in fn:
                    if f.lower().endswith((".ttf", ".otf")):
                        _FONT_INDEX.setdefault(f.lower(), os.path.join(dp, f))
    return _FONT_INDEX


def find_font(kind, quiet=False):
    if kind in _FONT_FOUND:
        return _FONT_FOUND[kind]
    k = kind
    while k:
        for p in FONT_FILES.get(k, []):
            if Path(p).is_file():
                _FONT_FOUND[kind] = Path(p)
                return Path(p)
        idx = _font_index()
        for n in FONT_NAMES.get(k, []):
            if n.lower() in idx:
                _FONT_FOUND[kind] = Path(idx[n.lower()])
                return _FONT_FOUND[kind]
        k = FONT_NEXT.get(k)
    idx = _font_index()
    if idx:
        p = Path(sorted(idx.values())[0])
        _FONT_FOUND[kind] = p
        return p
    if quiet:
        return None
    die("There are no fonts this tool can use (.ttf). Put one in the film folder and add it to film.json "
        'as "fonts": {"title": "my-font.ttf"}.')


class TTF:
    """Just enough of a TrueType font to measure text, so titles fit the frame exactly."""

    def __init__(self, path):
        self.upm, self.adv, self.cmap, self.ok = 1000, [], {}, False
        try:
            self._load(Path(path).read_bytes())
            self.ok = bool(self.adv and self.cmap)
        except Exception:
            self.ok = False

    def _load(self, d):
        base = struct.unpack(">I", d[12:16])[0] if d[:4] == b"ttcf" else 0
        n = struct.unpack(">H", d[base + 4:base + 6])[0]
        t = {}
        for i in range(n):
            r = base + 12 + 16 * i
            t[d[r:r + 4].decode("latin-1")] = struct.unpack(">II", d[r + 8:r + 16])
        ho = t["head"][0]
        self.upm = struct.unpack(">H", d[ho + 18:ho + 20])[0] or 1000
        hh = t["hhea"][0]
        nh = struct.unpack(">H", d[hh + 34:hh + 36])[0]
        mo = t["hmtx"][0]
        self.adv = [struct.unpack(">H", d[mo + 4 * i:mo + 4 * i + 2])[0] for i in range(nh)]
        co = t["cmap"][0]
        nsub = struct.unpack(">H", d[co + 2:co + 4])[0]
        best = None
        for i in range(nsub):
            pid, eid, off = struct.unpack(">HHI", d[co + 4 + 8 * i:co + 12 + 8 * i])
            fmt = struct.unpack(">H", d[co + off:co + off + 2])[0]
            score = {(3, 10): 4, (0, 4): 4, (3, 1): 3, (0, 3): 3}.get((pid, eid), 1 if pid == 0 else 0)
            if fmt in (4, 12) and (best is None or score > best[0]):
                best = (score, co + off, fmt)
        if not best:
            return
        _s, so, fmt = best
        if fmt == 4:
            segx2 = struct.unpack(">H", d[so + 6:so + 8])[0]
            seg = segx2 // 2
            ends = struct.unpack(f">{seg}H", d[so + 14:so + 14 + segx2])
            starts = struct.unpack(f">{seg}H", d[so + 16 + segx2:so + 16 + 2 * segx2])
            deltas = struct.unpack(f">{seg}h", d[so + 16 + 2 * segx2:so + 16 + 3 * segx2])
            rpos = so + 16 + 3 * segx2
            ros = struct.unpack(f">{seg}H", d[rpos:rpos + segx2])
            for k in range(seg):
                s, e, dl, ro = starts[k], ends[k], deltas[k], ros[k]
                if s == 0xFFFF:
                    continue
                for c in range(s, min(e, 0x2FFF) + 1):
                    if ro == 0:
                        g = (c + dl) & 0xFFFF
                    else:
                        gp = rpos + 2 * k + ro + 2 * (c - s)
                        g = struct.unpack(">H", d[gp:gp + 2])[0]
                        if g:
                            g = (g + dl) & 0xFFFF
                    if g:
                        self.cmap[c] = g
        else:
            ng = struct.unpack(">I", d[so + 12:so + 16])[0]
            for k in range(ng):
                s, e, g0 = struct.unpack(">III", d[so + 16 + 12 * k:so + 28 + 12 * k])
                for c in range(s, min(e, 0x2FFF) + 1):
                    self.cmap[c] = g0 + (c - s)

    def width(self, text, size):
        if not self.ok:
            return len(text) * size * 0.56
        tot = 0.0
        for ch in text:
            g = self.cmap.get(ord(ch))
            if g is None:
                tot += self.upm * 0.5
            else:
                tot += self.adv[g] if g < len(self.adv) else self.adv[-1]
        return tot * size / self.upm


_TTFS = {}


def ttf(path):
    key = str(path)
    if key not in _TTFS:
        _TTFS[key] = TTF(path)
    return _TTFS[key]


def fit(font, lines, max_w, max_size, min_size=10):
    w1 = max((ttf(font).width(l, 100) for l in lines if l), default=0) / 100
    if w1 <= 0:
        return int(max_size)
    return int(max(min_size, min(max_size, max_w / (w1 * 1.03))))


def wrap(font, text, size, max_w):
    """Lines that fit max_w. Runs of spaces are kept inside a line (the gaps in a credits block)."""
    lines, cur = [], ""
    for gap, w in re.findall(r"( *)(\S+)", str(text)):
        t = (cur + (gap or " ") + w) if cur else w
        if cur and ttf(font).width(t, size) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def split_title(title, font, max_w, max_size, max_lines=2):
    """The title on one line if it's big enough there, or on 2 (or 3, on a tall frame) balanced lines."""
    from itertools import combinations
    ws = title.split()
    best = ([title], fit(font, [title], max_w, max_size))
    if len(ws) < 2 or best[1] >= max_size * 0.72:
        return best
    for n in range(2, min(max_lines, len(ws)) + 1):
        for cuts in combinations(range(1, len(ws)), n - 1):
            edges = (0,) + cuts + (len(ws),)
            lines = [" ".join(ws[edges[i]:edges[i + 1]]) for i in range(n)]
            size = fit(font, lines, max_w, max_size)
            if size > best[1] * 1.15:
                best = (lines, size)
    return best


def spaced(s):
    """Wide letter spacing for small credit lines."""
    return "   ".join(" ".join(list(w)) for w in str(s).split())


class Ink:
    """Writes the text and fonts drawtext reads into the work folder, so no path needs escaping."""

    def __init__(self, work):
        self.work = Path(work)
        self.n = 0
        self.fonts = {}
        (self.work / "f").mkdir(parents=True, exist_ok=True)

    def font(self, path):
        key = str(path)
        if key not in self.fonts:
            name = f"f/{len(self.fonts) + 1}{Path(key).suffix.lower() or '.ttf'}"
            shutil.copyfile(key, self.work / name)
            self.fonts[key] = name
        return self.fonts[key]

    def draw(self, text, font, size, color, x, y, alpha=None, shadow=0, box=False):
        self.n += 1
        tf = f"t{self.n:03d}.txt"
        (self.work / tf).write_text(str(text), encoding="utf-8")
        parts = [f"fontfile={self.font(font)}", f"textfile={tf}", "expansion=none", f"fontsize={q(size)}",
                 f"fontcolor={color}", f"x={q(x)}", f"y={q(y)}"]
        if shadow:
            parts += ["shadowcolor=black@0.65", f"shadowx={shadow}", f"shadowy={shadow}"]
        if alpha is not None:
            parts.append(f"alpha={q(alpha)}")
        if box:
            parts += ["box=1", "boxcolor=black@0.6", "boxborderw=6"]
        return "drawtext=" + ":".join(parts)


# ---------------------------------------------------------------- the cast

def load_cast(movie, need=False):
    p = movie / "cast.json"
    if not p.exists():
        if need:
            die("There's no cast.json in the film folder yet: write the cast first.")
        return []
    data = read_json(p)
    people = data.get("people", []) if isinstance(data, dict) else data
    if not isinstance(people, list):
        die('cast.json needs a "people" list.')
    cast, seen = [], set()
    for i, raw in enumerate(people, 1):
        if not isinstance(raw, dict):
            die(f"cast.json: person {i} should be an object with a name and a photo.")
        name = str(raw.get("name") or "").strip()
        if not name:
            die(f"cast.json: person {i} has no name.")
        pid = ascii_id(raw.get("id") or name.split()[0]) or f"p{i}"
        if pid in seen:
            if raw.get("id"):
                die(f'cast.json: two people have the id "{pid}". Give each one a different id.')
            pid = ascii_id(re.sub(r"\(.*?\)", " ", name)) or f"p{i}"
            if pid in seen:
                pid = f"{pid}-{i}"
        seen.add(pid)
        photos = raw.get("photos") or raw.get("photo") or []
        if isinstance(photos, str):
            photos = [photos]
        voice, vid = raw.get("voice"), str(raw.get("voice_id") or "").strip()
        vname = ""
        if isinstance(voice, dict):
            vname = str(voice.get("name") or "").strip()
            vid = vid or str(voice.get("id") or "").strip()
        elif voice:
            v = str(voice).strip()
            if UUID.fullmatch(v):
                vid = vid or v
            else:
                vname = v
        cast.append({
            "id": pid, "name": name, "first": name.split()[0],
            "character": str(raw.get("character") or "").strip(),
            "role": str(raw.get("role") or "").strip(),
            "why": str(raw.get("why") or "").strip(),
            "line": str(raw.get("line") or "").strip(),
            "costume": str(raw.get("costume") or "").strip(),
            "spot": str(raw.get("spot") or "").strip(),
            "sounds": str(raw.get("sounds") or "").strip(),
            "voice": vname, "voice_id": vid,
            "say": str(raw.get("say") or "").strip(),
            "star": bool(raw.get("star")),
            "photos": [str(x) for x in photos if str(x).strip()],
        })
    if need and not cast:
        die("cast.json has nobody in it yet.")
    firsts = [c["first"].lower() for c in cast]
    for c in cast:  # two people called Sam: the prompts use their whole names, so the AI can tell them apart
        if firsts.count(c["first"].lower()) > 1:
            c["first"] = re.sub(r"\s*\(.*?\)", "", c["name"]).strip() or c["name"]
    cast.sort(key=lambda c: 0 if c["star"] else 1)
    return cast


def cast_photos(movie, person):
    return [p for p in (movie / "photos" / f"{person['id']}-{k}.jpg" for k in (1, 2, 3)) if p.exists()]


def char_design(movie, person):
    """Their character design, once it's made: characters/maya.png."""
    return newest(movie / "characters", person["id"], STILL_EXT)


def find_person(word, cast):
    w = str(word).strip().lower()
    for c in cast:
        if w in (c["id"], c["first"].lower(), c["name"].lower()):
            return c
    a = ascii_id(w)
    for c in cast:
        if a and a in (c["id"], ascii_id(c["first"]), ascii_id(c["name"])):
            return c
    return None


def studio_name(t, cast):
    if t.get("studio"):
        return str(t["studio"])
    if len(cast) > 1:
        return "Group Chat Animation Studios"
    if cast:
        return f"{cast[0]['first']} Animation Studios"
    return "Animation Studio"


# ---------------------------------------------------------------- the film

def load_film(movie, cast, fix_ids=True):
    path = movie / "film.json"
    raw = read_json(path)
    if not isinstance(raw, dict):
        die("film.json should be an object with a title and scenes.")
    errors, warns = [], []
    G = styles()
    t = {
        "title": str(raw.get("title") or "").strip(),
        "tagline": str(raw.get("tagline") or "").strip(),
        "style": str(raw.get("style") or "3d").strip().lower(),
        "format": str(raw.get("format") or "16:9").strip(),
        "resolution": str(raw.get("resolution") or "720p").strip().lower(),
        "studio": str(raw.get("studio") or "").strip(),
        "director": str(raw.get("director") or "").strip(),
        "bars": bool(raw.get("bars")),
        "look": str(raw.get("look") or "").strip(),
        "accent": str(raw.get("accent") or "").strip(),
        "fonts": raw.get("fonts") if isinstance(raw.get("fonts"), dict) else {},
        "music": str(raw.get("music") or "").strip(),
        "music_by": str(raw.get("music_by") if raw.get("music_by") is not None else "").strip(),
        "music_by_set": "music_by" in raw,
        "narrator": str(raw.get("narrator") or "").strip(),
        "narrator_voice": "", "narrator_voice_id": str(raw.get("narrator_voice_id") or "").strip(),
    }
    nv = raw.get("narrator_voice")
    if isinstance(nv, dict):
        t["narrator_voice"] = str(nv.get("name") or "").strip()
        t["narrator_voice_id"] = t["narrator_voice_id"] or str(nv.get("id") or "").strip()
    elif nv:
        v = str(nv).strip()
        if UUID.fullmatch(v):
            t["narrator_voice_id"] = t["narrator_voice_id"] or v
        else:
            t["narrator_voice"] = v
    if t["music"] and not resolve_path(movie, t["music"]).is_file():
        warns.append(f'Can\'t find the music "{t["music"]}". Check the path: until then the film has no music.')
    if not t["title"]:
        errors.append('film.json needs a "title".')
    if t["style"] not in G:
        errors.append(f'"{t["style"]}" isn\'t one of the styles. Pick one of: {", ".join(G)}.')
    if t["format"] not in SIZES:
        errors.append(f'"format" is {FORMATS_SAID}.')
    if t["resolution"] not in RESOLUTIONS:
        errors.append('"resolution" is "480p" (a cheap draft), "720p" or "1080p".')
    if t["accent"] and not re.fullmatch(r"#[0-9A-Fa-f]{6}", t["accent"]):
        errors.append('"accent" is a colour like "#F0A53C".')
    for key, lo, hi, default in (("scene_sound", 0.0, 1.0, 0.7), ("music_volume", 0.0, 2.0, 1.0),
                                 ("music_from", 0.0, 600.0, 0.0)):
        v = raw.get(key, default)
        try:
            v = float(v)
            if not lo <= v <= hi:
                raise ValueError
        except (TypeError, ValueError):
            errors.append(f'"{key}" is a number from {lo:g} to {hi:g}.')
            v = default
        t[key] = v

    rs = raw.get("scenes") or []
    if not isinstance(rs, list):
        errors.append('"scenes" should be a list.')
        rs = []
    used = set()
    for s in rs:
        if isinstance(s, dict) and s.get("id") is not None:
            try:
                used.add(int(s["id"]))
            except (TypeError, ValueError):
                pass
    nxt = max(used, default=0) + 1
    changed, seen, scenes = False, set(), []
    for i, s in enumerate(rs, 1):
        if not isinstance(s, dict):
            errors.append(f"Scene {i} should be an object.")
            continue
        sid = s.get("id")
        if sid is None:
            sid = nxt
            nxt += 1
            s["id"] = sid
            changed = True
        try:
            sid = int(sid)
            if sid < 1 or isinstance(s.get("id"), bool):
                raise ValueError
        except (TypeError, ValueError):
            errors.append(f'Scene {i}: "id" should be a whole number.')
            continue
        if sid in seen:
            errors.append(f"Two scenes have the id {sid}. Each scene needs its own.")
            continue
        seen.add(sid)
        typ = str(s.get("type") or ("shot" if (s.get("action") or s.get("photo")) else "")).strip().lower()
        if typ not in TYPES:
            errors.append(f'Scene {sid}: "type" is one of {", ".join(TYPES)}.')
            continue
        try:
            sec = float(s.get("seconds", DEFAULT_SEC[typ]))
        except (TypeError, ValueError):
            errors.append(f'Scene {sid}: "seconds" should be a number.')
            continue
        lo, hi = LIMITS[typ]
        if not lo <= sec <= hi:
            errors.append(f"Scene {sid}: {sec:g} seconds is outside {lo:g} to {hi:g} for a {typ}.")
        sc = {"id": sid, "type": typ, "seconds": sec, "vo": str(s.get("vo") or "").strip(),
              "hush": bool(s.get("hush")), "beat": str(s.get("beat") or "").strip().lower(),
              "text": str(s.get("text") or "").strip(), "sub": str(s.get("sub") or "").strip(),
              "people": [], "line": "", "speaker": None, "name_card": None, "photo": ""}
        for key, default in (("vo_at", VO_AT), ("line_at", LINE_AT), ("sfx_at", 0.0)):
            try:
                sc[key] = max(0.0, float(s.get(key, default)))
            except (TypeError, ValueError):
                sc[key] = default
        if typ == "shot":
            sc["photo"] = str(s.get("photo") or "").strip()
            if sc["photo"] and not resolve_path(movie, sc["photo"]).is_file():
                errors.append(f'Scene {sid}: can\'t find the photo "{sc["photo"]}". Check the path.')
            sc["action"] = str(s.get("action") or "").strip()
            if not sc["action"] and not sc["photo"]:
                errors.append(f'Scene {sid}: a shot needs an "action": what happens in it.')
            sc["place"] = str(s.get("place") or "").strip()
            sc["camera"] = str(s.get("camera") or "").strip()
            sc["sfx"] = str(s.get("sfx") or "").strip()
            sc["line"] = str(s.get("line") or "").strip()
            who = s.get("cast", s.get("who", []))
            if isinstance(who, str):
                who = [who]
            if not isinstance(who, list):
                who = []
            ppl = []
            for w in who:
                if str(w).strip().lower() in ("all", "everyone", "everybody", "the whole cast"):
                    ppl += [c["id"] for c in cast]
                    continue
                c = find_person(w, cast)
                if not c:
                    errors.append(f'Scene {sid}: "{w}" isn\'t in cast.json.')
                else:
                    ppl.append(c["id"])
            sc["people"] = list(dict.fromkeys(ppl))
            if s.get("speaker"):
                c = find_person(s["speaker"], cast)
                if not c:
                    errors.append(f'Scene {sid}: the speaker "{s["speaker"]}" isn\'t in cast.json.')
                sc["speaker"] = c["id"] if c else None
                if c and not sc["line"]:
                    warns.append(f'Scene {sid}: there\'s a "speaker" but no "line" for them to say.')
                if c and c["id"] not in sc["people"]:
                    sc["people"].append(c["id"])
                    if sc["line"]:
                        warns.append(f'Scene {sid}: {c["first"]} says the line but isn\'t in the shot\'s "cast", so '
                                     f'they\'ve been put in the shot. If they speak from off screen, make it narration '
                                     '("vo") instead.')
            elif sc["line"] and sc["people"]:
                sc["speaker"] = sc["people"][0]
                if len(sc["people"]) > 1:
                    first = next((c["first"] for c in cast if c["id"] == sc["people"][0]), sc["people"][0])
                    warns.append(f'Scene {sid}: {len(sc["people"])} people are in the shot: who says the line? Add '
                                 f'"speaker" (it\'s {first} for now).')
            nc = s.get("name_card")
            if nc:
                if nc is True:
                    sc["name_card"] = sc["people"][0] if sc["people"] else None
                    if not sc["people"]:
                        warns.append(f"Scene {sid}: a name card needs someone in the shot.")
                else:
                    c = find_person(nc, cast)
                    if not c:
                        errors.append(f'Scene {sid}: the name card "{nc}" isn\'t in cast.json.')
                    sc["name_card"] = c["id"] if c else None
            try:
                sc["from"] = max(0.0, float(s.get("from", 0) or 0))
            except (TypeError, ValueError):
                errors.append(f'Scene {sid}: "from" is the second the clip starts at.')
                sc["from"] = 0.0
            snd = s.get("sound")
            if snd is True:
                snd = 1.0
            elif snd is False:
                snd = 0.0
            if snd is not None:
                try:
                    snd = float(snd)
                    if not 0 <= snd <= 2:
                        raise ValueError
                except (TypeError, ValueError):
                    errors.append(f'Scene {sid}: "sound" is a level from 0 (none) to 1 (full).')
                    snd = None
            sc["sound"] = snd
            sc["clip"] = str(s.get("clip") or "").strip()
            if sc["clip"] and not resolve_path(movie, sc["clip"]).is_file():
                warns.append(f'Scene {sid}: can\'t find the clip "{sc["clip"]}". Check the path: until then '
                             "the shot shows as not made.")
        elif typ == "card" and not sc["text"]:
            errors.append(f'Scene {sid}: a card needs "text", like "MEANWHILE...".')
        scenes.append(sc)
    if changed and fix_ids:
        write_json(path, raw)  # new scenes get their id written in, so every message matches the file
    total = timeline(scenes)
    t["scene_count"] = len(scenes)
    return t, scenes, errors, warns, total


def timeline(scenes):
    t = 0.0
    for sc in scenes:
        n = max(1, int(round(sc["seconds"] * FPS)))
        sc["frames"], sc["dur"], sc["start"] = n, n / FPS, t
        t += n / FPS
    return t


def vo_wps(G):
    """How fast this style's narrator talks, in words a second (the free draft voice is made to match)."""
    try:
        return max(1.8, min(3.2, float(G.get("say", {}).get("rate", WPS * 60)) / 60))
    except (TypeError, ValueError, AttributeError):
        return WPS


def vo_room(s, vos, scenes, by, total):
    """Where a narration line starts, and what it has to stop before: the next line, a character's line,
    the quiet moment, the title or the end."""
    st = s["start"] + s["vo_at"]
    ends = [(total, "the end")]
    i = vos.index(s)
    if i + 1 < len(vos):
        ends.append((vos[i + 1]["start"] + vos[i + 1]["vo_at"], "the next narration"))
    for x in scenes:
        if x["start"] <= st + 0.05:
            continue
        if x["hush"]:
            ends.append((x["start"], f"the quiet moment in scene {x['id']}"))
        if x["type"] == "shot" and x["line"]:
            who = by[x["speaker"]]["first"] + "'s" if x.get("speaker") in by else "the"
            ends.append((x["start"] + 0.15, f"{who} line in scene {x['id']}"))
        if x["type"] == "title":
            ends.append((x["start"] + 0.3, "the title"))
    return st, min(ends, key=lambda e: e[0])


def review(movie, t, scenes, cast, total):
    """Things worth fixing before anything gets made."""
    w = []
    by = {c["id"]: c for c in cast}
    shots = [s for s in scenes if s["type"] == "shot"]
    film = len(shots) > 1
    if film and total < 20:
        w.append(f"It's {total:.0f} seconds: short for a short film. Most are 30 to 90, with 5 to 8 shots.")
    elif total > 180:
        w.append(f"It's {mmss(total)}: long. Every shot costs credits to make: most AI shorts are 30 to 90 seconds.")
    if film:
        n_title = sum(1 for s in scenes if s["type"] == "title")
        if n_title == 0 and len(shots) >= 3:
            w.append('There\'s no title card. Add {"type": "title"} after the first shot or two.')
        elif n_title > 1:
            w.append("There's more than one title card.")
        if len(shots) >= 3 and not any(s["type"] == "end" for s in scenes):
            w.append('There\'s no end card. Add {"type": "end"} last, for THE END and the credits.')
    for c in cast:
        n = sum(1 for s in shots if c["id"] in s["people"])
        if film and n == 0:
            w.append(f"{c['name']} isn't in any shot.")
        elif film and c["star"] and n < 2:
            w.append(f"{c['name']} is the star but is in only one shot.")
        if not c["photos"] and not char_design(movie, c):
            drawn = [s["id"] for s in shots if c["id"] in s["people"] and not s["photo"]]
            if drawn:
                w.append(f"{c['name']} has no photo of their own, so scene {', '.join(map(str, drawn))} can't show what "
                         'they look like. Add a photo of them to cast.json (a group photo works, with "spot": '
                         "where they are in it).")
    wps = vo_wps(styles().get(t["style"], {}))
    vos = [s for s in scenes if s["vo"]]
    for s in vos:
        st, (end, what) = vo_room(s, vos, scenes, by, total)
        room = end - st - 0.2
        est = words(s["vo"]) / wps + 0.3
        if est > room:
            w.append(f"Scene {s['id']}: the narration takes about {est:.1f} s but there's {max(room, 0):.1f} s "
                     f"before {what}. Cut it to about {max(1, min(14, int(room * wps)))} words, or give the scene more time.")
        if words(s["vo"]) > 16:
            w.append(f"Scene {s['id']}: the narration is {words(s['vo'])} words. It lands best in short lines, "
                     "under 16 words: split it over two scenes.")
    for s in shots:
        if len(s["people"]) > 4 and not s["photo"]:
            w.append(f"Scene {s['id']}: {len(s['people'])} characters. Faces in groups over 4 come out less exact: "
                     "make it a wide shot, or split it.")
        if s["line"]:
            est = words(s["line"]) / TALK_WPS + 0.6
            if est > s["dur"]:
                w.append(f"Scene {s['id']}: the line takes about {est:.1f} s but the shot is {s['dur']:.1f} s.")
            if words(s["line"]) > 12:
                w.append(f"Scene {s['id']}: the line is {words(s['line'])} words. Short lines play best: under 10.")
            if len(s["people"]) > 1:
                w.append(f"Scene {s['id']}: a line in a group shot can't be lip-synced (the lip-sync works on one "
                         "character alone, and drops the others): it plays like a dub. For a lip-synced line, give "
                         "it a shot of the speaker alone.")
            elif words(s["line"]) < 7:
                w.append(f"Scene {s['id']}: the line is {words(s['line'])} words, too short to lip-sync (it needs "
                         "about 2 seconds of talking: 7 words or more). Shorter, it plays like a dub, which works "
                         "when the speaker is seen from behind or far away.")
            if not s["speaker"]:
                w.append(f"Scene {s['id']}: who says the line? Add them to the shot, or a \"speaker\".")
            if s["vo"]:
                w.append(f"Scene {s['id']}: narration and a line in the same shot talk over each other.")
        if s["seconds"] > 10:
            w.append(f"Scene {s['id']}: {s['seconds']:g} s is long for one shot. AI clips hold together best under 8 s: "
                     "split it in two.")
        if s["from"] + s["seconds"] > CLIP_MAX:
            w.append(f"Scene {s['id']}: starts {s['from']:g} s in and runs {s['seconds']:g} s, past the "
                     f"{CLIP_MAX} s a clip is made at.")
    for s in scenes:
        if s["type"] == "card" and (len(s["text"]) > 40 or words(s["text"]) > 6):
            w.append(f"Scene {s['id']}: cards land best at 2 to 5 words. \"{s['text']}\" is long.")
    big = [s["id"] for s in scenes if s["beat"] == "big"]
    if len(big) > 1:
        w.append(f"More than one scene is \"big\" ({', '.join(map(str, big))}): the music peaks once, at scene "
                 f"{big[0]}. Keep \"big\" on the one biggest moment.")
    if film and shots and cast and not any(s["people"] for s in shots):
        w.append("Nobody from the cast is in any shot.")
    return w


def music_plan(t, scenes, total, G):
    """The score's brief, with the moments it has to hit."""
    shots = [s for s in scenes if s["type"] == "shot"]
    length = int(math.ceil(total + 1))
    title_t = next((s["start"] for s in scenes if s["type"] == "title"), None)
    end_t = next((s["start"] for s in scenes if s["type"] == "end"), None)
    big = next((s["start"] for s in scenes if s["beat"] == "big"), None)
    if big is None and len(shots) >= 3:
        before = [s for s in shots if end_t is None or s["start"] < end_t]
        big = before[-1]["start"] if before else None
    hush = [(s["start"], s["start"] + s["dur"]) for s in scenes if s["hush"]]
    p = [f"Instrumental score for a short animated film, {length} seconds long: {G['music']}."]
    if len(shots) <= 1 and title_t is None and end_t is None:
        p.append("One mood all the way through that fits the scene: a gentle start, a little lift in the middle "
                 "and a clean, happy ending.")
    else:
        at = 0.0
        if title_t is not None and title_t > 0.5:
            p.append(f"0:00 to {mmss_f(title_t)}: a gentle opening that sets the scene.")
            p.append(f"At {mmss_f(title_t)}: the main theme starts, warm and catchy, for the title.")
            at = title_t
        elif title_t is not None:
            p.append("0:00: the main theme starts right away, warm and catchy, for the title.")
        for a, b in hush:
            if a > at:
                p.append(f"{mmss_f(at)} to {mmss_f(a)}: the story moves along, playful and lively.")
                p.append(f"At {mmss_f(a)}: everything drops to near silence for about {max(1, round(b - a))} seconds.")
                at = b
        if big is not None and big >= at - 0.05:
            if big - at > 0.5:
                p.append(f"{mmss_f(at)} to {mmss_f(big)}: the story builds, getting bigger and more exciting.")
            p.append(f"At {mmss_f(big)}: the biggest, most exciting moment of the film.")
            at = big
        if end_t is not None and end_t >= at - 0.05:
            if end_t - at > 0.5:
                p.append(f"{mmss_f(at)} to {mmss_f(end_t)}: it settles into a warm, happy resolution.")
            p.append(f"At {mmss_f(end_t)}: the main theme returns for the end card, with a final flourish.")
    p.append(f"It ends cleanly at {mmss(length)}. No vocals, no lyrics.")
    return {"seconds": length, "big": round(big, 2) if big is not None else None,
            "hush": [[round(a, 2), round(b, 2)] for a, b in hush],
            "title": round(title_t, 2) if title_t is not None else None,
            "end": round(end_t, 2) if end_t is not None else None, "brief": " ".join(p)}


def load_all(args, need_scenes=True):
    movie = resolve_movie(args)
    cast = load_cast(movie)
    if not (movie / "film.json").exists():
        die(f'There\'s no film.json in {movie} yet: write the story first, or start with animator.py new "Title".')
    t, scenes, errors, warns, total = load_film(movie, cast)
    if errors:
        for e in errors:
            out("FIX", e)
        die("Fix film.json and run it again.")
    if need_scenes and not scenes:
        die("film.json has no scenes yet.")
    return movie, t, scenes, cast, total, styles()[t["style"]], warns


def style_fonts(movie, t, G):
    kinds = {"title": G["fonts"]["title"], "card": G["fonts"]["card"], "text": G["fonts"]["text"],
             "light": "light", "sans": "sans", "narrow": "narrow"}
    res = {}
    for role, kind in kinds.items():
        p = t["fonts"].get(role)
        if p:
            pp = resolve_path(movie, p)
            if pp.is_file() and pp.suffix.lower() in (".ttf", ".otf"):
                res[role] = pp
                continue
            out("NOTE", f'The {role} font "{p}" isn\'t a .ttf or .otf file here, so the usual one is used.')
        res[role] = find_font(kind)
    return res


DAMAGED = {}


def playable(p):
    """A video with a picture in it. A broken or half-finished download counts as not made (check says so)."""
    if not p or not ffmpeg(required=False):
        return p
    if probe(p)["video"]:
        return p
    DAMAGED[str(p)] = p
    return None


def talk_clip(movie, sc):
    """The clip with the mouth lip-synced to the line: scenes/scene-03-talk.mp4."""
    return playable(newest(movie / "scenes", f"scene-{sc['id']:02d}-talk", VIDEO_EXT))


def shot_clip(movie, sc, talk=True):
    if talk:
        tc = talk_clip(movie, sc)
        if tc:
            return tc
    if sc.get("clip"):
        p = resolve_path(movie, sc["clip"])
        return playable(p) if p.is_file() else None
    return playable(newest(movie / "scenes", f"scene-{sc['id']:02d}", VIDEO_EXT))


def damaged_notes(movie):
    return [f"{rel(movie, p)} isn't a video that plays (a broken download?): delete it and make or add it again. "
            "Until then it counts as not made." for p in DAMAGED.values()]


def long_lines(movie, scenes):
    """Recorded lines that run on past their shot (a lip-synced clip is cut to its shot, so it can't)."""
    msgs = []
    for s in scenes:
        if s["type"] != "shot" or not s["line"] or talk_clip(movie, s):
            continue
        lf = line_file(movie, s)
        if not lf:
            continue
        lead, last = speech_span(lf)
        d, room = last - lead, s["dur"] - s["line_at"]
        if d > room + 0.3:
            msgs.append(f"Scene {s['id']}: {lf.name} talks for {d:.1f} s, but the shot has {room:.1f} s left for it, "
                        f"so it runs {d - room:.1f} s into what comes next. Say it faster, or give the shot more time.")
    return msgs


def sync_line(movie, sc, stale=()):
    """The line ready for the lip-sync, sound/line-03-sync.mp3: silence, then the words where they fall in the
    shot (line_at into it, as in the cut without a lip-sync). Intone gives the clip back up to the last word,
    rounded up to the second (4 s at least: silence after the words doesn't count, so the cut plays the rest
    of a longer shot from the first clip), and won't take a line with under 2 s of talking. An MP3, as
    Higgsfield keeps every sound upload as one. None until the clip and the line, in a real voice, are made."""
    lf, clip = line_file(movie, sc), shot_clip(movie, sc, talk=False)
    if not real_voice(lf) or lf in stale or not clip or talk_seconds(lf) < LIPSYNC_TALK:
        return None
    ev, lead = voice_event(lf), speech_span(lf)[0]
    words_at = sc["from"] + sc["line_at"]
    dest = movie / "sound" / f"line-{sc['id']:02d}-sync.mp3"
    if dest.exists() and dest.stat().st_mtime >= max(lf.stat().st_mtime, clip.stat().st_mtime):
        if abs(speech_span(dest)[0] - words_at) < 0.08:
            return dest
    delay = max(0.0, words_at - (lead - ev["ss"]))
    run_ff(["-ss", f"{ev['ss']:.3f}", "-t", f"{ev['dur']:.3f}", "-i", str(lf),
            "-af", f"adelay={int(round(delay * 1000))}:all=1",
            "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", str(dest)], f"make {dest.name}")
    return dest


def shot_text(s):
    return re.sub(r"\s+", " ", f"{s['photo']} {s['action']} {s['line']}".lower()).strip()


def changed_since_made(movie, shots):
    """A picture or clip whose shot was rewritten or renumbered after it was made: the wrong clip in the wrong
    place. Each made file is noted in .made.json the first time it's seen, with the shot it was made for."""
    path = movie / ".made.json"
    try:
        rec = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError):
        rec = {}
    rec = rec if isinstance(rec, dict) else {}
    msgs, changed = [], False
    for s in shots:
        now = shot_text(s)
        for f in dict.fromkeys(x for x in (shot_still(movie, s), shot_clip(movie, s, talk=False), talk_clip(movie, s)) if x):
            key, mt = rel(movie, f), round(f.stat().st_mtime, 3)
            r = rec.get(key)
            same = isinstance(r, dict) and r.get("mtime") == mt
            if same and "text" in r:
                was = str(r.get("text") or "")
                if was and now and difflib.SequenceMatcher(None, was, now).ratio() < 0.5:
                    msgs.append(f"Scene {s['id']}: {f.name} was made for a different shot (\"{r.get('action') or was}\"). "
                                "If the scenes were renumbered, put their ids back; if the shot was rewritten, make it again.")
                continue
            # a lip-synced clip's record also keeps the words it says (voice_changed): keep them
            rec[key] = {**(r if same else {}), "mtime": mt, "text": now, "action": s["action"][:90]}
            changed = True
    if changed:
        write_json(path, rec)
    return msgs


def said(words):
    return re.sub(r"[^a-z0-9']+", " ", (words or "").lower().replace("\u2019", "'")).strip()


def voice_changed(movie, scenes):
    """Voices made for words that have changed since: a line rewritten after its voice, free draft or lip-sync
    was made still says the old words. Each is noted in .made.json the first time it's seen, with the words
    it was made for. Returns {file: (scene, the old words, the new words)}."""
    path = movie / ".made.json"
    try:
        rec = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError):
        rec = {}
    rec = rec if isinstance(rec, dict) else {}
    stale, changed = {}, False
    for s in scenes:
        pairs = [(vo_file(movie, s), s["vo"])] if s["vo"] else []
        if s["type"] == "shot" and s["line"]:
            pairs += [(line_file(movie, s), s["line"]), (talk_clip(movie, s), s["line"])]
        for f, words in pairs:
            if not f:
                continue
            key, mt = rel(movie, f), round(f.stat().st_mtime, 3)
            r = rec.get(key)
            same = isinstance(r, dict) and r.get("mtime") == mt
            if same and "said" in r:
                if said(r["said"]) != said(words):
                    stale[f] = (s, r["said"], words)
                continue
            rec[key] = {**(r if same else {}), "mtime": mt, "said": words}
            changed = True
    if changed:
        write_json(path, rec)
    return stale


def stale_notes(movie, stale):
    msgs = []
    for f, (s, old, new) in stale.items():
        fix = ("voice --say makes it again" if is_draft(f) else "make the lip-sync again (voices)"
               if f.stem.endswith("-talk") else "make it again (voices), or record it again")
        msgs.append(f"Scene {s['id']}: {rel(movie, f)} says \"{old}\", but the words are now \"{new}\": {fix}. "
                    "It counts as not made until then.")
    return msgs


def shot_still(movie, sc):
    return newest(movie / "stills", f"scene-{sc['id']:02d}", STILL_EXT)


def line_file(movie, sc):
    return newest(movie / "sound", f"line-{sc['id']:02d}", AUDIO_EXT + VIDEO_EXT)


def vo_file(movie, sc):
    return newest(movie / "sound", f"vo-{sc['id']:02d}", AUDIO_EXT + VIDEO_EXT)


def is_draft(f):
    """A free Mac voice from voice --say (line-03.say.wav): it plays in the cut, good for the timing, but it
    isn't a finished voice, so the plan still lists that line to make."""
    return bool(f) and f.name.lower().endswith(".say.wav")


def real_voice(f):
    return bool(f) and not is_draft(f)


def sfx_file(movie, sc):
    return newest(movie / "sound", f"sfx-{sc['id']:02d}", AUDIO_EXT + VIDEO_EXT)


def music_file(movie, t):
    if t["music"]:
        p = resolve_path(movie, t["music"])
        return p if p.is_file() else None
    return newest(movie / "sound", "music", AUDIO_EXT)


def scene_photo(movie, sc, make=False):
    """The photo a shot redraws, as a JPG in photos/ that any app can read (an iPhone HEIC is converted)."""
    if not sc.get("photo"):
        return None
    src = resolve_path(movie, sc["photo"])
    dst = movie / "photos" / f"scene-{sc['id']:02d}.jpg"
    if src.is_file() and src.resolve() == dst.resolve():
        return dst
    if src.is_file() and src.parent.resolve() == (movie / "photos").resolve() and src.suffix.lower() in STILL_EXT:
        return src
    if make and src.is_file() and (not dst.exists() or src.stat().st_mtime > dst.stat().st_mtime):
        convert_photo(src, dst)
    if dst.exists():
        return dst
    return src if src.is_file() else None


SHAPES = {"16:9": 16 / 9, "4:3": 4 / 3, "1:1": 1.0, "3:4": 3 / 4, "9:16": 9 / 16}


def closest_format(size):
    """The film shape nearest a picture's own: a 4:3 photo stays 4:3, a phone photo is 3:4."""
    if not size or not size[1]:
        return "4:3"
    r = size[0] / size[1]
    return min(SHAPES, key=lambda k: abs(math.log(r / SHAPES[k])))


def shape_note(photo, fmt):
    """A line for the prompt when the photo is a different shape from the film."""
    size = any_image_size(photo) if photo else None
    if not size or not size[1]:
        return ""
    have = closest_format(size)
    if have == fmt:
        return ""
    r, want = size[0] / size[1], SHAPES[fmt]
    if want > r:
        return (f"The photo is narrower than the {fmt} frame: fill the frame by continuing the scene naturally "
                "at the sides, without cropping anyone out.")
    return (f"The photo is wider than the {fmt} frame: keep everyone in it, and continue the scene naturally "
            "above and below to fill the frame.")


def card_sub(p):
    """The small line under a name card: 'as "RUSH HOUR"' when the character is the person's name with a
    nickname in it, so the name isn't said twice; otherwise the whole character, or the role."""
    ch = p["character"]
    if not ch:
        return p["role"]
    m = re.search(r'["“”]([^"“”]+)["“”]', ch)
    if m and p["first"].lower() in ch.lower():
        return f'as "{m.group(1).strip()}"'
    return f"as {ch}"


# ---------------------------------------------------------------- pages

PAGE_CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0b0b0d;color:#eee;font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
header{padding:44px 24px 18px;text-align:center}
.kicker{letter-spacing:.32em;font-size:12px;color:var(--a);text-transform:uppercase}
h1{font-family:Impact,"Arial Narrow Bold","Helvetica Neue",sans-serif;font-weight:400;font-size:clamp(40px,8vw,84px);
letter-spacing:.02em;margin:8px 0 0;text-transform:uppercase;line-height:1}
.tag{color:#b8b8b8;font-style:italic;margin-top:10px}
.meta{color:#8a8a8a;font-size:13px;margin-top:10px}
footer{color:#777;text-align:center;font-size:13px;padding:18px 24px 48px;max-width:900px;margin:0 auto}
"""


def write_cast_page(movie, t, cast, G, scenes=()):
    accent = t.get("accent") or G["accent"]
    in_photo = {}
    for s in scenes:
        if s["type"] == "shot" and s["photo"]:
            for p in s["people"]:
                in_photo.setdefault(p, s)
    cards = []
    for c in cast:
        ph = cast_photos(movie, c)
        d = char_design(movie, c)
        if not ph and c["id"] in in_photo:
            sp = scene_photo(movie, in_photo[c["id"]])
            ph = [sp] if sp else []
        pics = ""
        if ph:
            pics += f'<figure><img src="{html.escape(rel(movie, ph[0]))}" alt=""><figcaption>the photo</figcaption></figure>'
        if d:
            pics += f'<figure><img src="{html.escape(rel(movie, d))}" alt=""><figcaption>the character</figcaption></figure>'
        if not pics:
            pics = '<div class="noimg">no photo yet</div>'
        voice = c["voice"] or ("picked" if c["voice_id"] else "")
        cards.append(
            '<article class="card"><div class="pics">' + pics + '</div><div class="info">'
            + ('<span class="star">STARRING</span>' if c["star"] else "")
            + f'<div class="name">{html.escape(c["name"])}</div>'
            + (f'<div class="as">{html.escape(card_sub(c))}</div>' if c["character"] else "")
            + (f'<div class="role">{html.escape(c["role"])}</div>' if c["role"] else "")
            + (f'<div class="why">{html.escape(c["why"])}</div>' if c["why"] else "")
            + (f'<div class="voice">Voice: {html.escape(voice)}'
               + (f' &middot; {html.escape(c["sounds"])}' if c["sounds"] else "") + "</div>"
               if (voice or c["sounds"]) else "")
            + (f'<div class="line">&ldquo;{html.escape(c["line"])}&rdquo;</div>' if c["line"] else "")
            + "</div></article>")
    css = PAGE_CSS + """
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:22px;padding:18px 24px;max-width:1200px;margin:0 auto}
.card{background:#16161b;border-radius:14px;overflow:hidden;box-shadow:0 10px 30px rgba(0,0,0,.45)}
.pics{display:flex;gap:2px;background:#222}
.pics figure{margin:0;flex:1;position:relative}
.pics img,.noimg{width:100%;aspect-ratio:3/4;object-fit:cover;display:block;background:#222}
.pics figcaption{position:absolute;left:8px;bottom:6px;font-size:11px;letter-spacing:.12em;text-transform:uppercase;background:rgba(0,0,0,.6);padding:2px 6px;border-radius:4px}
.noimg{display:flex;align-items:center;justify-content:center;color:#666}
.info{padding:14px 16px 18px}
.name{font-size:26px;font-weight:800;line-height:1.1}
.as{color:var(--a);font-weight:700;text-transform:uppercase;font-size:13px;letter-spacing:.1em;margin-top:4px}
.role{color:#bdbdbd;font-size:13px;margin-top:6px}
.why{color:#e2e2e2;font-size:14px;margin-top:10px;border-left:3px solid var(--a);padding-left:10px}
.voice{color:#9fd3ff;font-size:13px;margin-top:8px}
.line{color:#fff;font-style:italic;margin-top:10px}
.star{display:inline-block;background:var(--a);color:#111;font-weight:800;font-size:10px;letter-spacing:.16em;padding:2px 8px;border-radius:99px;margin-bottom:8px}
"""
    title = t["title"] or "Untitled"
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>The cast of {html.escape(title)}</title>
<style>:root{{--a:{html.escape(accent)}}}{css}</style></head><body>
<header><div class="kicker">{html.escape(G['name'])} &middot; the cast</div><h1>{html.escape(title)}</h1>
{f'<div class="tag">{html.escape(t["tagline"])}</div>' if t.get("tagline") else ""}</header>
<main class="grid">{''.join(cards)}</main>
<footer>Cast by Claude from what you said about each of them. Made with AI.</footer>
</body></html>"""
    (movie / "cast.html").write_text(page, encoding="utf-8")
    return movie / "cast.html"


def write_storyboard(movie, t, scenes, cast, total, G, mplan):
    accent = t.get("accent") or G["accent"]
    by = {c["id"]: c for c in cast}
    ratio = t["format"].replace(":", "/")
    rows = []
    for s in scenes:
        if s["type"] == "shot":
            clip, still = shot_clip(movie, s), shot_still(movie, s)
            photo = scene_photo(movie, s)
            poster = f' poster="{html.escape(rel(movie, still))}"' if still else ""
            if clip:
                at = s.get("from", 0) + min(0.5, s["dur"] / 2)  # the browser shows this frame before it plays
                media = (f'<video src="{html.escape(rel(movie, clip))}#t={at:.2f}"{poster} controls muted playsinline '
                         'preload="metadata"></video>')
            elif still:
                media = f'<img src="{html.escape(rel(movie, still))}" alt="">'
            elif photo:
                media = (f'<div class="photo"><img src="{html.escape(rel(movie, photo))}" alt="">'
                         '<span>the photo, before</span></div>')
            else:
                media = f'<div class="ph">scene {s["id"]}<br><small>not made yet</small></div>'
            who = ", ".join(by[p]["first"] for p in s["people"]) or ("the photo" if s["photo"] else "no cast")
            act = s["action"] or (PHOTO_ACTION if s["photo"] else "")
            body = (f'<div class="type">Shot &middot; scene {s["id"]} &middot; {html.escape(who)}</div>'
                    f'<div class="act">{html.escape(act)}</div>')
            bits = [x for x in (s["place"], s["camera"]) if x]
            if s["photo"]:
                bits.insert(0, "from the photo")
            if bits:
                body += f'<div class="sm">{html.escape(" · ".join(bits))}</div>'
            if s["name_card"]:
                p = by[s["name_card"]]
                body += (f'<div class="sm">Name card: {html.escape(p["name"].upper())} / '
                         f'{html.escape(card_sub(p).upper())}</div>')
            if s["line"]:
                sp = by[s["speaker"]]["first"] if s["speaker"] else "?"
                body += f'<div class="line">{html.escape(sp)}: &ldquo;{html.escape(s["line"])}&rdquo;</div>'
        else:
            label = {"logo": studio_name(t, cast) + " presents", "card": s["text"], "title": s["text"] or t["title"],
                     "end": s["text"] or G["end"]}[s["type"]]
            if s["type"] == "card" and s["sub"]:
                label += " / " + s["sub"]
            media = f'<div class="cardbox">{html.escape(label.upper())}</div>'
            kind = {"logo": "Studio logo", "card": "Card", "title": "Title card", "end": "End card"}[s["type"]]
            body = f'<div class="type">{kind} &middot; scene {s["id"]}</div>'
            if s["type"] == "title" and t["tagline"]:
                body += f'<div class="sm">{html.escape(t["tagline"])}</div>'
            if s["type"] == "end":
                body += '<div class="sm">Then the credits: who starred, and who made it.</div>'
        if s["vo"]:
            body += f'<div class="vo">NARRATOR: &ldquo;{html.escape(s["vo"])}&rdquo;</div>'
        if s["hush"]:
            body += '<div class="sm">The music drops out here.</div>'
        if s["beat"] == "big":
            body += '<div class="sm">The music\'s biggest moment.</div>'
        rows.append(f'<div class="row"><div class="tc">{mmss(s["start"])}<small>{s["dur"]:.1f} s</small></div>'
                    f'<div class="media">{media}</div><div class="txt">{body}</div></div>')
    chips = "".join(f'<span class="chip">{html.escape(c["name"])}'
                    + (f' <i>as {html.escape(c["character"])}</i>' if c["character"] else "") + "</span>" for c in cast)
    w, h = SIZES[t["format"]]
    width = "300px" if w > h else ("200px" if w == h else "160px")
    css = PAGE_CSS + f"""
.chips{{margin-top:14px}}
.chip{{display:inline-block;background:#1d1d24;border:1px solid #2c2c36;border-radius:99px;padding:4px 12px;margin:3px;font-size:13px}}
.chip i{{color:var(--a);font-style:normal}}
main{{max-width:1080px;margin:0 auto;padding:8px 18px}}
.row{{display:grid;grid-template-columns:64px {width} 1fr;gap:18px;align-items:start;padding:14px 0;border-bottom:1px solid #1f1f26}}
.tc{{font-variant-numeric:tabular-nums;color:var(--a);font-weight:700}}
.tc small{{display:block;color:#777;font-weight:400}}
.media video,.media img,.ph,.cardbox,.photo{{width:100%;aspect-ratio:{ratio};object-fit:cover;border-radius:8px;background:#000;display:block}}
.photo{{position:relative;overflow:hidden}}
.photo img{{filter:grayscale(.35) brightness(.8)}}
.photo span{{position:absolute;left:8px;bottom:6px;font-size:11px;letter-spacing:.1em;text-transform:uppercase;background:rgba(0,0,0,.65);padding:2px 6px;border-radius:4px}}
.ph{{display:flex;flex-direction:column;align-items:center;justify-content:center;color:#666;background:#15151a;border:1px dashed #333}}
.cardbox{{display:flex;align-items:center;justify-content:center;text-align:center;padding:10px;font-weight:800;font-size:20px;letter-spacing:.04em;color:#fff;border:1px solid #222}}
.type{{color:#8d8d8d;font-size:12px;text-transform:uppercase;letter-spacing:.12em}}
.act{{font-size:17px;margin-top:4px}}
.sm{{color:#a9a9a9;font-size:13px;margin-top:4px}}
.vo{{margin-top:8px;color:#fff;font-style:italic}}
.line{{margin-top:8px;color:var(--a)}}
@media(max-width:640px){{.row{{grid-template-columns:52px 1fr}}.txt{{grid-column:1/3}}}}
"""
    title = t["title"] or "Untitled"
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}: the film, shot by shot</title>
<style>:root{{--a:{html.escape(accent)}}}{css}</style></head><body>
<header><div class="kicker">{html.escape(G['name'])} &middot; the film, shot by shot</div><h1>{html.escape(title)}</h1>
{f'<div class="tag">{html.escape(t["tagline"])}</div>' if t["tagline"] else ""}
<div class="meta">{mmss(total)} &middot; {len(scenes)} scenes &middot; {t['format']}</div>
<div class="chips">{chips}</div></header>
<main>{''.join(rows)}</main>
<footer><b>The music:</b> {html.escape(mplan['brief'])}<br><br>Written by Claude. Made with AI.</footer>
</body></html>"""
    (movie / "storyboard.html").write_text(page, encoding="utf-8")
    return movie / "storyboard.html"


# ---------------------------------------------------------------- commands: setup

def cmd_doctor(args):
    feats = ff_features()
    ready = True
    if not feats:
        out("FFMPEG", "missing. " + NO_FFMPEG)
        ready = False
    else:
        out("FFMPEG", f"{feats['version']} at {feats['path']}")
        need = [("drawtext", "draws the titles and the credits"), ("sidechain", "lowers the music under the voices"),
                ("loudnorm", "evens out the volume"), ("x264", "makes the MP4"), ("aac", "makes the sound")]
        for k, what in need:
            if not feats[k]:
                out("MISSING", f"this ffmpeg has no {k}, which {what}. Homebrew's ffmpeg has it all.")
                ready = False
        if feats["major"] and feats["major"] < 5:
            out("OLD", f"ffmpeg {feats['version']} is old; 5 or newer is needed for the sound mix.")
            ready = False
    for kind in ("round", "hand", "serif", "sans", "light", "black", "impact", "narrow"):
        p = find_font(kind, quiet=True)
        out("FONT", f"{kind}: {p}" if p else f"{kind}: none found")
        if not p:
            ready = False
    if shutil.which("say"):
        n = len([v for v, loc in say_voices() if loc.startswith("en_")])
        out("VOICES", f"free draft voices are here (the Mac's say: {n} English voices, one for each character)")
    else:
        out("VOICES", "no free draft voices here: record the lines, or make them with Higgsfield")
    out("PHOTOS", "iPhone HEIC photos convert by themselves" if shutil.which("sips") else
        "send photos as JPG or PNG (this computer can't read HEIC)")
    out("FILMS", str(studio_home()))
    out("READY" if ready else "NOT READY", "everything's here" if ready else "fix the lines above first")


def check_style_format(style, fmt):
    G = styles()
    if style not in G:
        die(f'"{style}" isn\'t one of the styles. Pick one of: {", ".join(G)}.')
    if fmt and fmt not in SIZES:
        die(f"The format is {FORMATS_SAID}.")
    return G


def cmd_new(args):
    title = " ".join(args.title).strip()
    if not title:
        die('Give the film a title: animator.py new "Lunch Quest"')
    style = (args.style or "3d").lower()
    fmt = args.format or "16:9"
    G = check_style_format(style, fmt)
    folder = Path(args.folder).expanduser().resolve() if args.folder else studio_home() / slugify(title)
    existed = (folder / "film.json").exists()
    for sub in ("photos", "characters", "stills", "scenes", "sound"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    if existed:
        raw = read_json(folder / "film.json")
        raw = raw if isinstance(raw, dict) else {}
        have_s = str(raw.get("style") or "3d").lower()
        have_f = str(raw.get("format") or "16:9")
        name = str(raw.get("title") or title)
        out("OPENED", f"{name} ({G[have_s]['name'] if have_s in G else have_s}, {have_f})")
        if args.style and style != have_s:
            out("NOTE", f'It\'s already {have_s}. To change it, set "style" in film.json.')
        if args.format and fmt != have_f:
            out("NOTE", f'It\'s already {have_f}. To change it, set "format" in film.json.')
    else:
        write_json(folder / "film.json", {"title": title, "tagline": "", "style": style, "format": fmt,
                                          "scenes": []})
        out("NEW", f"{title} ({G[style]['name']}, {fmt})")
    if not (folder / "cast.json").exists():
        write_json(folder / "cast.json", {"people": []})
    set_current(folder)
    out("FOLDER", str(folder))
    out("NEXT", "write cast.json (who's in it, with a photo each), then film.json (the story, shot by shot)")


def cmd_cartoon(args):
    src = Path(args.photo).expanduser()
    if not src.is_file():
        die(f"Can't find the picture {args.photo}.")
    if src.suffix.lower() not in PHOTO_EXT:
        die(f"{src.name} isn't a picture this tool can read (JPG, PNG, HEIC or WebP).")
    style = (args.style or "3d").lower()
    size = any_image_size(src)
    fmt = args.format or closest_format(size)
    G = check_style_format(style, fmt)
    if args.seconds is not None and not LIMITS["shot"][0] <= args.seconds <= LIMITS["shot"][1]:
        die(f"--seconds is how long it moves: {LIMITS['shot'][0]:g} to {LIMITS['shot'][1]:g} (5 is the usual).")
    people = [n.strip() for n in (args.who or "").split(",") if n.strip()]
    firsts = [ascii_id(n.split()[0]) for n in people]
    ids = [f if firsts.count(f) == 1 else ascii_id(n) for n, f in zip(people, firsts)]
    if len(set(ids)) < len(ids) or not all(ids):
        die('Two people in --who have the same name. Tell them apart, like "Sam B, Sam K".')
    title = (args.title or "").strip() or "My Cartoon"
    folder = Path(args.folder).expanduser().resolve() if args.folder else unique_folder(studio_home() / slugify(title))
    if (folder / "film.json").exists():
        die(f"There's already a film in {folder}. Pick another --folder, or leave --folder out.")
    for sub in ("photos", "characters", "stills", "scenes", "sound"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    scene = {"id": 1, "type": "shot", "seconds": float(args.seconds or 5)}
    if args.as_is:
        ext = src.suffix.lower()
        dst = folder / "stills" / ("scene-01" + (ext if ext in STILL_EXT else ".jpg"))
        if ext in STILL_EXT:
            shutil.copyfile(src, dst)
        else:
            convert_photo(src, dst)
        scene["action"] = args.action or PHOTO_ACTION
    else:
        dst = folder / "photos" / "scene-01.jpg"
        convert_photo(src, dst)
        scene["photo"] = "photos/scene-01.jpg"
        if args.action:
            scene["action"] = args.action
    if people:
        scene["cast"] = ids
    spots = order_spots(len(people))
    write_json(folder / "cast.json", {"people": [dict({"name": n}, **({"id": i} if i != f else {}),
                                                      **({"spot": sp} if sp else {}))
                                                 for n, i, f, sp in zip(people, ids, firsts, spots)]})
    write_json(folder / "film.json", {"title": title, "style": style, "format": fmt, "scenes": [scene]})
    set_current(folder)
    shape = f"{size[0]}x{size[1]}" if size else "unknown size"
    out("NEW", f"{title} ({G[style]['name']}, {fmt}, from {src.name}, {shape})")
    out("FOLDER", str(folder))
    a = argparse.Namespace(movie=str(folder))
    movie, t, scenes, cast, total, G, warns = load_all(a)
    plan = build_plan(movie, t, scenes, cast, total, G)
    write_json(movie / "shots.json", plan)
    if args.as_is:
        out("SCENE", f"the picture is scene 1 as it is: {rel(movie, dst)}")
        out("NEXT", "make it move with /animate (shots.json has the clip's prompt)")
        return
    st = plan["stills"][0]
    out("PHOTO", rel(movie, dst))
    out("PICTURE", f"make it as {st['save_as']}, with the photo as the reference (model auto, use_case "
        f"illustration, {fmt}). The prompt (also in shots.json):")
    print()
    print(st["params"]["prompt"])
    print()
    out("NEXT", "make the picture with Higgsfield (about 1 credit), or in ChatGPT or Gemini with the photo and the "
        "prompt, then: animator.py add --still 1. Then check makes the before-and-after")


def order_spots(n):
    """Where each person is in a photo, from the left: --who lists them in that order."""
    if n < 2:
        return [""] * n
    if n == 2:
        return ["on the left", "on the right"]
    if n == 3:
        return ["on the left", "in the middle", "on the right"]
    nth = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"]
    return [f"{nth[k]} from the left" if k < len(nth) else f"number {k + 1} from the left" for k in range(n)]


def cmd_styles(args):
    G = styles()
    if args.name:
        g = G.get(args.name.lower())
        if not g:
            die(f'"{args.name}" isn\'t one of the styles. Pick one of: {", ".join(G)}.')
        out("STYLE", f"{args.name.lower()}: {g['name']}")
        out("LOOK", g["look"])
        out("MOTION", g["motion"])
        out("MUSIC", g["music"])
        out("NARRATOR", g["vo"])
        out("SOUNDS", g["sfx"])
        out("CARDS", " / ".join(g["cards"]) + f" / {g['end']}")
        return
    out("STYLES", f"{len(G)}")
    for k, g in G.items():
        print(f"  {k:<10} {g['name']}: {g['look'].split(',')[0]}")


def cmd_cast(args):
    movie = resolve_movie(args)
    cast = load_cast(movie, need=True)
    t = {"title": "", "tagline": "", "style": "3d", "accent": ""}
    scenes = []
    if (movie / "film.json").exists():
        raw = read_json(movie / "film.json")
        if isinstance(raw, dict):
            t.update({k: str(raw.get(k) or t[k]) for k in t})
        ft, fs, errors, _w, _total = load_film(movie, cast, fix_ids=False)
        scenes = [] if errors else fs
    G = styles().get(t["style"].lower(), styles()["3d"])
    problems = 0
    for c in cast:
        role = f" as {c['character']}" if c["character"] else ""
        role += f" ({c['role']})" if c["role"] else ""
        if not c["photos"]:
            in_photo = [s["id"] for s in scenes if s["type"] == "shot" and s["photo"] and c["id"] in s["people"]]
            if char_design(movie, c):
                out("CAST", f"{c['name']}{role}: drawn from {rel(movie, char_design(movie, c))}")
            elif in_photo:
                out("CAST", f"{c['name']}{role}: in the photo of scene {', '.join(map(str, in_photo))} "
                    "(no photo of their own, so only in that shot)")
            else:
                out("NO PHOTO", f"{c['name']}: add a photo of them to cast.json (a group photo works, with \"spot\": "
                    "where they are in it).")
                problems += 1
            continue
        if len(c["photos"]) > 3:
            out("NOTE", f"{c['name']}: only the first 3 photos are used.")
        made = []
        for k, src in enumerate(c["photos"][:3], 1):
            sp = resolve_path(movie, src)
            if not sp.is_file():
                die(f"Can't find {c['name']}'s photo: {src}")
            if sp.suffix.lower() not in PHOTO_EXT:
                die(f"{sp.name} isn't a photo this tool can read (JPG, PNG, HEIC or WebP).")
            dst = movie / "photos" / f"{c['id']}-{k}.jpg"
            convert_photo(sp, dst)
            made.append(dst)
        for k in range(len(made) + 1, 4):
            old = movie / "photos" / f"{c['id']}-{k}.jpg"
            if old.exists():
                old.unlink()
        sizes = [image_size(p) for p in made]
        small = [s for s in sizes if s and min(s) < 512]
        dims = ", ".join(f"{s[0]}x{s[1]}" for s in sizes if s)
        pid = f" (id {c['id']})" if c["id"] != ascii_id(c["name"].split()[0]) else ""
        spot = f', "{c["spot"]}" in it' if c["spot"] else ""
        out("STAR" if c["star"] else "CAST", f"{c['name']}{pid}{role}: {len(made)} photo{'s' if len(made) > 1 else ''} "
            f"{dims}{spot}" + (", character made" if char_design(movie, c) else ""))
        if small:
            out("SMALL", f"{c['name']}: a photo is under 512 pixels. A bigger, sharper one keeps the face truer "
                "(1000 or more on the short side is best).")
        if not c["character"] and not c["role"]:
            out("", f"{c['first']} plays themselves (give them a \"character\" or a \"role\" to play someone else)")
    page = write_cast_page(movie, t, cast, G, scenes)
    out("PHOTOS", str(movie / "photos"))
    out("CAST SHEET", str(page))
    out("OPEN IT", page.as_uri())
    if problems:
        out("NEXT", "add the missing photos to cast.json and run cast again")
    else:
        out("NEXT", "look at every photo in photos/: each face clear, in good light, no sunglasses. In a group "
            'photo, "spot" says which one they are. Then write film.json and run script')


# ---------------------------------------------------------------- commands: the story and the shots

def cmd_script(args):
    movie, t, scenes, cast, total, G, warns = load_all(args)
    by = {c["id"]: c for c in cast}
    out("FILM", f"{t['title']} ({G['name']}, {t['format']}, {mmss(total)}, {len(scenes)} scene{'s' if len(scenes) != 1 else ''})")
    if t["tagline"]:
        out("TAGLINE", t["tagline"])
    print()
    for s in scenes:
        head = f"  {mmss(s['start']):>5}  {s['type'].upper():<5} #{s['id']:<3}"
        if s["type"] == "shot":
            who = ", ".join(by[p]["first"] for p in s["people"]) or ("the photo" if s["photo"] else "no cast")
            act = s["action"] or PHOTO_ACTION
            print(f"{head} {s['dur']:.1f} s  [{who}] " + ("(from the photo) " if s["photo"] else "") + act)
            if s["name_card"]:
                p = by[s["name_card"]]
                print(f"{'':22}NAME CARD {p['name'].upper()} / {card_sub(p).upper()}")
            if s["line"]:
                sp = by[s["speaker"]]["first"] if s["speaker"] else "?"
                print(f"{'':22}{sp.upper()}: \"{s['line']}\"")
        else:
            label = {"logo": studio_name(t, cast) + " presents", "card": s["text"] + (f" / {s['sub']}" if s["sub"] else ""),
                     "title": (s["text"] or t["title"]) + (f" / {s['sub'] or t['tagline']}" if (s["sub"] or t["tagline"]) else ""),
                     "end": (s["text"] or G["end"]) + ", then the credits"}[s["type"]]
            print(f"{head} {s['dur']:.1f} s  {label.upper() if s['type'] in ('logo', 'card') else label}")
        if s["vo"]:
            print(f"{'':22}NARRATOR \"{s['vo']}\"")
        if s["hush"]:
            print(f"{'':22}(the music drops out)")
    print()
    mp = music_plan(t, scenes, total, G)
    out("MUSIC", f"a {mp['seconds']} s score (a second longer than the film, to fade out)"
        + (f", the biggest moment at {mmss_f(mp['big'])}" if mp["big"] is not None else "") + ".")
    page = write_storyboard(movie, t, scenes, cast, total, G, mp)
    out("STORYBOARD", str(page))
    out("OPEN IT", page.as_uri())
    all_w = warns + review(movie, t, scenes, cast, total)
    for w in all_w:
        out("WARN", w)
    if not all_w:
        out("LOOKS GOOD", "nothing to fix")
    out("NEXT", "make it: shots (every prompt), then the characters, the pictures and the clips (making.md). "
        "A free preview first: voice --say, then cut")


def ref_words(idx, word):
    if len(idx) == 1:
        return f"reference {word} {idx[0]}"
    return f"reference {word}s {', '.join(map(str, idx[:-1]))} and {idx[-1]}"


def who_text(p, idx, design=False):
    """How a prompt names someone: 'Maya (the character in reference image 2) as Captain Crumb, wearing a cape'."""
    if idx and design:
        s = f"{p['first']} (the character in {ref_words(idx, 'image')})"
    elif idx and p["spot"]:
        s = f"{p['first']} (the person {p['spot']} in {ref_words(idx, 'photo')})"
    elif idx:
        s = f"{p['first']} (the person in {ref_words(idx, 'photo')})"
    else:
        s = p["first"]
    if p["character"] and p["character"].lower() != p["first"].lower():
        s += f" as {p['character']}"
    elif p["role"] and not p["character"]:
        s += f" as {p['role'][0].lower() + p['role'][1:]}"
    if p["costume"]:
        s += f", wearing {p['costume']}"
    return s


def photo_who(people):
    """'Who's who: Sam is the person on the left; Jo is the person on the right.'"""
    known = [p for p in people if p["spot"]]
    rest = [p["first"] for p in people if not p["spot"]]
    bits = []
    if known:
        bits.append("Who's who: " + "; ".join(f"{p['first']} is the person {p['spot']}" for p in known) + ".")
    if rest:
        names = rest[0] if len(rest) == 1 else ", ".join(rest[:-1]) + " and " + rest[-1]
        bits.append(("Also in it: " if known else "In it: ") + names + ".")
    return " ".join(bits)


def build_plan(movie, t, scenes, cast, total, G):
    by = {c["id"]: c for c in cast}
    photos = {c["id"]: [rel(movie, p) for p in cast_photos(movie, c)] for c in cast}
    designs = {c["id"]: char_design(movie, c) for c in cast}
    fmt = t["format"]
    look = G["look"] + (f", {t['look']}" if t["look"] else "")
    kind, style_kind = a_kind(G), G["kind"]
    plan = {"film": t["title"], "folder": str(movie), "style": G["name"], "format": fmt, "resolution": t["resolution"],
            "photos": photos, "characters": [], "stills": [], "clips": [], "lines": [], "narration": [],
            "lipsync": [], "sounds": [], "music": None, "totals": {}}
    shots = [s for s in scenes if s["type"] == "shot"]
    acting = {p for s in shots for p in s["people"] if not s["photo"]}
    stale = voice_changed(movie, scenes)
    fresh = lambda f: real_voice(f) and f not in stale  # noqa: E731

    # 1. Everyone becomes a character once, from their photos, so they look the same in every shot.
    for c in cast:
        if not photos[c["id"]]:
            continue
        ph = photos[c["id"]][:3]
        who = who_text(c, list(range(1, len(ph) + 1)))
        prompt = (f"A character design sheet for {kind} film: {who}. Turn them into {an(style_kind)} character who "
                  "still looks exactly like themselves: the same face shape, eyes, nose, smile, hair (its colour, "
                  "length and style), skin tone, age and build, and any glasses, beard or freckles, so anyone who "
                  "knows them would recognise them at once. A full-body front view in a relaxed, friendly pose, and "
                  f"a large close-up of the face beside it. Plain light background. Look: {look}. "
                  "No text, no labels, no logos, no watermarks.")
        plan["characters"].append({"who": c["id"], "name": c["name"], "save_as": f"characters/{c['id']}.png",
                                   "refs": ph, "made": bool(designs[c["id"]]), "needed": c["id"] in acting,
                                   "params": {"model": "auto", "use_case": "characters", "aspect_ratio": "4:3",
                                              "prompt": prompt}})

    def looks(people, start=0, per=None):
        """Each person's reference: their character design once it's made, or else their photos."""
        per = per or (1 if len(people) > 3 else (2 if len(people) > 1 else 3))
        refs, labels = [], []
        for p in people:
            d = designs[p["id"]]
            ph, design = ([rel(movie, d)], True) if d else (photos[p["id"]][:per], False)
            idx = list(range(start + len(refs) + 1, start + len(refs) + len(ph) + 1))
            labels.append((p, idx, design))
            refs += ph
        return refs, labels

    for s in shots:
        people = [by[p] for p in s["people"]]
        tag = f"scene-{s['id']:02d}"
        own = bool(s["clip"])
        # 2. The picture each shot starts from.
        if s["photo"]:
            ph = scene_photo(movie, s)
            refs = [rel(movie, ph) if ph else s["photo"]]
            drefs, dlabels = looks([p for p in people if designs[p["id"]]], start=1)
            refs += drefs
            sp = [f"Redraw this photo (reference image 1) as a frame from {kind} film, {FORMAT_WORDS[fmt]} frame.",
                  "Keep everything in the photo: every person and animal in it, where they are, their poses, "
                  "expressions and clothes, the camera angle and the place.",
                  f"Turn each person into {an(style_kind)} character who still looks exactly like themselves: the same "
                  "face shape, hair, skin tone, age and build, and any glasses they wear, so they'd know themselves "
                  "at once."]
            if people:
                sp.append(photo_who(people))
            if dlabels:
                sp.append("Draw " + "; ".join(f"{p['first']} like the character in {ref_words(idx, 'image')}"
                                              for p, idx, _d in dlabels) + ".")
            note = shape_note(ph, fmt)
            if note:
                sp.append(note)
        else:
            refs, labels = looks(people)
            sp = [f"A frame from {kind} film, {FORMAT_WORDS[fmt]} frame.", sentence(s["action"])]
            if s["place"]:
                sp.append(f"Setting: {sentence(s['place'])}")
            if s["camera"]:
                sp.append(f"Camera: {sentence(s['camera'])}")
            if people:
                sp.append(f"Starring {'; '.join(who_text(p, idx, d) for p, idx, d in labels)}.")
                if any(d for _p, _i, d in labels):
                    sp.append("Each character looks exactly like their reference image: the same face, hair, colours "
                              "and proportions.")
                if any(idx and not d for _p, idx, d in labels):
                    sp.append(f"Draw each person from a reference photo as {an(style_kind)} character who still looks "
                              "exactly like them: the same face shape, hair, skin tone, age and build.")
        sp.append(f"Look: {look}.")
        sp.append("Composed and lit like a frame from a feature animated film. No text, no captions, no logos, "
                  "no watermarks.")
        if not own:
            plan["stills"].append({"scene": s["id"], "save_as": f"stills/{tag}.png", "refs": refs,
                                   "made": bool(shot_still(movie, s)),
                                   "params": {"model": "auto", "use_case": "illustration", "aspect_ratio": fmt,
                                              "prompt": " ".join(sp)}})
        # 3. The clip: the picture, moving, with its own sound.
        speaker = by.get(s["speaker"]) if s["speaker"] else None
        crefs, clabels = looks([p for p in people if designs[p["id"]]])
        vp = [f"Animate this frame as a shot from {kind} film.", sentence(s["action"] or PHOTO_ACTION)]
        if s["photo"] and people:
            vp.append(photo_who(people))
        if s["camera"]:
            vp.append(f"Camera: {sentence(s['camera'])}")
        if s["place"] and not s["photo"]:
            vp.append(f"Setting: {sentence(s['place'])}")
        if clabels:
            names = "; ".join(f"{p['first']}: {ref_words(idx, 'image')}" for p, idx, _d in clabels)
            vp.append(f"Start from the first frame exactly, and keep every character on model, as in the first frame "
                      f"and their reference images ({names}): the same faces, hair, colours and proportions in every frame.")
        elif people or s["photo"]:
            vp.append("Start from the first frame exactly, and keep every character on model: the same faces, hair, "
                      "colours and proportions in every frame.")
        else:
            vp.append("Start from the first frame exactly, and keep its look in every frame.")
        vp.append(f"Look: {look}. {G['motion']}")
        if s["line"] and speaker:
            how = f", in {speaker['sounds']}" if speaker["sounds"] else ""
            vp.append(f'{speaker["first"]} says{how}: "{s["line"]}"' + (f" Only {speaker['first']} speaks." if len(people) > 1 else ""))
        elif people or s["photo"]:
            vp.append("Nobody speaks.")
        vp.append(f"Sound: {s['sfx'] or G['sfx']}. No music. No on-screen text or subtitles.")
        gen = max(CLIP_MIN, min(CLIP_MAX, int(math.ceil(s["from"] + s["seconds"] - 0.05))))
        if not own:
            plan["clips"].append({
                "scene": s["id"], "save_as": f"scenes/{tag}.mp4", "seconds_used": s["seconds"], "from": s["from"],
                "start_image": f"stills/{tag}.png", "refs": crefs, "talks": bool(s["line"] and speaker),
                "made": bool(shot_clip(movie, s, talk=False)),
                "params": {"model": "seedance_2_5", "mode": "omni_reference", "duration": gen,
                           "resolution": t["resolution"], "aspect_ratio": fmt, "generate_audio": True,
                           "prompt": " ".join(vp)}})
        # 4. The line in the character's own voice, then the mouth matched to it.
        if s["line"] and speaker:
            vid = speaker["voice_id"]
            plan["lines"].append({
                "scene": s["id"], "who": speaker["name"], "line": s["line"],
                "voice": (speaker["voice"] or ("picked" if vid else "not picked yet"))
                + (f" ({speaker['sounds']})" if speaker["sounds"] else ""),
                "save_as": f"sound/line-{s['id']:02d}.mp3", "made": fresh(line_file(movie, s)),
                "params": {"model": "elevenlabs_v4", "prompt": s["line"],
                           "dialogue": [{"text": s["line"], "voice_type": "preset", "voice_id": vid or PICK}]}})
            if len(s["people"]) > 1:
                plan["lines"][-1]["dub"] = f"plays over the clip like a dub: {GROUP_DUB}"
            else:
                clip, sync, tc = shot_clip(movie, s, talk=False), sync_line(movie, s, stale), talk_clip(movie, s)
                lf = line_file(movie, s)
                entry = {
                    "scene": s["id"], "video": rel(movie, clip) if clip else f"scenes/{tag}.mp4",
                    "audio": rel(movie, sync) if sync else f"sound/line-{s['id']:02d}-sync.mp3",
                    "ready": bool(sync), "upload": "both files, with media_upload: a clip's job id doesn't work here",
                    "save_as": f"scenes/{tag}-talk.mp4", "made": bool(tc) and tc not in stale,
                    "params": {"model": "intone", "resolution": t["resolution"]}}
                if fresh(lf) and talk_seconds(lf) < LIPSYNC_TALK:
                    entry["too_short"] = (f"{talk_seconds(lf):.1f} s of talking, and the lip-sync needs "
                                          f"{LIPSYNC_TALK:g}: it plays like a dub. To lip-sync it, make the line "
                                          "longer (7 words or more) and its voice again")
                plan["lipsync"].append(entry)
        # 5. Extra sound effects, only where the clip's own sound needs one.
        if s["sfx"]:
            plan["sounds"].append({"scene": s["id"], "search": s["sfx"], "at": s["sfx_at"],
                                   "save_as": f"sound/sfx-{s['id']:02d}.mp3", "made": bool(sfx_file(movie, s))})
    nid = t["narrator_voice_id"]
    for s in scenes:
        if s["vo"]:
            plan["narration"].append({
                "scene": s["id"], "text": s["vo"], "save_as": f"sound/vo-{s['id']:02d}.mp3",
                "voice": (t["narrator_voice"] or ("picked" if nid else "not picked yet")) + f" ({t['narrator'] or G['vo']})",
                "made": fresh(vo_file(movie, s)),
                "params": {"model": "elevenlabs_v4", "prompt": s["vo"],
                           "dialogue": [{"text": s["vo"], "voice_type": "preset", "voice_id": nid or PICK}]}})
    mp = music_plan(t, scenes, total, G)
    plan["music"] = {"save_as": "sound/music.mp3", "plan": mp, "made": bool(music_file(movie, t)),
                     "params": {"model": "elevenlabs_music_v2_5", "prompt": mp["brief"], "duration": mp["seconds"],
                                "force_instrumental": True}}

    def todo(key, need=False):
        return [x for x in plan[key] if not x["made"] and (not need or x.get("needed", True))]
    clips, lips = todo("clips"), [x for x in todo("lipsync") if "too_short" not in x]
    gen = {c["scene"]: c["params"]["duration"] for c in plan["clips"]}
    plan["totals"] = {"characters": len(todo("characters", need=True)), "stills": len(todo("stills")),
                      "clips": len(clips), "clip_seconds": sum(c["params"]["duration"] for c in clips),
                      "lines": len(todo("lines")), "narration": len(todo("narration")),
                      "lipsync": len(lips), "lipsync_seconds": sum(gen.get(x["scene"], 5) for x in lips),
                      "music_seconds": 0 if plan["music"]["made"] or len(scenes) == 1 else mp["seconds"]}
    plan["music"]["optional"] = len(scenes) == 1
    return plan


# Intone won't lip-sync a recording with under 2 seconds of talking in it ("The voice has no speech"):
# in December 2026 it refused lines with 1.4 to 1.7 s of talking and took ones with 2.4 s and more. And it
# works on one character alone: given a shot of three, it rebuilt the shot around the speaker and dropped
# the other two. So only a shot with the speaker alone in it gets a lip-sync; a group shot's line is a dub.
LIPSYNC_TALK = 2.0
GROUP_DUB = ("it's a group shot, and the lip-sync works on one character alone (it rebuilds the shot around "
             "them and drops the others)")

# Higgsfield's prices in December 2026, for a first idea only: the estimate tools give today's. A lip-sync
# (Intone) costs what Seedance does for the same seconds of clip.
GUIDE_PRICE = {"character": 1.0, "still": 0.75, "line": 0.23, "music_s": 0.15,
               "clip_s": {"480p": 3.0, "720p": 7.0, "1080p": 16.0}}


def rough_cost(plan, resolution):
    tt = plan["totals"]
    c = (tt["characters"] * GUIDE_PRICE["character"] + tt["stills"] * GUIDE_PRICE["still"]
         + (tt["lines"] + tt["narration"]) * GUIDE_PRICE["line"] + tt["music_seconds"] * GUIDE_PRICE["music_s"])
    return c + (tt["clip_seconds"] + tt["lipsync_seconds"]) * GUIDE_PRICE["clip_s"][resolution]


def cmd_shots(args):
    movie, t, scenes, cast, total, G, warns = load_all(args)
    missing = [c["name"] for c in cast if c["photos"] and not cast_photos(movie, c)]
    if missing:
        die(f"No photos copied yet for {', '.join(missing)}: run cast first.")
    for s in scenes:
        if s["type"] == "shot" and s["photo"]:
            scene_photo(movie, s, make=True)
    for w in warns + stale_notes(movie, voice_changed(movie, scenes)):
        out("WARN", w)
    plan = build_plan(movie, t, scenes, cast, total, G)
    write_json(movie / "shots.json", plan)
    for ch in plan["characters"]:
        state = "made" if ch["made"] else ("to make" if ch["needed"] else "not needed (only in a photo shot)")
        out("CHARACTER", f"{ch['name']}: {state}")
    for c in plan["clips"]:
        st = next(x for x in plan["stills"] if x["scene"] == c["scene"])
        sc = next(s for s in scenes if s["id"] == c["scene"])
        what = "the photo, redrawn" if sc["photo"] else f"{len(st['refs'])} reference{'s' if len(st['refs']) != 1 else ''}"
        out(f"SHOT {c['scene']}", f"picture ({what}) {'made' if st['made'] else 'to make'}; "
            f"{c['params']['duration']} s clip ({c['seconds_used']:g} s used) {'made' if c['made'] else 'to make'}"
            + (", talks" if c["talks"] else ""))
    tt = plan["totals"]
    bits = [f"{tt['characters']} character{'s' if tt['characters'] != 1 else ''}", f"{tt['stills']} pictures",
            f"{tt['clips']} clips ({tt['clip_seconds']} s of video at {t['resolution']}, {t['format']})"]
    if tt["lines"] or tt["narration"]:
        n = tt['lines'] + tt['narration']
        bits.append(f"{n} voice line{'s' if n != 1 else ''}")
    if tt["lipsync"]:
        bits.append(f"{tt['lipsync']} lip-sync{'s' if tt['lipsync'] != 1 else ''}")
    if tt["music_seconds"]:
        bits.append(f"{tt['music_seconds']} s of music")
    out("TO MAKE", ", ".join(bits))
    if any(tt.values()):
        lo = rough_cost(plan, "480p")
        out("ROUGHLY", f"about {rough_cost(plan, t['resolution']):.0f} credits on Higgsfield at {t['resolution']}"
            + (f" (about {lo:.0f} at 480p)" if t["resolution"] != "480p" else "")
            + (", the lip-syncs included" if tt["lipsync"] else "")
            + ". December 2026 prices: run the estimates before you ask")
    out("PROMPTS", str(movie / "shots.json"))
    out("NEXT", "price it, ask once, then make it in order: the characters, the pictures, the clips, the voices, "
        "the music (making.md)")


# ---------------------------------------------------------------- commands: check

def contact_sheet(movie, items, fmt, dest, font):
    if not items:
        return None
    work = fresh_work(movie, ".studio-sheet")
    ink = Ink(work)
    tw, th = (384, 216) if fmt == "16:9" else (216, 384)
    for i, (label, src, at) in enumerate(items, 1):
        pre = ["-ss", f"{at:.2f}"] if at is not None else []
        vf = (f"scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},setsar=1,"
              + ink.draw(label, font, 20, "white", 8, 8, box=True))
        run_ff(pre + ["-i", str(src), "-frames:v", "1", "-vf", vf, f"c-{i:03d}.png"], f"grab a frame of {label}", cwd=work)
    cols = min(len(items), 4 if fmt == "16:9" else 6)
    rows = int(math.ceil(len(items) / cols))
    run_ff(["-i", "c-%03d.png", "-vf", f"tile={cols}x{rows}:padding=6:margin=6:color=0x111111", "-frames:v", "1",
            "-q:v", "3", str(dest)], "make the contact sheet", cwd=work)
    shutil.rmtree(work, ignore_errors=True)
    return dest


def make_compare(movie, photo, still, dest, font):
    """The photo and the cartoon side by side: the before and after."""
    work = fresh_work(movie, ".anim-compare")
    ink = Ink(work)
    h = 900
    a = ink.draw("PHOTO", font, 34, "white", 24, 22, box=True)
    b = ink.draw("CARTOON", font, 34, "white", 24, 22, box=True)
    run_ff(["-i", str(photo), "-i", str(still), "-filter_complex",
            f"[0:v]scale=-2:{h},setsar=1,{a}[l];[1:v]scale=-2:{h},setsar=1,{b}[r];"
            "[l][r]hstack=inputs=2,pad=iw+24:ih+24:12:12:color=0x111111[v]",
            "-map", "[v]", "-frames:v", "1", "-q:v", "3", str(dest)], "make the before and after", cwd=work)
    shutil.rmtree(work, ignore_errors=True)
    return dest


def cmd_check(args):
    movie, t, scenes, cast, total, G, warns = load_all(args)
    W, H = SIZES[t["format"]]
    want = W / H
    shots = [s for s in scenes if s["type"] == "shot"]
    by = {c["id"]: c for c in cast}
    stale = voice_changed(movie, scenes)
    fresh = lambda f: real_voice(f) and f not in stale  # noqa: E731
    for w in warns + changed_since_made(movie, shots) + stale_notes(movie, stale):
        out("WARN", w)
    acting = {p for s in shots for p in s["people"] if not s["photo"]}
    need = [c for c in cast if c["photos"] and c["id"] in acting]
    if need:
        gone = [c["first"] for c in need if not char_design(movie, c)]
        out("CHARACTERS", f"{len(need) - len(gone)} of {len(need)} made" + (f". Not yet: {', '.join(gone)}" if gone else ""))
    stills = clips = 0
    items, missing_clip, missing_still, compares = [], [], [], []
    font = find_font("sans")
    for s in shots:
        clip, still = shot_clip(movie, s), shot_still(movie, s)
        stills += bool(still)
        if still and s["photo"]:
            ph = scene_photo(movie, s)
            if ph:
                dest = movie / f"compare-{s['id']:02d}.jpg"
                if not dest.exists() or dest.stat().st_mtime < max(still.stat().st_mtime, ph.stat().st_mtime):
                    make_compare(movie, ph, still, dest, font)
                compares.append(dest)
        if not clip:
            missing_clip.append(s["id"])
            if still:
                items.append((f"{s['id']} picture", still, None))
            else:
                missing_still.append(s["id"])
            continue
        clips += 1
        info = probe(clip)
        need_s = s["from"] + s["dur"]
        notes = []
        if not info["video"]:
            out(f"SCENE {s['id']}", f"{clip.name} has no picture in it.")
            continue
        talk = clip.stem.endswith("-talk")
        first = shot_clip(movie, s, talk=False) if talk else None
        if info["duration"] + 0.05 < need_s and first and probe(first)["duration"] > info["duration"] + 0.1:
            notes.append(f"the lip-sync stops after the last word, at {info['duration']:.1f} s: the rest of the shot "
                         f"comes from {first.name}")
        elif info["duration"] + 0.05 < need_s:
            notes.append(f"it's {info['duration']:.1f} s but needs {need_s:.1f} s (from {s['from']:g} s + {s['dur']:.1f} s): "
                         f"the last {need_s - info['duration']:.1f} s hold still")
        if info["height"] and abs(info["width"] / info["height"] - want) > 0.08:
            notes.append(f"it's {info['width']}x{info['height']}, not {t['format']}: it gets cropped to fit")
        if s["line"]:
            lf = line_file(movie, s)
            group = len(s["people"]) > 1
            if talk and group:
                notes.append(f"lip-synced to the line, but {GROUP_DUB}: check everyone is still in it, or delete "
                             f"{clip.name} to use the first clip with the line as a dub")
            elif talk:
                notes.append("lip-synced to the line")
            elif lf and group:
                notes.append(f"the line plays over the clip like a dub ({lf.name}): {GROUP_DUB}")
            elif lf and real_voice(lf) and lf not in stale and talk_seconds(lf) < LIPSYNC_TALK:
                notes.append(f"the line plays over the clip like a dub ({lf.name}): it has {talk_seconds(lf):.1f} s "
                             f"of talking, and the lip-sync needs {LIPSYNC_TALK:g}. To lip-sync it, make the line "
                             "longer (7 words or more) and its voice again")
            elif lf:
                sync = sync_line(movie, s, stale)
                notes.append(f"the line plays over the clip ({lf.name}), not lip-synced yet: run the lip-sync "
                             + (f"with {rel(movie, sync)} " if sync else "")
                             + "(voices) so the mouth matches, or keep it like a dub")
            elif info["audio"]:
                notes.append("the line is in the clip's own sound, in the clip's own voice")
            else:
                notes.append("it has no sound, so the line isn't heard: make the line (voices), or record it")
        used = (f", using {s['from']:.1f} to {min(need_s, info['duration']):.1f} s of it" if s["from"] > 0 else "")
        out(f"SCENE {s['id']}", f"{clip.name}: {info['duration']:.1f} s, {info['width']}x{info['height']}"
            + (", sound" if info["audio"] else ", no sound") + used + ("" if notes else ": fine"))
        for n in notes:
            out("", n)
        items.append((str(s["id"]), clip, min(max(0.0, info["duration"] - 0.1), s["from"] + s["dur"] / 2)))
    if stills or missing_still:
        out("PICTURES", f"{stills} made" + (f". Not made yet: scene {', '.join(map(str, missing_still))}"
                                           if missing_still else ""))
    out("CLIPS", f"{clips} of {len(shots)}" + (f". Missing: scene {', '.join(map(str, missing_clip))}" if missing_clip else ""))
    lines = [s for s in shots if s["line"] and s["speaker"]]
    if lines:
        synced = [s for s in lines if talk_clip(movie, s) and talk_clip(movie, s) not in stale]
        have = [s for s in lines if fresh(line_file(movie, s)) or s in synced]
        drafts = sum(1 for s in lines if s not in have and is_draft(line_file(movie, s)))
        out("LINES", f"{len(have)} of {len(lines)} in the characters' voices, {len(synced)} lip-synced"
            + (f". Not made yet: scene {', '.join(str(s['id']) for s in lines if s not in have)}"
               if len(have) < len(lines) else "")
            + (f" ({drafts} free draft{'s' if drafts != 1 else ''} until then)" if drafts else ""))
        for m in long_lines(movie, scenes):
            out("TOO LONG", m)
    vos = [s for s in scenes if s["vo"]]
    if vos:
        for s in vos:
            f = vo_file(movie, s)
            if not f:
                continue
            lead, last = speech_span(f)
            d = last - lead
            st, (end, what) = vo_room(s, vos, scenes, by, total)
            if st + d > end + 0.05:
                out("NARRATION", f"{f.name} talks for {d:.1f} s and runs {st + d - end:.1f} s into {what}. "
                    "Make it shorter or faster, or give the scene more time.")
        gone = [f"vo-{s['id']:02d}" for s in vos if not fresh(vo_file(movie, s))]
        drafts = sum(1 for s in vos if is_draft(vo_file(movie, s)))
        out("NARRATION", f"{len(vos) - len(gone)} of {len(vos)} lines" + (f". Missing: {', '.join(gone)}" if gone else "")
            + (f" ({drafts} free draft{'s' if drafts != 1 else ''} until then)" if drafts else ""))
    fx = [s for s in shots if sfx_file(movie, s)]
    if fx:
        out("SOUNDS", f"extra sound effects in scene {', '.join(str(s['id']) for s in fx)}")
    m = music_file(movie, t)
    if m:
        md = probe(m)["duration"] - t["music_from"]
        out("MUSIC", f"{m.name}, {md:.0f} s" + ("" if md + 0.5 >= total else
            f": the film is {total:.0f} s, so the music ends at {mmss(md)}"))
    else:
        out("MUSIC", "none (it's optional for a single shot)" if len(scenes) == 1 else "none yet (sound/music.mp3)")
    for m in damaged_notes(movie):
        out("DAMAGED", m)
    sheet = contact_sheet(movie, items, t["format"], movie / "contact.jpg", font) if items else None
    write_storyboard(movie, t, scenes, cast, total, G, music_plan(t, scenes, total, G))
    for c in compares:
        out("BEFORE/AFTER", f"{c}  (the photo and the cartoon side by side: is everyone still themselves?)")
    if sheet:
        out("CONTACT", f"{sheet}  (every shot made so far in one picture: look at it)")
    if missing_still and len(missing_still) == len(shots):
        out("NEXT", "make the pictures (shots.json), or cut a free preview now")
    elif missing_clip:
        out("NEXT", "make the missing clips, or cut a preview now (a missing clip shows its picture, slowly moving). "
            "To finish without a shot, take it out of film.json")
    elif (lines and len([s for s in lines if real_voice(line_file(movie, s)) or talk_clip(movie, s)]) < len(lines)) \
            or any(not real_voice(vo_file(movie, s)) for s in vos) or (len(shots) > 1 and not m):
        out("NEXT", "the voices and the music (voices), then cut")
    else:
        out("NEXT", "cut")


# ---------------------------------------------------------------- commands: voices

def say_voices():
    r = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, errors="replace")
    names = []
    for line in r.stdout.splitlines():
        m = re.match(r"^(.+?)\s+([a-z]{2}_[A-Z]{2})\s+#", line)
        if m:
            names.append((m.group(1).strip(), m.group(2)))
    return names


# The free draft voices: lower ones and higher ones, best first. A character's "sounds" picks the kind
# ("a deep, gruff voice" gets a lower one); "say" in cast.json picks the exact voice.
SAY_LOW = ["Daniel", "Rishi", "Reed (English (US))", "Eddy (English (US))", "Rocko (English (US))", "Ralph", "Aman",
           "Fred", "Grandpa (English (US))", "Albert"]
SAY_HIGH = ["Samantha", "Karen", "Moira", "Tessa", "Flo (English (US))", "Sandy (English (US))",
            "Shelley (English (US))", "Tara", "Kathy", "Grandma (English (US))", "Junior"]
LOW_WORDS = re.compile(r"\b(deep|low|lower|gruff|gravel\w*|husky|booming|baritone|bass|rumbl\w*|growl\w*|"
                       r"man|man's|male|boy|dad|father|grandpa|grandfather|uncle|guy|he|his|him)\b", re.I)
HIGH_WORDS = re.compile(r"\b(high|higher|squeak\w*|chirp\w*|soprano|sweet|tiny|little|girl|woman|woman's|female|"
                        r"mom|mum|mother|grandma|grandmother|aunt|she|her|hers)\b", re.I)


def say_kind(c, prev):
    """Which free voices suit a character: their "sounds" decides, or else the opposite of the character
    before them, so two people who talk one after the other sound different."""
    text = c.get("sounds") or ""
    low, high = len(LOW_WORDS.findall(text)), len(HIGH_WORDS.findall(text))
    if low != high:
        return "low" if low > high else "high"
    return "low" if prev == "high" else "high"


def say_line(text, voice, rate, dst, work, tag, wps=None):
    txt = work / f"{tag}.txt"
    txt.write_text(text, encoding="utf-8")
    aiff = work / f"{tag}.aiff"
    r = subprocess.run(["say", "-v", voice, "-r", str(rate), "-o", str(aiff), "-f", str(txt)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not aiff.exists():
        die(f"The Mac couldn't read {tag} aloud: {r.stderr.strip()[:200]}")
    af = "aresample=44100,highpass=f=70,acompressor=threshold=0.12:ratio=3:attack=5:release=80,alimiter=limit=0.9:level=0"
    if wps:  # narration is slowed to the style's storytelling pace
        said = probe(aiff)["duration"] or 1.0
        tempo = max(0.7, min(1.1, said / (words(text) / wps + 0.15)))
        af = f"atempo={tempo:.4f}," + af
    run_ff(["-i", str(aiff), "-af", af, "-ac", "2", str(dst)], f"finish {tag}")
    lead, last = speech_span(dst)
    return last - lead


def cmd_voice(args):
    movie, t, scenes, cast, total, G, warns = load_all(args)
    by = {c["id"]: c for c in cast}
    vos = [s for s in scenes if s["vo"]]
    lines = [s for s in scenes if s["type"] == "shot" and s["line"] and s["speaker"]]
    if not vos and not lines:
        die('No lines yet: add a "line" (and who says it) to a shot, or narration ("vo") to a scene, in film.json.')
    talkers = [by[x] for x in dict.fromkeys(s["speaker"] for s in lines)]
    if not args.say:
        for c in talkers:
            v = c["voice"] or ("picked (voice_id)" if c["voice_id"] else "not picked yet")
            out("VOICE", f"{c['first']}: {v}" + (f", {c['sounds']}" if c["sounds"] else ""))
        if vos:
            v = t["narrator_voice"] or ("picked (narrator_voice_id)" if t["narrator_voice_id"] else "not picked yet")
            out("NARRATOR", f"{v}, {t['narrator'] or G['vo']}")
        stale = voice_changed(movie, scenes)
        for s in lines:
            f, tc = line_file(movie, s), talk_clip(movie, s)
            state = ("lip-synced" if tc else (f"free draft {f.name}" if is_draft(f) else f"HAVE {f.name}" if f else "missing"))
            if (tc or f) in stale:
                state = f"OLD WORDS in {(tc or f).name}: make it again"
            out(f"LINE {s['id']:02d}", f"{state}  {by[s['speaker']]['first']}: \"{s['line']}\"")
        for s in vos:
            f = vo_file(movie, s)
            state = (('free draft ' if is_draft(f) else 'HAVE ') + f.name) if f else 'missing'
            if f and f in stale:
                state = f"OLD WORDS in {f.name}: make it again"
            out(f"VO {s['id']:02d}", f"{state}  \"{s['vo']}\"")
        out("NEXT", "make them with Higgsfield (shots.json: lines, narration, lipsync), record them "
            "(animator.py add memo.m4a --line 3), or voice --say for free draft voices")
        return
    if not shutil.which("say"):
        die("The free draft voices need a Mac. Record the lines yourself, or make them with Higgsfield.")
    have = say_voices()
    names = [n for n, _ in have]
    eng = [n for n, loc in have if loc.startswith("en_")]
    if not names:
        die("The Mac's say command has no voices installed.")
    nar = args.voice or G["say"]["voice"]
    nar = next((n for n in [nar, "Daniel", "Samantha", "Fred"] if n in names), eng[0] if eng else names[0])
    if args.voice and nar != args.voice:
        out("NOTE", f'There\'s no voice "{args.voice}" on this Mac, so {nar} narrates.')
    pools = {k: [n for n in v if n in names and n != nar] for k, v in (("low", SAY_LOW), ("high", SAY_HIGH))}
    rest = [n for n in eng if n not in SAY_LOW + SAY_HIGH and n != nar]
    cast_voice, used = {}, {c["say"] for c in talkers if c["say"] in names}
    prev = None
    for c in talkers:
        if c["say"] and c["say"] in names:
            cast_voice[c["id"]] = c["say"]
            prev = "low" if c["say"] in SAY_LOW else "high" if c["say"] in SAY_HIGH else prev
            continue
        if c["say"]:
            out("NOTE", f'There\'s no voice "{c["say"]}" on this Mac, so {c["first"]} gets another one.')
        kind = prev = say_kind(c, prev)
        other = "low" if kind == "high" else "high"
        free = [n for n in pools[kind] + pools[other] + rest if n not in used] or pools[kind] or [nar]
        cast_voice[c["id"]] = free[0]
        used.add(free[0])
    work = fresh_work(movie)
    (movie / "sound").mkdir(exist_ok=True)
    made = 0
    stale = voice_changed(movie, scenes)
    for s in lines:
        c = by[s["speaker"]]
        old = line_file(movie, s)
        if real_voice(old) and old not in stale:
            out("KEPT", f"{old.name}: a real voice, so no free draft replaces it")
            continue
        if old and old not in stale and not args.redo:
            out("KEPT", f"{old.name} (add --redo to make it again)")
            continue
        dst = movie / "sound" / f"line-{s['id']:02d}.say.wav"
        d = say_line(s["line"], cast_voice[c["id"]], args.rate or 185, dst, work, f"line-{s['id']:02d}")
        out(f"LINE {s['id']:02d}", f"{dst.name}, {d:.1f} s, {c['first']} in {cast_voice[c['id']]}'s voice  \"{s['line']}\"")
        if s["line_at"] + d > s["dur"] + 0.05:
            out("TOO LONG", f"it runs {s['line_at'] + d - s['dur']:.1f} s past the end of the shot: shorten the line, "
                "or give the shot more time")
        made += 1
    rate = int(args.rate or G["say"]["rate"])
    wps = max(1.5, min(4.0, rate / 60))
    for s in vos:
        old = vo_file(movie, s)
        if real_voice(old) and old not in stale:
            out("KEPT", f"{old.name}: a real voice, so no free draft replaces it")
            continue
        if old and old not in stale and not args.redo:
            out("KEPT", f"{old.name} (add --redo to make it again)")
            continue
        dst = movie / "sound" / f"vo-{s['id']:02d}.say.wav"
        d = say_line(s["vo"], nar, rate, dst, work, f"vo-{s['id']:02d}", wps=wps)
        out(f"VO {s['id']:02d}", f"{dst.name}, {d:.1f} s  \"{s['vo']}\"")
        st, (end, what) = vo_room(s, vos, scenes, by, total)
        if st + d > end + 0.05:
            out("TOO LONG", f"it runs {st + d - end:.1f} s into {what}: shorten the line, or give the scene more time")
        made += 1
    shutil.rmtree(work, ignore_errors=True)
    out("VOICES", f"{made} draft line{'s' if made != 1 else ''}: "
        + ", ".join(f"{by[k]['first']} is {v}" for k, v in cast_voice.items())
        + (f", the narrator is {nar}" if vos else "")
        + ". It's a free draft: Higgsfield voices, or your friends recording their own lines, sound far better.")
    out("NEXT", "check, then cut")


# ---------------------------------------------------------------- commands: bring in a file

ADD_KINDS = {"still": ("stills", "scene-{:02d}", PHOTO_EXT), "clip": ("scenes", "scene-{:02d}", VIDEO_EXT),
             "talk": ("scenes", "scene-{:02d}-talk", VIDEO_EXT), "line": ("sound", "line-{:02d}", AUDIO_EXT + VIDEO_EXT),
             "vo": ("sound", "vo-{:02d}", AUDIO_EXT + VIDEO_EXT), "sfx": ("sound", "sfx-{:02d}", AUDIO_EXT + VIDEO_EXT),
             "music": ("sound", "music", AUDIO_EXT + VIDEO_EXT), "character": ("characters", "{}", PHOTO_EXT)}


def newest_download(exts):
    best = None
    for d in ("Downloads", "Desktop"):
        folder = Path.home() / d
        if not folder.is_dir():
            continue
        for p in folder.iterdir():
            if p.is_file() and p.suffix.lower() in exts and not p.name.startswith("."):
                if best is None or p.stat().st_mtime > best.stat().st_mtime:
                    best = p
    return best


def cmd_add(args):
    movie = resolve_movie(args)
    chosen = [(k, getattr(args, k)) for k in ADD_KINDS if getattr(args, k) not in (None, False)]
    if len(chosen) != 1:
        die("Say what it is, once: --still 3, --clip 3, --talk 3, --line 3, --vo 3, --sfx 3, --music or --character maya.")
    kind, val = chosen[0]
    sub, stem, exts = ADD_KINDS[kind]
    cast = load_cast(movie)
    if kind == "character":
        p = find_person(val, cast)
        if not p:
            die(f'"{val}" isn\'t in cast.json.')
        stem = stem.format(p["id"])
    elif kind != "music":
        t, scenes, errors, warns, total = load_film(movie, cast)
        sc = next((s for s in scenes if s["id"] == val), None)
        if not sc:
            die(f"There's no scene {val} in film.json.")
        if kind != "vo" and sc["type"] != "shot":
            die(f"Scene {val} is a {sc['type']}, not a shot.")
        if kind in ("line", "talk") and not sc["line"]:
            die(f'Scene {val} has no "line" in film.json. Write the words there first (the timing checks use them), '
                "then add the recording.")
        if kind == "vo" and not sc["vo"]:
            die(f'Scene {val} has no narration ("vo") in film.json. Write the words there first (the timing checks '
                "use them), then add the recording.")
        stem = stem.format(val)
    if args.file:
        src = Path(args.file).expanduser()
        if not src.is_file():
            die(f"Can't find {args.file}.")
    else:
        src = newest_download(exts)
        if not src:
            die("Nothing like that in Downloads or on the Desktop. Give the file: animator.py add ~/Desktop/clip.mp4 --clip 3")
        age = time.time() - src.stat().st_mtime
        when = (f"{int(age // 60)} min ago" if age < 5400 else
                f"{age / 3600:.0f} hours ago" if age < 172800 else f"{age / 86400:.0f} days ago")
        out("FOUND", f"{src.name}, the newest in {src.parent.name} ({when})")
    if src.suffix.lower() not in exts:
        die(f"{src.name} isn't the right kind of file for a {kind}.")
    if kind in ("clip", "talk") and not probe(src)["video"]:  # checked before anything is replaced
        die(f"{src.name} isn't a video that plays (a broken or unfinished download?). Download it again.")
    if kind in ("line", "vo", "sfx", "music") and not probe(src)["audio"]:
        die(f"{src.name} has no sound in it that this tool can read.")
    folder = movie / sub
    folder.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()
    if kind in ("still", "character") and ext not in STILL_EXT:
        dst = folder / f"{stem}.jpg"
        convert_photo(src, dst, max_side=4096)
    elif kind in ("line", "vo", "sfx", "music") and ext in VIDEO_EXT:
        dst = folder / f"{stem}.m4a"
        run_ff(["-i", str(src), "-vn", "-c:a", "aac", "-b:a", "192k", str(dst)], f"take the sound out of {src.name}")
        out("SOUND", f"took the sound out of {src.name}")
    else:
        dst = folder / f"{stem}{ext}"
        if src.resolve() != dst.resolve():
            shutil.copyfile(src, dst)  # a fresh copy is the newest, so it's the one that's used
        else:
            os.utime(dst)
    for old in folder.glob(stem + ".*"):
        if old != dst and old.suffix.lower() in exts + AUDIO_EXT:
            out("NOTE", f"{old.name} is still there, but {dst.name} is newer, so it's the one used")
    if kind in ("still", "character"):
        size = any_image_size(dst)
        out("ADDED", f"{rel(movie, dst)}" + (f", {size[0]}x{size[1]}" if size else ""))
    else:
        info = probe(dst)
        out("ADDED", f"{rel(movie, dst)}, {info['duration']:.1f} s"
            + (f", {info['width']}x{info['height']}" if info["video"] else "") + (", sound" if info["audio"] else ""))
    out("NEXT", "shots again (the pictures' prompts now use this character), then check" if kind == "character"
        else "check (it looks at everything made so far)")


# ---------------------------------------------------------------- commands: the cut

def render_frames(work, dest, W, H, frames, draws=(), blocks=(), post=(), bg="black"):
    """A card: text on a background, plus blocks of text drawn small and stretched tall (billing)."""
    dur = frames / FPS + 0.5
    args = ["-f", "lavfi", "-i", f"color=c={bg}:s={W}x{H}:r={FPS}:d={dur:.3f}"]
    fc = [f"[0:v]{','.join(draws) if draws else 'null'}[b0]"]
    last = "b0"
    for k, (bw, bh, stretch, bdraws, y) in enumerate(blocks, 1):
        args += ["-f", "lavfi", "-i", f"color=c=black@0.0:s={bw}x{bh}:r={FPS}:d={dur:.3f},format=rgba"]
        fc.append(f"[{k}:v]{','.join(bdraws)},scale={bw}:{int(bh * stretch)}[k{k}]")
        fc.append(f"[{last}][k{k}]overlay=x=(W-w)/2:y={int(y)}[b{k}]")
        last = f"b{k}"
    fc.append(f"[{last}]{','.join(post) if post else 'null'},format=yuv420p[v]")
    run_ff(args + ["-filter_complex", ";".join(fc), "-map", "[v]", "-frames:v", str(frames)] + ENC + [dest.name],
           f"draw {dest.stem}", cwd=work)


def music_credit(t):
    """Who the credits say made the music: "music_by" when it's set ("" leaves the credit out), nobody for
    your own track (the "music" key), and AI for music made for the film."""
    if t.get("music_by_set"):
        return t["music_by"].upper() or None
    if t.get("music") or not t.get("music_made", True):
        return None
    return "AI"


def billing_groups(t, cast, G):
    """The credits, each one a group that stays on one line. The cast's names can wrap between names."""
    studio = studio_name(t, cast).upper()
    names = [c["name"].upper() for c in cast] or ["YOU"]
    director = (t["director"] or (cast[0]["name"] if cast else "YOU")).upper()
    groups = [[f"{studio} PRESENTS"], [f"\"{t['title'].upper()}\""], [f"STARRING {names[0]}"] + names[1:],
              ["WRITTEN BY CLAUDE"]]
    who = music_credit(t)
    if who:
        groups.append([f"MUSIC BY {who}"])
    groups.append([f"DIRECTED BY {director}"])
    return groups


def billing_lines(font, groups, size, max_w, max_lines=4):
    """The credits block as the fewest lines that fit, balanced so no credit splits ("CASTING BY / CLAUDE")
    and no name sits alone on a line."""
    atoms, seps = [], []
    for g in groups:
        for k, a in enumerate(g):
            if atoms:
                seps.append("   " if k else "     ")
            atoms.append(a)
    n = len(atoms)
    if not n:
        return []

    def text(i, j):
        s = atoms[i]
        for k in range(i + 1, j):
            s += seps[k - 1] + atoms[k]
        return s

    cache = {}

    def width(i, j):
        if (i, j) not in cache:
            cache[(i, j)] = ttf(font).width(text(i, j), size)
        return cache[(i, j)]

    inf = float("inf")
    most = min(max_lines, n)
    for lines in range(1, most + 1):
        best = [[inf] * (lines + 1) for _ in range(n + 1)]  # best[j][l]: the longest line, atoms[:j] on l lines
        cut = [[0] * (lines + 1) for _ in range(n + 1)]
        best[0][0] = 0
        for l in range(1, lines + 1):
            for j in range(l, n + 1):
                for i in range(l - 1, j):
                    if best[i][l - 1] < inf:
                        v = max(best[i][l - 1], width(i, j))
                        if v < best[j][l]:
                            best[j][l], cut[j][l] = v, i
        if best[n][lines] <= max_w or lines == most:
            res, j = [], n
            for l in range(lines, 0, -1):
                i = cut[j][l]
                res.append(text(i, j))
                j = i
            return res[::-1]
    return [text(0, n)]


def cmd_cut(args):
    movie, t, scenes, cast, total, G, warns = load_all(args)
    t["music_made"] = bool(music_file(movie, t))
    for w in warns:
        out("WARN", w)
    W, H = SIZES[t["format"]]
    base = min(W, H)
    fonts = style_fonts(movie, t, G)
    accent = col(t["accent"] or G["accent"])
    white = col(G.get("color", "#FFFFFF"))
    by = {c["id"]: c for c in cast}
    bars = t["bars"] and t["format"] == "16:9"
    barh = int((H - W / 2.39) / 2) if bars else 0
    work = fresh_work(movie)
    ink = Ink(work)
    segs, preview = [], []
    notes = (changed_since_made(movie, [s for s in scenes if s["type"] == "shot"]) + long_lines(movie, scenes)
             + stale_notes(movie, voice_changed(movie, scenes)))
    for i, s in enumerate(scenes):
        seg = work / f"s{i + 1:03d}.mp4"
        segs.append(seg.name)
        prev_card = i > 0 and scenes[i - 1]["type"] != "shot"
        next_card = i + 1 < len(scenes) and scenes[i + 1]["type"] != "shot"
        dur, frames = s["dur"], s["frames"]
        if s["type"] == "shot":
            over = []
            if bars:
                over += [f"drawbox=x=0:y=0:w=iw:h={barh}:color=black:t=fill",
                         f"drawbox=x=0:y=ih-{barh}:w=iw:h={barh}:color=black:t=fill"]
            if s["name_card"]:
                p = by[s["name_card"]]
                n1 = p["name"].upper()
                sub = card_sub(p).upper()
                s1 = fit(fonts["card"], [n1], W * 0.8, int(base * 0.068))
                s2 = fit(fonts["text"], [sub], W * 0.8, int(base * 0.036)) if sub else 0
                x = int(base * 0.07)
                y2 = H - barh - int(base * 0.085) - s2
                y1 = y2 - int(s1 * 1.08)
                a = "if(lt(t,0.3),0,if(lt(t,0.7),(t-0.3)/0.4,1))"
                over.append(ink.draw(n1, fonts["card"], s1, white, x, y1, alpha=a, shadow=3))
                if sub:
                    over.append(ink.draw(sub, fonts["text"], s2, accent, x + 2, y2, alpha=a, shadow=2))
            fades = []
            if prev_card:
                fades.append("fade=t=in:st=0:d=0.25")
            if next_card:
                fades.append(f"fade=t=out:st={max(0.0, dur - 0.3):.3f}:d=0.3")
            clip, still = shot_clip(movie, s), shot_still(movie, s)
            from_photo = not still and bool(s["photo"])
            still = still or (scene_photo(movie, s) if s["photo"] else None)
            cover = [f"scale={W}:{H}:force_original_aspect_ratio=increase", f"crop={W}:{H}", "setsar=1"]
            if clip:
                info = probe(clip)
                start = s["from"]
                if info["duration"] and start >= info["duration"] - 0.2:
                    notes.append(f"Scene {s['id']}: the clip is only {info['duration']:.1f} s, so it starts at 0.")
                    start = 0.0
                avail = (info["duration"] or dur) - start
                if info["height"] and abs(info["width"] / info["height"] - W / H) > 0.08:
                    notes.append(f"Scene {s['id']}: the clip is {info['width']}x{info['height']}, not {t['format']}, "
                                 "so it's cropped to fit.")
                vf = cover + [f"fps={FPS}"]
                first = shot_clip(movie, s, talk=False) if clip.stem.endswith("-talk") else None
                more = (probe(first)["duration"] or 0) - (start + avail) if first else 0
                if avail < dur - 0.02 and more > 0.1:
                    # the lip-sync stops after the last word: the rest of the shot comes from the first clip
                    vf2 = vf + ([f"tpad=stop_mode=clone:stop_duration={dur - avail - more + 0.5:.2f}"]
                                if avail + more < dur - 0.02 else [])
                    graph = (f"[0:v]{','.join(vf)}[a];[1:v]{','.join(vf2)}[b];[a][b]concat=n=2:v=1:a=0"
                             + "".join("," + f for f in over + fades) + "[v]")
                    run_ff(["-ss", f"{start:.3f}", "-t", f"{avail:.3f}", "-i", str(clip),
                            "-ss", f"{start + avail:.3f}", "-i", str(first), "-filter_complex", graph,
                            "-map", "[v]", "-an", "-frames:v", str(frames)] + ENC + [seg.name],
                           f"cut scene {s['id']}", cwd=work)
                else:
                    if avail < dur - 0.02:
                        vf.append(f"tpad=stop_mode=clone:stop_duration={dur - avail + 0.5:.2f}")
                        notes.append(f"Scene {s['id']}: the clip runs out {dur - avail:.1f} s early, so its last frame holds.")
                    run_ff(["-ss", f"{start:.3f}", "-i", str(clip), "-vf", ",".join(vf + over + fades), "-an",
                            "-frames:v", str(frames)] + ENC + [seg.name], f"cut scene {s['id']}", cwd=work)
            elif still:
                zoom = f"scale=w='trunc({W}*(1+0.06*t/{dur:.3f})/2)*2':h=-2:eval=frame"
                vf = cover + [zoom, f"crop={W}:{H}", "setsar=1"]
                run_ff(["-loop", "1", "-framerate", str(FPS), "-i", str(still), "-vf", ",".join(vf + over + fades),
                        "-frames:v", str(frames)] + ENC + [seg.name], f"cut scene {s['id']} from its picture", cwd=work)
                preview.append(f"{s['id']} (" + ("the photo" if from_photo else "its picture") + " for now)")
            else:
                sz = int(base * 0.04)
                lines = wrap(fonts["light"], s["action"], sz, W * 0.78)[:4]
                d = [ink.draw(f"SCENE {s['id']}  ·  NOT MADE YET", fonts["sans"], int(base * 0.026), col("#8A8A8A"),
                              "(w-text_w)/2", int(H * 0.32))]
                y = H * 0.42
                for ln in lines:
                    d.append(ink.draw(ln, fonts["light"], sz, col("#D8D8D8"), "(w-text_w)/2", int(y)))
                    y += sz * 1.35
                render_frames(work, seg, W, H, frames, draws=d + over, post=fades, bg="0x15171C")
                preview.append(str(s["id"]))
            continue
        fin = "fade=t=in:st=0:d=0.4"
        fout = f"fade=t=out:st={max(0.0, dur - 0.45):.3f}:d=0.45"
        if s["type"] == "logo":
            name = spaced(studio_name(t, cast).upper())
            s1 = fit(fonts["sans"], [name], W * 0.84, int(base * 0.042))
            s2 = int(base * 0.022)
            d = [ink.draw(name, fonts["sans"], s1, white, "(w-text_w)/2", int(H / 2 - s1 * 0.9)),
                 ink.draw(spaced("PRESENTS"), fonts["light"], s2, col("#BBBBBB"), "(w-text_w)/2", int(H / 2 + s1 * 0.6))]
            render_frames(work, seg, W, H, frames, draws=d, post=["fade=t=in:st=0:d=0.6",
                          f"fade=t=out:st={max(0.0, dur - 0.6):.3f}:d=0.6"])
        elif s["type"] == "card":
            txt = s["text"].upper()
            lines = [txt] if fit(fonts["card"], [txt], W * 0.86, base * 0.095) >= base * 0.06 else \
                wrap(fonts["card"], txt, base * 0.075, W * 0.86)
            s1 = fit(fonts["card"], lines, W * 0.86, int(base * 0.095))
            gap = s1 * 1.12
            top = H / 2 - (len(lines) * gap) / 2 - (base * 0.02 if s["sub"] else 0)
            d = [ink.draw(ln, fonts["card"], s1, white, "(w-text_w)/2", int(top + k * gap)) for k, ln in enumerate(lines)]
            if s["sub"]:
                s2 = fit(fonts["text"], [s["sub"].upper()], W * 0.8, int(base * 0.04))
                d.append(ink.draw(s["sub"].upper(), fonts["text"], s2, accent, "(w-text_w)/2",
                                  int(top + len(lines) * gap + base * 0.02)))
            render_frames(work, seg, W, H, frames, draws=d, post=[fin, fout])
        elif s["type"] == "title":
            title = (s["text"] or t["title"]).upper()
            lines, s1 = split_title(title, fonts["title"], W * 0.86, int(base * 0.17), 3 if H > W else 2)
            gap = s1 * 1.02
            tag = (s["sub"] or t["tagline"]).upper()
            s2 = fit(fonts["light"], [spaced(tag)], W * 0.86, int(base * 0.03)) if tag else 0
            block = len(lines) * gap + (s2 * 2.2 if tag else 0)
            top = H / 2 - block / 2
            d = [ink.draw(ln, fonts["title"], s1, white, "(w-text_w)/2", int(top + k * gap)) for k, ln in enumerate(lines)]
            if tag:
                d.append(ink.draw(spaced(tag), fonts["light"], s2, accent, "(w-text_w)/2", int(top + len(lines) * gap + s2 * 0.9)))
            zoom = [f"scale=w='trunc({W}*(1+0.045*t/{dur:.3f})/2)*2':h=-2:eval=frame", f"crop={W}:{H}"]
            render_frames(work, seg, W, H, frames, draws=d, post=zoom + ["fade=t=in:st=0:d=0.5",
                          f"fade=t=out:st={max(0.0, dur - 0.6):.3f}:d=0.6"])
        else:  # end
            title = (s["text"] or G["end"]).upper()
            lines, s1 = split_title(title, fonts["title"], W * 0.8, int(base * 0.12), 3 if H > W else 2)
            rel_txt = t["title"].upper()
            s2 = fit(fonts["card"], [rel_txt], W * 0.8, int(base * 0.06))
            tall = H > W
            bsize = int(base * (0.025 if tall else 0.019))
            bw = W * (0.88 if tall else 0.8)
            blines = billing_lines(fonts["narrow"], billing_groups(t, cast, G), bsize, bw, 5 if tall else 4)
            bsize = fit(fonts["narrow"], blines, bw, bsize)
            bh = int(len(blines) * bsize * 1.25 + 6)
            block = len(lines) * s1 * 1.02 + base * 0.03 + s2 + base * 0.07 + bh * 2.3
            y = max(H * 0.1, (H * 0.88 - block) / 2)  # the whole block in the middle, above MADE WITH AI
            d = []
            for ln in lines:
                d.append(ink.draw(ln, fonts["title"], s1, white, "(w-text_w)/2", int(y)))
                y += s1 * 1.02
            y += base * 0.03
            d.append(ink.draw(rel_txt, fonts["card"], s2, accent, "(w-text_w)/2", int(y)))
            y += s2 + base * 0.07
            bd = [ink.draw(ln, fonts["narrow"], bsize, col("#E6E6E6"), "(w-text_w)/2", int(3 + k * bsize * 1.25))
                  for k, ln in enumerate(blines)]
            made = spaced("MADE WITH AI")
            s3 = int(base * 0.02)
            d.append(ink.draw(made, fonts["light"], s3, col("#FFFFFF", 0.7), "(w-text_w)/2", int(H * 0.9)))
            render_frames(work, seg, W, H, frames, draws=d, blocks=[(W, bh, 2.3, bd, y)],
                          post=[fin, f"fade=t=out:st={max(0.0, dur - 0.6):.3f}:d=0.6"])
    (work / "list.txt").write_text("".join(f"file '{n}'\n" for n in segs), encoding="utf-8")
    run_ff(["-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "video.mp4"], "join the scenes", cwd=work)
    sound = mix_sound(movie, t, scenes, total, work)
    name = "film-preview.mp4" if preview else "film.mp4"
    dest = movie / name
    run_ff(["-i", str(work / "video.mp4"), "-i", str(work / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(dest)], "put it together")
    if not preview and (movie / "film-preview.mp4").exists():
        (movie / "film-preview.mp4").unlink()
    info = probe(dest)
    for n in notes + damaged_notes(movie):
        out("NOTE", n)
    drafts = [f.name for s in scenes for f in (
        line_file(movie, s) if s["type"] == "shot" and s["line"] and not talk_clip(movie, s) else None,
        vo_file(movie, s) if s["vo"] else None) if is_draft(f)]
    if drafts:
        out("NOTE", f"The voices are free Mac drafts for now ({', '.join(drafts)}): make the real ones (voices) "
            "before anyone else sees it.")
    out("SOUND", sound)
    if preview:
        out("PREVIEW", f"not made yet: scene {', '.join(preview)}. This is a moving storyboard to check the "
            "story and the timing. Make those clips, or take them out of film.json, and cut again: then it saves "
            "film.mp4.")
    out("FILM", f"{dest}  ({mmss(info['duration'])}, {info['width']}x{info['height']})")
    items = []
    for s in scenes:
        at = s["start"] + s["dur"] * (0.5 if s["type"] == "shot" else 0.6)
        items.append((f"{mmss(s['start'])} #{s['id']}", dest, min(at, max(0.0, info["duration"] - 0.05))))
    sheet = contact_sheet(movie, items, t["format"], movie / "film-frames.jpg", find_font("sans"))
    shutil.rmtree(work, ignore_errors=True)
    out("FRAMES", f"{sheet}  (a frame from every scene of the cut: look at it before you show it)")
    out("OPEN IT", dest.as_uri())


VOICE_LUFS, FX_LUFS, MUSIC_LUFS, MASTER_LUFS = -16.0, -21.0, -18.5, -14.0


def mix_sound(movie, t, scenes, total, work):
    """Every sound at the right level: each one is measured and set to a standard loudness first, the music
    drops under the voices, and the whole mix is brought to streaming loudness (-14 LUFS) without clipping."""
    events = []

    def clip_event(path, s, lvl, kind, what):
        info = probe(path)
        start = s["from"] if s["from"] < info["duration"] - 0.2 else 0.0
        events.append({"path": path, "at": s["start"], "vol": lvl, "kind": kind, "what": what,
                       "ss": start, "dur": min(s["dur"], max(0.1, info["duration"] - start))})

    for s in scenes:
        vo = vo_file(movie, s) if s["vo"] else None
        if vo:
            events.append(dict(voice_event(vo), at=s["start"] + s["vo_at"], what="vo"))
        if s["type"] != "shot":
            continue
        tc, clip = talk_clip(movie, s), shot_clip(movie, s, talk=False)
        line = line_file(movie, s) if s["line"] else None
        if tc and probe(tc)["audio"]:
            # the lip-synced clip carries the line; the first clip said it in another voice, so it stays out
            clip_event(tc, s, 1.0, "voice", "talk")
        elif line:
            events.append(dict(voice_event(line), at=s["start"] + s["line_at"], what="line"))
            if clip and probe(clip)["audio"] and s["sound"]:  # off, unless the shot asks for it
                clip_event(clip, s, s["sound"], "fx", "fx")
        elif clip and probe(clip)["audio"]:
            talks = bool(s["line"])
            lvl = s["sound"] if s["sound"] is not None else (1.0 if talks else t["scene_sound"])
            if lvl > 0:
                clip_event(clip, s, lvl, "voice" if talks else "fx", "clip-talk" if talks else "fx")
        sx = sfx_file(movie, s)
        if sx:
            events.append({"path": sx, "at": s["start"] + s["sfx_at"], "vol": 1.0, "kind": "fx", "what": "sfx",
                           "ss": 0.0, "dur": max(0.1, min(probe(sx)["duration"] or 1.0, s["dur"] - s["sfx_at"]))})
    music = music_file(movie, t)
    args, fc, voice, fx = [], [], [], []
    for k, e in enumerate(events):
        if "ss" in e:
            args += ["-ss", f"{e['ss']:.3f}", "-t", f"{e['dur']:.3f}"]
        args += ["-i", str(e["path"])]
        target = VOICE_LUFS if e["kind"] == "voice" else FX_LUFS
        gain = level_to(e["path"], target, e.get("ss"), e.get("dur")) + 20 * math.log10(e["vol"])
        ms = int(round(e["at"] * 1000))
        ch = f"[{k}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={gain:.2f}dB"
        if "ss" in e:
            ch += f",afade=t=in:d=0.04,afade=t=out:st={max(0.0, e['dur'] - 0.06):.3f}:d=0.06"
        ch += f",adelay={ms}|{ms}[e{k}]"
        fc.append(ch)
        (voice if e["kind"] == "voice" else fx).append(f"[e{k}]")

    def mixdown(labels, name):
        if len(labels) == 1:
            fc.append(f"{labels[0]}anull[{name}]")
        else:
            fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:dropout_transition=0[{name}]")

    def count(what, one, many):
        n = sum(1 for e in events if e["what"] == what)
        return [f"{n} {one if n == 1 else many}"] if n else []

    parts, desc = [], []
    desc += count("talk", "lip-synced line", "lip-synced lines")
    desc += count("line", "line in a character's voice", "lines in the characters' voices")
    desc += count("clip-talk", "line spoken in its clip", "lines spoken in their clips")
    desc += count("vo", "narration line", "narration lines")
    if voice:
        mixdown(voice, "vox0")
    if fx:
        mixdown(fx, "fx")
        n = sum(1 for e in events if e["what"] == "fx")
        if n:
            by_hand = any(s.get("sound") is not None for s in scenes if s["type"] == "shot")
            desc.append(f"{n} shot sound{'s' if n != 1 else ''} at {round(t['scene_sound'] * 100)}%"
                        + (" (some set per shot)" if by_hand else ""))
        desc += count("sfx", "added sound effect", "added sound effects")
    if music:
        mi = len(events)
        args += ["-i", str(music)]
        mlen = probe(music)["duration"] - t["music_from"]
        end = min(total, max(0.5, mlen))
        mgain = level_to(music, MUSIC_LUFS) + 20 * math.log10(max(t["music_volume"], 0.001))
        ch = (f"[{mi}:a]atrim=start={t['music_from']:.3f},asetpts=PTS-STARTPTS,"
              f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={mgain:.2f}dB")
        for s in scenes:
            if s["hush"]:
                ch += f",volume=enable='between(t,{s['start']:.3f},{s['start'] + s['dur']:.3f})':volume=0.08"
        ch += f",afade=t=in:d=0.3,afade=t=out:st={max(0.0, end - 2.5):.3f}:d=2.5,apad=whole_dur={total:.3f}[mus]"
        fc.append(ch)
        if voice:
            fc.append(f"[vox0]apad=whole_dur={total:.3f},asplit=2[vox][key]")
            fc.append("[mus][key]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=350:makeup=1[musd]")
            parts += ["[vox]", "[musd]"]
        else:
            parts.append("[mus]")
        desc.append(f"music ({music.name}" + (f" from {mmss_f(t['music_from'])}" if t["music_from"] else "")
                    + (f", at {round(t['music_volume'] * 100)}%" if abs(t["music_volume"] - 1) > 0.001 else "")
                    + (", lowered under the voices" if voice else "") + ")")
    elif voice:
        parts.append("[vox0]")
    if fx:
        parts.append("[fx]")
    if not parts:
        run_ff(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{total:.3f}", str(work / "sound.wav")],
               "make the silent sound track")
        return "none yet: no voices, music or shot sound, so the film is silent"
    mixdown(parts, "mix")
    fc.append(f"[mix]apad=whole_dur={total:.3f},atrim=0:{total:.3f}[aout]")
    raw = work / "sound-raw.wav"
    run_ff(args + ["-filter_complex", ";".join(fc), "-map", "[aout]", "-ac", "2", "-c:a", "pcm_f32le", str(raw)],
           "mix the sound")
    have = loudness(raw)
    gain = max(-20.0, min(20.0, MASTER_LUFS - have)) if have is not None else 0.0
    run_ff(["-i", str(raw), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.79:attack=4:release=60:level=0:latency=1",
            "-c:a", "pcm_s16le", str(work / "sound.wav")], "even out the volume")
    final = loudness(work / "sound.wav")
    return ", ".join(desc) + (f"; loudness {final:.1f} LUFS (streaming apps play at -14)" if final is not None else "")


# ---------------------------------------------------------------- commands: status

def cmd_status(args):
    movie = resolve_movie(args, must=False)
    if not movie:
        out("FILM", 'none yet. Start one: animator.py cartoon photo.jpg, or animator.py new "Your Title" --style 3d')
        out("FILMS", str(studio_home()))
        return
    cast = load_cast(movie)
    out("FOLDER", str(movie))
    if not (movie / "film.json").exists():
        out("NEXT", "write film.json")
        return
    t, scenes, errors, warns, total = load_film(movie, cast)
    if errors:
        out("FILM", f"film.json has {len(errors)} thing{'s' if len(errors) != 1 else ''} to fix: run script")
        return
    G = styles()[t["style"]]
    shots = [s for s in scenes if s["type"] == "shot"]
    made = sum(1 for s in shots if shot_clip(movie, s))
    stills = sum(1 for s in shots if shot_still(movie, s))
    acting = {p for s in shots for p in s["people"] if not s["photo"]}
    need = [c for c in cast if c["photos"] and c["id"] in acting]
    designed = sum(1 for c in need if char_design(movie, c))
    lines = [s for s in shots if s["line"] and s["speaker"]]
    voiced = sum(1 for s in lines if real_voice(line_file(movie, s)) or talk_clip(movie, s))
    vos = [s for s in scenes if s["vo"]]
    narrated = sum(1 for s in vos if real_voice(vo_file(movie, s)))
    out("FILM", f"{t['title']} ({G['name']}, {t['format']}, {mmss(total)}, {len(scenes)} scene{'s' if len(scenes) != 1 else ''})")
    out("CAST", ", ".join(f"{c['name']}" + (f" as {c['character']}" if c["character"] else "") for c in cast) or "nobody yet")
    if need:
        out("CHARACTERS", f"{designed} of {len(need)} made")
    out("PICTURES", f"{stills} of {len(shots)} made")
    out("CLIPS", f"{made} of {len(shots)} made")
    if lines:
        out("LINES", f"{voiced} of {len(lines)} in the characters' voices")
    if vos:
        out("NARRATION", f"{narrated} of {len(vos)} lines")
    out("MUSIC", music_file(movie, t).name if music_file(movie, t) else
        ("none (it's optional for a single shot)" if len(scenes) == 1 else "none yet"))
    for f in ("film.mp4", "film-preview.mp4", "cast.html", "storyboard.html"):
        if (movie / f).exists():
            out("MADE", f)
    if not scenes:
        nxt = "write the story in film.json, then run script"
    elif designed < len(need):
        nxt = "the characters (shots.json), then the pictures"
    elif stills < len([s for s in shots if not s["clip"]]):
        todo = [str(s["id"]) for s in shots if not shot_still(movie, s) and not shot_clip(movie, s)]
        nxt = f"the pictures for scene {', '.join(todo)}" if todo else "the clips"
    elif made < len(shots):
        todo = [str(s["id"]) for s in shots if not shot_clip(movie, s)]
        nxt = f"the clips for scene {', '.join(todo)}. cut makes a preview meanwhile"
    elif voiced < len(lines) or narrated < len(vos) or (len(shots) > 1 and not music_file(movie, t)):
        nxt = "the voices and the music"
    elif not (movie / "film.mp4").exists():
        nxt = "cut"
    else:
        nxt = "it's done. Show the people in it first"
    out("NEXT", nxt)


# ---------------------------------------------------------------- main

class Parser(argparse.ArgumentParser):
    def error(self, message):
        m = re.match(r"argument cmd: invalid choice: '([^']*)'", message)
        if m:
            message = (f'"{m.group(1)}" isn\'t a command. The commands: doctor, cartoon, new, styles, cast, script, '
                       "shots, check, voice, add, cut and status")
        message = message.replace("the following arguments are required:", "it needs:")
        print(f"STOP       {message}.")
        print(f"HELP       {self.prog} --help")
        sys.exit(2)


def main():
    ap = Parser(prog="animator.py", description="The Animation Studio tool.")
    ap.add_argument("--film", dest="film_top", help=argparse.SUPPRESS)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--film", dest="movie", help="the film folder (default: the one you're on)")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("doctor", parents=[common], help="what this computer has")
    p = sub.add_parser("cartoon", parents=[common], help="one photo, ready to become a cartoon scene")
    p.add_argument("photo")
    p.add_argument("--style", help="3d, 2d, anime, clay, comic, toon, storybook or paper (default: 3d)")
    p.add_argument("--title", help="what to call it (it names the folder)")
    p.add_argument("--who", help='the names of the people in it, left to right: "Maya, Leo"')
    p.add_argument("--action", help="what happens when it moves")
    p.add_argument("--seconds", type=float, help="how long the clip is (default 5)")
    p.add_argument("--format", help="the shape: 16:9, 9:16, 1:1, 4:3 or 3:4 (default: the photo's own)")
    p.add_argument("--as-is", action="store_true", help="it's already a cartoon or a drawing: use it as the scene")
    p.add_argument("--folder", help="make it here instead of the Animation Studio folder")
    p = sub.add_parser("new", parents=[common], help="a folder for a new short film")
    p.add_argument("title", nargs="+")
    p.add_argument("--style", help="3d, 2d, anime, clay, comic, toon, storybook or paper (default: 3d)")
    p.add_argument("--format", help='"16:9" for YouTube or a TV (the default), "9:16" for Reels, TikTok and Shorts, '
                   '"1:1", "4:3" or "3:4"')
    p.add_argument("--folder", help="make it here instead of the Animation Studio folder")
    p = sub.add_parser("styles", parents=[common], help="the animation styles")
    p.add_argument("name", nargs="?")
    sub.add_parser("cast", parents=[common], help="the cast sheet from cast.json")
    sub.add_parser("script", parents=[common], help="the film, shot by shot")
    sub.add_parser("shots", parents=[common], help="every character, picture, clip, line and song to make")
    sub.add_parser("check", parents=[common], help="what's made and what's missing")
    p = sub.add_parser("voice", parents=[common], help="the lines and the narration")
    p.add_argument("--say", action="store_true", help="free draft voices from the Mac, one for each character")
    p.add_argument("--voice", help="the narrator's Mac voice (say -v '?' lists them)")
    p.add_argument("--rate", type=int, help="how fast they talk, in words a minute")
    p.add_argument("--redo", action="store_true", help="replace lines you already have")
    p = sub.add_parser("add", parents=[common], help="bring in a file made in another app")
    p.add_argument("file", nargs="?", help="the file (default: the newest one in Downloads or on the Desktop)")
    for k, h in (("still", "the picture for scene N"), ("clip", "the clip for scene N"),
                 ("talk", "the lip-synced clip for scene N"), ("line", "the line spoken in scene N"),
                 ("vo", "the narration for scene N"), ("sfx", "a sound effect for scene N")):
        p.add_argument(f"--{k}", type=int, metavar="N", help=h)
    p.add_argument("--music", action="store_true", help="the music")
    p.add_argument("--character", metavar="NAME", help="someone's character design")
    sub.add_parser("cut", parents=[common], help="the film")
    sub.add_parser("status", parents=[common], help="the film you're on")
    args = ap.parse_args()
    if getattr(args, "movie", None) is None and args.film_top:
        args.movie = args.film_top  # --film before the command works too
    cmds = {"doctor": cmd_doctor, "cartoon": cmd_cartoon, "new": cmd_new, "styles": cmd_styles, "cast": cmd_cast,
            "script": cmd_script, "shots": cmd_shots, "check": cmd_check, "voice": cmd_voice, "add": cmd_add,
            "cut": cmd_cut, "status": cmd_status}
    if not args.cmd:
        ap.print_help()
        return
    cmds[args.cmd](args)


if __name__ == "__main__":
    main()
