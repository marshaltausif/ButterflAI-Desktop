"""Offline regression tests. Run from the repo root after staging the AI sources."""
import math
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[2]
app = root / 'ButterflAI'
sys.path.insert(0, str(app))
import construction
import dimensions
import live_agent
import requirements_ai
import rfcheck
import rf_features

class DesignTests(unittest.TestCase):
    def test_staged_source_matches(self):
        for pattern in ('*.py', '*.js'):
            for src in (root/'AI').glob(pattern):
                self.assertEqual(src.read_bytes(), (app/src.name).read_bytes(), src.name)

    def test_units_and_explicit_center(self):
        req = dict(prompt='400 MHz to 6 GHz', freq=3.2)
        with self.assertRaises(ValueError):
            rfcheck.band(req)
        self.assertEqual(rfcheck.band(dict(req, centerOnly=True)), (3.2,.25,False))
        self.assertEqual(rfcheck.band(dict(freq=2.5,prompt='2000 MHz to 3 GHz')), (2.5,.2,True))

    def test_radii_are_distinct(self):
        tests = requirements_ai.parse('PEC wire radius 0.8 mm, winding radius 30 mm')
        r = requirements_ai.values(tests)
        self.assertEqual((r['radius mm'],r['winding radius mm']),(.8,30))

    def test_formula_and_rotated_profile(self):
        profile, report = construction.exponential_profile(
            [1,-1,2,0,0,2,550,70,.01,550,275,0,100,-120,100,-120,2])
        self.assertLessEqual(report['errorBoundMM'],.01)
        pts = profile['pts'][:report['segments']+1]
        for (a,b),(c,d) in zip(pts,pts[1:]):
            actual = 2*math.exp(math.log(35)*(a+c)/1100)
            self.assertLessEqual(abs(actual-(b+d)/2),.01)
        other = construction.move(profile,'rotate',[2,90,0,0,0])
        self.assertEqual(other['normal'],0)
        self.assertEqual(other['z'],-1)

    def test_data_only_math(self):
        for formula in ['unknown(1)','pi.real','sqrt(-1)','exp(9999)']:
            with self.assertRaises(ValueError):
                dimensions.resolve(dict(project={},variables='',_internal=True,_cad=['='+formula]))

    def test_direct_edit(self):
        model = dict(variables=[dict(id='pitch',value=42,unit='mm',low=38,high=46)],operations=[])
        delta = live_agent.direct(model,'increase pitch by 1 mm')
        changed = live_agent.apply_delta(model,delta)
        self.assertEqual(changed['variables'][0]['value'],43)
        self.assertEqual(model['variables'][0]['value'],42)

    def test_launch(self):
        width = rf_features.width(1.6,4.4,50)
        self.assertAlmostEqual(rf_features.microstrip(width,1.6,4.4),50,places=5)
        for w,x in [(width,0),(1,0),(width,2)]:
            d = dict(z0=50, objects=[
                dict(type='box',er=4.4,a=[-5,-5,0],b=[25,5,1.6]),
                dict(type='box',a=[-5,-5,0],b=[25,5,0]),
                dict(type='box',a=[0,-w/2,1.6],b=[20,w/2,1.6]),
                dict(type='port',a=[x,0,0],b=[x,0,1.6])])
            if x or w==1:
                with self.assertRaises(ValueError):
                    rf_features.check_line(d,{'feed line':'microstrip'})
            else:
                self.assertTrue(rf_features.check_line(d,{'feed line':'microstrip'}))

if __name__ == '__main__':
    unittest.main()
