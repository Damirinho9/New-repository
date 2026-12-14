#include <KsAPI.h>
#include <ksConstants.h>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <locale>
#include <codecvt>
#include <filesystem>
#include <cmath>
#include <unistd.h>

using namespace ksapi;
static std::ofstream lg("/tmp/950920_writer.log", std::ios::out|std::ios::app);
static IKompasDocumentPtr g_doc{};
static int g_attempts=0;
static bool g_done=false;

static void logx(const std::string&s){ lg<<s<<std::endl; lg.flush(); }
static std::wstring w8(const std::string&s){
  std::wstring_convert<std::codecvt_utf8<wchar_t>> cv;
  return cv.from_bytes(s);
}
static std::string unhex(const std::string& h){
  std::string o; o.reserve(h.size()/2);
  auto v=[](char c)->int{ if(c>='0'&&c<='9') return c-'0'; if(c>='a'&&c<='f') return c-'a'+10; if(c>='A'&&c<='F') return c-'A'+10; return 0; };
  for(size_t i=0;i+1<h.size();i+=2) o.push_back(char((v(h[i])<<4)|v(h[i+1])));
  return o;
}
static std::vector<std::string> split(const std::string&s,char d='\t'){
  std::vector<std::string> v; std::string x; std::stringstream ss(s);
  while(std::getline(ss,x,d)) v.push_back(x);
  return v;
}
static bool ready2d(const IKompasDocumentPtr& doc, IKompasDocument2DPtr& d2, IViewPtr& view, IDrawingContainerPtr& dc){
  if(!doc){ logx("CTX_NO_DOC"); return false; }
  d2=doc;
  if(!d2){ logx("CTX_NO_DOC2D"); return false; }
  auto vm=d2->GetViewsAndLayersManager(); if(!vm){ logx("CTX_NO_VIEWS_MANAGER"); return false; }
  auto views=vm->GetViews(); if(!views){ logx("CTX_NO_VIEWS"); return false; }
  int vc=0; try{ vc=views->GetCount(); }catch(...){}
  logx("CTX_VIEW_COUNT="+std::to_string(vc));
  view=views->GetActiveView();
  if(!view && vc>0){
    try{ view=views->GetItem(0); }catch(...){}
  }
  if(!view){ logx("CTX_NO_VIEW"); return false; }
  try{ view->SetVisible(true); }catch(...){}
  try{ view->SetCurrent(true); }catch(...){}
  try{ view->Update(); }catch(...){}
  dc=view; if(!dc){ logx("CTX_NO_DRAWING_CONTAINER"); return false; }
  auto lines=dc->GetLineSegments(); if(!lines){ logx("CTX_NO_LINES_COLLECTION"); return false; }
  auto p=lines->Add(); if(!p){ logx("CTX_TEST_LINE_ADD_FAILED"); return false; }
  p->SetX1(-1000);p->SetY1(-1000);p->SetX2(-999);p->SetY2(-1000);p->SetStyle(ksCSConstruction);
  bool ok=p->Update();
  if(ok){ try{ p->Delete(); }catch(...){} }
  logx(std::string("CTX_TEST_LINE_UPDATE=")+(ok?"1":"0"));
  return ok;
}

extern "C" __attribute__((visibility("default")))
int run_950920_writer(){
  if(g_done) return 0;
  ++g_attempts;
  try{
    IApplication& app=GetKompasApplication();
    if(g_attempts==1){
      int ma=0,mi=0,re=0,bu=0; app.GetSystemVersion(ma,mi,re,bu);
      logx("APP=KOMPAS in-process");
      logx("VERSION="+std::to_string(ma)+"."+std::to_string(mi)+"."+std::to_string(re)+" BUILD="+std::to_string(bu));
    }
    app.SetHideMessage(ksHideMessageYes);
    auto lm=app.GetApplicationLicenseManager();
    bool lic2=lm && lm->IsKompasModuleActive(ksKompasModule2D);
    logx(std::string("TRY=")+std::to_string(g_attempts)+" LICENSE_2D="+(lic2?"1":"0"));

    // Do not gate document creation on IsKompasModuleActive().
    // In KOMPAS Study the built-in educational 2D entitlement is activated lazily
    // when the first drawing is actually created/opened.  Earlier runs waited for
    // LICENSE_2D to become true and therefore never triggered the module itself.
    auto docs=app.GetDocuments();
    if(!docs){ logx("DOCUMENTS_PENDING"); return g_attempts<180?3:1; }
    if(!g_doc){
      g_doc=docs->AddWithDefaultSettings(ksDocumentDrawing,false);
      logx(std::string("ADD_DEFAULT_DRAWING_HIDDEN=")+(g_doc?"1":"0"));
      if(!g_doc){
        g_doc=docs->AddWithDefaultSettings(ksDocumentDrawing,true);
        logx(std::string("ADD_DEFAULT_DRAWING_VISIBLE=")+(g_doc?"1":"0"));
      }
      if(!g_doc){
        g_doc=docs->Add(ksDocumentDrawing,false);
        logx(std::string("ADD_DRAWING_HIDDEN=")+(g_doc?"1":"0"));
      }
      if(!g_doc){
        g_doc=docs->Add(ksDocumentDrawing,true);
        logx(std::string("ADD_DRAWING_VISIBLE=")+(g_doc?"1":"0"));
      }
      if(!g_doc) return g_attempts<180?3:1;
    }

    IKompasDocument2DPtr d2{}; IViewPtr view{}; IDrawingContainerPtr dc{};
    if(!ready2d(g_doc,d2,view,dc)){
      logx("DRAWING_CONTEXT_PENDING");
      return g_attempts<180?3:1;
    }
    logx("DRAWING_CONTEXT_READY");

    try{ g_doc->SetAuthor(L"Качанова Полина Сергеевна"); }catch(...){}

    auto sheets=g_doc->GetLayoutSheets();
    if(!sheets||sheets->GetCount()<1){ logx("FAIL no layout sheet"); return 1; }
    auto sheet=sheets->GetItem(0); if(!sheet){ logx("FAIL sheet0"); return 1; }
    const std::wstring lyt=L"/opt/ascon/kompas3d-v25/Sys/GRAPHIC_2023.LYT";
    if(std::filesystem::exists(lyt)){
      sheet->SetLayoutLibraryFileName(lyt);
      sheet->SetLayoutStyleNumber(1);
    }
    auto fmt=sheet->GetFormat();
    if(!fmt){ logx("FAIL format"); return 1; }
    fmt->SetFormat(ksFormatA1);
    fmt->SetVerticalOrientation(false);
    if(!sheet->Update()) logx("WARN sheet update false");
    logx("SHEET=A1_LANDSCAPE");

    auto stamp=sheet->GetStamp();
    if(stamp){
      struct Cell{int n; const wchar_t* s;};
      Cell cells[]={
        {1,L"Главная схема электрических соединений\nподстанции горного района"},
        {2,L"Пз-423.01.19.00.00 Э3"},
        {6,L"б/м"},{8,L"1"},{9,L"ЮУрГУ\nКафедра ЭССиСЭ"},
        {110,L"Качанова"},{111,L"Заварухин"},{130,L"2026"},{131,L"2026"}
      };
      for(auto &c:cells){ try{ auto t=stamp->GetText(c.n); if(t)t->SetStr(c.s); }catch(...){} }
      stamp->Update();
    }

    auto lines=dc->GetLineSegments();
    auto circles=dc->GetCircles();
    auto texts=dc->GetDrawingTexts();
    if(!lines||!circles||!texts){ logx("FAIL collections"); return 1; }

    std::ifstream in("/tmp/950920_geom.tsv");
    if(!in){ logx("FAIL geom file"); return 1; }
    int nl=0,nc=0,nt=0,nf=0;
    std::string row;
    while(std::getline(in,row)){
      if(row.empty()) continue;
      auto p=split(row); if(p.empty()) continue;
      if(p[0]=="L" && p.size()>=6){
        auto o=lines->Add(); if(!o){logx("FAIL line add");return 1;}
        o->SetX1(std::stod(p[1]));o->SetY1(std::stod(p[2]));o->SetX2(std::stod(p[3]));o->SetY2(std::stod(p[4]));
        o->SetStyle(p[5]=="thick"?ksCSThick:ksCSNormal);
        if(!o->Update()){logx("FAIL line update");return 1;} ++nl;
      }else if(p[0]=="C" && p.size()>=4){
        auto o=circles->Add(); if(!o){logx("FAIL circle add");return 1;}
        o->SetXc(std::stod(p[1]));o->SetYc(std::stod(p[2]));o->SetRadius(std::stod(p[3]));o->SetStyle(ksCSNormal);
        if(!o->Update()){logx("FAIL circle update");return 1;} ++nc;
      }else if(p[0]=="F" && p.size()>=4){
        double x=std::stod(p[1]),y=std::stod(p[2]),r=std::stod(p[3]);
        for(double k: {1.0,0.72,0.44,0.18}){
          auto o=circles->Add(); if(!o){logx("FAIL dot add");return 1;}
          o->SetXc(x);o->SetYc(y);o->SetRadius(r*k);o->SetStyle(ksCSNormal);
          if(!o->Update()){logx("FAIL dot update");return 1;}
        } ++nf;
      }else if(p[0]=="T" && p.size()>=7){
        double x=std::stod(p[1]),y=std::stod(p[2]),h=std::stod(p[3]),ang=std::stod(p[5]);
        int align=std::stoi(p[4]);
        std::wstring ws=w8(unhex(p[6]));
        auto t=texts->Add(); if(!t){logx("FAIL text add");return 1;}
        t->SetX(x);t->SetY(y);
        if(std::abs(ang)>1e-9) t->SetAngle(ang);
        ITextPtr tx=t; if(!tx){logx("FAIL IText cast");return 1;}
        auto ln=tx->Add(); if(!ln){logx("FAIL text line");return 1;}
        try{ ln->SetAlign(static_cast<ksAlignEnum>(align)); }catch(...){}
        auto item=ln->Add(); if(!item){logx("FAIL text item");return 1;}
        item->SetStr(ws);
        ITextFontPtr font=item; if(font)font->SetHeight(h);
        if(!t->Update()){logx("FAIL text update");return 1;} ++nt;
      }
    }
    logx("CREATED_LINES="+std::to_string(nl));
    logx("CREATED_CIRCLES="+std::to_string(nc));
    logx("CREATED_TEXTS="+std::to_string(nt));
    logx("CREATED_DOTS="+std::to_string(nf));
    if(nl<400||nc<90||nt<70||nf<40){ logx("FAIL insufficient geometry"); return 1; }

    const std::wstring out=L"/tmp/950920_Схема_исправлено.cdw";
    std::filesystem::remove(out);
    if(!g_doc->SaveAs(out)){ logx("FAIL SaveAs CDW"); return 1; }
    logx("SAVEAS_CDW_PASS");
    if(!std::filesystem::exists(out)||std::filesystem::file_size(out)<10000){ logx("FAIL CDW size"); return 1; }

    if(!g_doc->Close(kdDoNotSaveChanges)){ logx("FAIL close"); return 1; }
    g_doc={};
    IKompasDocumentPtr reopened{};
    for(int i=0;i<30&&!reopened;i++){ reopened=docs->Open(out,true,true); if(!reopened) usleep(250000); }
    if(!reopened){ logx("FAIL reopen CDW"); return 1; }
    int dtype=reopened->GetDocumentType();
    logx("REOPEN_DOCUMENT_TYPE="+std::to_string(dtype));
    logx("EXPECTED_DOCUMENT_TYPE="+std::to_string((int)ksDocumentDrawing));
    if(dtype!=ksDocumentDrawing){ logx("FAIL wrong doctype"); return 1; }
    IKompasDocument2DPtr rd2=reopened;
    auto rvm=rd2?rd2->GetViewsAndLayersManager():IViewsAndLayersManagerPtr{};
    auto rvs=rvm?rvm->GetViews():IViewsPtr{};
    auto rv=rvs?rvs->GetActiveView():IViewPtr{};
    IDrawingContainerPtr rdc=rv;
    int rl=rdc?rdc->GetLineSegments()->GetCount():-1;
    int rc=rdc?rdc->GetCircles()->GetCount():-1;
    int rt=rdc?rdc->GetDrawingTexts()->GetCount():-1;
    logx("REOPEN_LINES="+std::to_string(rl));
    logx("REOPEN_CIRCLES="+std::to_string(rc));
    logx("REOPEN_TEXTS="+std::to_string(rt));
    if(rl<400||rc<200||rt<70){ logx("FAIL reopened counts"); return 1; }
    reopened->Save();
    reopened->Close(kdDoNotSaveChanges);
    logx("CDW_SIZE="+std::to_string(std::filesystem::file_size(out)));
    logx("RESULT=PASS_NATIVE_950920_CDW");
    g_done=true;
    return 0;
  }catch(const std::exception&e){
    logx(std::string("EXCEPTION=")+e.what());
  }catch(...){
    logx("EXCEPTION=unknown");
  }
  return 1;
}
