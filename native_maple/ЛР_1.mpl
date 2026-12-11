restart: with(plots):
# ЛР 1. ДПТ независимого возбуждения
L := [[0.,0.],[0.2,0.21],[0.4,0.45],[0.6,0.7],[0.8,0.9],[1.,1.],
      [1.2,1.05],[1.4,1.07],[1.6,1.09],[1.8,1.10],[2.,1.11]]:
Phi0 := CurveFitting:-Spline(L, x):
Tm := 7: Tf := 2:
RunModel := proc(ua0, If0, Mc0, rd0, tmax)
  local ode1,ode2,ode3,Init,Phit,Sol,iaf,iff,omf,p;
  Phit := subs(x=i[f](t),Phi0):
  ode1 := diff(i[a](t),t)=ua0-(1+rd0)*i[a](t)-omega(t)*Phit:
  ode2 := diff(i[f](t),t)=(If0-i[f](t))/Tf:
  ode3 := diff(omega(t),t)=(Phit*i[a](t)-Mc0)/Tm:
  Init := i[a](0)=0,i[f](0)=1,omega(0)=0:
  Sol := dsolve({ode1,ode2,ode3,Init},{i[a](t),i[f](t),omega(t)},numeric,output=listprocedure):
  iaf := eval(i[a](t),Sol): iff := eval(i[f](t),Sol): omf := eval(omega(t),Sol):
  p := plot([iaf(t),iff(t),omf(t)],t=0..tmax,legend=["ia","if","omega"]):
  return Sol,p;
end proc:
SolNom, pNom := RunModel(1.0,1.0,0.1,0,100): pNom;
Pif := []:
for q in [0.7,0.85,1.0,1.15,1.3] do S,p := RunModel(1.0,q,0.1,0,100): Pif := [op(Pif),p]: od:
display(Pif);
Pua := []:
for q in [0.7,0.85,1.0,1.15,1.3] do S,p := RunModel(q,1.0,0.1,0,100): Pua := [op(Pua),p]: od:
display(Pua);
Prd := []:
for q in [1.0,1.5,2.0,2.5,3.0] do S,p := RunModel(1.0,1.0,0.1,q,100): Prd := [op(Prd),p]: od:
display(Prd);
Pmc := []:
for q in [0,0.05,0.10,0.15,0.20,0.25,0.30] do S,p := RunModel(1.0,1.0,q,0,100): Pmc := [op(Pmc),p]: od:
display(Pmc);
