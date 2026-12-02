import sys
sys.path.insert(0, "/opt/ascon/kompas3d-v25/Bin")
import ksapi
from constants import constants as c
app = ksapi.GetKompas()
if app is None:
    raise SystemExit(2)
print("APP", app.GetApplicationName(True), "BUILD", app.GetBuildNumber(), flush=True)
lm = app.GetApplicationLicenseManager()
active = bool(lm and lm.IsKompasModuleActive(c.ksKompasModule2D))
print("LICENSE2D", int(active), flush=True)
docs = app.GetDocuments()
probe = docs.AddWithDefaultSettings(c.ksDocumentDrawing, False)
print("PROBE", probe, flush=True)
if probe is None:
    raise SystemExit(3)
print("PROBE_TYPE", probe.GetDocumentType(), flush=True)
probe.Close(c.kdDoNotSaveChanges)
