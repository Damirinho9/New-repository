import unittest
from collections import Counter
from schedule.solver import *
class SolverTests(unittest.TestCase):
 def setUp(self):
  self.ns=[Need(1,1,1,20,'lecture',2),Need(2,1,2,15,'lecture',1),Need(3,2,1,20,'lab',1)]
  self.rs=[Room(1,30,'lecture'),Room(2,25,'lab'),Room(3,10,'lecture')]
  self.ss=[Slot(i,d,o) for i,(d,o) in enumerate([(1,1),(1,2),(2,1),(2,2)],1)]
 def test_load(self): self.assertEqual(Counter(p.need for p in solve(self.ns,self.rs,self.ss)),{1:2,2:1,3:1})
 def test_no_conflicts(self):
  ps=solve(self.ns,self.rs,self.ss,{(1,1)})
  for p in ps: self.assertEqual(violations(p,{n.id:n for n in self.ns},{r.id:r for r in self.rs},{s.id:s for s in self.ss},{(1,1)},[q for q in ps if q!=p]),[])
 def test_teacher(self):
  with self.assertRaises(SchedulingError):solve([Need(1,1,1,20,'lecture',1),Need(2,1,2,20,'lab',1)],self.rs,self.ss[:1])
 def test_group(self):
  with self.assertRaises(SchedulingError):solve([Need(1,1,1,20,'lecture',1),Need(2,2,1,20,'lab',1)],self.rs,self.ss[:1])
 def test_room(self):
  with self.assertRaises(SchedulingError):solve([Need(1,1,1,20,'lecture',1),Need(2,2,2,20,'lecture',1)],self.rs,self.ss[:1])
 def test_capacity(self):
  with self.assertRaises(SchedulingError):solve([Need(1,1,1,100,'lecture',1)],self.rs,self.ss)
 def test_type(self):
  with self.assertRaises(SchedulingError):solve([Need(1,1,1,20,'gym',1)],self.rs,self.ss)
 def test_availability(self):
  with self.assertRaises(SchedulingError):solve([self.ns[0]],self.rs,self.ss,{(1,s.id) for s in self.ss})
 def test_limit(self):
  with self.assertRaisesRegex(SchedulingError,'Лимит'):solve(self.ns,self.rs,self.ss,limit=0)
 def test_determinism(self):self.assertEqual(solve(self.ns,self.rs,self.ss),solve(self.ns,self.rs,self.ss))
 def test_manual_conflict(self):
  errs=violations(Placement(2,1,1),{n.id:n for n in self.ns},{r.id:r for r in self.rs},{s.id:s for s in self.ss},set(),[Placement(1,1,1)])
  self.assertIn('Преподаватель занят',errs);self.assertIn('Аудитория занята',errs)
 def test_empty(self):self.assertEqual(solve([],self.rs,self.ss),[])
if __name__=='__main__':unittest.main()
