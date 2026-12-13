param(
  [Parameter(Mandatory=$true)][object]$App,
  [Parameter(Mandatory=$true)][string]$OutDir,
  [Parameter(Mandatory=$true)][string]$WorkDir
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

New-Item -ItemType Directory -Force $OutDir | Out-Null
New-Item -ItemType Directory -Force $WorkDir | Out-Null
$LogPath = Join-Path $WorkDir 'build-validation.txt'
Remove-Item $LogPath -ErrorAction SilentlyContinue

function Log([string]$s) {
  $s | Tee-Object -FilePath $LogPath -Append
}
function Q([string]$s) {
  if ($null -eq $s) { return "NULL" }
  return "'" + $s.Replace("'","''") + "'"
}
function D([datetime]$d) {
  return "#" + $d.ToString("MM/dd/yyyy",[Globalization.CultureInfo]::InvariantCulture) + "#"
}
function Exec([object]$db,[string]$sql) {
  $db.Execute($sql,128)
}
function Add-Relation([object]$db,[string]$name,[string]$parent,[string]$parentField,[string]$child,[string]$childField,[int]$attrs=0) {
  $rel = $db.CreateRelation($name,$parent,$child,$attrs)
  $fld = $rel.CreateField($parentField)
  $fld.ForeignName = $childField
  $rel.Fields.Append($fld)
  $db.Relations.Append($rel)
}
function Add-Query([object]$db,[string]$name,[string]$sql) {
  $q = $db.CreateQueryDef($name,$sql)
  $q.Close()
}
function Save-Rename-Form([object]$app,[object]$form,[string]$desired) {
  $tmp = $form.Name
  $app.DoCmd.Save(2,$tmp)
  $app.DoCmd.Close(2,$tmp,1)
  $app.DoCmd.Rename($desired,2,$tmp)
}
function Save-Rename-Report([object]$app,[object]$report,[string]$desired) {
  $tmp = $report.Name
  $app.DoCmd.Save(3,$tmp)
  $app.DoCmd.Close(3,$tmp,1)
  $app.DoCmd.Rename($desired,3,$tmp)
}
function New-SimpleForm([object]$app,[string]$name,[string]$source,[object[]]$fields,[bool]$continuous=$false,[string]$oleField='') {
  $f = $app.CreateForm()
  $f.RecordSource = $source
  $f.Caption = $name
  if ($continuous) { $f.DefaultView = 1 } else { $f.DefaultView = 0 }
  $y = 400
  foreach($field in $fields) {
    $label = $app.CreateControl($f.Name,100,0,'','',400,$y,2100,300)
    $label.Caption = $field
    if ($field -eq $oleField) {
      $ctl = $app.CreateControl($f.Name,108,0,'',$field,2700,$y,4200,1600)
      $ctl.Name = 'oleFlag'
      $ctl.SizeMode = 3
      $y += 1800
    } elseif ($field -eq 'Пол') {
      $ctl = $app.CreateControl($f.Name,106,0,'',$field,2700,$y,400,300)
      $y += 450
    } else {
      $ctl = $app.CreateControl($f.Name,109,0,'',$field,2700,$y,4200,330)
      $y += 450
    }
  }
  $f.Section(0).Height = [Math]::Max($y+300,1800)
  Save-Rename-Form $app $f $name
}
function New-TabularReport([object]$app,[string]$name,[string]$source,[object[]]$fields) {
  $r = $app.CreateReport()
  $r.RecordSource = $source
  $r.Caption = $name
  $x = 250
  foreach($field in $fields) {
    $w = 1700
    if($field -match 'температура|осадков|устройство|Национальность|Религия') { $w = 2500 }
    try {
      $lab = $app.CreateReportControl($r.Name,100,3,'','',$x,100,$w,280)
      $lab.Caption = $field
    } catch {
      $lab = $app.CreateReportControl($r.Name,100,0,'','',$x,50,$w,250)
      $lab.Caption = $field
    }
    $ctl = $app.CreateReportControl($r.Name,109,0,'',$field,$x,380,$w,300)
    $x += $w + 100
  }
  $r.Section(0).Height = 760
  Save-Rename-Report $app $r $name
}
function New-ColumnReport([object]$app,[string]$name,[string]$source,[object[]]$fields) {
  $r = $app.CreateReport()
  $r.RecordSource = $source
  $r.Caption = $name
  $y=250
  foreach($field in $fields) {
    $lab=$app.CreateReportControl($r.Name,100,0,'','',300,$y,2400,280)
    $lab.Caption=$field
    $ctl=$app.CreateReportControl($r.Name,109,0,'',$field,2800,$y,4300,300)
    $y+=400
  }
  $r.Section(0).Height=$y+200
  Save-Rename-Report $app $r $name
}
function New-FlagBitmaps([string]$dir) {
  Add-Type -AssemblyName System.Drawing
  New-Item -ItemType Directory -Force $dir | Out-Null
  $maps = @{}
  $specs = @(
    @('Австралия','australia'),@('Австрия','austria'),@('Аргентина','argentina'),@('Боливия','bolivia'),
    @('Египет','egypt'),@('Израиль','israel'),@('Индия','india'),@('Италия','italy'),@('Южная Корея','south_korea'),@('Япония','japan')
  )
  foreach($sp in $specs) {
    $country=$sp[0];$base=$sp[1]
    $bmp=New-Object System.Drawing.Bitmap 300,180
    $g=[System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $white=[System.Drawing.Brushes]::White
    $red=[System.Drawing.Brushes]::Red
    $blue=[System.Drawing.Brushes]::Blue
    $green=[System.Drawing.Brushes]::Green
    $yellow=[System.Drawing.Brushes]::Gold
    $black=[System.Drawing.Brushes]::Black
    switch($country) {
      'Австрия' {
        $g.FillRectangle($red,0,0,300,60);$g.FillRectangle($white,0,60,300,60);$g.FillRectangle($red,0,120,300,60)
      }
      'Аргентина' {
        $sky=New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(90,180,245))
        $g.FillRectangle($sky,0,0,300,60);$g.FillRectangle($white,0,60,300,60);$g.FillRectangle($sky,0,120,300,60);$g.FillEllipse($yellow,135,75,30,30);$sky.Dispose()
      }
      'Боливия' {
        $g.FillRectangle($red,0,0,300,60);$g.FillRectangle($yellow,0,60,300,60);$g.FillRectangle($green,0,120,300,60)
      }
      'Египет' {
        $g.FillRectangle($red,0,0,300,60);$g.FillRectangle($white,0,60,300,60);$g.FillRectangle($black,0,120,300,60);$g.FillRectangle($yellow,142,78,16,24)
      }
      'Израиль' {
        $g.FillRectangle($white,0,0,300,180);$g.FillRectangle($blue,0,28,300,12);$g.FillRectangle($blue,0,140,300,12)
        $pen=New-Object System.Drawing.Pen ([System.Drawing.Color]::Blue),5
        $g.DrawPolygon($pen,@([Drawing.Point]::new(150,60),[Drawing.Point]::new(120,115),[Drawing.Point]::new(180,115)))
        $g.DrawPolygon($pen,@([Drawing.Point]::new(150,120),[Drawing.Point]::new(120,65),[Drawing.Point]::new(180,65)));$pen.Dispose()
      }
      'Индия' {
        $orange=New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255,153,51))
        $g.FillRectangle($orange,0,0,300,60);$g.FillRectangle($white,0,60,300,60);$g.FillRectangle($green,0,120,300,60)
        $pen=New-Object System.Drawing.Pen ([System.Drawing.Color]::Navy),4;$g.DrawEllipse($pen,135,75,30,30);$pen.Dispose();$orange.Dispose()
      }
      'Италия' {
        $g.FillRectangle($green,0,0,100,180);$g.FillRectangle($white,100,0,100,180);$g.FillRectangle($red,200,0,100,180)
      }
      'Южная Корея' {
        $g.FillRectangle($white,0,0,300,180);$g.FillPie($red,120,60,60,60,180,180);$g.FillPie($blue,120,60,60,60,0,180)
        $pen=New-Object System.Drawing.Pen ([System.Drawing.Color]::Black),6
        $g.DrawLine($pen,45,45,85,65);$g.DrawLine($pen,45,60,85,80);$g.DrawLine($pen,215,100,255,120);$g.DrawLine($pen,215,115,255,135);$pen.Dispose()
      }
      'Япония' {
        $g.FillRectangle($white,0,0,300,180);$g.FillEllipse($red,105,45,90,90)
      }
      'Австралия' {
        $navy=New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(0,40,104))
        $g.FillRectangle($navy,0,0,300,180)
        $g.FillRectangle($white,0,0,120,70);$g.FillRectangle($blue,0,0,120,70)
        $penW=New-Object System.Drawing.Pen ([System.Drawing.Color]::White),14
        $penR=New-Object System.Drawing.Pen ([System.Drawing.Color]::Red),7
        $g.DrawLine($penW,0,0,120,70);$g.DrawLine($penW,120,0,0,70);$g.DrawLine($penR,0,0,120,70);$g.DrawLine($penR,120,0,0,70)
        $g.FillRectangle($white,52,0,16,70);$g.FillRectangle($white,0,27,120,16);$g.FillRectangle($red,57,0,6,70);$g.FillRectangle($red,0,32,120,6)
        foreach($pt in @(@(220,45),@(250,90),@(200,125),@(260,145),@(150,105))) {$g.FillEllipse($white,$pt[0],$pt[1],10,10)}
        $penW.Dispose();$penR.Dispose();$navy.Dispose()
      }
    }
    $path=Join-Path $dir ($base+'.bmp')
    $bmp.Save($path,[System.Drawing.Imaging.ImageFormat]::Bmp)
    $g.Dispose();$bmp.Dispose()
    $maps[$country]=$path
  }
  return $maps
}

function Build-Kadry([object]$app,[string]$path) {
  if(Test-Path $path){Remove-Item $path -Force}
  $app.NewCurrentDatabase($path)
  $db=$app.CurrentDb()
  Log 'KADRY: database created'

  Exec $db "CREATE TABLE [Должности] ([Код должности] COUNTER CONSTRAINT [PK_Должности] PRIMARY KEY, [Должность] TEXT(100), [Оклад] MONEY)"
  Exec $db "CREATE TABLE [Отделы] ([Код отдела] COUNTER CONSTRAINT [PK_Отделы] PRIMARY KEY, [Отдел] TEXT(100), [Телефон_отдела] TEXT(30))"
  Exec $db "CREATE TABLE [Сотрудники] ([Код сотрудника] COUNTER CONSTRAINT [PK_Сотрудники] PRIMARY KEY, [Фамилия] TEXT(80), [Имя] TEXT(80), [Отчество] TEXT(80), [Адрес] TEXT(180), [Телефон_дом] TEXT(40), [Дети] SMALLINT, [Дата_рожд] DATETIME, [Семейное_положение] SMALLINT, [Пол] BIT, [Надбавка] MONEY, [Код отдела] INTEGER, [Код должности] INTEGER)"
  foreach($r in @(
    @('Управляющий',50000),@('Заместитель управляющего',40000),@('Ведущий специалист',30000),@('Специалист',20000)
  )) { Exec $db ("INSERT INTO [Должности] ([Должность],[Оклад]) VALUES ("+(Q $r[0])+","+$r[1]+")") }
  foreach($r in @(
    @('Кредитный','334'),@('Валютный','335'),@('Юридический','336'),@('Отдел кадров','337'),@('Информационный','338')
  )) { Exec $db ("INSERT INTO [Отделы] ([Отдел],[Телефон_отдела]) VALUES ("+(Q $r[0])+","+(Q $r[1])+")") }

  $people=@(
    @('Иванов','Иван','Васильевич','ул. Пушкина, д. 2, кв. 15','8-914-46-47-485',2,'1960-01-01',2,$true,300,1,1),
    @('Петрова','Надежда','Юрьевна','ул. Ленина, д. 8, кв. 46','8-965-45-23-654',2,'1965-06-15',2,$false,250,1,2),
    @('Сурков','Роман','Викторович','ул. Лесная, д. 45, кв. 9','8-965-498-88-88',3,'1970-07-15',2,$true,400,1,2),
    @('Иванова','Ольга','Дмитриевна','ул. Свободы, д. 456, кв. 145','8-913-759-86-42',1,'1975-04-02',2,$false,100,1,3),
    @('Василькова','Елена','Андреевна','ул. Ленина, д. 46, кв. 14','8-945-789-99-91',2,'1979-03-24',2,$false,50,1,3),
    @('Кошкин','Максим','Викторович','ул. Морская, д. 15, кв. 48','8-913-457-78-12',1,'1980-09-15',2,$true,300,1,3),
    @('Лапкина','Марина','Сергеевна','ул. Пушкина, д. 45, кв. 18','8-915-465-96-96',0,'1988-12-20',1,$false,120,1,4),
    @('Цветкова','Анна','Викторовна','ул. Морская, д. 26, кв. 22','8-916-456-89-78',1,'1985-11-26',2,$false,50,1,4),
    @('Орлов','Алексей','Петрович','ул. Садовая, д. 8, кв. 21','8-916-111-10-01',2,'1972-02-11',2,$true,280,2,1),
    @('Соколова','Ирина','Владимировна','ул. Полевая, д. 18, кв. 7','8-916-111-10-02',1,'1974-08-03',2,$false,220,2,2),
    @('Морозов','Денис','Олегович','ул. Центральная, д. 5, кв. 12','8-916-111-10-03',1,'1981-05-17',2,$true,160,2,3),
    @('Федорова','Оксана','Игоревна','ул. Молодежная, д. 14, кв. 28','8-916-111-10-04',0,'1984-10-09',1,$false,140,2,3),
    @('Громов','Павел','Сергеевич','ул. Школьная, д. 22, кв. 31','8-916-111-10-05',2,'1987-01-28',2,$true,90,2,4),
    @('Беляева','Татьяна','Алексеевна','ул. Заречная, д. 7, кв. 19','8-916-111-10-06',0,'1990-06-12',1,$false,80,2,4),
    @('Кузнецов','Андрей','Михайлович','ул. Набережная, д. 9, кв. 4','8-916-111-20-01',2,'1971-09-21',2,$true,310,3,1),
    @('Новикова','Екатерина','Романовна','ул. Комсомольская, д. 41, кв. 16','8-916-111-20-02',2,'1976-03-13',2,$false,210,3,2),
    @('Зайцев','Олег','Николаевич','ул. Парковая, д. 11, кв. 32','8-916-111-20-03',1,'1980-12-05',2,$true,170,3,3),
    @('Егорова','Людмила','Викторовна','ул. Луговая, д. 26, кв. 6','8-916-111-20-04',1,'1983-07-30',2,$false,150,3,3),
    @('Крылов','Владислав','Ильич','ул. Гагарина, д. 3, кв. 15','8-916-111-20-05',0,'1988-11-19',1,$true,100,3,4),
    @('Макарова','Светлана','Геннадьевна','ул. Чехова, д. 17, кв. 25','8-916-111-20-06',1,'1991-04-07',2,$false,95,3,4),
    @('Смирнова','Наталья','Павловна','ул. Мира, д. 10, кв. 10','8-916-111-30-01',2,'1973-05-08',2,$false,270,4,1),
    @('Волков','Сергей','Анатольевич','ул. Советская, д. 33, кв. 22','8-916-111-30-02',2,'1978-10-22',2,$true,205,4,2),
    @('Киселева','Мария','Игоревна','ул. Южная, д. 13, кв. 8','8-916-111-30-03',1,'1985-02-14',2,$false,135,4,3),
    @('Тихонов','Илья','Андреевич','ул. Восточная, д. 27, кв. 9','8-916-111-30-04',0,'1989-09-09',1,$true,85,4,4),
    @('Романова','Дарья','Сергеевна','ул. Северная, д. 6, кв. 17','8-916-111-30-05',0,'1992-01-25',1,$false,75,4,4),
    @('Лебедев','Алексей','Викторович','ул. Новая, д. 1, кв. 3','8-916-111-40-01',2,'1975-12-18',2,$true,290,5,1),
    @('Ковалева','Юлия','Олеговна','ул. Цветочная, д. 19, кв. 11','8-916-111-40-02',1,'1981-06-06',2,$false,200,5,2),
    @('Гусев','Никита','Романович','ул. Строителей, д. 25, кв. 20','8-916-111-40-03',0,'1988-03-04',1,$true,90,5,4),
    @('Павлова','Алёна','Игоревна','ул. Березовая, д. 12, кв. 24','8-916-111-40-04',0,'1993-08-16',1,$false,80,5,4)
  )
  foreach($p in $people) {
    $sex = if($p[8]){-1}else{0}
    $sql="INSERT INTO [Сотрудники] ([Фамилия],[Имя],[Отчество],[Адрес],[Телефон_дом],[Дети],[Дата_рожд],[Семейное_положение],[Пол],[Надбавка],[Код отдела],[Код должности]) VALUES ("+
      (Q $p[0])+","+(Q $p[1])+","+(Q $p[2])+","+(Q $p[3])+","+(Q $p[4])+","+$p[5]+","+(D ([datetime]$p[6]))+","+$p[7]+","+$sex+","+$p[9]+","+$p[10]+","+$p[11]+")"
    Exec $db $sql
  }
  Add-Relation $db 'Должности_Сотрудники' 'Должности' 'Код должности' 'Сотрудники' 'Код должности' 0
  Add-Relation $db 'Отделы_Сотрудники' 'Отделы' 'Код отдела' 'Сотрудники' 'Код отдела' 0

  Add-Query $db 'Запрос_Все сотрудники' "SELECT Сотрудники.Фамилия, Сотрудники.Имя, Отделы.Отдел, Должности.Должность, Сотрудники.Надбавка FROM (Отделы INNER JOIN Сотрудники ON Отделы.[Код отдела]=Сотрудники.[Код отдела]) INNER JOIN Должности ON Сотрудники.[Код должности]=Должности.[Код должности];"
  Add-Query $db 'Запрос_Все сотрудники_сорт' "SELECT * FROM [Запрос_Все сотрудники] ORDER BY Отдел, Надбавка DESC;"

  New-SimpleForm $app 'Штатное расписание' 'Должности' @('Код должности','Должность','Оклад') $true
  New-SimpleForm $app 'Структура организации' 'Отделы' @('Код отдела','Отдел','Телефон_отдела') $true
  New-SimpleForm $app 'Карточка сотрудника' 'Сотрудники' @('Код сотрудника','Фамилия','Имя','Отчество','Адрес','Телефон_дом','Дети','Дата_рожд','Семейное_положение','Пол','Надбавка','Код отдела','Код должности') $false

  $r=$app.CreateReport()
  $r.RecordSource='Запрос_Все сотрудники_сорт'
  $r.Caption='Отчет_надбавки сотрудников'
  $tmp=$r.Name
  try {
    $idx=$app.CreateGroupLevel($tmp,'Отдел',1,0)
    $r.Section(5).Height=450
    $lab=$app.CreateReportControl($tmp,100,5,'','',300,50,1200,280);$lab.Caption='Отдел:'
    $ctl=$app.CreateReportControl($tmp,109,5,'','Отдел',1600,50,3000,300)
  } catch { Log ("KADRY: group header warning: "+$_.Exception.Message) }
  $x=300
  foreach($field in @('Фамилия','Имя','Должность','Надбавка')) {
    $lab=$app.CreateReportControl($tmp,100,0,'','',$x,50,1800,250);$lab.Caption=$field
    $ctl=$app.CreateReportControl($tmp,109,0,'',$field,$x,330,1800,300)
    $x+=1900
  }
  $r.Section(0).Height=700
  Save-Rename-Report $app $r 'Отчет_надбавки сотрудников'

  $cnt=$app.DCount('*','Сотрудники')
  Log ("KADRY: employees="+$cnt)
  Log ("KADRY: forms="+$app.CurrentProject.AllForms.Count+" reports="+$app.CurrentProject.AllReports.Count+" queries="+$app.CurrentData.AllQueries.Count)
  $app.CloseCurrentDatabase()
}

function Build-Geo([object]$app,[string]$path,[string]$flagDir) {
  if(Test-Path $path){Remove-Item $path -Force}
  $app.NewCurrentDatabase($path)
  $db=$app.CurrentDb()
  Log 'GEO: database created'

  Exec $db "CREATE TABLE [Атлас мира] ([Страна] TEXT(50) CONSTRAINT [PK_Атлас] PRIMARY KEY, [Столица] TEXT(80), [Часть света] TEXT(50), [Площадь, кв км] INTEGER, [Денежная единица] TEXT(50), [Рельеф] TEXT(80), [Тип экономики] TEXT(80))"
  Exec $db "CREATE TABLE [Климат] ([Код климата] COUNTER CONSTRAINT [PK_Климат] PRIMARY KEY, [Страна] TEXT(50), [Регион] TEXT(30), [Средняя температура июля] SMALLINT, [Средняя температура января] SMALLINT, [Среднегодовой уровень осадков, мм] INTEGER)"
  Exec $db "CREATE TABLE [Население] ([Страна] TEXT(50) CONSTRAINT [PK_Население] PRIMARY KEY, [Численность чел] INTEGER, [Плотность чел/кв км] INTEGER, [Религия] TEXT(150), [Национальность] TEXT(150))"
  Exec $db "CREATE TABLE [О государстве] ([Страна] TEXT(50) CONSTRAINT [PK_Государство] PRIMARY KEY, [Государственное устройство] TEXT(100), [Государственный язык] TEXT(100), [Флаг] IMAGE)"

  $atlas=@(
    @('Израиль','Тель-Авив','Азия',20770,'шекель','равнинный','индустриально-аграрная'),
    @('Австрия','Вена','Европа',83900,'Евро','горный','сфера услуг'),
    @('Южная Корея','Сеул','Азия',99400,'вона','горно-равнинный','индустриальная'),
    @('Италия','Рим','Европа',301300,'Евро','горный','индустриальная'),
    @('Япония','Токио','Азия',377873,'иена','горный','индустриальная'),
    @('Египет','Каир','Африка',1001450,'фунт','горно-равнинный','аграрная'),
    @('Боливия','Ла-Пас','Америка',1098600,'боливиано','горный','аграрная'),
    @('Аргентина','Буэнос-Айрес','Америка',2766890,'песо','горно-равнинный','аграрная'),
    @('Индия','Нью-Дели','Азия',3287600,'рупия','горно-равнинный','аграрная'),
    @('Австралия','Канберра','Австралия',7686850,'доллар','горно-равнинный','индустриальная')
  )
  foreach($r in $atlas){Exec $db ("INSERT INTO [Атлас мира] VALUES ("+(Q $r[0])+","+(Q $r[1])+","+(Q $r[2])+","+$r[3]+","+(Q $r[4])+","+(Q $r[5])+","+(Q $r[6])+")")}

  $climate=@(
    @('Австралия','',22,34,500),@('Австрия','',20,-3,900),@('Аргентина','юг',1,9,200),@('Аргентина','север',18,28,500),
    @('Боливия','',18,28,2000),@('Египет','',35,25,100),@('Израиль','',30,15,500),@('Индия','',28,20,2500),
    @('Италия','север',20,3,1500),@('Италия','юг',27,11,1000),@('Южная Корея','',26,0,1300),@('Япония','север',19,-10,1200),@('Япония','юг',28,16,1500)
  )
  foreach($r in $climate){Exec $db ("INSERT INTO [Климат] ([Страна],[Регион],[Средняя температура июля],[Средняя температура января],[Среднегодовой уровень осадков, мм]) VALUES ("+(Q $r[0])+","+(Q $r[1])+","+$r[2]+","+$r[3]+","+$r[4]+")")}

  $pop=@(
    @('Австралия',19731000,2,'христианство, ислам, иудаизм','английские потомки'),
    @('Австрия',8100000,96,'христианство','австрийцы'),
    @('Аргентина',38740000,14,'христианство','испанцы, индейцы, метисы'),
    @('Боливия',8300000,7,'христианство','индейцы, метисы'),
    @('Египет',70712000,70,'ислам','египтяне'),
    @('Израиль',6029000,290,'иудаизм, христианство','евреи'),
    @('Индия',1045845000,318,'индуизм','индийцы'),
    @('Италия',57600000,191,'христианство','итальянцы'),
    @('Южная Корея',48289000,485,'буддизм, христианство','корейцы'),
    @('Япония',126700000,335,'буддизм, конфуцианство','японцы')
  )
  foreach($r in $pop){Exec $db ("INSERT INTO [Население] VALUES ("+(Q $r[0])+","+$r[1]+","+$r[2]+","+(Q $r[3])+","+(Q $r[4])+")")}

  $state=@(
    @('Австралия','конституционная монархия','английский'),@('Австрия','республика','немецкий'),@('Аргентина','республика','испанский'),
    @('Боливия','республика','испанский'),@('Египет','республика','арабский'),@('Израиль','парламентская демократия','иврит, арабский'),
    @('Индия','республика','хинди, английский'),@('Италия','республика','итальянский'),@('Южная Корея','республика','корейский'),@('Япония','конституционная монархия','японский')
  )
  foreach($r in $state){Exec $db ("INSERT INTO [О государстве] ([Страна],[Государственное устройство],[Государственный язык]) VALUES ("+(Q $r[0])+","+(Q $r[1])+","+(Q $r[2])+")")}

  Add-Relation $db 'Атлас_Климат' 'Атлас мира' 'Страна' 'Климат' 'Страна' 4352
  Add-Relation $db 'Атлас_Население' 'Атлас мира' 'Страна' 'Население' 'Страна' 4352
  Add-Relation $db 'Атлас_Государство' 'Атлас мира' 'Страна' 'О государстве' 'Страна' 4352

  Add-Query $db 'Запрос по странам' "SELECT [Страна],[Столица],[Часть света] FROM [Атлас мира];"
  Add-Query $db 'Наибольшие страны' "SELECT [Страна],[Столица],[Часть света],[Площадь, кв км] FROM [Атлас мира] WHERE [Площадь, кв км]>1000000;"
  Add-Query $db 'Наименьшие страны' "SELECT [Страна],[Столица],[Часть света],[Площадь, кв км] FROM [Атлас мира] WHERE [Площадь, кв км]<1000000;"
  Add-Query $db 'Влажные страны' "SELECT * FROM [Климат] WHERE [Среднегодовой уровень осадков, мм]>1000;"
  Add-Query $db 'Засушливые страны' "SELECT * FROM [Климат] WHERE [Среднегодовой уровень осадков, мм]<1000;"
  Add-Query $db 'Теплые страны' "SELECT * FROM [Климат] WHERE ([Средняя температура января]>18 AND [Средняя температура июля]>25) OR ([Средняя температура января]>25 AND [Средняя температура июля]>18);"
  Add-Query $db 'Самые жаркие страны' "SELECT [Страна],[Регион],[Средняя температура июля],[Средняя температура января],[Среднегодовой уровень осадков, мм] FROM [Климат] WHERE [Средняя температура июля]>20 AND [Средняя температура января]>20;"
  Add-Query $db 'Устройство' "SELECT * FROM [О государстве] WHERE [Государственное устройство]='республика';"
  Add-Query $db 'Фильтр_Европа' "SELECT * FROM [Атлас мира] WHERE [Часть света]='Европа';"
  Add-Query $db 'Фильтр_Азия' "SELECT * FROM [Атлас мира] WHERE [Часть света]='Азия';"
  Add-Query $db 'Фильтр_Америка' "SELECT * FROM [Атлас мира] WHERE [Часть света]='Америка';"
  Add-Query $db 'Фильтр_Площадь_00' "SELECT * FROM [Атлас мира] WHERE CStr([Площадь, кв км]) Like '*00';"
  Add-Query $db 'Фильтр_Площадь_00_И' "SELECT * FROM [Атлас мира] WHERE CStr([Площадь, кв км]) Like '*00' AND [Страна] Like 'И*';"
  Add-Query $db 'Фильтр_Евро_Иена' "SELECT * FROM [Атлас мира] WHERE [Денежная единица] IN ('Евро','иена');"
  Add-Query $db 'Фильтр_Христиане' "SELECT * FROM [Население] WHERE [Религия] Like '*христианство*';"
  Add-Query $db 'Фильтр_Австрийцы_Корейцы' "SELECT * FROM [Население] WHERE [Национальность] IN ('австрийцы','корейцы');"
  Add-Query $db 'Политическая география_источник' "SELECT [Атлас мира].[Страна],[Атлас мира].[Столица],[О государстве].[Государственное устройство],[О государстве].[Государственный язык],[О государстве].[Флаг] FROM [Атлас мира] INNER JOIN [О государстве] ON [Атлас мира].[Страна]=[О государстве].[Страна];"

  New-SimpleForm $app 'Атлас мира' 'Атлас мира' @('Страна','Столица','Часть света','Площадь, кв км','Денежная единица','Рельеф','Тип экономики') $false
  New-SimpleForm $app 'Климат' 'Климат' @('Код климата','Страна','Регион','Средняя температура июля','Средняя температура января','Среднегодовой уровень осадков, мм') $false
  New-SimpleForm $app 'Население' 'Население' @('Страна','Численность чел','Плотность чел/кв км','Религия','Национальность') $false
  New-SimpleForm $app 'О государстве' 'О государстве' @('Страна','Государственное устройство','Государственный язык','Флаг') $false 'Флаг'
  New-SimpleForm $app 'Политическая география' 'Политическая география_источник' @('Страна','Столица','Государственное устройство','Государственный язык','Флаг') $false 'Флаг'
  New-SimpleForm $app 'Экономическая география' 'Атлас мира' @('Страна','Тип экономики','Денежная единица') $false
  New-SimpleForm $app 'Физическая география_Климат' 'Климат' @('Страна','Регион','Средняя температура июля','Средняя температура января','Среднегодовой уровень осадков, мм') $true

  $fm=$app.CreateForm()
  $fm.RecordSource='Атлас мира';$fm.Caption='Физическая география';$fm.DefaultView=0
  $y=300
  foreach($field in @('Страна','Часть света','Площадь, кв км','Рельеф')){
    $lab=$app.CreateControl($fm.Name,100,0,'','',300,$y,1900,280);$lab.Caption=$field
    $ctl=$app.CreateControl($fm.Name,109,0,'',$field,2300,$y,3500,300);$y+=420
  }
  $sub=$app.CreateControl($fm.Name,112,0,'','',300,$y,7000,2600)
  $sub.SourceObject='Form.Физическая география_Климат'
  $sub.LinkMasterFields='Страна';$sub.LinkChildFields='Страна'
  $fm.Section(0).Height=$y+2900
  Save-Rename-Form $app $fm 'Физическая география'

  New-TabularReport $app 'Самые жаркие страны' 'Самые жаркие страны' @('Страна','Регион','Средняя температура июля','Средняя температура января','Среднегодовой уровень осадков, мм')
  New-ColumnReport $app 'Население' 'Население' @('Страна','Численность чел','Плотность чел/кв км','Религия','Национальность')
  New-TabularReport $app 'Республики' 'Устройство' @('Страна','Государственное устройство','Государственный язык')

  $flags=New-FlagBitmaps $flagDir
  $oleOk=0;$oleFail=0
  try {
    $app.DoCmd.OpenForm('О государстве',0)
    $form=$app.Forms.Item('О государстве')
    foreach($country in $flags.Keys){
      try{
        $rs=$form.RecordsetClone
        $criteria="[Страна]=" + (Q $country)
        $rs.FindFirst($criteria)
        if(-not $rs.NoMatch){
          $form.Bookmark=$rs.Bookmark
          $ole=$form.Controls.Item('oleFlag')
          $ole.OLETypeAllowed=1
          $ole.Class='Paint.Picture'
          $ole.SourceDoc=$flags[$country]
          $ole.Action=0
          if($form.Dirty){$form.Dirty=$false}
          $oleOk++
        }
        $rs.Close()
      }catch{
        $oleFail++
        Log ("GEO: OLE fail "+$country+" :: "+$_.Exception.Message)
      }
    }
    $app.DoCmd.Close(2,'О государстве',1)
  } catch { Log ("GEO: OLE loader failed :: "+$_.Exception.Message) }
  Log ("GEO: OLE embedded="+$oleOk+" failed="+$oleFail)

  $cntA=$app.DCount('*','Атлас мира');$cntC=$app.DCount('*','Климат');$cntP=$app.DCount('*','Население');$cntS=$app.DCount('*','О государстве')
  Log ("GEO: counts atlas="+$cntA+" climate="+$cntC+" population="+$cntP+" state="+$cntS)
  Log ("GEO: forms="+$app.CurrentProject.AllForms.Count+" reports="+$app.CurrentProject.AllReports.Count+" queries="+$app.CurrentData.AllQueries.Count)
  $app.CloseCurrentDatabase()
}

$kadry=Join-Path $OutDir 'Кадры.accdb'
$geo=Join-Path $OutDir 'Географическая.accdb'
$flagDir=Join-Path $WorkDir 'flags'

Build-Kadry $App $kadry
Build-Geo $App $geo $flagDir

foreach($dbPath in @($kadry,$geo)){
  try{
    $App.OpenCurrentDatabase($dbPath)
    Log ("VERIFY OPEN PASS: "+[IO.Path]::GetFileName($dbPath))
    Log ("VERIFY objects forms="+$App.CurrentProject.AllForms.Count+" reports="+$App.CurrentProject.AllReports.Count+" queries="+$App.CurrentData.AllQueries.Count)
    foreach($f in $App.CurrentProject.AllForms){ try{$App.DoCmd.OpenForm($f.Name,0);$App.DoCmd.Close(2,$f.Name,0)}catch{Log("VERIFY FORM FAIL "+$f.Name+" :: "+$_.Exception.Message)} }
    foreach($r in $App.CurrentProject.AllReports){ try{$App.DoCmd.OpenReport($r.Name,2);$App.DoCmd.Close(3,$r.Name,0)}catch{Log("VERIFY REPORT FAIL "+$r.Name+" :: "+$_.Exception.Message)} }
    $App.CloseCurrentDatabase()
  }catch{Log("VERIFY DB FAIL "+$dbPath+" :: "+$_.Exception.Message)}
}
Log 'BUILD COMPLETE'
