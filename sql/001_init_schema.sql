SET client_encoding = 'UTF8';

-- Схема базы данных для учёта оборудования КИПиА (сельское хозяйство)

-- 1. Подразделения (цеха, участки, лаборатории)
CREATE TABLE departments (
    id      SERIAL PRIMARY KEY,
    name    VARCHAR(100) NOT NULL,
    code    VARCHAR(20),
    address VARCHAR(150)
);

-- 2. Физические лица
CREATE TABLE people (
    id          SERIAL PRIMARY KEY,
    last_name   VARCHAR(50) NOT NULL,
    first_name  VARCHAR(50) NOT NULL,
    middle_name VARCHAR(50),
    birth_date  DATE,
    phone       VARCHAR(20),
    email       VARCHAR(100)
);

-- 3. Сотрудники (связывают человека с подразделением)
CREATE TABLE employees (
    id            SERIAL PRIMARY KEY,
    person_id     INTEGER REFERENCES people(id),
    department_id INTEGER REFERENCES departments(id),
    position      VARCHAR(100),
    hire_date     DATE
);

-- 4. Типы приборов КИПиА (без дублирования единиц измерения)
CREATE TABLE equipment_types (
    id                           SERIAL PRIMARY KEY,
    name                         VARCHAR(100) NOT NULL,
    verification_interval_months INTEGER NOT NULL,
    description                  TEXT
);

-- 5. Справочник измеряемых величин и единиц измерения (строгая 3НФ)
CREATE TABLE measurement_parameters (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(80) NOT NULL,
    unit VARCHAR(20) NOT NULL,
    UNIQUE (name, unit)
);

-- 6. Оборудование (конкретные приборы)
CREATE TABLE equipment (
    id                SERIAL PRIMARY KEY,
    serial_number     VARCHAR(50) NOT NULL,
    equipment_type_id INTEGER REFERENCES equipment_types(id),
    model_name        VARCHAR(120) NOT NULL,
    manufacturer      VARCHAR(100) NOT NULL,
    purchase_date     DATE NOT NULL,
    cost              NUMERIC(12, 2) NOT NULL,
    lifespan_years    INTEGER NOT NULL,
    daily_hours       NUMERIC(4, 1) DEFAULT 16
);

-- 7. Измеряемые параметры и диапазоны приборов (1:M к equipment, ссылка на measurement_parameters)
CREATE TABLE equipment_measurements (
    id             SERIAL PRIMARY KEY,
    equipment_id   INTEGER NOT NULL REFERENCES equipment(id),
    parameter_id   INTEGER NOT NULL REFERENCES measurement_parameters(id),
    range_min      NUMERIC(12, 3) NOT NULL,
    range_max      NUMERIC(12, 3) NOT NULL,
    accuracy_class NUMERIC(6, 3),
    CHECK (range_min <= range_max)
);

-- 8. Статусы и закрепление приборов
CREATE TABLE equipment_statuses (
    id            SERIAL PRIMARY KEY,
    equipment_id  INTEGER REFERENCES equipment(id),
    status        VARCHAR(30) NOT NULL,
    department_id INTEGER REFERENCES departments(id),
    employee_id   INTEGER REFERENCES employees(id),
    assigned_at   DATE,
    comment       TEXT
);

-- 9. История поверок
CREATE TABLE verification_histories (
    id                 SERIAL PRIMARY KEY,
    equipment_id       INTEGER REFERENCES equipment(id),
    verification_date  DATE NOT NULL,
    result             VARCHAR(30) NOT NULL,
    certificate_number VARCHAR(100),
    verifier_org       VARCHAR(150)
);
