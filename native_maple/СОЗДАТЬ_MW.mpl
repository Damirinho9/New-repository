restart:
with(DocumentTools):
with(DocumentTools:-Layout):
Edir := Equation('currentdir(worksheetdir)',style=TwoDimInput,executable=true):
Tdir := Textfield(Edir,alignment=left,prompt=">",style=MapleInput):
E1 := Equation('read("ЛР_1.mpl")',style=TwoDimInput,executable=true):
W1 := Worksheet(
        Group(Input(Textfield("Лабораторная работа 1. ДПТ независимого возбуждения",alignment=left,style=Text))),
        Group(Input(Tdir)),
        Group(Input(Textfield(E1,alignment=left,prompt=">",style=MapleInput)))
      ):
FileTools:-Text:-WriteFile("ЛР_1.mw",ContentToString(W1)):
E2 := Equation('read("ЛР_2.mpl")',style=TwoDimInput,executable=true):
W2 := Worksheet(
        Group(Input(Textfield("Лабораторная работа 2. Генератор последовательного возбуждения",alignment=left,style=Text))),
        Group(Input(Tdir)),
        Group(Input(Textfield(E2,alignment=left,prompt=">",style=MapleInput)))
      ):
FileTools:-Text:-WriteFile("ЛР_2.mw",ContentToString(W2)):
E3 := Equation('read("ЛР_3.mpl")',style=TwoDimInput,executable=true):
W3 := Worksheet(
        Group(Input(Textfield("Лабораторная работа 3. Установившиеся режимы трансформатора",alignment=left,style=Text))),
        Group(Input(Tdir)),
        Group(Input(Textfield(E3,alignment=left,prompt=">",style=MapleInput)))
      ):
FileTools:-Text:-WriteFile("ЛР_3.mw",ContentToString(W3)):
printf("Созданы ЛР_1.mw, ЛР_2.mw, ЛР_3.mw\n"):
