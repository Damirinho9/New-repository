import java.io.BufferedWriter;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.*;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public final class CreateAccessDb {
    private static final String DB_NAME = "7351919_Дела_отдела_дознания.accdb";

    private record CaseRow(String number, LocalDate date, String article, String status, LocalDate deadline) {}
    private record PersonRow(int caseId, String fio, String role, LocalDate birth) {}
    private record DocRow(int caseId, String title, String type, LocalDate date, String link) {}

    public static void main(String[] args) throws Exception {
        Path outDir = Path.of("out").toAbsolutePath();
        Files.createDirectories(outDir);
        Path dbPath = outDir.resolve(DB_NAME);
        Files.deleteIfExists(dbPath);

        Class.forName("net.ucanaccess.jdbc.UcanaccessDriver");
        String url = "jdbc:ucanaccess://" + dbPath + ";newDatabaseVersion=V2010;memory=true;immediatelyReleaseResources=true";
        System.out.println("Creating native ACE/ACCDB file: " + dbPath);

        try (Connection cn = DriverManager.getConnection(url)) {
            cn.setAutoCommit(false);
            createSchema(cn);
            insertData(cn);
            createViewsBestEffort(cn);
            cn.commit();
            exportQueryResults(cn, outDir);
        }

        if (!Files.exists(dbPath) || Files.size(dbPath) < 1024) {
            throw new IllegalStateException("ACCDB was not created or is suspiciously small");
        }

        verifyReopen(dbPath);
        System.out.println("ACCESS_NATIVE_BUILD=PASS");
        System.out.println("ACCDB_SIZE=" + Files.size(dbPath));
    }

    private static void createSchema(Connection cn) throws SQLException {
        try (Statement st = cn.createStatement()) {
            st.executeUpdate("CREATE TABLE [Дела] (" +
                    "[ID] COUNTER PRIMARY KEY, " +
                    "[НомерДела] TEXT(30) NOT NULL, " +
                    "[Дата] DATETIME, " +
                    "[Статья] TEXT(80), " +
                    "[Статус] TEXT(40), " +
                    "[Срок] DATETIME)");

            st.executeUpdate("CREATE TABLE [Фигуранты] (" +
                    "[ID] COUNTER PRIMARY KEY, " +
                    "[ДелоID] LONG NOT NULL, " +
                    "[ФИО] TEXT(120), " +
                    "[Роль] TEXT(50), " +
                    "[ДатаРождения] DATETIME, " +
                    "CONSTRAINT [FK_Фигуранты_Дела] FOREIGN KEY ([ДелоID]) REFERENCES [Дела] ([ID]))");

            st.executeUpdate("CREATE TABLE [Документы] (" +
                    "[ID] COUNTER PRIMARY KEY, " +
                    "[ДелоID] LONG NOT NULL, " +
                    "[Название] TEXT(150), " +
                    "[Тип] TEXT(50), " +
                    "[Дата] DATETIME, " +
                    "[Ссылка] TEXT(255), " +
                    "CONSTRAINT [FK_Документы_Дела] FOREIGN KEY ([ДелоID]) REFERENCES [Дела] ([ID]))");

            // A visible fallback catalogue with the exact Access SQL for the two required queries.
            // If the JDBC driver's CREATE VIEW support persists them as Access queries, the views below are created too.
            st.executeUpdate("CREATE TABLE [Запросы_SQL] ([ID] COUNTER PRIMARY KEY, [Название] TEXT(120), [SQLТекст] TEXT(255))");
        }
    }

    private static void insertData(Connection cn) throws SQLException {
        List<CaseRow> cases = List.of(
                new CaseRow("Д-001/26", LocalDate.of(2026,1,12), "ст. 158 УК РФ", "В производстве", LocalDate.of(2026,2,12)),
                new CaseRow("Д-002/26", LocalDate.of(2026,1,19), "ст. 159 УК РФ", "Завершено", LocalDate.of(2026,2,19)),
                new CaseRow("Д-003/26", LocalDate.of(2026,2,3), "ст. 115 УК РФ", "В производстве", LocalDate.of(2026,3,3)),
                new CaseRow("Д-004/26", LocalDate.of(2026,2,14), "ст. 158 УК РФ", "Приостановлено", LocalDate.of(2026,3,14)),
                new CaseRow("Д-005/26", LocalDate.of(2026,3,1), "ст. 327 УК РФ", "Завершено", LocalDate.of(2026,4,1)),
                new CaseRow("Д-006/26", LocalDate.of(2026,3,18), "ст. 159 УК РФ", "В производстве", LocalDate.of(2026,4,18)),
                new CaseRow("Д-007/26", LocalDate.of(2026,4,7), "ст. 116 УК РФ", "Завершено", LocalDate.of(2026,5,7)),
                new CaseRow("Д-008/26", LocalDate.of(2026,5,11), "ст. 158 УК РФ", "В производстве", LocalDate.of(2026,6,11)),
                new CaseRow("Д-009/26", LocalDate.of(2026,6,2), "ст. 327 УК РФ", "Завершено", LocalDate.of(2026,7,2)),
                new CaseRow("Д-010/26", LocalDate.of(2026,7,9), "ст. 159 УК РФ", "В производстве", LocalDate.of(2026,8,9)),
                new CaseRow("Д-011/26", LocalDate.of(2026,8,16), "ст. 115 УК РФ", "Завершено", LocalDate.of(2026,9,16)),
                new CaseRow("Д-012/26", LocalDate.of(2026,9,5), "ст. 158 УК РФ", "В производстве", LocalDate.of(2026,10,5)),
                new CaseRow("Д-013/26", LocalDate.of(2026,10,12), "ст. 116 УК РФ", "Завершено", LocalDate.of(2026,11,12)),
                new CaseRow("Д-014/26", LocalDate.of(2026,11,2), "ст. 327 УК РФ", "В производстве", LocalDate.of(2026,12,2))
        );
        try (PreparedStatement ps = cn.prepareStatement("INSERT INTO [Дела] ([НомерДела],[Дата],[Статья],[Статус],[Срок]) VALUES (?,?,?,?,?)")) {
            for (CaseRow r : cases) {
                ps.setString(1, r.number()); ps.setDate(2, Date.valueOf(r.date())); ps.setString(3, r.article()); ps.setString(4, r.status()); ps.setDate(5, Date.valueOf(r.deadline())); ps.addBatch();
            }
            ps.executeBatch();
        }

        List<PersonRow> people = List.of(
                new PersonRow(1,"Иванов Алексей Сергеевич","подозреваемый",LocalDate.of(1995,4,18)),
                new PersonRow(1,"Петрова Мария Игоревна","свидетель",LocalDate.of(1991,9,11)),
                new PersonRow(2,"Сидоров Павел Олегович","подозреваемый",LocalDate.of(1988,2,24)),
                new PersonRow(3,"Орлова Анна Дмитриевна","потерпевшая",LocalDate.of(1999,7,8)),
                new PersonRow(3,"Кузнецов Илья Романович","свидетель",LocalDate.of(1993,12,20)),
                new PersonRow(4,"Соколова Елена Андреевна","подозреваемая",LocalDate.of(1990,5,16)),
                new PersonRow(5,"Волков Максим Денисович","подозреваемый",LocalDate.of(1987,3,1)),
                new PersonRow(6,"Морозова Дарья Павловна","потерпевшая",LocalDate.of(1996,10,6)),
                new PersonRow(6,"Новиков Артём Ильич","подозреваемый",LocalDate.of(1992,8,14)),
                new PersonRow(7,"Фёдорова Полина Кирилловна","свидетель",LocalDate.of(2000,1,29)),
                new PersonRow(8,"Лебедев Никита Сергеевич","подозреваемый",LocalDate.of(1994,6,3)),
                new PersonRow(8,"Захарова Ольга Романовна","потерпевшая",LocalDate.of(1989,11,22)),
                new PersonRow(9,"Михайлов Роман Викторович","подозреваемый",LocalDate.of(1991,2,15)),
                new PersonRow(10,"Беляева Ксения Олеговна","свидетель",LocalDate.of(1998,7,30)),
                new PersonRow(10,"Тарасов Денис Андреевич","подозреваемый",LocalDate.of(1990,9,17)),
                new PersonRow(11,"Васильева Алиса Ильинична","потерпевшая",LocalDate.of(1997,12,5)),
                new PersonRow(12,"Комаров Егор Павлович","подозреваемый",LocalDate.of(1993,4,9)),
                new PersonRow(12,"Громова Софья Львовна","свидетель",LocalDate.of(1995,3,27)),
                new PersonRow(13,"Андреев Матвей Романович","подозреваемый",LocalDate.of(1986,1,13)),
                new PersonRow(14,"Макарова Виктория Артёмовна","потерпевшая",LocalDate.of(1999,8,25))
        );
        try (PreparedStatement ps = cn.prepareStatement("INSERT INTO [Фигуранты] ([ДелоID],[ФИО],[Роль],[ДатаРождения]) VALUES (?,?,?,?)")) {
            for (PersonRow r : people) {
                ps.setInt(1, r.caseId()); ps.setString(2, r.fio()); ps.setString(3, r.role()); ps.setDate(4, Date.valueOf(r.birth())); ps.addBatch();
            }
            ps.executeBatch();
        }

        List<DocRow> docs = new ArrayList<>();
        String[][] raw = {
                {"1","Протокол осмотра","Протокол","2026-01-13"},{"1","Объяснение свидетеля","Объяснение","2026-01-14"},
                {"2","Постановление о возбуждении","Постановление","2026-01-19"},{"2","Протокол опроса","Протокол","2026-01-21"},
                {"3","Заявление потерпевшей","Заявление","2026-02-03"},{"3","Медицинская справка","Справка","2026-02-04"},
                {"4","Протокол изъятия","Протокол","2026-02-15"},{"4","Фототаблица","Приложение","2026-02-15"},
                {"5","Заключение специалиста","Заключение","2026-03-04"},{"5","Постановление","Постановление","2026-03-07"},
                {"6","Протокол осмотра телефона","Протокол","2026-03-19"},{"6","Скриншоты переписки","Приложение","2026-03-19"},
                {"7","Объяснение","Объяснение","2026-04-08"},{"7","Постановление о завершении","Постановление","2026-05-01"},
                {"8","Протокол опроса","Протокол","2026-05-12"},{"8","Справка о стоимости","Справка","2026-05-14"},
                {"9","Акт исследования","Акт","2026-06-05"},{"9","Постановление","Постановление","2026-06-10"},
                {"10","Заявление","Заявление","2026-07-09"},{"10","Протокол осмотра","Протокол","2026-07-10"},
                {"11","Медицинское заключение","Заключение","2026-08-17"},{"12","Протокол опроса","Протокол","2026-09-06"},
                {"13","Постановление о завершении","Постановление","2026-11-01"},{"14","Протокол принятия заявления","Протокол","2026-11-02"},
                {"14","Объяснение потерпевшей","Объяснение","2026-11-03"}
        };
        for (int i = 0; i < raw.length; i++) {
            int caseId = Integer.parseInt(raw[i][0]);
            docs.add(new DocRow(caseId, raw[i][1], raw[i][2], LocalDate.parse(raw[i][3]), "docs/case-" + caseId + "/document-" + (i + 1) + ".pdf"));
        }
        try (PreparedStatement ps = cn.prepareStatement("INSERT INTO [Документы] ([ДелоID],[Название],[Тип],[Дата],[Ссылка]) VALUES (?,?,?,?,?)")) {
            for (DocRow r : docs) {
                ps.setInt(1, r.caseId()); ps.setString(2, r.title()); ps.setString(3, r.type()); ps.setDate(4, Date.valueOf(r.date())); ps.setString(5, r.link()); ps.addBatch();
            }
            ps.executeBatch();
        }

        String q1 = "SELECT * FROM [Дела] WHERE [Статус]='В производстве' ORDER BY [Дата]";
        String q2 = "SELECT [Статья], Count(*) AS [КоличествоДел] FROM [Дела] GROUP BY [Статья] ORDER BY [Статья]";
        try (PreparedStatement ps = cn.prepareStatement("INSERT INTO [Запросы_SQL] ([Название],[SQLТекст]) VALUES (?,?)")) {
            ps.setString(1, "Все дела со статусом в производстве"); ps.setString(2, q1); ps.addBatch();
            ps.setString(1, "Количество дел по статьям"); ps.setString(2, q2); ps.addBatch();
            ps.executeBatch();
        }
    }

    private static void createViewsBestEffort(Connection cn) {
        String[] ddl = {
                "CREATE VIEW [Все дела со статусом в производстве] AS SELECT * FROM [Дела] WHERE [Статус]='В производстве'",
                "CREATE VIEW [Количество дел по статьям] AS SELECT [Статья], Count(*) AS [КоличествоДел] FROM [Дела] GROUP BY [Статья]"
        };
        for (String sql : ddl) {
            try (Statement st = cn.createStatement()) {
                st.executeUpdate(sql);
                System.out.println("VIEW_CREATE_ATTEMPT=PASS: " + sql.substring(12, sql.indexOf(" AS ")));
            } catch (SQLException ex) {
                System.out.println("VIEW_CREATE_ATTEMPT=UNSUPPORTED: " + ex.getMessage());
            }
        }
    }

    private static void exportQueryResults(Connection cn, Path outDir) throws SQLException, IOException {
        exportCsv(cn,
                "SELECT [ID],[НомерДела],[Дата],[Статья],[Статус],[Срок] FROM [Дела] WHERE [Статус]='В производстве' ORDER BY [Дата]",
                outDir.resolve("query_в_производстве.csv"));
        exportCsv(cn,
                "SELECT [Статья], Count(*) AS [КоличествоДел] FROM [Дела] GROUP BY [Статья] ORDER BY [Статья]",
                outDir.resolve("query_количество_по_статьям.csv"));
    }

    private static void exportCsv(Connection cn, String sql, Path file) throws SQLException, IOException {
        try (Statement st = cn.createStatement(); ResultSet rs = st.executeQuery(sql); BufferedWriter w = Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {
            ResultSetMetaData md = rs.getMetaData();
            for (int c = 1; c <= md.getColumnCount(); c++) {
                if (c > 1) w.write(';');
                w.write(md.getColumnLabel(c));
            }
            w.newLine();
            while (rs.next()) {
                for (int c = 1; c <= md.getColumnCount(); c++) {
                    if (c > 1) w.write(';');
                    Object v = rs.getObject(c);
                    String s = v == null ? "" : v.toString().replace(";", ",").replace("\n", " ");
                    w.write(s);
                }
                w.newLine();
            }
        }
    }

    private static void verifyReopen(Path dbPath) throws Exception {
        String url = "jdbc:ucanaccess://" + dbPath + ";memory=true;immediatelyReleaseResources=true";
        try (Connection cn = DriverManager.getConnection(url)) {
            assertCount(cn, "SELECT Count(*) FROM [Дела]", 14, "Дела");
            assertCount(cn, "SELECT Count(*) FROM [Фигуранты]", 20, "Фигуранты");
            assertCount(cn, "SELECT Count(*) FROM [Документы]", 25, "Документы");
            assertCount(cn, "SELECT Count(*) FROM [Дела] WHERE [Статус]='В производстве'", 7, "В производстве");
            assertCount(cn, "SELECT Count(*) FROM [Запросы_SQL]", 2, "Запросы_SQL");

            DatabaseMetaData md = cn.getMetaData();
            int fkCount = 0;
            try (ResultSet rs = md.getImportedKeys(null, null, "Фигуранты")) { while (rs.next()) fkCount++; }
            try (ResultSet rs = md.getImportedKeys(null, null, "Документы")) { while (rs.next()) fkCount++; }
            if (fkCount < 2) throw new IllegalStateException("Foreign-key verification failed: " + fkCount);
            System.out.println("FOREIGN_KEYS=" + fkCount);

            List<String> views = new ArrayList<>();
            try (ResultSet rs = md.getTables(null, null, "%", new String[]{"VIEW"})) {
                while (rs.next()) views.add(rs.getString("TABLE_NAME"));
            }
            System.out.println("PERSISTED_VIEWS=" + views);
        }
    }

    private static void assertCount(Connection cn, String sql, int expected, String label) throws SQLException {
        try (Statement st = cn.createStatement(); ResultSet rs = st.executeQuery(sql)) {
            if (!rs.next()) throw new IllegalStateException("No result for " + label);
            int actual = rs.getInt(1);
            if (actual != expected) throw new IllegalStateException(label + " count: expected " + expected + ", got " + actual);
            System.out.println("VERIFY_" + label.replace(' ', '_') + "=" + actual);
        }
    }
}
