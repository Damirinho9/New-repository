#include <KsAPI.h>
#include <KompasLibraryActions.h>

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

namespace fs = std::filesystem;
static ksapi::IApplication * g_app = nullptr;

static void logline(const std::string & s) {
  std::ofstream f("/tmp/7338048_native_avi_app.log", std::ios::app);
  f << s << "\n";
}

static void put4(std::ostream & o, const char s[5]) {
  o.write(s, 4);
}
static void u16(std::ostream & o, uint16_t v) {
  char b[2]={(char)(v&255),(char)((v>>8)&255)}; o.write(b,2);
}
static void u32(std::ostream & o, uint32_t v) {
  char b[4]={(char)(v&255),(char)((v>>8)&255),(char)((v>>16)&255),(char)((v>>24)&255)}; o.write(b,4);
}
static void i16(std::ostream & o, int16_t v) { u16(o,(uint16_t)v); }
static void i32(std::ostream & o, int32_t v) { u32(o,(uint32_t)v); }

static std::vector<uint8_t> readall(const fs::path & p) {
  std::ifstream f(p,std::ios::binary);
  if(!f) throw std::runtime_error("cannot open frame "+p.string());
  f.seekg(0,std::ios::end);
  auto n=f.tellg();
  if(n<=0) throw std::runtime_error("empty frame "+p.string());
  f.seekg(0);
  std::vector<uint8_t> d((size_t)n);
  f.read((char*)d.data(),d.size());
  return d;
}

static std::pair<int,int> jpeg_size(const std::vector<uint8_t> & d) {
  if(d.size()<4 || d[0]!=0xff || d[1]!=0xd8) throw std::runtime_error("not jpeg");
  size_t i=2;
  while(i+8<d.size()) {
    if(d[i]!=0xff) { ++i; continue; }
    while(i<d.size() && d[i]==0xff) ++i;
    if(i>=d.size()) break;
    uint8_t m=d[i++];
    if(m==0xd8 || m==0xd9 || (m>=0xd0 && m<=0xd7) || m==0x01) continue;
    if(i+1>=d.size()) break;
    uint16_t len=(uint16_t(d[i])<<8)|d[i+1];
    if(len<2 || i+len>d.size()) break;
    bool sof=(m>=0xc0 && m<=0xc3)||(m>=0xc5 && m<=0xc7)||
             (m>=0xc9 && m<=0xcb)||(m>=0xcd && m<=0xcf);
    if(sof && len>=7) {
      int h=(int(d[i+3])<<8)|d[i+4];
      int w=(int(d[i+5])<<8)|d[i+6];
      if(w<=0 || h<=0) throw std::runtime_error("bad jpeg dimensions");
      return {w,h};
    }
    if(m==0xda) break;
    i+=len;
  }
  throw std::runtime_error("jpeg SOF not found");
}

static void patch_u32(std::fstream & f, std::streampos p, uint32_t v) {
  auto cur=f.tellp(); f.seekp(p); u32(f,v); f.seekp(cur);
}

struct Idx { uint32_t off; uint32_t size; };

static void build_avi(const fs::path & dir, const fs::path & out, int fps) {
  std::vector<fs::path> files;
  for(auto & e: fs::directory_iterator(dir)) {
    if(!e.is_regular_file()) continue;
    auto ext=e.path().extension().string();
    std::transform(ext.begin(),ext.end(),ext.begin(),[](unsigned char c){return (char)std::tolower(c);});
    if(ext==".jpg" || ext==".jpeg") files.push_back(e.path());
  }
  std::sort(files.begin(),files.end());
  if(files.size()<2) throw std::runtime_error("not enough JPEG frames");
  if(fps<=0 || fps>120) throw std::runtime_error("invalid fps");

  auto first=readall(files.front());
  auto [w,h]=jpeg_size(first);
  if(w>32767 || h>32767) throw std::runtime_error("frame too large");
  uint32_t maxFrame=0;
  for(const auto & p: files) {
    auto d=readall(p);
    auto wh=jpeg_size(d);
    if(wh.first!=w || wh.second!=h) throw std::runtime_error("mixed frame dimensions");
    maxFrame=std::max<uint32_t>(maxFrame,(uint32_t)d.size());
  }

  fs::create_directories(out.parent_path());
  std::fstream f(out,std::ios::binary|std::ios::in|std::ios::out|std::ios::trunc);
  if(!f) throw std::runtime_error("cannot create AVI");

  put4(f,"RIFF"); auto riffSizePos=f.tellp(); u32(f,0); put4(f,"AVI ");

  // LIST hdrl
  put4(f,"LIST"); auto hdrlSizePos=f.tellp(); u32(f,0); auto hdrlDataStart=f.tellp(); put4(f,"hdrl");

  // avih
  put4(f,"avih"); u32(f,56);
  u32(f,(uint32_t)(1000000/fps));            // dwMicroSecPerFrame
  u32(f,maxFrame*(uint32_t)fps);             // dwMaxBytesPerSec
  u32(f,0);                                  // padding
  u32(f,0x10);                               // AVIF_HASINDEX
  u32(f,(uint32_t)files.size());             // total frames
  u32(f,0); u32(f,1);                        // initial, streams
  u32(f,maxFrame);                           // suggested buffer
  u32(f,(uint32_t)w); u32(f,(uint32_t)h);
  for(int i=0;i<4;i++) u32(f,0);

  // LIST strl
  put4(f,"LIST"); auto strlSizePos=f.tellp(); u32(f,0); auto strlDataStart=f.tellp(); put4(f,"strl");

  put4(f,"strh"); u32(f,56);
  put4(f,"vids"); put4(f,"MJPG");
  u32(f,0);                                  // flags
  u16(f,0); u16(f,0);                        // priority, language
  u32(f,0);                                  // initial frames
  u32(f,1); u32(f,(uint32_t)fps);            // scale, rate
  u32(f,0);                                  // start
  u32(f,(uint32_t)files.size());             // length
  u32(f,maxFrame);
  u32(f,0xffffffffu);                        // quality
  u32(f,0);                                  // sample size
  i16(f,0); i16(f,0); i16(f,(int16_t)w); i16(f,(int16_t)h);

  put4(f,"strf"); u32(f,40);
  u32(f,40); i32(f,w); i32(f,h);
  u16(f,1); u16(f,24); put4(f,"MJPG");
  u32(f,maxFrame); i32(f,0); i32(f,0); u32(f,0); u32(f,0);

  auto afterStrl=f.tellp();
  patch_u32(f,strlSizePos,(uint32_t)(afterStrl-strlDataStart));
  auto afterHdrl=f.tellp();
  patch_u32(f,hdrlSizePos,(uint32_t)(afterHdrl-hdrlDataStart));

  // LIST movi
  put4(f,"LIST"); auto moviSizePos=f.tellp(); u32(f,0); auto moviDataStart=f.tellp(); put4(f,"movi");
  std::vector<Idx> index; index.reserve(files.size());
  uint32_t off=4; // relative to the 'movi' list type
  for(const auto & p: files) {
    auto d=readall(p);
    put4(f,"00dc"); u32(f,(uint32_t)d.size());
    f.write((char*)d.data(),d.size());
    if(d.size()&1) f.put('\0');
    index.push_back({off,(uint32_t)d.size()});
    off += 8 + (uint32_t)d.size() + ((uint32_t)d.size()&1u);
  }
  auto afterMovi=f.tellp();
  patch_u32(f,moviSizePos,(uint32_t)(afterMovi-moviDataStart));

  put4(f,"idx1"); u32(f,(uint32_t)(index.size()*16));
  for(const auto & e:index) {
    put4(f,"00dc"); u32(f,0x10); u32(f,e.off); u32(f,e.size);
  }

  auto end=f.tellp();
  patch_u32(f,riffSizePos,(uint32_t)(end-std::streamoff(8)));
  f.flush();
  if(!f) throw std::runtime_error("AVI write failed");
  logline("AVI_OK frames="+std::to_string(files.size())+
          " size="+std::to_string((long long)end)+
          " width="+std::to_string(w)+" height="+std::to_string(h)+
          " fps="+std::to_string(fps));
}

static void RunCommand(uint32_t commandId, ksapi::ksRunCommandModeEnum mode) {
  (void)commandId; (void)mode;
  try {
    const char * fd=std::getenv("K733_FRAMES_DIR");
    const char * op=std::getenv("K733_AVI_PATH");
    const char * fpss=std::getenv("K733_FPS");
    fs::path frames=fd?fs::path(fd):fs::path("video7338048/frames");
    fs::path out=op?fs::path(op):fs::path("video7338048/7338048_Анимация_КОМПАС.avi");
    int fps=fpss?std::stoi(fpss):25;
    build_avi(frames,out,fps);
    std::ofstream ok("/tmp/7338048_native_avi_pass.txt");
    ok << out.string() << "\n";
  } catch(const std::exception & e) {
    logline(std::string("AVI_ERR ")+e.what());
    std::ofstream er("/tmp/7338048_native_avi_error.txt");
    er << e.what() << "\n";
  }
}

APP_EXP_FUNC(bool) LoadKompasLibrary(ksapi::IApplication & app,
                                     ksapi::IKompasLibraryActions & actions) {
  g_app=&app;
  actions.AddRunCommandHandler(RunCommand);
  logline("LOAD");
  const char * autorun = std::getenv("K733_AUTORUN");
  if (autorun && std::string(autorun) == "1") {
    logline("AUTORUN");
    RunCommand(1u, static_cast<ksapi::ksRunCommandModeEnum>(0));
  }
  return true;
}

APP_EXP_FUNC(void) UnloadKompasLibrary() {
  logline("UNLOAD");
  g_app=nullptr;
}
