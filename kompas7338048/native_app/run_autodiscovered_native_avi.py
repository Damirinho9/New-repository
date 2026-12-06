from __future__ import annotations
import pathlib, time
import ksapi

TARGET_NAME="7338048NativeAvi"
PASS=pathlib.Path("/tmp/7338048_native_avi_pass.txt")
ERR=pathlib.Path("/tmp/7338048_native_avi_error.txt")
LOG=pathlib.Path("/tmp/7338048_native_avi_app.log")
OUT=pathlib.Path("video7338048/7338048_Анимация_КОМПАС.avi").resolve()
for p in [PASS,ERR,LOG]:
    try:p.unlink()
    except FileNotFoundError:pass

app=None
for _ in range(60):
    try: app=ksapi.GetKompas()
    except Exception: app=None
    if app is not None: break
    time.sleep(1)
if app is None: raise RuntimeError("KOMPAS API unavailable")

print("APP",app.GetApplicationName(True),app.GetBuildNumber(),flush=True)
pls=app.GetLibraryManager().GetProceduresLibraries()
print("COUNT",pls.GetCount(),flush=True)
found=None
for i in range(pls.GetCount()):
    q=pls.GetItem(i)
    name=getattr(q,"GetLibraryName",lambda:None)()
    path=getattr(q,"GetFullPath",lambda:None)()
    print("LIB",i,name,path,flush=True)
    if name in (TARGET_NAME,"7338048 Native AVI") or (path and "7338048NativeAvi" in path):
        found=q
if found is None:
    for key in [TARGET_NAME,"7338048 Native AVI","lib7338048NativeAvi.rtw"]:
        try:
            q=pls.GetItemByName(key)
            print("BY_NAME",key,q,flush=True)
            if q is not None:
                found=q
                break
        except Exception as e:
            print("BY_NAME_ERR",key,repr(e),flush=True)
if found is None:
    raise RuntimeError("native AVI library not auto-discovered")

print("FOUND",found.GetLibraryName(),found.GetFullPath(),flush=True)
print("METHODS",[x for x in dir(found) if not x.startswith("_")],flush=True)
print("STATE_BEFORE",
      "attach",found.IsAttach(),
      "enable",found.IsEnable(),
      "executable",found.IsExecutable(),
      "autostart",found.GetAutoStartStatus(),
      flush=True)

# Official KOMPAS library lifecycle: registered -> attached -> command execution.
try:
    ar=found.SetAttach(True)
    print("SET_ATTACH",ar,flush=True)
except Exception as e:
    print("SET_ATTACH_ERR",repr(e),flush=True)
for _ in range(80):
    try: app.PumpWaitingMessages()
    except Exception: pass
    if found.IsAttach():
        break
    time.sleep(.05)

print("STATE_ATTACHED",
      "attach",found.IsAttach(),
      "enable",found.IsEnable(),
      "executable",found.IsExecutable(),
      "autostart",found.GetAutoStartStatus(),
      flush=True)

# K733_AUTORUN makes the RTW perform its work from LoadKompasLibrary itself.
# KOMPAS may unload a procedure library immediately after probing/attaching it;
# that is acceptable once the native PASS marker exists.
for _ in range(240):
    try: app.PumpWaitingMessages()
    except Exception: pass
    if PASS.exists() or ERR.exists(): break
    time.sleep(.05)

if not PASS.exists() and not ERR.exists():
    # Fallback only for installations that keep the library attached and expose
    # executable commands through IProceduresLibrary.
    for cmd in (1,0):
        try:
            r=found.Execute(cmd, False, None)
            print("EXECUTE",cmd,r,flush=True)
        except Exception as e:
            print("EXEC_ERR",cmd,repr(e),flush=True)
            continue
        for _ in range(240):
            try: app.PumpWaitingMessages()
            except Exception: pass
            if PASS.exists() or ERR.exists(): break
            time.sleep(.05)
        if PASS.exists() or ERR.exists():
            break

if LOG.exists():
    print("NATIVE_LOG\n"+LOG.read_text(errors="replace"),flush=True)
if ERR.exists():
    raise RuntimeError("native AVI app: "+ERR.read_text(errors="replace"))
if not PASS.exists():
    raise RuntimeError("native AVI RTW did not complete")
if not OUT.exists() or OUT.stat().st_size<100000:
    raise RuntimeError(f"AVI missing/small: {OUT}")
head=OUT.read_bytes()[:12]
if head[:4]!=b"RIFF" or head[8:12]!=b"AVI ":
    raise RuntimeError(f"bad AVI header {head!r}")
print("AVI",OUT,OUT.stat().st_size,flush=True)
print("RESULT=7338048_NATIVE_AVI_AUTODISCOVERY_PASS",flush=True)
