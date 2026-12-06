from __future__ import annotations
import pathlib, time
import ksapi

LIB=pathlib.Path("kompas7338048/native_app/lib7338048NativeAvi.so").resolve()
OUT=pathlib.Path("video7338048/7338048_Анимация_КОМПАС.avi").resolve()
PASS=pathlib.Path("/tmp/7338048_native_avi_pass.txt")
ERR=pathlib.Path("/tmp/7338048_native_avi_error.txt")
LOG=pathlib.Path("/tmp/7338048_native_avi_app.log")
for p in [PASS,ERR,LOG]:
    try: p.unlink()
    except FileNotFoundError: pass

app=None
for _ in range(60):
    try: app=ksapi.GetKompas()
    except Exception: app=None
    if app is not None: break
    time.sleep(1)
if app is None: raise RuntimeError("KOMPAS API unavailable")
print("APP",app.GetApplicationName(True),app.GetBuildNumber(),flush=True)
lm=app.GetLibraryManager()
print("LIBMGR",type(lm),[x for x in dir(lm) if not x.startswith("_")],flush=True)
pls=lm.GetProceduresLibraries()
print("PROCLIBS",type(pls),[x for x in dir(pls) if not x.startswith("_")],flush=True)
lib=None
errors=[]
for args in [
    (str(LIB),"7338048 Native AVI"),
    (str(LIB),""),
]:
    try:
        lib=pls.Add(*args)
        print("ADD",args,lib,type(lib),flush=True)
        if lib is not None: break
    except Exception as e:
        errors.append((args,repr(e)))
        print("ADD_ERR",args,repr(e),flush=True)
if lib is None:
    raise RuntimeError(f"cannot add native AVI library: {errors}")
print("LIB_METHODS",[x for x in dir(lib) if not x.startswith("_")],flush=True)

executed=False
for args in [(1,False,None),(0,False,None),(1,None,False),(0,None,False)]:
    try:
        r=lib.Execute(*args)
        print("EXECUTE",args,r,flush=True)
        for _ in range(100):
            if PASS.exists() or ERR.exists(): break
            try: app.PumpWaitingMessages()
            except Exception: pass
            time.sleep(.05)
        if PASS.exists():
            executed=True
            break
    except Exception as e:
        print("EXEC_ERR",args,repr(e),flush=True)

if LOG.exists(): print("NATIVE_LOG\n"+LOG.read_text(errors="replace"),flush=True)
if ERR.exists(): raise RuntimeError("native AVI app: "+ERR.read_text(errors="replace"))
if not executed or not PASS.exists():
    raise RuntimeError("native AVI RunCommand did not complete")
if not OUT.exists() or OUT.stat().st_size<100000:
    raise RuntimeError(f"AVI missing/small: {OUT}")
with OUT.open("rb") as f:
    head=f.read(12)
if head[:4]!=b"RIFF" or head[8:12]!=b"AVI ":
    raise RuntimeError(f"bad AVI header: {head!r}")
print("AVI",OUT,OUT.stat().st_size,flush=True)
print("RESULT=7338048_NATIVE_AVI_APP_PASS",flush=True)
