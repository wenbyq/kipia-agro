SET client_encoding = 'UTF8';

-- Удаляем старые представления (если есть), чтобы скрипт можно было перезапускать
DROP VIEW IF EXISTS
    v_report_by_types,
    v_report_by_employees,
    v_report_by_departments,
    v_verification_schedule,
    v_depreciation,
    v_equipment_measurements,
    v_last_verification,
    v_current_status
CASCADE;

-- ============================================================================
-- 0. Сводка всех измеряемых параметров прибора в одну строку (STRING_AGG)
-- ============================================================================
CREATE VIEW v_equipment_measurements AS
SELECT
    em.equipment_id,
    COUNT(*)::int AS metrics_count,
    STRING_AGG(
        mp.name || ': ' || TRIM_SCALE(em.range_min)::text || '..'
        || TRIM_SCALE(em.range_max)::text || ' ' || mp.unit
        || COALESCE(' (кл. ' || TRIM_SCALE(em.accuracy_class)::text || ')', ''),
        '; '
        ORDER BY em.id
    ) AS measurement_summary
FROM equipment_measurements em
JOIN measurement_parameters mp ON mp.id = em.parameter_id
GROUP BY em.equipment_id;

-- ============================================================================
-- 1. Актуальный статус каждого прибора (самая свежая запись из журнала статусов)
-- ============================================================================
CREATE VIEW v_current_status AS
SELECT DISTINCT ON (equipment_id)
    equipment_id,
    status,
    department_id,
    employee_id,
    assigned_at,
    comment
FROM equipment_statuses
ORDER BY equipment_id, assigned_at DESC, id DESC;

-- ============================================================================
-- 2. Дата последней успешной поверки ('Годен') для каждого прибора
-- ============================================================================
CREATE VIEW v_last_verification AS
SELECT
    equipment_id,
    MAX(verification_date) AS last_verification_date
FROM verification_histories
WHERE result = 'Годен'
GROUP BY equipment_id;

-- ============================================================================
-- 3. Макрос: расчёт амортизации, остаточной стоимости и наработки часов
-- ============================================================================
CREATE VIEW v_depreciation AS
WITH base AS (
    SELECT
        e.id,
        e.serial_number,
        e.manufacturer,
        e.model_name,
        e.equipment_type_id,
        t.name AS type_name,
        COALESCE(em.metrics_count, 0) AS metrics_count,
        COALESCE(em.measurement_summary, 'Не указаны') AS measurement_range,
        cs.department_id,
        COALESCE(d.name, 'Не закреплён') AS department_name,
        cs.employee_id,
        COALESCE(p.last_name || ' ' || p.first_name, 'Не назначен') AS employee_name,
        COALESCE(cs.status, 'На складе') AS status,
        cs.assigned_at,
        e.purchase_date,
        e.cost,
        e.lifespan_years,
        e.daily_hours,
        GREATEST(
            0,
            (EXTRACT(YEAR FROM AGE(CURRENT_DATE, e.purchase_date)) * 12
             + EXTRACT(MONTH FROM AGE(CURRENT_DATE, e.purchase_date)))::int
        ) AS months_in_use
    FROM equipment e
    JOIN equipment_types t ON e.equipment_type_id = t.id
    LEFT JOIN v_equipment_measurements em ON em.equipment_id = e.id
    LEFT JOIN v_current_status cs ON cs.equipment_id = e.id
    LEFT JOIN departments d       ON cs.department_id = d.id
    LEFT JOIN employees emp       ON cs.employee_id = emp.id
    LEFT JOIN people p            ON emp.person_id = p.id
)
SELECT
    id,
    serial_number,
    manufacturer,
    model_name,
    equipment_type_id,
    type_name,
    metrics_count,
    measurement_range,
    department_id,
    department_name,
    employee_id,
    employee_name,
    status,
    purchase_date,
    cost,
    lifespan_years,
    daily_hours,
    months_in_use,
    ROUND(cost / lifespan_years, 2) AS annual_depreciation,
    LEAST(cost, ROUND((cost / (lifespan_years * 12.0)) * months_in_use, 2)) AS accumulated_depreciation,
    GREATEST(0, ROUND(cost - (cost / (lifespan_years * 12.0)) * months_in_use, 2)) AS residual_cost,
    LEAST(100.0, ROUND((months_in_use / (lifespan_years * 12.0)) * 100, 1)) AS wear_percent,
    ROUND(
        GREATEST(
            0,
            (CASE WHEN status = 'Списано' THEN assigned_at ELSE CURRENT_DATE END - purchase_date)
        ) * daily_hours,
        1
    ) AS operating_hours
FROM base
ORDER BY id;

-- ============================================================================
-- 4. Макрос: график поверок и оставшийся ресурс до следующей поверки
-- ============================================================================
CREATE VIEW v_verification_schedule AS
WITH base AS (
    SELECT
        e.id,
        e.serial_number,
        e.manufacturer,
        e.model_name,
        t.name AS type_name,
        COALESCE(d.name, 'Не закреплён') AS department_name,
        COALESCE(cs.status, 'На складе') AS status,
        lv.last_verification_date,
        t.verification_interval_months,
        (COALESCE(lv.last_verification_date, e.purchase_date)
         + make_interval(months => t.verification_interval_months))::date AS next_verification_date
    FROM equipment e
    JOIN equipment_types t       ON e.equipment_type_id = t.id
    LEFT JOIN v_current_status cs ON cs.equipment_id = e.id
    LEFT JOIN departments d       ON cs.department_id = d.id
    LEFT JOIN v_last_verification lv ON lv.equipment_id = e.id
)
SELECT
    id,
    serial_number,
    manufacturer,
    model_name,
    type_name,
    department_name,
    status,
    last_verification_date,
    verification_interval_months,
    next_verification_date,
    (next_verification_date - CURRENT_DATE) AS days_left,
    CASE
        WHEN status = 'Списано'   THEN 'Списан'
        WHEN status = 'На поверке' THEN 'Сейчас на поверке'
        WHEN next_verification_date < CURRENT_DATE THEN 'Просрочено'
        WHEN DATE_TRUNC('month', next_verification_date) = DATE_TRUNC('month', CURRENT_DATE)
            THEN 'В этом месяце'
        WHEN DATE_TRUNC('month', next_verification_date) = DATE_TRUNC('month', CURRENT_DATE + INTERVAL '1 month')
            THEN 'В следующем месяце'
        ELSE 'В норме'
    END AS verification_state
FROM base
ORDER BY days_left, id;

-- ============================================================================
-- 5. Сводный отчёт по подразделениям (местам установки)
-- ============================================================================
CREATE VIEW v_report_by_departments AS
SELECT
    d.id,
    d.code,
    d.name AS department_name,
    COUNT(vd.id) AS equipment_count,
    COALESCE(SUM(vd.cost), 0) AS total_cost,
    COALESCE(SUM(vd.residual_cost), 0) AS total_residual_cost
FROM departments d
LEFT JOIN v_depreciation vd ON vd.department_id = d.id
GROUP BY d.id, d.code, d.name
ORDER BY total_cost DESC, d.id;

-- ============================================================================
-- 6. Сводный отчёт по закреплённым сотрудникам
-- ============================================================================
CREATE VIEW v_report_by_employees AS
SELECT
    emp.id,
    p.last_name || ' ' || p.first_name || COALESCE(' ' || p.middle_name, '') AS full_name,
    emp.position,
    d.name AS department_name,
    COUNT(vd.id) AS equipment_count,
    COALESCE(SUM(vd.cost), 0) AS total_cost,
    COALESCE(SUM(vd.residual_cost), 0) AS total_residual_cost
FROM employees emp
JOIN people p      ON emp.person_id = p.id
JOIN departments d ON emp.department_id = d.id
LEFT JOIN v_depreciation vd ON vd.employee_id = emp.id
GROUP BY emp.id, p.last_name, p.first_name, p.middle_name, emp.position, d.name
ORDER BY equipment_count DESC, emp.id;

-- ============================================================================
-- 7. Сводный отчёт по группам / типам приборов (единицы выводятся динамически)
-- ============================================================================
CREATE VIEW v_report_by_types AS
WITH type_units AS (
    SELECT
        e.equipment_type_id,
        STRING_AGG(DISTINCT mp.unit, ', ' ORDER BY mp.unit) AS units
    FROM equipment e
    JOIN equipment_measurements em ON em.equipment_id = e.id
    JOIN measurement_parameters mp ON mp.id = em.parameter_id
    GROUP BY e.equipment_type_id
)
SELECT
    t.id,
    t.name AS type_name,
    t.verification_interval_months,
    COALESCE(tu.units, '—') AS units,
    COUNT(vd.id) AS equipment_count,
    COALESCE(SUM(vd.cost), 0) AS total_cost,
    COALESCE(SUM(vd.residual_cost), 0) AS total_residual_cost
FROM equipment_types t
LEFT JOIN type_units tu ON tu.equipment_type_id = t.id
LEFT JOIN v_depreciation vd ON vd.equipment_type_id = t.id
GROUP BY t.id, t.name, t.verification_interval_months, tu.units
ORDER BY equipment_count DESC, t.id;
