"""Two small pixel scenes for the same display path as video."""

WIDTH, HEIGHT = 480, 300


def write_demos(directory):
    def backdrop():
        return bytearray(b"".join(bytes((19 + y // 16, 24 + y // 12, 39 + y // 6)) * WIDTH
                                  for y in range(HEIGHT)))

    def rect(x, y, width, height, color):
        row = bytes.fromhex(color) * width
        for line in range(y, y + height):
            start = (line * WIDTH + x) * 3
            pixels[start:start + len(row)] = row

    def window(x, y, width, height):
        rect(x + 6, y + 8, width, height, "151427")
        rect(x, y, width, height, "272c44")
        rect(x, y, width, 16, "414661")
        for index, color in enumerate(("f595a1", "f5cd91", "88d8ba")):
            rect(x + 7 + index * 10, y + 6, 5, 5, color)

    pixels = backdrop()
    window(27, 39, 209, 164)
    for index, width in enumerate((83, 103, 58, 90, 72, 96)):
        y = 67 + index * 19
        if index == 2:
            rect(32, y - 4, 198, 13, "414d6b")
        rect(40, y, 7, 6, "88d8ba")
        rect(54, y, width, 4, "a9bace")
    window(188, 111, 259, 127)
    for index, (width, color) in enumerate(((143, "88d8ba"), (85, "a9bace"), (173, "b8a2ed"), (46, "88d8ba"))):
        y = 141 + index * 18
        rect(201, y, 6, 5, "f5cd91")
        rect(213, y, width, 4, color)
    rect(175, 261, 130, 23, "292e48")
    for index, color in enumerate(("88d8ba", "a6caff", "b8a2ed", "f595a1", "f5cd91")):
        rect(185 + index * 25, 267, 12, 11, color)

    header = f"P6\n{WIDTH} {HEIGHT}\n255\n".encode()
    desktop = directory / "Shaddai desktop.ppm"
    desktop.write_bytes(header + pixels)
    pixels = backdrop()
    for index, hue in enumerate(((255, 107, 124), (255, 193, 117), (97, 223, 171), (99, 186, 255), (188, 142, 255))):
        for step in range(12):
            level = (step + 1) / 12
            color = bytes(round(value * level) for value in hue).hex()
            rect(30 + step * 35, 31 + index * 49, 29, 41, color)
    colors = directory / "Shaddai color ramps.ppm"
    colors.write_bytes(header + pixels)
    return desktop, colors
