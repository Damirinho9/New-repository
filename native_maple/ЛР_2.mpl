restart: with(plots):
# ЛР 2. Генератор последовательного возбуждения
L := [[0.,0.],[0.2,0.21],[0.4,0.45],[0.6,0.7],[0.8,0.9],[1.,1.],
      [1.2,1.05],[1.4,1.07],[1.6,1.09],[1.8,1.10],[2.,1.11],[2.5,1.14]]:
Phi0 := CurveFitting:-Spline(L, x): phi[0] := 0.01: Tm := 110:
RunGen := proc(Mc0,tmax)
  local Phit,Mt,deq1,deq2,Sol,iaf,omf,p1,p2;
  Phit := subs(x=ia(t),Phi0): Mt := (phi[0]+Phit)*ia(t):
  deq1 := diff(ia(t),t)=(phi[0]+Phit)*omega(t)-ia(t):
  deq2 := diff(omega(t),t)=(Mc0-Mt)/Tm:
  Sol := dsolve({deq1,deq2,ia(0)=0,omega(0)=0},{ia(t),omega(t)},numeric,method=rkf45,output=listprocedure):
  iaf := eval(ia(t),Sol): omf := eval(omega(t),Sol):
  p1 := plot([iaf(t),omf(t)],t=0..tmax,legend=["ia","omega"]):
  p2 := plot([iaf(t),omf(t),t=0..tmax],0..1.4,0..1.1,thickness=2):
  return Sol,p1,p2;
end proc:
S08,p08,ph08 := RunGen(0.8,1000): p08: ph08;
S02,p02,ph02 := RunGen(0.2,1000): p02: ph02;
for q in [0.46,0.44,0.432,0.431,0.430,0.425,0.42,0.40] do
  S,p,ph := RunGen(q,4000): print(q); p;
od:
# Базовое время для перевода периода: tb=Ta=0.017 с.
