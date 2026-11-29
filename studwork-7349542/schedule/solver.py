"""Deterministic bounded backtracking for a weekly timetable; no Django dependency."""
from dataclasses import dataclass
from collections import Counter

@dataclass(frozen=True)
class Need:
    id:int; teacher:int; group:int; size:int; kind:str; count:int
@dataclass(frozen=True)
class Room:
    id:int; capacity:int; kind:str
@dataclass(frozen=True)
class Slot:
    id:int; day:int; order:int
@dataclass(frozen=True)
class Placement:
    need:int; slot:int; room:int

class SchedulingError(ValueError): pass

def violations(p, needs, rooms, slots, blocked, existing):
    n=needs[p.need]; r=rooms[p.room]; s=slots[p.slot]; errors=[]
    if r.capacity<n.size: errors.append('Недостаточная вместимость аудитории')
    if r.kind!=n.kind: errors.append('Тип аудитории не соответствует занятию')
    if (n.teacher,s.id) in blocked: errors.append('Преподаватель недоступен')
    for q in existing:
        m=needs[q.need]
        if q.slot!=p.slot: continue
        if m.teacher==n.teacher: errors.append('Преподаватель занят')
        if m.group==n.group: errors.append('Группа занята')
        if q.room==p.room: errors.append('Аудитория занята')
    if sum(q.need==p.need for q in existing)>=n.count: errors.append('Превышена нагрузка по учебному плану')
    return list(dict.fromkeys(errors))

def solve(needs, rooms, slots, blocked=(), limit=100000):
    ns={n.id:n for n in needs}; rs={r.id:r for r in rooms}; ss={s.id:s for s in slots}; blocked=set(blocked)
    if any(n.count<1 for n in needs): raise SchedulingError('Некорректная нагрузка')
    candidates={n.id:[Placement(n.id,s.id,r.id) for s in slots for r in rooms if not violations(Placement(n.id,s.id,r.id),ns,rs,ss,blocked,[])] for n in needs}
    todo=Counter({n.id:n.count for n in needs}); placed=[]; nodes=0
    def search():
        nonlocal nodes
        if not any(todo.values()): return True
        nodes+=1
        if nodes>limit: raise SchedulingError('Лимит перебора исчерпан; решение не подтверждено')
        options={i:[p for p in candidates[i] if not violations(p,ns,rs,ss,blocked,placed)] for i in todo if todo[i]}
        i=min(options,key=lambda x:(len(options[x]),x))
        # Soft preference: spread lessons of a group over days, then use small rooms.
        def rank(p):
            day=ss[p.slot].day
            load=sum(ns[q.need].group==ns[i].group and ss[q.slot].day==day for q in placed)
            return (load,ss[p.slot].day,ss[p.slot].order,rs[p.room].capacity,p.room)
        for p in sorted(options[i],key=rank):
            todo[i]-=1; placed.append(p)
            if search(): return True
            placed.pop();todo[i]+=1
        return False
    if not search(): raise SchedulingError('Нет допустимого расписания при заданных ограничениях')
    return sorted(placed,key=lambda p:(ss[p.slot].day,ss[p.slot].order,p.room,p.need))
