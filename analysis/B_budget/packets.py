"""Experimental request and feedback payloads. No PHY delivery model."""

import struct

import numpy as np
from control import ACTIONS


def request(seq, action):
    d, rb, ms, off, bits = ACTIONS[action]
    assert bits and off >= 8 and off + ms <= 16
    # Sequence, relative start slot, slot count, RB, DM-RS, quantizer, basis order.
    return struct.pack("!H6B", seq, off * 2, ms * 2, rb, d, bits, 4)


def reply(obs, bits):
    # Flatten the complex coefficients interleaving real and imaginary parts.
    xy = np.stack([obs.real, obs.imag], axis=-1).ravel()
    step = np.float32(np.max(abs(xy)) / (2 ** (bits - 1) - 1))
    assert len(xy) == 512 and step > 0
    q = np.rint(xy / float(step)).astype(np.int32)
    packed = np.packbits(((q[:, None] >> np.arange(bits - 1, -1, -1)) & 1).astype("uint8"))
    return struct.pack("!f", step) + packed.tobytes()


def decode(p, bits):
    scale = struct.unpack("!f", p[:4])[0]
    data = np.unpackbits(np.frombuffer(p[4:], dtype="uint8")).reshape(-1, bits)
    q = data @ (1 << np.arange(bits - 1, -1, -1))
    q = np.where(q >= 1 << (bits - 1), q - (1 << bits), q)
    return (q[::2] + 1j * q[1::2]) * scale
