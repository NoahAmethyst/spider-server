"""Zhihu web zse-v4 form encoding, implemented for protocol interoperability.

Protocol reference: zly2006/zhihu-plus-plus, rs-zse-sign/src/lib.rs
at 4495384a99630625a38beb63f4207f3afb571c85. Constants are protocol tables;
regression vectors were cross-checked with the independent Rust implementation.
"""

import struct
from urllib.parse import quote

ZK = (1170614578, 1024848638, 1413669199, 3951632832, 3528873006, 2921909214, 4151847688, 3997739139, 1933479194, 3323781115, 3888513386, 460404854, 3747539722, 2403641034, 2615871395, 2119585428, 2265697227, 2035090028, 2773447226, 4289380121, 4217216195, 2200601443, 3051914490, 1579901135, 1321810770, 456816404, 2903323407, 4065664991, 330002838, 3506006750, 363569021, 2347096187)

ZB = (20, 223, 245, 7, 248, 2, 194, 209, 87, 6, 227, 253, 240, 128, 222, 91, 237, 9, 125, 157, 230, 93, 252, 205, 90, 79, 144, 199, 159, 197, 186, 167, 39, 37, 156, 198, 38, 42, 43, 168, 217, 153, 15, 103, 80, 189, 71, 191, 97, 84, 247, 95, 36, 69, 14, 35, 12, 171, 28, 114, 178, 148, 86, 182, 32, 83, 158, 109, 22, 255, 94, 238, 151, 85, 77, 124, 254, 18, 4, 26, 123, 176, 232, 193, 131, 172, 143, 142, 150, 30, 10, 146, 162, 62, 224, 218, 196, 229, 1, 192, 213, 27, 110, 56, 231, 180, 138, 107, 242, 187, 54, 120, 19, 44, 117, 228, 215, 203, 53, 239, 251, 127, 81, 11, 133, 96, 204, 132, 41, 115, 73, 55, 249, 147, 102, 48, 122, 145, 106, 118, 74, 190, 29, 16, 174, 5, 177, 129, 63, 113, 99, 31, 161, 76, 246, 34, 211, 13, 60, 68, 207, 160, 65, 111, 82, 165, 67, 169, 225, 57, 112, 244, 155, 51, 236, 200, 233, 58, 61, 47, 100, 137, 185, 64, 17, 70, 234, 163, 219, 108, 170, 166, 59, 149, 52, 105, 24, 212, 78, 173, 45, 0, 116, 226, 119, 136, 206, 135, 175, 195, 25, 92, 121, 208, 126, 139, 3, 75, 141, 21, 130, 98, 241, 40, 154, 66, 184, 49, 181, 46, 243, 88, 101, 183, 8, 23, 72, 188, 104, 179, 210, 134, 250, 201, 164, 89, 216, 202, 220, 50, 221, 152, 140, 33, 235, 214)

ALPHABET = '6fpLRqJO8M/c3jnYxFkUVC4ZIG12SiH=5v0mXDazWBTsuw7QetbKdoPyAl+hN9rgE'


def block(data):
    words = list(struct.unpack('>4I', data))
    for i in range(32):
        x = words[i + 1] ^ words[i + 2] ^ words[i + 3] ^ ZK[i]
        x = int.from_bytes(bytes(ZB[b] for b in x.to_bytes(4, 'big')), 'big')
        y = x
        for n in (2, 10, 18, 24):
            y ^= ((x << n) | (x >> (32 - n))) & 0xffffffff
        words.append(words[i] ^ y)
    return struct.pack('>4I', *words[-4:][::-1])


def encrypt(form):
    plain = b'\x0c\x00' + quote(form, safe="-_.!~*'()").encode()
    pad = 16 - len(plain) % 16
    plain += bytes([pad]) * pad
    prev = bytes(b ^ k ^ 42 for b, k in zip(plain[:16], b'059053f7d15e01d7'))
    prev = block(prev)
    out = prev
    for i in range(16, len(plain), 16):
        prev = block(bytes(a ^ b for a, b in zip(plain[i:i+16], prev)))
        out += prev
    out += b'\x00' * ((-len(out)) % 3)
    result = ''
    counter = 0
    for p in range(len(out)-1, -1, -3):
        v = 0
        for j in range(3):
            v |= (out[p-j] ^ ((58 >> (8 * (counter % 4))) & 255)) << (8*j)
            counter += 1
        result += ''.join(ALPHABET[(v >> n) & 63] for n in (0, 6, 12, 18))
    return result


