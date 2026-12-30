#!/usr/bin/env python3
"""Check the six unused Yellow classes against Crystal's compiled tables."""
from pathlib import Path
import re
import subprocess
import tempfile
from verify_route2 import ROOT
from verify_route22_rival import Check

CLASSES = (
    ('ENGINEER', 'Engineer', 'engineer', 50, 0x2b),
    ('CUE_BALL', 'CueBall', 'cue_ball', 25, 0x4a),
    ('GAMBLER', 'Gambler', 'gambler', 70, 0x2d),
    ('ROCKER', 'Rocker', 'rocker', 25, 0x2c),
    ('TAMER', 'Tamer', 'tamer', 40, 0x23),
    ('CHANNELER', 'Channeler', 'channeler', 30, 0x30),
)


def verify(stem):
    rom = Check(stem)
    names = re.findall(r'^\s*trainerclass (\w+)', (ROOT/'constants/trainer_constants.asm').read_text(), re.M)
    assert names[0x45:0x4b] == [entry[0] for entry in CLASSES]
    for key, label, asset, reward, sprite in CLASSES:
        index = names.index(key)-1
        title = key.replace('_', ' ')
        encoded = bytes(0x7f if char == ' ' else 0x80+ord(char)-ord('A') for char in title)
        assert rom.data('TrainerClassNames').split(b'\x50')[index] == encoded
        # Follow the trainer group pointer exactly as ReadTrainerParty does.
        pointer = int.from_bytes(rom.data('TrainerGroups')[index*2:index*2+2], 'little')
        assert pointer == rom.symbols[label+'Group'][1]
        assert rom.symbols[label+'Group'][0] == rom.symbols['TrainerGroups'][0]
        party = rom.data(label+'Group'); end = party.index(0x50)
        assert party[:end] == encoded
        assert end < 11 and party[end+1] == 0 # normal party, learnset moves
        assert party[end+2] == 5 and 1 <= party[end+3] <= 251 and party[end+4] == 255
        attributes = rom.data('TrainerClassAttributes')[index*7:index*7+7]
        assert attributes[:3] == bytes([0, 0, reward])
        assert int.from_bytes(attributes[3:5], 'little') == 3 # AI_BASIC | AI_SETUP
        assert rom.data('TrainerClassDVs')[index*2:index*2+2] == bytes([0x78 if key=='CHANNELER' else 0x98, 0x88])
        assert rom.data('BTTrainerClassGenders')[index] == int(key=='CHANNELER')
        assert rom.data('BTTrainerClassSprites')[index] == sprite
        # dba_pic stores the picture bank minus PICS_FIX ($36).
        bank, address = rom.symbols[label+'Pic']
        ptr = rom.data('TrainerPicPointers')[index*3:index*3+3]
        assert ptr == bytes([bank-0x36, address & 255, address >> 8])
        compressed = (ROOT/f'gfx/trainers/{asset}.2bpp.lz').read_bytes()
        assert rom.data(label+'Pic')[:len(compressed)] == compressed
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'portrait.2bpp'
            subprocess.run([str(ROOT/'tools/lzcompress'), '-u', str(ROOT/f'gfx/trainers/{asset}.2bpp.lz'), str(target)], check=True)
            assert target.read_bytes() == (ROOT/f'gfx/trainers/{asset}.2bpp').read_bytes()
            assert target.stat().st_size == 7*7*16
        palette = (ROOT/f'gfx/trainers/{asset}.gbcpal').read_bytes()
        assert rom.data('TrainerPalettes')[(index+1)*4:(index+2)*4] == palette[2:6]
        assert len(palette)==8
        for offset in (0,2,4,6):
            color = int.from_bytes(palette[offset:offset+2], 'little')
            assert color & 31 == (color >> 5) & 31 == (color >> 10) & 31
        # Preparing classes must not make any map trainer or Battle Tower entry use them.
        for directory in ('maps', 'data/battle_tower'):
            for path in (ROOT/directory).glob('*.asm'):
                assert not re.search(r'\b'+key+r'\b', path.read_text()), (key, path.name)
    print(f'{stem}: six classes, parties, AI/rewards/DVs, genders, sprite defaults, portrait pointers/decompression and palettes passed; no placements')


if __name__ == '__main__':
    for stem in ('pokecrystal', 'pokecrystal_debug'):
        verify(stem)
