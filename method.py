"""One scientific illustration described in points, with native editable objects."""
from base64 import b64encode
from dataclasses import dataclass
from io import BytesIO
from math import isfinite
from xml.etree import ElementTree as ET

from palette import TONES
from workflow import local, require


@dataclass
class Mark:
    kind: str
    box: tuple
    color: str
    text: str = ""
    size: float = 1
    bold: bool = False
    image: bytes = b""


def marks(parts, root):
    meaningful = False
    for part in parts:
        kind = part["type"]
        color = TONES[part.get("color", "ink")]
        if kind == "path":
            points = part["points"]
            require(len(points) >= 2, "A path needs at least two points")
            for start, end in zip(points, points[1:]):
                yield Mark("line", (*start, *end), color, size=part.get("weight", 1))
        elif kind == "points":
            radius = part.get("radius", 2)
            points = part["points"]
            meaningful |= len({(x, y) for x, y in points}) >= 3
            for x, y in points:
                yield Mark("dot", (x-radius, y-radius, 2*radius, 2*radius), color)
        elif kind == "matrix":
            rows, colors = part["rows"], part["colors"]
            x, y = part["at"]
            step = part["cell"]
            side = step - part.get("gap", 1)
            require(len(rows) >= 2 and len(rows[0]) >= 2 and all(len(row) == len(rows[0]) for row in rows),
                    "Use a rectangular matrix of at least 2 by 2")
            require(0 < side <= step, "Check matrix cell and gap")
            meaningful |= len({colors[c] for row in rows for c in row}) > 1
            for i, row in enumerate(rows):
                for j, symbol in enumerate(row):
                    yield Mark("cell", (x+j*step, y+i*step, side, side), TONES[colors[symbol]])
        elif kind == "text":
            x, y = part["at"]
            size = part.get("size", 9)
            width = part["width"]
            require(part["text"].strip() and "\n" not in part["text"], "Use one line per text mark")
            yield Mark("text", (x-width/2, y-size*0.8, width, size*1.6), color, part["text"],
                       size, part.get("bold", False))
        elif kind == "image":
            from PIL import Image, ImageOps

            with Image.open(local(root, part["path"])) as original:
                pixels = ImageOps.exif_transpose(original).convert("RGBA")
            width = part["width"]
            buf = BytesIO()
            pixels.save(buf, format="PNG")
            yield Mark("image", (*part["at"], width, width*pixels.height/pixels.width), color,
                       image=buf.getvalue())
            meaningful = True
        else:
            raise ValueError(f"Unknown method mark {kind}. Use text, image, path, points or matrix.")
    require(meaningful, "Illustrate the mechanism with an image, spatial samples or a nonuniform matrix")


def drawio(objects, width, height, path):
    doc = ET.Element("mxfile", host="app.diagrams.net")
    page = ET.SubElement(doc, "diagram", id="method", name="Method")
    model = ET.SubElement(page, "mxGraphModel", grid="0", pageWidth=str(width), pageHeight=str(height))
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")
    for i, obj in enumerate(objects, 2):
        cell = ET.SubElement(root, "mxCell", id=str(i), parent="1", value=obj.text)
        geo = ET.SubElement(cell, "mxGeometry", {"as": "geometry"})
        x, y, w, h = obj.box
        if obj.kind == "line":
            cell.set("edge", "1")
            cell.set("style", f"endArrow=none;startArrow=none;strokeColor={obj.color};strokeWidth={obj.size};")
            geo.set("relative", "1")
            ET.SubElement(geo, "mxPoint", {"as": "sourcePoint"}, x=str(x), y=str(y))
            ET.SubElement(geo, "mxPoint", {"as": "targetPoint"}, x=str(w), y=str(h))
            continue
        cell.set("vertex", "1")
        geo.attrib.update(x=str(x), y=str(y), width=str(w), height=str(h))
        if obj.kind == "text":
            style = ("text;html=0;align=center;verticalAlign=middle;spacing=0;fontFamily=Arial;"
                     f"fontSize={obj.size};fontColor={obj.color};fontStyle={int(obj.bold)};")
        elif obj.kind == "image":
            style = "shape=image;imageAspect=0;image=data:image/png," + b64encode(obj.image).decode() + ";"
        else:
            shape = "ellipse" if obj.kind == "dot" else "rectangle"
            style = f"shape={shape};fillColor={obj.color};strokeColor=none;"
        cell.set("style", style)
    ET.indent(doc)
    ET.ElementTree(doc).write(path, encoding="utf-8", xml_declaration=True)


def powerpoint(objects, width, height, path):
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.util import Pt
    except ImportError as error:
        raise ValueError("For PPTX install python-pptx>=1.0 or omit pptx for draw.io") from error

    deck = Presentation()
    deck.slide_width, deck.slide_height = Pt(width), Pt(height)
    shapes = deck.slides.add_slide(deck.slide_layouts[6]).shapes
    for obj in objects:
        box = [Pt(v) for v in obj.box]
        color = RGBColor.from_string(obj.color[1:])
        if obj.kind == "line":
            line = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *box).line
            line.color.rgb = color
            line.width = Pt(obj.size)
        elif obj.kind == "text":
            frame = shapes.add_textbox(*box).text_frame
            frame.margin_top = frame.margin_bottom = frame.margin_left = frame.margin_right = 0
            frame.word_wrap = False
            frame.auto_size = None
            frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = frame.paragraphs[0]
            para.alignment = PP_ALIGN.CENTER
            para.text = obj.text
            para.font.name = "Arial"
            para.font.size = Pt(obj.size)
            para.font.bold = obj.bold
            para.font.color.rgb = color
        elif obj.kind == "image":
            shapes.add_picture(BytesIO(obj.image), *box)
        else:
            kind = MSO_SHAPE.OVAL if obj.kind == "dot" else MSO_SHAPE.RECTANGLE
            shape = shapes.add_shape(kind, *box)
            shape.fill.solid()
            shape.fill.fore_color.rgb = color
            shape.line.fill.background()
            shape.shadow.inherit = False
    deck.save(path)


def render_method(spec, root, out):
    from matplotlib.backends.backend_agg import RendererAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Circle, Rectangle
    from PIL import Image

    width = 252 if spec["width"] == "single" else 516
    height = spec["height"]
    require(isfinite(height) and height > 0, "Supply a positive method height in points")
    objects = list(marks(spec["parts"], root))
    fig = Figure(figsize=(width/72, height/72))
    renderer = RendererAgg(width, int(height), 72)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0))
    ax.set_axis_off()
    for i, obj in enumerate(objects, 1):
        x, y, w, h = obj.box
        require(isfinite(obj.size) and obj.size > 0, "Use positive stroke and type sizes")
        if obj.kind == "line":
            ax.plot([x, w], [y, h], lw=obj.size, color=obj.color, solid_capstyle="round", zorder=i)
        else:
            require(w > 0 and h > 0, f"Invalid {obj.kind} dimensions")
            if obj.kind == "text":
                text = ax.text(x+w/2, y+h/2, obj.text, ha="center", va="center", fontsize=obj.size,
                               weight="bold" if obj.bold else "normal", fontfamily=spec.get("font", "DejaVu Sans"),
                               color=obj.color, parse_math=False, zorder=i)
                bounds = text.get_window_extent(renderer)
                require(bounds.width <= w, f"Increase text width or shorten '{obj.text}'")
            elif obj.kind == "image":
                ax.imshow(Image.open(BytesIO(obj.image)), extent=(x, x+w, y+h, y), zorder=i)
            else:
                patch = Circle((x+w/2, y+h/2), w/2) if obj.kind == "dot" else Rectangle((x, y), w, h)
                patch.set(facecolor=obj.color, edgecolor="none", zorder=i)
                ax.add_patch(patch)
            w, h = x+w, y+h
        require(0 <= x <= width and 0 <= w <= width and 0 <= y <= height and 0 <= h <= height,
                f"{obj.kind} outside the {width} by {height} canvas: {obj.box}")
    base = out / spec["name"]
    if spec.get("pptx"):
        powerpoint(objects, width, height, base.with_suffix(".pptx"))
    drawio(objects, width, height, base.with_suffix(".drawio"))
    fig.savefig(base.with_suffix(".pdf"), dpi=300)
    fig.savefig(base.with_suffix(".png"), dpi=300)
