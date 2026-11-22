"""Build public/sound/trumpet.sf3: the trumpet Brassy plays, plus the metronome click.

Trumpet: the sustained, loud ("v3") B-flat trumpet recordings from the Versilian Community Sample Library
(VSCO 2 CE, CC0), one recording per few semitones. Each note keeps its real attack; the steady part is evened out
and looped so notes can be held as long as the music says. Samples are stored as Ogg Vorbis (SF3), which alphaTab
decodes itself.

Metronome: alphaTab clicks with percussion key 33 (bank 128, preset 0), copied from the Sonivox SoundFont that
ships with alphaTab (Apache-2.0).

Usage (from the repo root; needs numpy, soundfile and ffmpeg with libvorbis):
    ~/.venv/bin/python scripts/soundfont/build_trumpet.py [--vsco DIR]
Without --vsco, the recordings are downloaded (pinned commit) into a temporary directory.
"""
import argparse, math, os, struct, subprocess, sys, tempfile, urllib.parse, urllib.request
import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'public', 'sound', 'trumpet.sf3')
SONIVOX = os.path.join(ROOT, 'node_modules', '@coderline', 'alphatab', 'dist', 'soundfont', 'sonivox.sf2')
VSCO_COMMIT = '440300901dfe9275fd84e0b7763af1f8443ae62e'
VSCO_URL = f'https://raw.githubusercontent.com/sgossner/VSCO-2-CE/{VSCO_COMMIT}/Brass/Trumpet/sus/'
# VSCO names notes an octave lower than scientific pitch: its "C3" is middle C (MIDI 60). Values are MIDI roots.
NOTES = [('F2', 53), ('A2', 57), ('C3', 60), ('D#3', 63), ('G3', 67), ('A#3', 70), ('D4', 74), ('F4', 77),
         ('A4', 81), ('C5', 84)]
LAYER = 'v3'
SR = 44100
METRONOME_KEY = 33
VORBIS_QUALITY = '6'


def vsco_file(name):
    return f'Sum_SHTrumpet_sus_{name}_{LAYER}_rr1.wav'


def download(dest):
    for name, _ in NOTES:
        path = os.path.join(dest, vsco_file(name))
        if not os.path.exists(path):
            print('download', vsco_file(name))
            urllib.request.urlretrieve(VSCO_URL + urllib.parse.quote(vsco_file(name)), path)


def f0(x):
    """Fundamental frequency of a steady stretch, by autocorrelation (first strong peak, so no octave errors)."""
    x = x - x.mean(); n = len(x)
    spec = np.fft.rfft(x, 2 * n); ac = np.fft.irfft(spec * np.conj(spec))[:n]; ac /= ac[0]
    lo, hi = int(SR / 1200), int(SR / 70); seg = ac[lo:hi]
    i = int(np.argmax(seg > 0.85 * seg.max()))
    while i + 1 < len(seg) and seg[i + 1] > seg[i]: i += 1
    a, b, c = ac[lo + i - 1], ac[lo + i], ac[lo + i + 1]
    return SR / (lo + i + 0.5 * (a - c) / (a - 2 * b + c))


def prepare(path, root):
    x, sr = sf.read(path)
    if sr != SR: sys.exit(f'{path}: expected {SR} Hz, got {sr}')
    x = x.mean(1) if x.ndim == 2 else x
    env = np.abs(x); start = max(0, int(np.argmax(env > env.max() * 0.05)) - int(0.003 * SR))
    x = x[start:]
    hz = f0(x[int(0.45 * SR):int(1.0 * SR)]); period = SR / hz
    cents = 1200 * math.log2(hz / (440 * 2 ** ((root - 69) / 12)))

    # Loop: a whole number of periods (0.25-0.5 s) starting 0.4-1.2 s in, chosen where the waveform and the level
    # one loop later match best, so the seam neither clicks nor pumps.
    w = int(2 * period); lw = int(0.05 * SR)
    def cost(s, length):
        a = x[s - w:s + w]; b = x[s + length - w:s + length + w]
        level = np.sqrt(np.mean(x[s:s + lw] ** 2)) / np.sqrt(np.mean(x[s + length - lw:s + length] ** 2))
        return np.sum((a - b) ** 2) / (np.sum(a ** 2) + 1e-12) + (level - 1) ** 2
    best = None
    for k in range(int(0.25 * SR / period), int(0.5 * SR / period) + 1):
        length = int(round(k * period))
        for s in range(int(0.4 * SR), int(1.2 * SR), 11):
            c = cost(s, length)
            if best is None or c < best[0]: best = (c, s, length)
    _, ls, length = best
    match, ls, length = min((cost(s, length), s, length) for s in range(ls - 11, ls + 12))
    le = ls + length

    # Steady the sustain: divide out slow level changes from just before the loop on, so a short loop doesn't turn
    # the player's natural swell into a pulse. The attack stays as recorded.
    W = int(0.04 * SR); win = np.hanning(W); win /= win.sum()
    env = np.sqrt(np.convolve(x ** 2, win, 'same')) + 1e-6
    gain = np.clip(np.median(env[ls:le]) / env, 0.5, 2.0)
    fade = min(int(0.08 * SR), length // 2)
    r0, r1 = max(0, ls - fade - int(0.25 * SR)), ls - fade
    ramp = np.zeros(len(x)); ramp[r0:r1] = np.linspace(0, 1, r1 - r0); ramp[r1:] = 1
    x = x * (1 + ramp * (gain - 1))

    # Equal-power crossfade of the loop's end into the audio just before its start; the samples after the loop end
    # repeat the loop start (the synth reads a little past the end while interpolating).
    y = x[:le + 64].copy()
    t = np.linspace(0, 1, fade)
    y[le - fade:le] = x[le - fade:le] * np.cos(t * np.pi / 2) + x[ls - fade:ls] * np.sin(t * np.pi / 2)
    y[le:le + 64] = x[ls:ls + 64]
    rms = np.sqrt(np.mean(x[ls:le] ** 2))
    print(f'{os.path.basename(path)}: {hz:.1f} Hz ({cents:+.1f} cents), loop {ls / SR:.3f}-{le / SR:.3f} s, '
          f'match {match:.4f}')
    return dict(root=root, data=y / rms, ls=ls, le=le, cents=cents)


def vorbis(samples):
    pcm = np.clip(np.round(samples * 32767), -32768, 32767).astype('<i2').tobytes()
    out = subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', str(SR), '-ac', '1', '-i', 'pipe:0',
                          '-c:a', 'libvorbis', '-q:a', VORBIS_QUALITY, '-f', 'ogg', 'pipe:1'],
                         input=pcm, capture_output=True, check=True)
    return out.stdout


# ---------- minimal SoundFont reading (for the metronome click) ----------
def riff_chunks(d, off, end):
    while off + 8 <= end:
        cid = d[off:off + 4]; size = struct.unpack('<I', d[off + 4:off + 8])[0]
        yield cid, off + 8, size
        off += 8 + size + (size & 1)


def read_sf2(path):
    d = open(path, 'rb').read(); parts = {}
    for cid, o, size in riff_chunks(d, 12, len(d)):
        if cid == b'LIST':
            for c2, o2, s2 in riff_chunks(d, o + 4, o + size): parts[c2] = d[o2:o2 + s2]
    rec = lambda name, width: [parts[name][i:i + width] for i in range(0, len(parts[name]), width)]
    return dict(smpl=parts[b'smpl'], phdr=rec(b'phdr', 38), pbag=rec(b'pbag', 4), pgen=rec(b'pgen', 4),
                inst=rec(b'inst', 22), ibag=rec(b'ibag', 4), igen=rec(b'igen', 4), shdr=rec(b'shdr', 46))


def zones(hdr, i, off, bags, gens):
    b0 = struct.unpack('<H', hdr[i][off:off + 2])[0]; b1 = struct.unpack('<H', hdr[i + 1][off:off + 2])[0]
    out = []
    for b in range(b0, b1):
        g0 = struct.unpack('<H', bags[b][:2])[0]; g1 = struct.unpack('<H', bags[b + 1][:2])[0]
        out.append([struct.unpack('<HH', gens[g]) for g in range(g0, g1)])
    return out


def metronome_click(sf2):
    """The instrument zones of the standard drum kit that play METRONOME_KEY, with their sample data."""
    pi = next(i for i, r in enumerate(sf2['phdr'][:-1]) if struct.unpack('<HH', r[20:24]) == (0, 128))
    found = []
    for pz in zones(sf2['phdr'], pi, 24, sf2['pbag'], sf2['pgen']):
        pz = dict(pz)
        lo, hi = (pz[43] & 0xFF, pz[43] >> 8) if 43 in pz else (0, 127)
        if 41 not in pz or not lo <= METRONOME_KEY <= hi: continue
        izs = zones(sf2['inst'], pz[41], 20, sf2['ibag'], sf2['igen'])
        glob = [g for g in izs[0] if g[0] != 43] if izs and all(op != 53 for op, _ in izs[0]) else []
        for iz in izs:
            gd = dict(iz)
            if 53 not in gd: continue
            lo, hi = (gd[43] & 0xFF, gd[43] >> 8) if 43 in gd else (0, 127)
            if not lo <= METRONOME_KEY <= hi: continue
            r = sf2['shdr'][gd[53]]
            st, en, ls, le, rate = struct.unpack('<5I', r[20:40])
            gens = glob + [g for g in iz if g[0] not in (43, 53)]
            found.append(dict(gens=gens, pcm=sf2['smpl'][st * 2:en * 2], ls=ls - st, le=le - st, rate=rate,
                              root=r[40], corr=r[41], name=r[:20]))
    if not found: sys.exit('no metronome click found in the Sonivox drum kit')
    return found


# ---------- SoundFont writing ----------
def u16(v): return struct.pack('<H', v & 0xFFFF)
def gen(op, v): return u16(op) + u16(v)
def name20(s): return (s.encode() if isinstance(s, str) else s.rstrip(b'\0'))[:19].ljust(20, b'\0')


def chunk(cid, data):
    if len(data) % 2: data += b'\0'  # alphaTab's RIFF reader ignores pad bytes, so keep every chunk even-sized
    return cid + struct.pack('<I', len(data)) + data


def write_sf(notes, clicks):
    smpl = bytearray(); shdr = []
    def add_vorbis(name, data, ls, le, root, corr):
        ogg = vorbis(data); start = len(smpl); smpl.extend(ogg)
        # SF3: start/end are byte offsets of the Ogg stream; loop points are sample frames from its start.
        shdr.append(name20(name) + struct.pack('<5I', start, start + len(ogg), ls, le, SR)
                    + bytes([root, corr & 0xFF]) + u16(0) + u16(1 | 0x10))
        return len(shdr) - 1
    def add_pcm(name, pcm, ls, le, rate, root, corr):
        if len(smpl) % 2: smpl.append(0)
        base = len(smpl) // 2; frames = len(pcm) // 2; smpl.extend(pcm); smpl.extend(b'\0' * 92)
        shdr.append(name20(name) + struct.pack('<5I', base, base + frames, base + ls, base + le, rate)
                    + bytes([root, corr]) + u16(0) + u16(1))
        return len(shdr) - 1

    # One shared gain: every note has the same steady level; the loudest peak sits at -1 dBFS.
    g = 10 ** (-1 / 20) / max(np.abs(n['data']).max() for n in notes)
    inst, ibag, igen = [], [], []
    def begin_instrument(name): inst.append(name20(name) + u16(len(ibag)))
    def zone(gens):
        ibag.append(u16(len(igen)) + u16(0)); igen.extend(gen(op, v) for op, v in gens)

    begin_instrument('Trumpet VSCO')
    zone([(36, int(round(1200 * math.log2(0.12)))) , (54, 1)])  # global: release 0.12 s, loop continuously
    roots = [n['root'] for n in notes]
    for i, n in enumerate(notes):
        lo = 0 if i == 0 else (roots[i - 1] + roots[i]) // 2 + 1
        hi = 127 if i == len(notes) - 1 else (roots[i] + roots[i + 1]) // 2
        sid = add_vorbis(f'Trumpet {n["root"]}', n['data'] * g, n['ls'], n['le'], n['root'], int(round(-n['cents'])))
        zone([(43, lo | hi << 8), (53, sid)])

    begin_instrument('Metronome')
    for c in clicks:
        sid = add_pcm(c['name'], c['pcm'], c['ls'], c['le'], c['rate'], c['root'], c['corr'])
        zone([(43, METRONOME_KEY | METRONOME_KEY << 8)] + c['gens'] + [(53, sid)])

    inst.append(name20('EOI') + u16(len(ibag))); ibag.append(u16(len(igen)) + u16(0)); igen.append(b'\0' * 4)
    shdr.append(name20('EOS') + b'\0' * 26)
    phdr = [name20('Trumpet') + u16(56) + u16(0) + u16(0) + b'\0' * 12,
            name20('Metronome') + u16(0) + u16(128) + u16(1) + b'\0' * 12,
            name20('EOP') + u16(0) + u16(0) + u16(2) + b'\0' * 12]
    pbag = [u16(0) + u16(0), u16(1) + u16(0), u16(2) + u16(0)]
    pgen = [gen(41, 0), gen(41, 1), b'\0' * 4]
    lst = lambda kind, body: chunk(b'LIST', kind + body)
    info = (chunk(b'ifil', struct.pack('<HH', 3, 1)) + chunk(b'isng', b'EMU8000\0')
            + chunk(b'INAM', b'Brassy trumpet\0') + chunk(b'ICOP', b'Trumpet: VSCO 2 CE (CC0). Click: Sonivox (Apache-2.0)\0'))
    pdta = b''.join(chunk(c, b''.join(v)) for c, v in [
        (b'phdr', phdr), (b'pbag', pbag), (b'pmod', [b'\0' * 10]), (b'pgen', pgen), (b'inst', inst),
        (b'ibag', ibag), (b'imod', [b'\0' * 10]), (b'igen', igen), (b'shdr', shdr)])
    body = b'sfbk' + lst(b'INFO', info) + lst(b'sdta', chunk(b'smpl', bytes(smpl))) + lst(b'pdta', pdta)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'wb') as f: f.write(b'RIFF' + struct.pack('<I', len(body)) + body)
    print(f'wrote {os.path.relpath(OUT, ROOT)} ({len(body) + 8} bytes)')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--vsco', help='directory with the VSCO 2 CE Brass/Trumpet/sus recordings (downloaded if missing)')
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = args.vsco or tmp
        download(src)
        notes = [prepare(os.path.join(src, vsco_file(n)), r) for n, r in NOTES]
    write_sf(notes, metronome_click(read_sf2(SONIVOX)))


if __name__ == '__main__':
    main()
