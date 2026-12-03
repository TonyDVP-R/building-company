-- Схема базы данных MySQL 8.0+ для ИС строительной компании «КУТ»
-- Нормализована до 3НФ с внешними ключами и каскадными правилами

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Строительные объекты / ЖК
CREATE TABLE IF NOT EXISTS construction_sites (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    address VARCHAR(255) NOT NULL,
    client_name VARCHAR(150) NOT NULL,
    start_date DATE NOT NULL,
    planned_end_date DATE NOT NULL,
    budget DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    status ENUM('planning', 'building', 'completed', 'suspended') NOT NULL DEFAULT 'planning',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_sites_budget CHECK (budget >= 0),
    INDEX idx_sites_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Сотрудники и прорабы
CREATE TABLE IF NOT EXISTS employees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    role_ru VARCHAR(100) NOT NULL,
    role_ky VARCHAR(100) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    daily_rate DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    site_id INT NULL,
    status ENUM('active', 'on_leave', 'dismissed') NOT NULL DEFAULT 'active',
    CONSTRAINT fk_employees_site
        FOREIGN KEY (site_id) REFERENCES construction_sites(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
    CONSTRAINT chk_employees_rate CHECK (daily_rate >= 0),
    INDEX idx_employees_site (site_id),
    INDEX idx_employees_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Этапы строительных работ
CREATE TABLE IF NOT EXISTS work_stages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    site_id INT NOT NULL,
    stage_name_ru VARCHAR(150) NOT NULL,
    stage_name_ky VARCHAR(150) NOT NULL,
    foreman_id INT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    progress_percent TINYINT UNSIGNED NOT NULL DEFAULT 0,
    stage_cost DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    status ENUM('planned', 'in_progress', 'completed') NOT NULL DEFAULT 'planned',
    CONSTRAINT fk_stages_site
        FOREIGN KEY (site_id) REFERENCES construction_sites(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_stages_foreman
        FOREIGN KEY (foreman_id) REFERENCES employees(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
    CONSTRAINT chk_stages_progress CHECK (progress_percent <= 100),
    CONSTRAINT chk_stages_cost CHECK (stage_cost >= 0),
    INDEX idx_stages_site (site_id),
    INDEX idx_stages_foreman (foreman_id),
    INDEX idx_stages_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Справочник стройматериалов / Центральный склад
CREATE TABLE IF NOT EXISTS materials (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name_ru VARCHAR(150) NOT NULL,
    name_ky VARCHAR(150) NOT NULL,
    unit VARCHAR(20) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    stock_quantity DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    min_stock DECIMAL(12, 2) NOT NULL DEFAULT 10.00,
    CONSTRAINT chk_materials_price CHECK (unit_price >= 0),
    CONSTRAINT chk_materials_stock CHECK (stock_quantity >= 0),
    CONSTRAINT chk_materials_min_stock CHECK (min_stock >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Расход и списание материалов на объекты
CREATE TABLE IF NOT EXISTS material_allocations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    site_id INT NOT NULL,
    material_id INT NOT NULL,
    quantity DECIMAL(12, 2) NOT NULL,
    total_cost DECIMAL(15, 2) NOT NULL,
    allocation_date DATE NOT NULL,
    issued_by VARCHAR(150) NOT NULL,
    CONSTRAINT fk_allocations_site
        FOREIGN KEY (site_id) REFERENCES construction_sites(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_allocations_material
        FOREIGN KEY (material_id) REFERENCES materials(id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    CONSTRAINT chk_alloc_qty CHECK (quantity > 0),
    CONSTRAINT chk_alloc_cost CHECK (total_cost >= 0),
    INDEX idx_allocations_site (site_id),
    INDEX idx_allocations_material (material_id),
    INDEX idx_allocations_date (allocation_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Спецтехника
CREATE TABLE IF NOT EXISTS equipment (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    name_ky VARCHAR(150) NOT NULL DEFAULT '',
    plate_number VARCHAR(40) NOT NULL UNIQUE,
    site_id INT NULL,
    status ENUM('working', 'available', 'maintenance') NOT NULL DEFAULT 'available',
    CONSTRAINT fk_equipment_site
        FOREIGN KEY (site_id) REFERENCES construction_sites(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
    INDEX idx_equipment_site (site_id),
    INDEX idx_equipment_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
