"""Shared Okabe–Ito series colors and neutral annotation tones."""
INK = "#192E40"
COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", INK)
TONES = dict(zip(("blue", "orange", "green", "purple", "gold", "sky", "ink"), COLORS))
TONES.update(muted="#536B7D", light="#B6C8D4", pale="#E4EDF2", paper="#FFFFFF")


def tint(color, amount):
    channels = (int(color[i:i+2], 16) for i in (1, 3, 5))
    return "".join(f"{round(255 - (255 - c) * amount):02X}" for c in channels)
