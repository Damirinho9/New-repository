from __future__ import annotations
import pathlib, time
import ksapi

LIB=pathlib.Path("kompas7338048/native_app/lib7338048NativeAvi.rtw").resolve()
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
before=pls.GetCount()
print("COUNT_BEFORE",before,flush=True)
for args in [
    (str(LIB),""),
    (str(LIB),"7338048 Native AVI"),
]:
    try:
        ret=pls.Add(*args)
        after=pls.GetCount()
        print("ADD",args,"ret",ret,type(ret),"count",before,"->",after,flush=True)
        if ret is not None:
            lib=ret
        # The v25 Python wrapper may expose the void/nullable return as None
        # even though the collection is updated. Recover the registered item.
        if lib is None:
            for key in [str(LIB), LIB.name, "7338048 Native AVI"]:
                try:
                    cand=pls.GetItemByName(key)
                    print("GET_BY_NAME",key,cand,type(cand),flush=True)
                    if cand is not None:
                        lib=cand
                        break
                except Exception as e:
                    print("GET_BY_NAME_ERR",key,repr(e),flush=True)
        if lib is None and after>before:
            for idx in [after-1, after]:
                try:
                    cand=pls.GetItem(idx)
                    print("GET_ITEM",idx,cand,type(cand),flush=True)
                    if cand is not None:
                        lib=cand
                        break
                except Exception as e:
                    print("GET_ITEM_ERR",idx,repr(e),flush=True)
        if lib is not None:
            break
        before=after
    except Exception as e:
        errors.append((args,repr(e)))
        print("ADD_ERR",args,repr(e),flush=True)

if lib is None:
    # Dump all visible registered procedure libraries before failing.
    try:
        count=pls.GetCount()
        for i in range(count):
            try:
                q=pls.GetItem(i)
                print("COLLECTION_ITEM",i,q,type(q),
                      getattr(q,"GetLibraryName",lambda:None)(),
                      getattr(q,"GetFullPath",lambda:None)(),flush=True)
            except Exception as e:
                print("COLLECTION_ITEM_ERR",i,repr(e),flush=True)
    except Exception as e:
        print("COLLECTION_DUMP_ERR",repr(e),flush=True)
    raise RuntimeError(f"cannot recover added native AVI library: {errors}")
print("LIB_METHODS",[x for x in dir(lib) if not x.startswith("_")],flush=True)

executed=False
for args in [(1,None,False),(0,None,False),(1,False,None),(0,False,None)]:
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
