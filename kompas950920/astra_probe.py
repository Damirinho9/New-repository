import sys
sys.path.insert(0, "/opt/ascon/kompas3d-v25/Bin")
import ksapi
from constants import constants as c

app = ksapi.GetKompas()
if app is None:
    raise SystemExit("GetKompas returned None")

print("APP_NAME=", app.GetApplicationName(True))
print("BUILD=", app.GetBuildNumber())

lm = app.GetApplicationLicenseManager()
active = bool(lm and lm.IsKompasModuleActive(c.ksKompasModule2D))
print("LICENSE_2D=", int(active))

docs = app.GetDocuments()
d = docs.Add(c.ksDocumentDrawing, True)
print("DRAWING_ADD=", d)
if d is None:
    d = docs.AddWithDefaultSettings(c.ksDocumentDrawing, True)
    print("DRAWING_DEFAULT=", d)
if d is None:
    raise SystemExit("Cannot create ksDocumentDrawing in supported Astra Study")

print("PROBE_TYPE=", d.GetDocumentType())
d.Close(c.kdDoNotSaveChanges)
