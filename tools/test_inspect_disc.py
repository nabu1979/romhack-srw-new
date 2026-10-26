"""Synthetic sector/directory regression checks; contains no game bytes."""
import tempfile
import unittest
from pathlib import Path
from inspect_disc import inspect


def dual(data, at, value, width=4):
    data[at:at+width] = value.to_bytes(width, 'little')
    data[at+width:at+2*width] = value.to_bytes(width, 'big')


def record(name, lba, size, directory=False):
    name = name.encode('ascii') if isinstance(name, str) else name
    out = bytearray(33 + len(name) + (len(name) % 2 == 0))
    out[0] = len(out)
    dual(out, 2, lba)
    dual(out, 10, size)
    out[25] = 2 if directory else 0
    dual(out, 28, 1, 2)
    out[32] = len(name)
    out[33:33+len(name)] = name
    return out


def fixture():
    blocks = [bytearray(2048) for _ in range(24)]
    pvd = blocks[16]
    pvd[:7] = b'\x01CD001\x01'
    pvd[40:72] = b'SYNTHETIC'.ljust(32, b' ')
    dual(pvd, 80, len(blocks))
    dual(pvd, 128, 2048, 2)
    root = record(b'\x00',18,2048,True)
    pvd[156:156+len(root)] = root
    cnf = b'BOOT = cdrom:\\TEST.EXE;1\r\n'
    boot = bytearray(2064)
    boot[:8] = b'PS-X EXE'
    for at,value in [(0x10,0x80010000),(0x18,0x80010000),(0x1c,16)]:
        boot[at:at+4] = value.to_bytes(4,'little')
    directory = root + record(b'\x01',18,2048,True) + record('SYSTEM.CNF;1',20,len(cnf)) + record('TEST.EXE;1',21,len(boot))
    blocks[18][:len(directory)] = directory
    blocks[20][:len(cnf)] = cnf
    blocks[21][:] = boot[:2048]
    blocks[22][:16] = boot[2048:]
    sectors=[]
    for block in blocks:
        sector = bytearray(2352)
        sector[:12] = b'\x00'+b'\xff'*10+b'\x00'
        sector[15] = 2
        sector[24:2072] = block
        sectors.append(sector)
    return b''.join(sectors)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.image = self.root/'track.bin'
        self.image.write_bytes(fixture())
        (self.root/'private').mkdir()
        self.out = self.root/'private'/'identity'

    def mutate(self,at,value):
        data=bytearray(self.image.read_bytes());data[at:at+len(value)]=value;self.image.write_bytes(data)

    def test_inventory_and_boot(self):
        result=inspect(self.image,self.out)
        self.assertEqual(result['volume_id'],'SYNTHETIC')
        self.assertEqual(result['boot']['name'],'TEST.EXE')
        self.assertEqual(result['boot']['load'],0x80010000)
        self.assertEqual(result['boot']['load_size'],16)
        self.assertEqual((self.out/'BOOT.bin').stat().st_size,2064)
        self.assertFalse(result['runtime_verified'])

    def test_bad_sector_sync_rejected(self):
        self.mutate(16*2352,b'broken')
        with self.assertRaisesRegex(ValueError,'Mode2 sector'): inspect(self.image,self.out)

    def test_form2_directory_not_misread_as_form1(self):
        self.mutate(18*2352+18,b'\x20');self.mutate(18*2352+22,b'\x20')
        with self.assertRaisesRegex(ValueError,'Form1 subheader'): inspect(self.image,self.out)

    def test_disagreeing_endian_values_rejected(self):
        self.mutate(16*2352+24+84,b'\x00\x00\x00\x01')
        with self.assertRaisesRegex(ValueError,'dual endian'): inspect(self.image,self.out)

    def test_non_psx_boot_rejected(self):
        self.mutate(21*2352+24,b'NOT EXE!')
        with self.assertRaisesRegex(ValueError,'PSX executable'): inspect(self.image,self.out)

    def test_existing_or_nonprivate_output_refused(self):
        self.out.mkdir()
        with self.assertRaisesRegex(ValueError,'fresh private output'): inspect(self.image,self.out)
        with self.assertRaisesRegex(ValueError,'fresh private output'): inspect(self.image,self.root/'public')

    def test_private_path_traversal_refused(self):
        with self.assertRaisesRegex(ValueError,'fresh private output'):
            inspect(self.image,self.root/'private'/'..'/'public')
        self.assertFalse((self.root/'public').exists())

    def test_private_symlink_escape_refused(self):
        alias=self.root/'alias';alias.mkdir()
        actual=self.root/'public-root';actual.mkdir()
        (alias/'private').symlink_to(actual,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'fresh private output'):
            inspect(self.image,alias/'private'/'identity')
        self.assertEqual(list(actual.iterdir()),[])


if __name__=='__main__': unittest.main()
