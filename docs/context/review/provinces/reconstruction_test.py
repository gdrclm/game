"""Small geometry fixtures and regressions on the measured K4 crosswalk."""
import tempfile
from types import SimpleNamespace
import unittest
from pathlib import Path
import pygplates as pg

import reconstruction as r


def box(y, x, half):
    return pg.PolygonOnSphere([(y-half, x-half), (y+half, x-half),
                               (y+half, x+half), (y-half, x+half)])


class Crosswalk(unittest.TestCase):
    def test_interior_and_crossing(self):
        self.assertEqual(r.coverage(0, 0, [('a', box(0, 0, 2))], 'a'), 'whole')
        self.assertEqual(r.coverage(0, 0, [('a', box(0, 0, .4))], 'a'), 'mixed')

    def test_overlap_away_from_corners(self):
        polygons = [('a', box(0, 0, 2)), ('b', box(.25, .25, .04))]
        self.assertEqual(r.coverage(0, 0, polygons, 'a', depth=0), 'unresolved')
        self.assertEqual(r.coverage(0, 0, polygons, 'a'), 'mixed')

    def test_missing_and_wrong_owner(self):
        self.assertEqual(r.coverage(0, 0, [], 'a'), 'mixed')
        self.assertEqual(r.coverage(0, 0, [('b', box(0, 0, 2))], 'a'), 'mixed')

    def test_substituted_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'pdf').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'pdf'):
                r.sources(Path(tmp))

    def test_crossed_and_missing_edges(self):
        rows = {i: SimpleNamespace(prov_name=str(i), conjugate1=str(j), conjugate2='')
                for i, j in ((7,28), (28,7), (26,30), (30,26))}
        names = {str(i): 1 for i in rows}
        audit = {'reciprocal': [['7','28',1,1], ['26','30',1,1]]}
        self.assertEqual(len(r.check_pairs(rows, names, audit)), 4)
        rows[26].conjugate2 = '28'
        with self.assertRaisesRegex(ValueError, 'control'):
            r.check_pairs(rows, names, audit)
        rows[26].conjugate2 = ''
        rows[28].conjugate1 = ''
        with self.assertRaisesRegex(ValueError, 'reciprocal'):
            r.check_pairs(rows, names, audit)

    def test_real_control(self):
        data = r.read('reconstruction.json')
        regions = data['regions']
        self.assertEqual([regions[i]['wholeKinematicGroups'] for i in ('7','26','28','30')],
                         [[709], [709], [702], []])
        self.assertEqual([regions[i]['support'].get('whole', 0) for i in ('7','26','28','30')],
                         [38, 8, 6, 0])
        self.assertEqual(sum(a['profiles'] for a in regions.values()), 73)
        for a in regions.values():
            for _, pid, _, fid in a['rows']:
                self.assertEqual(data['features'][fid][0], pid)
                self.assertEqual(data['chains'][str(pid)][-1], 0)


if __name__ == '__main__':
    unittest.main()
