#include <KsAPI.h>
#include <KompasLibraryActions.h>
#include <fstream>
#include <string>

static ksapi::IApplication * g_app = nullptr;

static void write_marker(const char * text) {
    std::ofstream f("/tmp/7338048_native_app_marker.txt", std::ios::app);
    f << text << "\n";
    f.flush();
}

void RunCommand(unsigned int commandId, ksapi::ksRunCommandModeEnum mode) {
    write_marker("RUN_COMMAND");
    std::ofstream f("/tmp/7338048_native_app_command.txt");
    f << "command=" << commandId << "\n";
    f << "mode=" << static_cast<int>(mode) << "\n";
    if (g_app) {
        f << "app=" << "KOMPAS" << "\n";
        try {
            f << "build=" << g_app->GetBuildNumber() << "\n";
        } catch (...) {
            f << "build=ERR\n";
        }
    }
}

APP_EXP_FUNC(bool) LoadKompasLibrary(ksapi::IApplication & app,
                                     ksapi::IKompasLibraryActions & libraryActions) {
    g_app = &app;
    libraryActions.AddRunCommandHandler(RunCommand);
    write_marker("LOAD");
    return true;
}

APP_EXP_FUNC(void) UnloadKompasLibrary() {
    write_marker("UNLOAD");
    g_app = nullptr;
}
