"""Automatic MySQL database initialization and seed data for KUT Construction."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor

from config import DBConfig

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

REQUIRED_TABLES = {
    "construction_sites",
    "employees",
    "work_stages",
    "materials",
    "material_allocations",
    "equipment",
}


def _quote_identifier(identifier: str) -> str:
    """Safely backtick-quote a MySQL identifier."""
    cleaned = identifier.replace("`", "``")
    return f"`{cleaned}`"


def test_connection(cfg: DBConfig, check_db: bool = True) -> tuple[bool, str]:
    """Test MySQL server connection (and optionally database existence).

    Returns (success, error_message).
    """
    try:
        conn = pymysql.connect(
            host=cfg.host,
            port=cfg.port,
            user=cfg.user,
            password=cfg.password,
            database=cfg.database if check_db else None,
            charset="utf8mb4",
            connect_timeout=5,
            cursorclass=DictCursor,
        )
        conn.close()
        return True, ""
    except pymysql.MySQLError as exc:
        return False, str(exc)
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def is_database_initialized(cfg: DBConfig) -> bool:
    """Return True if database exists and all required tables are present."""
    try:
        conn = pymysql.connect(
            host=cfg.host,
            port=cfg.port,
            user=cfg.user,
            password=cfg.password,
            database=cfg.database,
            charset="utf8mb4",
            connect_timeout=5,
            cursorclass=DictCursor,
        )
        try:
            with conn.cursor() as cur:
                cur.execute("SHOW TABLES")
                rows = cur.fetchall()
                existing = {next(iter(row.values())) for row in rows}
                return REQUIRED_TABLES.issubset(existing)
        finally:
            conn.close()
    except pymysql.MySQLError:
        return False


def _execute_schema(conn: pymysql.connections.Connection) -> None:
    """Parse and execute DDL statements from schema.sql."""
    sql_text = SCHEMA_PATH.read_text(encoding="utf-8")
    lines = [
        line for line in sql_text.splitlines() if not line.strip().startswith("--")
    ]
    cleaned_sql = "\n".join(lines)
    statements = [stmt.strip() for stmt in cleaned_sql.split(";") if stmt.strip()]

    with conn.cursor() as cur:
        for stmt in statements:
            cur.execute(stmt)
    conn.commit()


def _seed_sample_data(conn: pymysql.connections.Connection) -> None:
    """Insert realistic seed data for KUT construction company if DB is empty."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS cnt FROM construction_sites")
        if cur.fetchone()["cnt"] > 0:
            return

        # 1. Construction sites (ЖК и объекты компании «КУТ», цены в сомах KGS)
        sites = [
            (
                "ЖК «КУТ Ордо»",
                "г. Бишкек, ул. Анкара, 42",
                "ОсОО «КУТ Девелопмент»",
                date(2025, 3, 1),
                date(2027, 6, 30),
                185_000_000.00,
                "building",
            ),
            (
                "ЖК «КУТ Парк»",
                "г. Бишкек, пр. Ч. Айтматова, 98/2",
                "ЗАО «Ордо Инвест»",
                date(2025, 7, 15),
                date(2027, 11, 15),
                240_000_000.00,
                "building",
            ),
            (
                "ЖК «КУТ Ала-Тоо»",
                "г. Бишкек, мкр. Джал-29, уч. 14",
                "ОсОО «Ала-Тоо Капитал»",
                date(2024, 2, 10),
                date(2026, 5, 20),
                142_000_000.00,
                "completed",
            ),
            (
                "Бизнес-центр «КУТ Плаза»",
                "г. Бишкек, ул. Ибраимова, 115",
                "ОАО «Бишкек Бизнес Групп»",
                date(2026, 9, 1),
                date(2028, 12, 1),
                310_000_000.00,
                "planning",
            ),
            (
                "ЖК «КУТ Юг»",
                "г. Ош, ул. Масалиева, 76",
                "ОсОО «ЮгСтройСервис»",
                date(2025, 5, 10),
                date(2027, 3, 30),
                128_000_000.00,
                "suspended",
            ),
        ]
        cur.executemany(
            """
            INSERT INTO construction_sites
                (name, address, client_name, start_date, planned_end_date, budget, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            sites,
        )

        cur.execute("SELECT id, name FROM construction_sites ORDER BY id")
        site_map = {row["name"]: row["id"] for row in cur.fetchall()}

        s_ordo = site_map["ЖК «КУТ Ордо»"]
        s_park = site_map["ЖК «КУТ Парк»"]
        s_alatoo = site_map["ЖК «КУТ Ала-Тоо»"]
        s_plaza = site_map["Бизнес-центр «КУТ Плаза»"]
        s_yug = site_map["ЖК «КУТ Юг»"]

        # 2. Employees and foremen
        employees = [
            ("Токтосунов Бакытбек Асанович", "Прораб", "Прораб (иш башкаруучу)", "+996 555 214-890", 4200.00, s_ordo, "active"),
            ("Сыдыков Алмазбек Маратович", "Прораб", "Прораб (иш башкаруучу)", "+996 700 341-225", 4500.00, s_park, "active"),
            ("Ибраимов Нурлан Канатбекович", "Инженер ПТО", "ӨТБ инженери", "+996 772 890-114", 3800.00, s_ordo, "active"),
            ("Жумабаев Эрлан Бектурович", "Крановщик", "Кран айдоочу", "+996 550 612-309", 3600.00, s_ordo, "active"),
            ("Кадыров Мирлан Төлөгөнович", "Каменщик", "Кыш коюучу уста", "+996 709 445-781", 3000.00, s_park, "active"),
            ("Абдыкеримова Айнура Эсеновна", "Сметчик", "Сметачы", "+996 551 778-902", 3500.00, s_plaza, "active"),
            ("Мамбетов Таалайбек Усенович", "Монолитчик", "Монолит куюучу", "+996 701 118-654", 3200.00, s_park, "active"),
            ("Осмонов Данияр Сабырович", "Электрик-монтажник", "Электрик-монтаждоочу", "+996 770 503-419", 3100.00, s_alatoo, "on_leave"),
            ("Турсунов Руслан Кыдырович", "Сварщик", "Ширетүүчү", "+996 559 902-331", 3300.00, None, "active"),
            ("Бегалиев Азамат Жумадилович", "Водитель спецтехники", "Атайын техника айдоочусу", "+996 708 234-910", 3400.00, s_ordo, "active"),
        ]
        cur.executemany(
            """
            INSERT INTO employees
                (full_name, role_ru, role_ky, phone, daily_rate, site_id, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            employees,
        )

        cur.execute("SELECT id, full_name FROM employees ORDER BY id")
        emp_map = {row["full_name"]: row["id"] for row in cur.fetchall()}
        f_bakyt = emp_map["Токтосунов Бакытбек Асанович"]
        f_almaz = emp_map["Сыдыков Алмазбек Маратович"]
        f_nurlan = emp_map["Ибраимов Нурлан Канатбекович"]
        f_ainura = emp_map["Абдыкеримова Айнура Эсеновна"]

        # 3. Work stages
        stages = [
            # ЖК «КУТ Ордо»
            (s_ordo, "Котлован и фундамент", "Котлован казуу жана пайдубал", f_bakyt, date(2025, 3, 5), date(2025, 6, 20), 100, 24_500_000.00, "completed"),
            (s_ordo, "Монолитный каркас", "Монолиттик каркас куюу", f_bakyt, date(2025, 6, 25), date(2026, 2, 15), 100, 52_000_000.00, "completed"),
            (s_ordo, "Кладка стен и перегородок", "Дубал жана тосмолорду кыштоо", f_bakyt, date(2026, 2, 20), date(2026, 9, 10), 75, 28_400_000.00, "in_progress"),
            (s_ordo, "Кровля и фасадные работы", "Чатыр жабуу жана фасад иштери", f_nurlan, date(2026, 9, 15), date(2027, 2, 28), 20, 21_000_000.00, "in_progress"),
            (s_ordo, "Внутренняя отделка и инженерия", "Ички жасалгалоо жана инженердик тармактар", f_nurlan, date(2027, 1, 15), date(2027, 6, 15), 0, 32_000_000.00, "planned"),
            # ЖК «КУТ Парк»
            (s_park, "Котлован и фундамент", "Котлован казуу жана пайдубал", f_almaz, date(2025, 7, 20), date(2025, 11, 30), 100, 31_200_000.00, "completed"),
            (s_park, "Монолитный каркас (1–12 этажи)", "Монолиттик каркас (1–12 кабат)", f_almaz, date(2025, 12, 5), date(2026, 12, 20), 65, 68_500_000.00, "in_progress"),
            (s_park, "Кладка стен", "Дубал кыштоо", f_almaz, date(2026, 8, 1), date(2027, 3, 15), 15, 34_000_000.00, "in_progress"),
            (s_park, "Фасад и благоустройство", "Фасад жана аймакты көрктөндүрүү", f_almaz, date(2027, 3, 20), date(2027, 11, 1), 0, 41_000_000.00, "planned"),
            # ЖК «КУТ Ала-Тоо» (completed)
            (s_alatoo, "Котлован и фундамент", "Котлован казуу жана пайдубал", f_bakyt, date(2024, 2, 15), date(2024, 5, 25), 100, 19_800_000.00, "completed"),
            (s_alatoo, "Монолитный каркас и кладка", "Монолиттик каркас жана дубал кыштоо", f_bakyt, date(2024, 6, 1), date(2025, 5, 10), 100, 64_000_000.00, "completed"),
            (s_alatoo, "Фасад и чистовая отделка", "Фасад жана таза жасалгалоо", f_nurlan, date(2025, 5, 15), date(2026, 5, 15), 100, 48_500_000.00, "completed"),
            # Бизнес-центр «КУТ Плаза» (planning)
            (s_plaza, "Проектно-изыскательские работы", "Долбоорлоо-изилдөө иштери", f_ainura, date(2026, 9, 5), date(2026, 12, 25), 40, 12_500_000.00, "in_progress"),
            (s_plaza, "Подготовка площадки и котлован", "Аянтчаны даярдоо жана котлован", f_almaz, date(2027, 1, 10), date(2027, 4, 20), 0, 29_000_000.00, "planned"),
            # ЖК «КУТ Юг» (suspended)
            (s_yug, "Котлован и свайное поле", "Котлован жана казык пайдубалы", f_bakyt, date(2025, 5, 15), date(2025, 10, 1), 85, 18_400_000.00, "in_progress"),
        ]
        cur.executemany(
            """
            INSERT INTO work_stages
                (site_id, stage_name_ru, stage_name_ky, foreman_id, start_date, end_date,
                 progress_percent, stage_cost, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            stages,
        )

        # 4. Materials (including 2 items with low stock for immediate visual alert)
        materials = [
            ("Цемент М500 (Кант)", "Цемент М500 (Кант)", "т", 8_200.00, 145.00, 30.00),
            ("Арматура А500С (Ø12–16 мм)", "Арматура А500С (Ø12–16 мм)", "т", 74_500.00, 68.50, 20.00),
            ("Кирпич жженый М150", "Күйгөн кыш М150", "шт", 14.50, 95_000.00, 20_000.00),
            ("Бетон товарный М300", "Даяр бетон М300", "м³", 5_400.00, 420.00, 100.00),
            ("Газоблок автоклавный 600×300×200", "Газоблок 600×300×200", "м³", 6_100.00, 18.00, 25.00),  # low stock!
            ("Песок мытый строительный", "Жуулган курулуш куму", "т", 950.00, 310.00, 50.00),
            ("Щебень фракция 5–20 мм", "Шагыл 5–20 мм", "т", 1_150.00, 260.00, 50.00),
            ("Базальтовый утеплитель 100 мм", "Базальт жылуулоочу 100 мм", "м³", 4_800.00, 12.00, 20.00),  # low stock!
            ("Сухая штукатурная смесь (25 кг)", "Кургак шыбак аралашмасы (25 кг)", "шт", 340.00, 1_400.00, 300.00),
            ("Профнастил оцинкованный С21", "Мырышталган профнастил С21", "м²", 790.00, 860.00, 150.00),
        ]
        cur.executemany(
            """
            INSERT INTO materials
                (name_ru, name_ky, unit, unit_price, stock_quantity, min_stock)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            materials,
        )

        cur.execute("SELECT id, name_ru, unit_price FROM materials ORDER BY id")
        mat_map = {row["name_ru"]: (row["id"], float(row["unit_price"])) for row in cur.fetchall()}

        # 5. Material allocations
        alloc_specs = [
            (s_ordo, "Цемент М500 (Кант)", 85.0, date(2026, 3, 12), "Токтосунов Б. А."),
            (s_ordo, "Арматура А500С (Ø12–16 мм)", 42.0, date(2026, 3, 18), "Токтосунов Б. А."),
            (s_ordo, "Кирпич жженый М150", 60_000.0, date(2026, 5, 4), "Ибраимов Н. К."),
            (s_ordo, "Бетон товарный М300", 520.0, date(2026, 6, 15), "Токтосунов Б. А."),
            (s_park, "Цемент М500 (Кант)", 60.0, date(2026, 4, 22), "Сыдыков А. М."),
            (s_park, "Арматура А500С (Ø12–16 мм)", 55.0, date(2026, 5, 19), "Сыдыков А. М."),
            (s_park, "Бетон товарный М300", 680.0, date(2026, 7, 10), "Сыдыков А. М."),
            (s_park, "Газоблок автоклавный 600×300×200", 90.0, date(2026, 9, 2), "Сыдыков А. М."),
            (s_alatoo, "Кирпич жженый М150", 120_000.0, date(2025, 1, 20), "Токтосунов Б. А."),
            (s_alatoo, "Базальтовый утеплитель 100 мм", 140.0, date(2025, 8, 14), "Ибраимов Н. К."),
            (s_yug, "Бетон товарный М300", 210.0, date(2025, 8, 5), "Токтосунов Б. А."),
        ]
        allocations = []
        for site_id, mat_name, qty, alloc_date, issued_by in alloc_specs:
            mat_id, price = mat_map[mat_name]
            allocations.append((site_id, mat_id, qty, round(qty * price, 2), alloc_date, issued_by))

        cur.executemany(
            """
            INSERT INTO material_allocations
                (site_id, material_id, quantity, total_cost, allocation_date, issued_by)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            allocations,
        )

        # 6. Equipment
        equipment_rows = [
            ("Башенный кран QTZ-80", "QTZ-80 мунара краны", "01 KG 412 AB", s_ordo, "working"),
            ("Башенный кран Liebherr 132 EC-H", "Liebherr 132 EC-H мунара краны", "01 KG 518 AC", s_park, "working"),
            ("Экскаватор-погрузчик JCB 3CX", "JCB 3CX экскаватор-жүктөгүч", "01 KG 704 AD", s_ordo, "working"),
            ("Автобетоносмеситель КАМАЗ (9 м³)", "КАМАЗ автобетон аралаштыргыч (9 м³)", "01 KG 889 AE", s_park, "working"),
            ("Автокран Ивановец 25т", "Ивановец 25т автокраны", "01 KG 231 AF", None, "available"),
            ("Самосвал HOWO 25т", "HOWO 25т самосвалы", "01 KG 945 AG", None, "available"),
            ("Гусеничный экскаватор CAT 320", "CAT 320 чынжырлуу экскаватору", "01 KG 316 AH", None, "maintenance"),
        ]
        cur.executemany(
            """
            INSERT INTO equipment
                (name, name_ky, plate_number, site_id, status)
            VALUES (%s, %s, %s, %s, %s)
            """,
            equipment_rows,
        )

    conn.commit()


def initialize_database(cfg: DBConfig, seed: bool = True) -> None:
    """Create database if needed, apply schema.sql, and optionally seed sample data."""
    server_conn = pymysql.connect(
        host=cfg.host,
        port=cfg.port,
        user=cfg.user,
        password=cfg.password,
        charset="utf8mb4",
        connect_timeout=8,
        cursorclass=DictCursor,
    )
    try:
        db_ident = _quote_identifier(cfg.database)
        with server_conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS {db_ident} "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        server_conn.commit()
    finally:
        server_conn.close()

    db_conn = pymysql.connect(
        host=cfg.host,
        port=cfg.port,
        user=cfg.user,
        password=cfg.password,
        database=cfg.database,
        charset="utf8mb4",
        connect_timeout=8,
        cursorclass=DictCursor,
    )
    try:
        _execute_schema(db_conn)
        if seed:
            _seed_sample_data(db_conn)
    finally:
        db_conn.close()
