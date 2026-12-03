"""Data access repository for KUT Construction Information System."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from typing import Any, Generator

import pymysql
from pymysql.cursors import DictCursor

from config import DBConfig, load_db_config


class RepositoryError(Exception):
    """Base domain exception for repository operations."""


class DatabaseConnectionError(RepositoryError):
    """Raised when connecting to MySQL fails."""


class ValidationError(RepositoryError):
    """Raised when input data violates business or uniqueness rules."""


class InsufficientStockError(RepositoryError):
    """Raised when attempting to allocate more material than available in stock."""

    def __init__(self, material_name: str, available: float, requested: float, unit: str) -> None:
        self.material_name = material_name
        self.available = available
        self.requested = requested
        self.unit = unit
        super().__init__(
            f"Insufficient stock for {material_name}: available {available} {unit}, requested {requested} {unit}"
        )


class RecordInUseError(RepositoryError):
    """Raised when deleting a record referenced by other records."""


class ConstructionRepository:
    """Encapsulates all MySQL CRUD, transactional allocations, and analytics."""

    def __init__(self, config: DBConfig | None = None) -> None:
        self._config = config or load_db_config()

    def set_config(self, config: DBConfig) -> None:
        """Update connection config (e.g. after DB settings dialog)."""
        self._config = config

    @property
    def config(self) -> DBConfig:
        return self._config

    @contextmanager
    def _connection(self) -> Generator[pymysql.connections.Connection, None, None]:
        """Yield a MySQL connection with DictCursor and safe rollback/close."""
        try:
            conn = pymysql.connect(
                host=self._config.host,
                port=self._config.port,
                user=self._config.user,
                password=self._config.password,
                database=self._config.database,
                charset="utf8mb4",
                connect_timeout=5,
                cursorclass=DictCursor,
                autocommit=False,
            )
        except pymysql.MySQLError as exc:
            raise DatabaseConnectionError(str(exc)) from exc

        try:
            yield conn
        except RepositoryError:
            conn.rollback()
            raise
        except pymysql.MySQLError as exc:
            conn.rollback()
            if exc.args and exc.args[0] == 1062:
                raise ValidationError(str(exc)) from exc
            if exc.args and exc.args[0] == 1451:
                raise RecordInUseError(str(exc)) from exc
            raise RepositoryError(str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Dashboard & Analytics
    # ------------------------------------------------------------------
    def get_dashboard_summary(self) -> dict[str, Any]:
        """Return KPI metrics, per-site readiness progress, and current work stages."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        COUNT(*) AS total_sites,
                        SUM(CASE WHEN status = 'building' THEN 1 ELSE 0 END) AS active_sites,
                        COALESCE(SUM(budget), 0) AS total_budget
                    FROM construction_sites
                    """
                )
                site_stats = cur.fetchone() or {}

                cur.execute(
                    "SELECT COALESCE(SUM(total_cost), 0) AS total_materials_spent FROM material_allocations"
                )
                mat_stats = cur.fetchone() or {}

                cur.execute(
                    """
                    SELECT COUNT(*) AS active_employees_on_sites
                    FROM employees
                    WHERE status = 'active' AND site_id IS NOT NULL
                    """
                )
                emp_stats = cur.fetchone() or {}

                cur.execute(
                    """
                    SELECT
                        COUNT(*) AS total_equipment,
                        SUM(CASE WHEN status = 'working' THEN 1 ELSE 0 END) AS working_equipment
                    FROM equipment
                    """
                )
                eq_stats = cur.fetchone() or {}

                cur.execute(
                    """
                    SELECT COUNT(*) AS low_stock_count
                    FROM materials
                    WHERE stock_quantity <= min_stock
                    """
                )
                stock_stats = cur.fetchone() or {}

                cur.execute(
                    """
                    SELECT
                        cs.id,
                        cs.name,
                        cs.status,
                        cs.budget,
                        cs.planned_end_date,
                        COALESCE(ROUND(AVG(ws.progress_percent), 1), 0) AS avg_progress,
                        COALESCE((SELECT SUM(ws2.stage_cost) FROM work_stages ws2 WHERE ws2.site_id = cs.id), 0) AS stages_cost,
                        COALESCE((SELECT SUM(ma.total_cost) FROM material_allocations ma WHERE ma.site_id = cs.id), 0) AS materials_cost
                    FROM construction_sites cs
                    LEFT JOIN work_stages ws ON ws.site_id = cs.id
                    GROUP BY cs.id
                    ORDER BY FIELD(cs.status, 'building', 'planning', 'suspended', 'completed'), cs.id
                    """
                )
                sites_progress = cur.fetchall()

                cur.execute(
                    """
                    SELECT
                        ws.id,
                        ws.site_id,
                        cs.name AS site_name,
                        ws.stage_name_ru,
                        ws.stage_name_ky,
                        ws.progress_percent,
                        ws.stage_cost,
                        ws.start_date,
                        ws.end_date,
                        ws.status,
                        e.full_name AS foreman_name
                    FROM work_stages ws
                    JOIN construction_sites cs ON cs.id = ws.site_id
                    LEFT JOIN employees e ON e.id = ws.foreman_id
                    ORDER BY FIELD(ws.status, 'in_progress', 'planned', 'completed'), ws.end_date ASC
                    LIMIT 15
                    """
                )
                current_stages = cur.fetchall()

        return {
            "total_sites": int(site_stats.get("total_sites") or 0),
            "active_sites": int(site_stats.get("active_sites") or 0),
            "total_budget": float(site_stats.get("total_budget") or 0),
            "total_materials_spent": float(mat_stats.get("total_materials_spent") or 0),
            "active_employees_on_sites": int(emp_stats.get("active_employees_on_sites") or 0),
            "total_equipment": int(eq_stats.get("total_equipment") or 0),
            "working_equipment": int(eq_stats.get("working_equipment") or 0),
            "low_stock_count": int(stock_stats.get("low_stock_count") or 0),
            "sites_progress": sites_progress,
            "current_stages": current_stages,
        }

    # ------------------------------------------------------------------
    # Construction Sites (Объекты / ЖК)
    # ------------------------------------------------------------------
    def list_sites(self, search: str = "", status: str = "") -> list[dict[str, Any]]:
        """List construction sites with optional search query and status filter."""
        query = """
            SELECT
                cs.*,
                COALESCE(ROUND(AVG(ws.progress_percent), 1), 0) AS avg_progress,
                COALESCE((SELECT SUM(ws2.stage_cost) FROM work_stages ws2 WHERE ws2.site_id = cs.id), 0) AS stages_cost,
                COALESCE((SELECT SUM(ma.total_cost) FROM material_allocations ma WHERE ma.site_id = cs.id), 0) AS materials_cost,
                (SELECT COUNT(*) FROM employees e WHERE e.site_id = cs.id AND e.status = 'active') AS staff_count,
                (SELECT COUNT(*) FROM equipment eq WHERE eq.site_id = cs.id) AS equipment_count
            FROM construction_sites cs
            LEFT JOIN work_stages ws ON ws.site_id = cs.id
            WHERE 1=1
        """
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            query += " AND (cs.name LIKE %s OR cs.address LIKE %s OR cs.client_name LIKE %s)"
            params.extend([like, like, like])
        if status and status != "all":
            query += " AND cs.status = %s"
            params.append(status)

        query += " GROUP BY cs.id ORDER BY cs.id DESC"
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def get_site_details(self, site_id: int) -> dict[str, Any] | None:
        """Fetch full site card details: site info, stages, staff, materials, equipment, budget."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM construction_sites WHERE id = %s", (site_id,))
                site = cur.fetchone()
                if not site:
                    return None

                cur.execute(
                    """
                    SELECT ws.*, e.full_name AS foreman_name
                    FROM work_stages ws
                    LEFT JOIN employees e ON e.id = ws.foreman_id
                    WHERE ws.site_id = %s
                    ORDER BY ws.start_date ASC, ws.id ASC
                    """,
                    (site_id,),
                )
                stages = cur.fetchall()

                cur.execute(
                    """
                    SELECT * FROM employees
                    WHERE site_id = %s
                    ORDER BY full_name ASC
                    """,
                    (site_id,),
                )
                employees = cur.fetchall()

                cur.execute(
                    """
                    SELECT ma.*, m.name_ru, m.name_ky, m.unit, m.unit_price
                    FROM material_allocations ma
                    JOIN materials m ON m.id = ma.material_id
                    WHERE ma.site_id = %s
                    ORDER BY ma.allocation_date DESC, ma.id DESC
                    """,
                    (site_id,),
                )
                allocations = cur.fetchall()

                cur.execute(
                    """
                    SELECT * FROM equipment
                    WHERE site_id = %s
                    ORDER BY name ASC
                    """,
                    (site_id,),
                )
                equipment = cur.fetchall()

        stages_cost = sum(float(s["stage_cost"]) for s in stages)
        materials_cost = sum(float(a["total_cost"]) for a in allocations)
        total_spent = stages_cost + materials_cost
        budget = float(site["budget"])
        remaining_budget = budget - total_spent
        avg_progress = (
            round(sum(int(s["progress_percent"]) for s in stages) / len(stages), 1)
            if stages
            else 0.0
        )

        return {
            "site": site,
            "stages": stages,
            "employees": employees,
            "allocations": allocations,
            "equipment": equipment,
            "stages_cost": stages_cost,
            "materials_cost": materials_cost,
            "total_spent": total_spent,
            "remaining_budget": remaining_budget,
            "avg_progress": avg_progress,
        }

    def create_site(self, data: dict[str, Any]) -> int:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO construction_sites
                        (name, address, client_name, start_date, planned_end_date, budget, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        data["name"],
                        data["address"],
                        data["client_name"],
                        data["start_date"],
                        data["planned_end_date"],
                        data["budget"],
                        data["status"],
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)

    def update_site(self, site_id: int, data: dict[str, Any]) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE construction_sites
                    SET name = %s,
                        address = %s,
                        client_name = %s,
                        start_date = %s,
                        planned_end_date = %s,
                        budget = %s,
                        status = %s
                    WHERE id = %s
                    """,
                    (
                        data["name"],
                        data["address"],
                        data["client_name"],
                        data["start_date"],
                        data["planned_end_date"],
                        data["budget"],
                        data["status"],
                        site_id,
                    ),
                )
                conn.commit()

    def delete_site(self, site_id: int) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM construction_sites WHERE id = %s", (site_id,))
                conn.commit()

    # ------------------------------------------------------------------
    # Work Stages (Этапы работ)
    # ------------------------------------------------------------------
    def list_work_stages(self, site_id: int | None = None, status: str = "") -> list[dict[str, Any]]:
        query = """
            SELECT
                ws.*,
                cs.name AS site_name,
                e.full_name AS foreman_name
            FROM work_stages ws
            JOIN construction_sites cs ON cs.id = ws.site_id
            LEFT JOIN employees e ON e.id = ws.foreman_id
            WHERE 1=1
        """
        params: list[Any] = []
        if site_id is not None:
            query += " AND ws.site_id = %s"
            params.append(site_id)
        if status and status != "all":
            query += " AND ws.status = %s"
            params.append(status)

        query += " ORDER BY cs.id ASC, ws.start_date ASC, ws.id ASC"
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def create_work_stage(self, data: dict[str, Any]) -> int:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO work_stages
                        (site_id, stage_name_ru, stage_name_ky, foreman_id,
                         start_date, end_date, progress_percent, stage_cost, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        data["site_id"],
                        data["stage_name_ru"],
                        data["stage_name_ky"],
                        data.get("foreman_id"),
                        data["start_date"],
                        data["end_date"],
                        data["progress_percent"],
                        data["stage_cost"],
                        data["status"],
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)

    def update_work_stage(self, stage_id: int, data: dict[str, Any]) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE work_stages
                    SET site_id = %s,
                        stage_name_ru = %s,
                        stage_name_ky = %s,
                        foreman_id = %s,
                        start_date = %s,
                        end_date = %s,
                        progress_percent = %s,
                        stage_cost = %s,
                        status = %s
                    WHERE id = %s
                    """,
                    (
                        data["site_id"],
                        data["stage_name_ru"],
                        data["stage_name_ky"],
                        data.get("foreman_id"),
                        data["start_date"],
                        data["end_date"],
                        data["progress_percent"],
                        data["stage_cost"],
                        data["status"],
                        stage_id,
                    ),
                )
                conn.commit()

    def update_stage_progress(self, stage_id: int, progress_percent: int, status: str) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE work_stages SET progress_percent = %s, status = %s WHERE id = %s",
                    (progress_percent, status, stage_id),
                )
                conn.commit()

    def delete_work_stage(self, stage_id: int) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM work_stages WHERE id = %s", (stage_id,))
                conn.commit()

    # ------------------------------------------------------------------
    # Materials & Warehouse Allocations (Склад и списание)
    # ------------------------------------------------------------------
    def list_materials(self, search: str = "", low_stock_only: bool = False) -> list[dict[str, Any]]:
        query = """
            SELECT
                m.*,
                (m.stock_quantity <= m.min_stock) AS is_low_stock,
                COALESCE((SELECT SUM(ma.quantity) FROM material_allocations ma WHERE ma.material_id = m.id), 0) AS total_allocated
            FROM materials m
            WHERE 1=1
        """
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            query += " AND (m.name_ru LIKE %s OR m.name_ky LIKE %s OR m.unit LIKE %s)"
            params.extend([like, like, like])
        if low_stock_only:
            query += " AND m.stock_quantity <= m.min_stock"

        query += " ORDER BY is_low_stock DESC, m.id ASC"
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def create_material(self, data: dict[str, Any]) -> int:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO materials (name_ru, name_ky, unit, unit_price, stock_quantity, min_stock)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        data["name_ru"],
                        data["name_ky"],
                        data["unit"],
                        data["unit_price"],
                        data["stock_quantity"],
                        data.get("min_stock", 10.0),
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)

    def update_material(self, material_id: int, data: dict[str, Any]) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE materials
                    SET name_ru = %s,
                        name_ky = %s,
                        unit = %s,
                        unit_price = %s,
                        stock_quantity = %s,
                        min_stock = %s
                    WHERE id = %s
                    """,
                    (
                        data["name_ru"],
                        data["name_ky"],
                        data["unit"],
                        data["unit_price"],
                        data["stock_quantity"],
                        data.get("min_stock", 10.0),
                        material_id,
                    ),
                )
                conn.commit()

    def restock_material(self, material_id: int, add_quantity: float) -> None:
        if add_quantity <= 0:
            raise ValidationError("Quantity to add must be positive")
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE materials SET stock_quantity = stock_quantity + %s WHERE id = %s",
                    (add_quantity, material_id),
                )
                conn.commit()

    def delete_material(self, material_id: int) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM materials WHERE id = %s", (material_id,))
                conn.commit()

    def allocate_material(
        self,
        site_id: int,
        material_id: int,
        quantity: float,
        allocation_date: date,
        issued_by: str,
        lang: str = "ru",
    ) -> float:
        """Atomically verify stock, deduct from warehouse, and record allocation.

        Returns calculated total_cost in KGS.
        """
        if quantity <= 0:
            raise ValidationError("Allocation quantity must be greater than zero")

        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, name_ru, name_ky, unit, unit_price, stock_quantity
                    FROM materials
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (material_id,),
                )
                mat = cur.fetchone()
                if not mat:
                    raise ValidationError("Selected material was not found")

                available = float(mat["stock_quantity"])
                mat_name = mat["name_ky"] if lang == "ky" and mat["name_ky"] else mat["name_ru"]
                if quantity > available:
                    raise InsufficientStockError(
                        material_name=mat_name,
                        available=available,
                        requested=quantity,
                        unit=mat["unit"],
                    )

                unit_price = float(mat["unit_price"])
                total_cost = round(quantity * unit_price, 2)

                cur.execute(
                    "UPDATE materials SET stock_quantity = stock_quantity - %s WHERE id = %s",
                    (quantity, material_id),
                )
                cur.execute(
                    """
                    INSERT INTO material_allocations
                        (site_id, material_id, quantity, total_cost, allocation_date, issued_by)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (site_id, material_id, quantity, total_cost, allocation_date, issued_by),
                )
                conn.commit()
                return total_cost

    def list_allocations(self, site_id: int | None = None) -> list[dict[str, Any]]:
        query = """
            SELECT
                ma.*,
                cs.name AS site_name,
                m.name_ru,
                m.name_ky,
                m.unit,
                m.unit_price
            FROM material_allocations ma
            JOIN construction_sites cs ON cs.id = ma.site_id
            JOIN materials m ON m.id = ma.material_id
            WHERE 1=1
        """
        params: list[Any] = []
        if site_id is not None:
            query += " AND ma.site_id = %s"
            params.append(site_id)

        query += " ORDER BY ma.allocation_date DESC, ma.id DESC"
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()

    # ------------------------------------------------------------------
    # Employees (Сотрудники и прорабы)
    # ------------------------------------------------------------------
    def list_employees(
        self, search: str = "", site_id: int | None = None, status: str = ""
    ) -> list[dict[str, Any]]:
        query = """
            SELECT
                e.*,
                cs.name AS site_name
            FROM employees e
            LEFT JOIN construction_sites cs ON cs.id = e.site_id
            WHERE 1=1
        """
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            query += " AND (e.full_name LIKE %s OR e.role_ru LIKE %s OR e.role_ky LIKE %s OR e.phone LIKE %s)"
            params.extend([like, like, like, like])
        if site_id is not None:
            query += " AND e.site_id = %s"
            params.append(site_id)
        if status and status != "all":
            query += " AND e.status = %s"
            params.append(status)

        query += " ORDER BY FIELD(e.status, 'active', 'on_leave', 'dismissed'), e.full_name ASC"
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def create_employee(self, data: dict[str, Any]) -> int:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO employees
                        (full_name, role_ru, role_ky, phone, daily_rate, site_id, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        data["full_name"],
                        data["role_ru"],
                        data["role_ky"],
                        data["phone"],
                        data["daily_rate"],
                        data.get("site_id"),
                        data["status"],
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)

    def update_employee(self, employee_id: int, data: dict[str, Any]) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE employees
                    SET full_name = %s,
                        role_ru = %s,
                        role_ky = %s,
                        phone = %s,
                        daily_rate = %s,
                        site_id = %s,
                        status = %s
                    WHERE id = %s
                    """,
                    (
                        data["full_name"],
                        data["role_ru"],
                        data["role_ky"],
                        data["phone"],
                        data["daily_rate"],
                        data.get("site_id"),
                        data["status"],
                        employee_id,
                    ),
                )
                conn.commit()

    def delete_employee(self, employee_id: int) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM employees WHERE id = %s", (employee_id,))
                conn.commit()

    # ------------------------------------------------------------------
    # Equipment (Спецтехника)
    # ------------------------------------------------------------------
    def list_equipment(self, search: str = "", status: str = "") -> list[dict[str, Any]]:
        query = """
            SELECT
                eq.*,
                cs.name AS site_name
            FROM equipment eq
            LEFT JOIN construction_sites cs ON cs.id = eq.site_id
            WHERE 1=1
        """
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            query += " AND (eq.name LIKE %s OR eq.name_ky LIKE %s OR eq.plate_number LIKE %s)"
            params.extend([like, like, like])
        if status and status != "all":
            query += " AND eq.status = %s"
            params.append(status)

        query += " ORDER BY FIELD(eq.status, 'working', 'available', 'maintenance'), eq.id ASC"
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def create_equipment(self, data: dict[str, Any]) -> int:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO equipment (name, name_ky, plate_number, site_id, status)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        data["name"],
                        data.get("name_ky", data["name"]),
                        data["plate_number"],
                        data.get("site_id"),
                        data["status"],
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)

    def update_equipment(self, equipment_id: int, data: dict[str, Any]) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE equipment
                    SET name = %s,
                        name_ky = %s,
                        plate_number = %s,
                        site_id = %s,
                        status = %s
                    WHERE id = %s
                    """,
                    (
                        data["name"],
                        data.get("name_ky", data["name"]),
                        data["plate_number"],
                        data.get("site_id"),
                        data["status"],
                        equipment_id,
                    ),
                )
                conn.commit()

    def delete_equipment(self, equipment_id: int) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM equipment WHERE id = %s", (equipment_id,))
                conn.commit()

    # ------------------------------------------------------------------
    # Financial Reports (Сводка и смета)
    # ------------------------------------------------------------------
    def get_financial_report(self, site_id: int | None = None) -> list[dict[str, Any]]:
        query = """
            SELECT
                cs.id,
                cs.name,
                cs.address,
                cs.client_name,
                cs.status,
                cs.start_date,
                cs.planned_end_date,
                cs.budget,
                COALESCE(ROUND((SELECT AVG(ws.progress_percent) FROM work_stages ws WHERE ws.site_id = cs.id), 1), 0) AS avg_progress,
                COALESCE((SELECT SUM(ws.stage_cost) FROM work_stages ws WHERE ws.site_id = cs.id), 0) AS stages_cost,
                COALESCE((SELECT SUM(ma.total_cost) FROM material_allocations ma WHERE ma.site_id = cs.id), 0) AS materials_cost,
                (SELECT COUNT(*) FROM employees e WHERE e.site_id = cs.id AND e.status = 'active') AS staff_count,
                (SELECT COUNT(*) FROM equipment eq WHERE eq.site_id = cs.id) AS equipment_count
            FROM construction_sites cs
            WHERE 1=1
        """
        params: list[Any] = []
        if site_id is not None:
            query += " AND cs.id = %s"
            params.append(site_id)

        query += " ORDER BY cs.id ASC"
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                rows = cur.fetchall()

        for row in rows:
            budget = float(row["budget"])
            stages_cost = float(row["stages_cost"])
            materials_cost = float(row["materials_cost"])
            total_spent = stages_cost + materials_cost
            row["budget"] = budget
            row["stages_cost"] = stages_cost
            row["materials_cost"] = materials_cost
            row["total_spent"] = total_spent
            row["remaining_budget"] = budget - total_spent
            row["utilization_percent"] = round((total_spent / budget * 100.0), 1) if budget > 0 else 0.0

        return rows
