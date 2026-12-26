"""Draw the two-tone mountain and speech mark at native icon resolutions."""

from PIL import Image, ImageDraw
from pathlib import Path
import sys

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
i = Image.new("RGBA", (1024, 1024))
d = ImageDraw.Draw(i)
d.rounded_rectangle((30, 30, 993, 993), radius=232, fill="#0D6058")
d.ellipse((637, 190, 777, 330), fill="#F4B374")
# The mountain crest and voice both use the same five strokes.
for x, y, b in [
    (230, 501, 589),
    (371, 343, 691),
    (512, 221, 796),
    (653, 449, 699),
    (794, 536, 593),
]:
    d.rounded_rectangle((x - 47, y, x + 47, b), radius=47, fill="#F3F6E7")
i.save(out / "Xiangyin.png")
i.save(out / "Xiangyin.ico", sizes=[(k, k) for k in [16, 24, 32, 48, 64, 128, 256]])
i.save(out / "Xiangyin.icns", format="ICNS")
