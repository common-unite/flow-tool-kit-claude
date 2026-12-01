#!/usr/bin/env python3
"""What a picture really is, and whether an SVG is only a drawing. Used wherever a picture enters a kit or leaves for an org.

An SVG is read by an XML parser that takes no entity and opens nothing outside the file, and only what is listed here may be in
it: the elements of a drawing, links to a part of the same drawing (#id), embedded PNG, JPEG, GIF or WebP pictures, and url(#id)
in styles. Anything else is refused with the reason, and the way on: a PNG of it. Standard library only.
"""
import base64
import binascii
import re
import xml.parsers.expat

MAX_BYTES, MAX_DEPTH = 10_000_000, 200
SVG, XLINK, XML = "http://www.w3.org/2000/svg", "http://www.w3.org/1999/xlink", "http://www.w3.org/XML/1998/namespace"
ELEMENTS = set("""svg g defs symbol use title desc metadata style path rect circle ellipse line polyline polygon text tspan textPath image
 linearGradient radialGradient meshgradient meshrow meshpatch stop clipPath mask pattern marker flowRoot flowRegion flowPara flowSpan filter
 feBlend feColorMatrix feComponentTransfer feComposite feConvolveMatrix feDiffuseLighting feDisplacementMap feDistantLight feDropShadow feFlood
 feFuncA feFuncB feFuncG feFuncR feGaussianBlur feMerge feMergeNode feMorphology feOffset fePointLight feSpecularLighting feSpotLight feTile
 feTurbulence""".split())
# What drawing programs keep for themselves beside the drawing; nothing shows or runs it
TOOLS = ("http://www.inkscape.org/namespaces/inkscape", "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd", "http://www.bohemiancoding.com/sketch/ns",
         "http://www.serif.com/", "http://www.figma.com/figma/ns")
NOTES = ("http://www.w3.org/1999/02/22-rdf-syntax-ns#", "http://purl.org/dc/", "http://creativecommons.org/ns#", "http://web.resource.org/cc/",
         "http://ns.adobe.com/", "adobe:ns:meta/", "http://c2pa.org/manifest", "http://www.inkscape.org/", "http://sodipodi.sourceforge.net/")  # inside <metadata> only
EMBEDDED = re.compile(r"data:image/(png|jpeg|jpg|gif|webp);base64,([A-Za-z0-9+/]+=*)", re.I)
OWN_PART = re.compile(r"#[^\s\"'<>()\\#:/]+")
NAMED_ENTITY = re.compile(r"&(?!(?:amp|lt|gt|quot|apos);)[^\s&;#<>\"']+;")
STARTS_SVG = re.compile(rb"<(?:[A-Za-z_][\w.-]*:)?svg[\s>/]")


class Refused(ValueError):
    pass


def content_kind(data):
    """The extension the bytes themselves say: .png, .jpg, .gif, .webp, .svg, or None for anything else."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    head = data.removeprefix(b"\xef\xbb\xbf").lstrip()
    return ".svg" if head[:1] == b"<" and STARTS_SVG.search(data) else None


def _bare(text):
    """Without the control characters and spaces a browser skips inside an address."""
    return "".join(c for c in text if c > " ")


def _link(value):
    bare = _bare(value)
    if OWN_PART.fullmatch(bare):
        return
    picture = EMBEDDED.fullmatch(bare)
    if not picture:
        raise Refused(f"a link to {bare[:60] or 'nothing'!r}")
    try:
        kind = content_kind(base64.b64decode(picture.group(2), validate=True))
    except (binascii.Error, ValueError):
        kind = None
    if kind not in (".png", ".jpg", ".gif", ".webp"):
        raise Refused("an embedded picture that is not one")


def _css(text, whole=True):
    """A style, read as a browser does: without comments, with escapes undone. whole: a style, not any other attribute."""
    def undone(css):
        return re.sub(r"\\(?:([0-9A-Fa-f]{1,6})\s?|(.))", lambda m: (chr(int(m.group(1), 16)) if 0 < int(m.group(1), 16) < 0x110000 else "") if m.group(1) else m.group(2),
                      css, flags=re.S)
    # Both with its comments and without: what looks like a comment can be two strings, and a word can have a comment beside it
    for form in (undone(text), undone(re.sub(r"/\*.*?(?:\*/|\Z)", "", text, flags=re.S))):
        low = _bare(form).lower()
        for start in (m.end() for m in re.finditer(r"url\(", low)):
            if not re.match(r"([\"']?)#[^\s\"'<>()\\#:/]+\1\)", low[start:]):
                raise Refused("a style that points outside the drawing")
        if whole:
            word = next((w for w in ("@import", "image-set(", "src(", "image(", "expression(", "-moz-binding", "behavior:", "javascript:") if w in low), None)
            if word:
                raise Refused(f"a style with {word.rstrip('(:')}")


def svg_problem(data):
    """Why this SVG is not only a drawing, in plain words; None when it is."""
    path, styles, seen = [], [], []

    def start(name, attributes):
        space, _, local = name.rpartition(" ")
        if "style" in path:
            raise Refused("an element inside a style")  # a browser takes only the style's own text, around it
        if not path and (local != "svg" or space not in (SVG, "")):
            raise Refused("something that is not a drawing")
        if len(path) >= MAX_DEPTH:
            raise Refused("too many levels")
        if space in (SVG, ""):
            if local not in ELEMENTS:
                raise Refused(f"<{local[:40]}>")
        elif not space.startswith(TOOLS) and not ("metadata" in path and space.startswith(NOTES)):
            raise Refused(f"<{local[:40]}> of another kind ({space[:60]})")
        path.append(local if space in (SVG, "") else "")
        if path[-1] == "style":
            styles.append("")
        for key, value in attributes.items():
            where, _, word = key.rpartition(" ")
            low = word.lower()
            if low.startswith("on"):
                raise Refused(f"an event ({word[:40]})")
            if low == "base" and where == XML:
                raise Refused("a base address")
            if low in ("href", "src"):
                _link(value)
            else:
                _css(value, low == "style")
        seen.append(local)

    def end(_):
        if path.pop() == "style":
            _css(styles.pop())

    def text(value):
        if styles:
            styles[-1] += value

    def doctype(_name, _system, _public, subset):
        if subset:
            raise Refused("a document type with its own definitions")

    def declaration(version, encoding, _standalone):
        if version != "1.0":
            raise Refused(f"another XML version ({version[:10]})")
        if encoding and encoding.lower() not in ("utf-8", "utf8", "us-ascii"):
            raise Refused(f"another encoding than UTF-8 ({encoding[:30]})")

    def instruction(target, _):
        if target.lower() != "xpacket":
            raise Refused(f"an instruction ({target[:30]})")

    def entity(*_):
        raise Refused("an entity")

    if len(data) > MAX_BYTES:
        return f"it is too large ({len(data)} bytes; at most {MAX_BYTES})"
    try:
        words = data.decode("utf-8")
    except UnicodeDecodeError:
        words = "\0"
    if "\0" in words:  # UTF-16 without its mark is valid UTF-8 full of NULs, and the parser would read it as UTF-16
        return "its text is not UTF-8, so it can't be read"
    if NAMED_ENTITY.search(words):  # also in an attribute, where a parser may drop it without a word
        return "it holds an entity"
    parser = xml.parsers.expat.ParserCreate("UTF-8", " ")
    parser.SetParamEntityParsing(xml.parsers.expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.buffer_text = True
    parser.StartElementHandler, parser.EndElementHandler, parser.CharacterDataHandler = start, end, text
    parser.StartDoctypeDeclHandler, parser.XmlDeclHandler, parser.ProcessingInstructionHandler = doctype, declaration, instruction
    parser.EntityDeclHandler = parser.SkippedEntityHandler = parser.ExternalEntityRefHandler = entity
    try:
        parser.Parse(data, True)
    except Refused as found:
        return f"it holds {found}"
    except (xml.parsers.expat.ExpatError, ValueError) as error:
        return f"it is not well formed ({str(error)[:80]})"
    return None


def problem(data, suffix=None):
    """Why these bytes are not a picture that can be used, in plain words with the way on; None when they are. suffix: the file's own."""
    kind = content_kind(data)
    if kind is None:
        return "this is not a PNG, JPG, GIF, WebP or SVG picture. Send a PNG of it"
    if suffix is not None and kind != {".jpeg": ".jpg"}.get(suffix.lower(), suffix.lower()):
        return f"the file is named {suffix} and is a {kind[1:].upper()}. Send a PNG of it"
    why = svg_problem(data) if kind == ".svg" else None
    return f"this SVG is not used, because {why}. Send a PNG of it, or export it again as a plain SVG" if why else None
