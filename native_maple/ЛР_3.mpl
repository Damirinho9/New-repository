restart: with(plots):
# ЛР 3. Установившиеся режимы трансформатора
U[1] := I: z[1] := 0.03+I*0.06: z[2] := 0.03+I*0.08: z[m] := 15.0+I*30.0:
eq1 := U[1]=-E[1]+z[1]*i[1]:
eq2 := U[2]=E[1]-z[2]*i[2]:
eq3 := E[1]=-z[m]*i[0]:
eq4 := i[0]=i[1]+i[2]:
eq5 := U[2]=i[2]*Z[n]*exp(I*phi[2]):
eta := 1-(Re(z[1])*abs(i[1])^2+Re(z[2])*abs(i[2])^2+Re(z[m])*abs(i[0])^2)/Re(U[1]*conjugate(i[1])):
assign(solve({eq1,eq2,eq3,eq4,eq5},{i[1],i[2],i[0],U[2],E[1]})):
Z[n]:=1: phi[2]:=Pi/16:
print(i[1],abs(i[1]),i[2],abs(i[2]),i[0],abs(i[0]),U[2],abs(U[2]),eta):
Z[n]:='Z[n]': phi[2]:='phi[2]':
p1:=plot(abs(subs(phi[2]=-Pi/4,U[2])),Z[n]=1..20):
p2:=plot(abs(subs(phi[2]=0,U[2])),Z[n]=1..20):
p3:=plot(abs(subs(phi[2]=Pi/4,U[2])),Z[n]=1..20): display([p1,p2,p3]);
pel:=Re(z[1])*abs(i[1])^2+Re(z[2])*abs(i[2])^2:
pm:=Re(z[m])*abs(i[0])^2:
plot([subs(phi[2]=0,pel),subs(phi[2]=0,pm)],Z[n]=0.8..3);
plot3d(eta,Z[n]=0.14..20,phi[2]=-Pi/2..Pi/2,axes=frame,style=patchcontour);
print(subs(Z[n]=1,phi[2]=0,[i[1],i[2],i[0],U[2],E[1]]));
U2x:=abs(z[m]/(z[1]+z[m])*U[1]): print(U2x,1-U2x);
U2n:=unapply(abs(subs(Z[n]=1,U[2])),phi[2]):
phi0:=fsolve(U2n(phi[2])=1,phi[2]=-Pi/2..0): print(phi0,cos(phi0));
Ik:=abs(subs(Z[n]=0,phi[2]=0,i[1])): print(Ik);
