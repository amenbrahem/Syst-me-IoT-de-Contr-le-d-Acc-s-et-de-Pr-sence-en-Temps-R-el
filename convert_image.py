from PIL import Image
import sys

def rgb_to_565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)

img = Image.open(sys.argv[1]).convert("RGB").resize((128, 80))
name = sys.argv[2]
w, h = img.size
pixels = list(img.getdata())

# Check if image is mostly white (the problem)
white_pixels = sum(1 for r,g,b in pixels if r>240 and g>240 and b>240)
total = len(pixels)
print(f"White pixels: {white_pixels}/{total} ({100*white_pixels//total}%)")
if white_pixels/total > 0.9:
    print("WARNING: Image is 90%+ white — use a logo with dark colors or non-white background!")

output = []
output.append(f"#define {name}_W {w}")
output.append(f"#define {name}_H {h}")
output.append(f"const uint16_t {name}[] PROGMEM = {{")
line = ""
for i, (r,g,b) in enumerate(pixels):
    end = "," if i < len(pixels)-1 else ""
    line += f"  0x{rgb_to_565(r,g,b):04X}{end}"
    if (i+1) % 16 == 0:
        output.append(line)
        line = ""
output.append("\n};")

with open("output.txt", "w") as f:
    f.write("\n".join(output))
print("Done! Check output.txt")