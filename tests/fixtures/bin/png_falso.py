"""Grava um PNG cinza w x h válido (pequeno em bytes) para os falsos do poppler."""
import struct
import sys
import zlib


def png(w, h):
    def bloco(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
    c = zlib.compressobj(9)
    corpo = b"".join(c.compress(b"\x00" + b"\x80" * w) for _ in range(h)) + c.flush()
    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + bloco(b"IDAT", corpo) + bloco(b"IEND", b""))


if __name__ == "__main__":
    with open(sys.argv[3], "wb") as f:
        f.write(png(int(sys.argv[1]), int(sys.argv[2])))
