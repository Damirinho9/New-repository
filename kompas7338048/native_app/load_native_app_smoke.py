from __future__ import annotations
import pathlib, time, ksapi

LIB=pathlib.Path("kompas7338048/native_app/lib7338048AnimationNative.so").resolve()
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
    (str(LIB),"7338048 Native Animation"),
    (str(LIB),""),
]:
    try:
        lib=pls.Add(*args)
        print("ADD_OK",args,lib,flush=True)
        if lib is not None: break
    except Exception as e:
        errors.append(("Add",args,repr(e)))
if lib is None:
    raise RuntimeError(f"cannot add procedure library: {errors}")
print("LIB",type(lib),[x for x in dir(lib) if not x.startswith("_")],flush=True)
# Try immediate execution using KsAPI documented signature and wrapper variants.
ok=None
for args in [
    (1,False,None),
    (1,None,False),
    (0,False,None),
    (0,None,False),
]:
    try:
        ok=lib.Execute(*args)
        print("EXECUTE",args,ok,flush=True)
        if ok: break
    except Exception as e:
        print("EXEC_ERR",args,repr(e),flush=True)
if not pathlib.Path("/tmp/7338048_native_app_marker.txt").exists():
    raise RuntimeError("native library was not loaded")
for _ in range(20):
    if pathlib.Path("/tmp/7338048_native_app_command.txt").exists(): break
    time.sleep(.1)
if not pathlib.Path("/tmp/7338048_native_app_command.txt").exists():
    raise RuntimeError(f"native RunCommand not executed; execute result={ok}")
print(pathlib.Path("/tmp/7338048_native_app_marker.txt").read_text(),flush=True)
print(pathlib.Path("/tmp/7338048_native_app_command.txt").read_text(),flush=True)
print("RESULT=7338048_NATIVE_APP_SMOKE_PASS",flush=True)
