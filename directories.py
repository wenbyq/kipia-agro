"""Справочники и журналы базы данных КИПиА (просмотр, поиск, добавление и удаление)."""

from datetime import date

import streamlit as st
from db import execute_query, fetch_df

STATUS_OPTIONS = ["В использовании", "На поверке", "В ремонте", "На складе", "Списано"]
VERIFICATION_RESULTS = ["Годен", "Не годен", "На поверке"]
MANUFACTURERS = [
    "ОВЕН",
    "НПО РИЗУР",
    "Метран",
    "Элемер",
    "Прософт-Системы",
    "Телесистемы",
    "ГлобалТест",
]


def show_departments():
    """1. Отделы и подразделения."""
    df = fetch_df(
        'SELECT id AS "ID", name AS "Название", code AS "Код", address AS "Адрес" '
        "FROM departments ORDER BY id"
    )

    h_title, h_add, h_del = st.columns([5, 1.3, 1.3], vertical_alignment="center")
    h_title.subheader("Отделы и подразделения")

    with h_add.popover("Добавить", type="primary", width="stretch"):
        with st.form("add_dept_form"):
            name = st.text_input("Название подразделения*")
            code = st.text_input("Код", placeholder="SKL-06")
            addr = st.text_input("Адрес")
            if st.form_submit_button("Сохранить", type="primary"):
                if name.strip():
                    execute_query(
                        "INSERT INTO departments (name, code, address) VALUES (%s, %s, %s)",
                        (name.strip(), code.strip() or None, addr.strip() or None),
                    )
                    st.rerun()
                else:
                    st.error("Введите название.")

    with h_del.popover("Удалить", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Выберите отдел",
                df["ID"].tolist(),
                format_func=lambda x: df.loc[df["ID"] == x, "Название"].iloc[0],
                key="del_dept",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_dept"):
                try:
                    execute_query("DELETE FROM departments WHERE id = %s", (int(del_id),))
                    st.rerun()
                except Exception:
                    st.error("Нельзя удалить: к отделу привязаны сотрудники или приборы.")

    with st.container(border=True):
        search = st.text_input("Поиск по названию или коду", placeholder="Элеватор или ELV...")
        view_df = df
        if search.strip():
            mask = (
                df["Название"].str.contains(search, case=False, na=False)
                | df["Код"].fillna("").str.contains(search, case=False, na=False)
            )
            view_df = df[mask]
        st.dataframe(view_df, hide_index=True)


def show_people():
    """2. Физические лица."""
    df = fetch_df(
        """
        SELECT id AS "ID", last_name AS "Фамилия", first_name AS "Имя",
               COALESCE(middle_name, '') AS "Отчество",
               TO_CHAR(birth_date, 'DD.MM.YYYY') AS "Дата рождения",
               COALESCE(phone, '') AS "Телефон",
               COALESCE(email, '') AS "Email"
        FROM people ORDER BY id
        """
    )

    h_title, h_add, h_del = st.columns([5, 1.3, 1.3], vertical_alignment="center")
    h_title.subheader("Физические лица")

    with h_add.popover("Добавить", type="primary", width="stretch"):
        with st.form("add_person_form"):
            ln = st.text_input("Фамилия*")
            fn = st.text_input("Имя*")
            mn = st.text_input("Отчество")
            bd = st.date_input("Дата рождения", value=date(1990, 1, 1), min_value=date(1940, 1, 1))
            ph = st.text_input("Телефон", placeholder="+7-927-...")
            em = st.text_input("Email")
            if st.form_submit_button("Сохранить", type="primary"):
                if ln.strip() and fn.strip():
                    execute_query(
                        """
                        INSERT INTO people (last_name, first_name, middle_name, birth_date, phone, email)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (ln.strip(), fn.strip(), mn.strip() or None, bd, ph.strip() or None, em.strip() or None),
                    )
                    st.rerun()
                else:
                    st.error("Заполните фамилию и имя.")

    with h_del.popover("Удалить", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Выберите физ. лицо",
                df["ID"].tolist(),
                format_func=lambda x: f"{df.loc[df['ID'] == x, 'Фамилия'].iloc[0]} {df.loc[df['ID'] == x, 'Имя'].iloc[0]}",
                key="del_person",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_person"):
                try:
                    execute_query("DELETE FROM people WHERE id = %s", (int(del_id),))
                    st.rerun()
                except Exception:
                    st.error("Нельзя удалить: человек числится в таблице сотрудников.")

    with st.container(border=True):
        search = st.text_input("Поиск по фамилии или телефону")
        view_df = df
        if search.strip():
            mask = (
                df["Фамилия"].str.contains(search, case=False, na=False)
                | df["Телефон"].str.contains(search, case=False, na=False)
            )
            view_df = df[mask]
        st.dataframe(view_df, hide_index=True)


def show_employees():
    """3. Сотрудники."""
    df = fetch_df(
        """
        SELECT emp.id AS "ID",
               p.last_name || ' ' || p.first_name || COALESCE(' ' || p.middle_name, '') AS "ФИО",
               d.name AS "Подразделение",
               emp.position AS "Должность",
               TO_CHAR(emp.hire_date, 'DD.MM.YYYY') AS "Дата приёма"
        FROM employees emp
        JOIN people p      ON emp.person_id = p.id
        JOIN departments d ON emp.department_id = d.id
        ORDER BY emp.id
        """
    )
    people_df = fetch_df("SELECT id, last_name || ' ' || first_name AS name FROM people ORDER BY id")
    depts_df = fetch_df("SELECT id, name FROM departments ORDER BY id")

    h_title, h_add, h_del = st.columns([5, 1.3, 1.3], vertical_alignment="center")
    h_title.subheader("Сотрудники")

    with h_add.popover("Добавить", type="primary", width="stretch"):
        with st.form("add_emp_form"):
            p_id = st.selectbox(
                "Физ. лицо",
                people_df["id"].tolist(),
                format_func=lambda x: people_df.loc[people_df["id"] == x, "name"].iloc[0],
            )
            d_id = st.selectbox(
                "Подразделение",
                depts_df["id"].tolist(),
                format_func=lambda x: depts_df.loc[depts_df["id"] == x, "name"].iloc[0],
            )
            pos = st.text_input("Должность*", placeholder="Инженер КИПиА")
            h_date = st.date_input("Дата приёма", value=date.today())
            if st.form_submit_button("Сохранить", type="primary"):
                if pos.strip():
                    execute_query(
                        "INSERT INTO employees (person_id, department_id, position, hire_date) VALUES (%s, %s, %s, %s)",
                        (int(p_id), int(d_id), pos.strip(), h_date),
                    )
                    st.rerun()
                else:
                    st.error("Укажите должность.")

    with h_del.popover("Удалить", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Выберите сотрудника",
                df["ID"].tolist(),
                format_func=lambda x: df.loc[df["ID"] == x, "ФИО"].iloc[0],
                key="del_emp",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_emp"):
                try:
                    execute_query("DELETE FROM employees WHERE id = %s", (int(del_id),))
                    st.rerun()
                except Exception:
                    st.error("Нельзя удалить: за сотрудником закреплены приборы.")

    with st.container(border=True):
        st.dataframe(df, hide_index=True)


def show_types():
    """4. Типы оборудования КИПиА."""
    df = fetch_df(
        """
        SELECT id AS "ID", name AS "Тип оборудования",
               verification_interval_months AS "МПИ, мес.",
               COALESCE(units, '') AS "Ед. изм.",
               COALESCE(description, '') AS "Описание"
        FROM equipment_types ORDER BY id
        """
    )

    h_title, h_add, h_del = st.columns([5, 1.3, 1.3], vertical_alignment="center")
    h_title.subheader("Типы оборудования")

    with h_add.popover("Добавить", type="primary", width="stretch"):
        with st.form("add_type_form"):
            name = st.text_input("Название типа*")
            mpi = st.number_input("Межповерочный интервал (мес.)*", min_value=1, value=12, step=1)
            units = st.text_input("Единицы измерения", placeholder="°C, %RH")
            desc = st.text_input("Описание")
            if st.form_submit_button("Сохранить", type="primary"):
                if name.strip():
                    execute_query(
                        "INSERT INTO equipment_types (name, verification_interval_months, units, description) VALUES (%s, %s, %s, %s)",
                        (name.strip(), int(mpi), units.strip() or None, desc.strip() or None),
                    )
                    st.rerun()
                else:
                    st.error("Введите название типа.")

    with h_del.popover("Удалить", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Выберите тип",
                df["ID"].tolist(),
                format_func=lambda x: df.loc[df["ID"] == x, "Тип оборудования"].iloc[0],
                key="del_type",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_type"):
                try:
                    execute_query("DELETE FROM equipment_types WHERE id = %s", (int(del_id),))
                    st.rerun()
                except Exception:
                    st.error("Нельзя удалить: к этому типу привязаны приборы.")

    with st.container(border=True):
        st.dataframe(df, hide_index=True)


def show_equipment():
    """5. Оборудование КИПиА."""
    df = fetch_df(
        """
        SELECT e.id AS "ID", e.serial_number AS "Зав. №", e.manufacturer AS "Производитель",
               e.model_name AS "Модель", t.name AS "Тип прибора",
               COALESCE(e.measurement_range, '') AS "Диапазон",
               e.accuracy_class AS "Кл. точности",
               TO_CHAR(e.purchase_date, 'DD.MM.YYYY') AS "Дата покупки",
               e.cost AS "Стоимость, ₽", e.lifespan_years AS "Срок, лет",
               e.daily_hours AS "Часов/сут"
        FROM equipment e
        JOIN equipment_types t ON e.equipment_type_id = t.id
        ORDER BY e.id
        """
    )
    types_df = fetch_df("SELECT id, name FROM equipment_types ORDER BY id")
    depts_df = fetch_df("SELECT id, name FROM departments ORDER BY id")
    emps_df = fetch_df(
        "SELECT emp.id, p.last_name || ' ' || p.first_name AS name "
        "FROM employees emp JOIN people p ON emp.person_id = p.id ORDER BY emp.id"
    )

    h_title, h_add, h_edit = st.columns([4.6, 1.4, 1.6], vertical_alignment="center")
    h_title.subheader("Оборудование КИПиА")

    with h_add.popover("Добавить", type="primary", width="stretch"):
        with st.form("add_eq_form"):
            serial = st.text_input("Заводской номер*", placeholder="OW-2026-0001")
            model = st.text_input("Модель прибора*", placeholder="ОВЕН ДТС035")
            maker = st.selectbox("Производитель", MANUFACTURERS)
            type_id = st.selectbox(
                "Тип прибора",
                types_df["id"].tolist(),
                format_func=lambda x: types_df.loc[types_df["id"] == x, "name"].iloc[0],
            )
            m_range = st.text_input("Диапазон измерений", placeholder="-50...+200 °C")
            c1, c2 = st.columns(2)
            acc = c1.number_input("Класс точности", min_value=0.001, value=0.5, format="%.3f")
            p_date = c2.date_input("Дата покупки", value=date.today())
            cost = c1.number_input("Стоимость, ₽", min_value=0.0, value=15000.0, step=500.0)
            life = c2.number_input("Срок службы, лет", min_value=1, value=8, step=1)
            hours = st.number_input("Наработка часов в сутки", min_value=1.0, max_value=24.0, value=16.0, step=1.0)
            dept_id = c1.selectbox(
                "Подразделение",
                depts_df["id"].tolist(),
                format_func=lambda x: depts_df.loc[depts_df["id"] == x, "name"].iloc[0],
            )
            emp_id = c2.selectbox(
                "Ответственный",
                emps_df["id"].tolist(),
                format_func=lambda x: emps_df.loc[emps_df["id"] == x, "name"].iloc[0],
            )
            if st.form_submit_button("Сохранить прибор", type="primary"):
                if serial.strip() and model.strip():
                    new_id = execute_query(
                        """
                        INSERT INTO equipment (serial_number, equipment_type_id, model_name, manufacturer,
                                               measurement_range, accuracy_class, purchase_date, cost, lifespan_years, daily_hours)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        (serial.strip(), int(type_id), model.strip(), maker, m_range.strip() or None,
                         float(acc), p_date, float(cost), int(life), float(hours)),
                    )
                    execute_query(
                        """
                        INSERT INTO equipment_statuses (equipment_id, status, department_id, employee_id, assigned_at, comment)
                        VALUES (%s, 'В использовании', %s, %s, %s, 'Ввод в эксплуатацию')
                        """,
                        (int(new_id), int(dept_id), int(emp_id), p_date),
                    )
                    st.rerun()
                else:
                    st.error("Укажите заводской номер и модель.")

    with h_edit.popover("Изменить / удалить", width="stretch"):
        if not df.empty:
            sel_id = st.selectbox(
                "Прибор",
                df["ID"].tolist(),
                format_func=lambda x: f"#{x} — {df.loc[df['ID'] == x, 'Модель'].iloc[0]}",
                key="edit_eq_sel",
            )
            row = df[df["ID"] == sel_id].iloc[0]
            with st.form("edit_eq_form"):
                new_cost = st.number_input("Стоимость, ₽", min_value=0.0, value=float(row["Стоимость, ₽"]), step=500.0)
                new_life = st.number_input("Срок службы, лет", min_value=1, value=int(row["Срок, лет"]), step=1)
                new_hours = st.number_input("Часов/сут", min_value=1.0, max_value=24.0, value=float(row["Часов/сут"]), step=1.0)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("Обновить", type="primary"):
                    execute_query(
                        "UPDATE equipment SET cost = %s, lifespan_years = %s, daily_hours = %s WHERE id = %s",
                        (float(new_cost), int(new_life), float(new_hours), int(sel_id)),
                    )
                    st.rerun()
                if b2.form_submit_button("Удалить"):
                    execute_query("DELETE FROM verification_histories WHERE equipment_id = %s", (int(sel_id),))
                    execute_query("DELETE FROM equipment_statuses WHERE equipment_id = %s", (int(sel_id),))
                    execute_query("DELETE FROM equipment WHERE id = %s", (int(sel_id),))
                    st.rerun()

    with st.container(border=True):
        search = st.text_input("Поиск по модели, заводскому номеру или производителю")
        view_df = df
        if search.strip():
            mask = (
                df["Модель"].str.contains(search, case=False, na=False)
                | df["Зав. №"].str.contains(search, case=False, na=False)
                | df["Производитель"].str.contains(search, case=False, na=False)
            )
            view_df = df[mask]
        st.dataframe(view_df, hide_index=True)


def show_statuses():
    """6. Статусы и закрепление оборудования."""
    df = fetch_df(
        """
        SELECT s.id AS "ID", e.serial_number AS "Зав. №", e.model_name AS "Модель",
               s.status AS "Статус", COALESCE(d.name, '—') AS "Подразделение",
               COALESCE(p.last_name || ' ' || p.first_name, '—') AS "Ответственный",
               TO_CHAR(s.assigned_at, 'DD.MM.YYYY') AS "Дата",
               COALESCE(s.comment, '') AS "Комментарий"
        FROM equipment_statuses s
        JOIN equipment e        ON s.equipment_id = e.id
        LEFT JOIN departments d ON s.department_id = d.id
        LEFT JOIN employees emp ON s.employee_id = emp.id
        LEFT JOIN people p      ON emp.person_id = p.id
        ORDER BY s.assigned_at DESC, s.id DESC
        """
    )
    eq_df = fetch_df("SELECT id, model_name FROM equipment ORDER BY id")
    depts_df = fetch_df("SELECT id, name FROM departments ORDER BY id")
    emps_df = fetch_df(
        "SELECT emp.id, p.last_name || ' ' || p.first_name AS name "
        "FROM employees emp JOIN people p ON emp.person_id = p.id ORDER BY emp.id"
    )

    h_title, h_add, h_del = st.columns([4.8, 1.5, 1.3], vertical_alignment="center")
    h_title.subheader("Статусы оборудования")

    with h_add.popover("Изменить статус", type="primary", width="stretch"):
        with st.form("add_status_form"):
            eq_id = st.selectbox(
                "Прибор",
                eq_df["id"].tolist(),
                format_func=lambda x: f"#{x} — {eq_df.loc[eq_df['id'] == x, 'model_name'].iloc[0]}",
            )
            status = st.selectbox("Новый статус", STATUS_OPTIONS)
            dept_id = st.selectbox(
                "Подразделение",
                depts_df["id"].tolist(),
                format_func=lambda x: depts_df.loc[depts_df["id"] == x, "name"].iloc[0],
            )
            emp_id = st.selectbox(
                "Ответственный",
                emps_df["id"].tolist(),
                format_func=lambda x: emps_df.loc[emps_df["id"] == x, "name"].iloc[0],
            )
            assigned = st.date_input("Дата изменения", value=date.today())
            comment = st.text_input("Комментарий")
            if st.form_submit_button("Сохранить", type="primary"):
                execute_query(
                    """
                    INSERT INTO equipment_statuses (equipment_id, status, department_id, employee_id, assigned_at, comment)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (int(eq_id), status, int(dept_id), int(emp_id), assigned, comment.strip() or None),
                )
                st.rerun()

    with h_del.popover("Удалить запись", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Запись истории",
                df["ID"].tolist(),
                format_func=lambda x: f"#{x} — {df.loc[df['ID'] == x, 'Модель'].iloc[0]} ({df.loc[df['ID'] == x, 'Статус'].iloc[0]})",
                key="del_status",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_status"):
                execute_query("DELETE FROM equipment_statuses WHERE id = %s", (int(del_id),))
                st.rerun()

    with st.container(border=True):
        st.dataframe(df, hide_index=True)


def show_verifications():
    """7. История поверок."""
    df = fetch_df(
        """
        SELECT v.id AS "ID", e.serial_number AS "Зав. №", e.model_name AS "Модель",
               TO_CHAR(v.verification_date, 'DD.MM.YYYY') AS "Дата поверки",
               v.result AS "Результат",
               COALESCE(v.certificate_number, '—') AS "№ свидетельства",
               COALESCE(v.verifier_org, '') AS "Организация"
        FROM verification_histories v
        JOIN equipment e ON v.equipment_id = e.id
        ORDER BY v.verification_date DESC, v.id DESC
        """
    )
    eq_df = fetch_df("SELECT id, model_name FROM equipment ORDER BY id")

    h_title, h_add, h_del = st.columns([4.8, 1.5, 1.3], vertical_alignment="center")
    h_title.subheader("История поверок")

    with h_add.popover("Записать поверку", type="primary", width="stretch"):
        with st.form("add_ver_form"):
            eq_id = st.selectbox(
                "Прибор",
                eq_df["id"].tolist(),
                format_func=lambda x: f"#{x} — {eq_df.loc[eq_df['id'] == x, 'model_name'].iloc[0]}",
            )
            v_date = st.date_input("Дата поверки", value=date.today())
            result = st.selectbox("Результат", VERIFICATION_RESULTS)
            cert = st.text_input("Номер свидетельства", placeholder="С-СМ/29-11-2026/00901")
            org = st.text_input("Организация-поверитель", value="ФБУ «Самарский ЦСМ»")
            sync_st = st.checkbox("Обновить текущий статус прибора", value=True)
            if st.form_submit_button("Сохранить", type="primary"):
                execute_query(
                    """
                    INSERT INTO verification_histories (equipment_id, verification_date, result, certificate_number, verifier_org)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (int(eq_id), v_date, result, cert.strip() or None, org.strip() or None),
                )
                if sync_st:
                    mapped = {"Годен": "В использовании", "На поверке": "На поверке", "Не годен": "Списано"}[result]
                    last_st = fetch_df(
                        "SELECT department_id, employee_id FROM v_current_status WHERE equipment_id = %s",
                        (int(eq_id),),
                    )
                    dept = int(last_st["department_id"].iloc[0]) if not last_st.empty else None
                    emp = int(last_st["employee_id"].iloc[0]) if not last_st.empty else None
                    execute_query(
                        """
                        INSERT INTO equipment_statuses (equipment_id, status, department_id, employee_id, assigned_at, comment)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (int(eq_id), mapped, dept, emp, v_date, f"По итогам поверки ({result})"),
                    )
                st.rerun()

    with h_del.popover("Удалить запись", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Запись поверки",
                df["ID"].tolist(),
                format_func=lambda x: f"#{x} — {df.loc[df['ID'] == x, 'Модель'].iloc[0]} ({df.loc[df['ID'] == x, 'Дата поверки'].iloc[0]})",
                key="del_ver",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_ver"):
                execute_query("DELETE FROM verification_histories WHERE id = %s", (int(del_id),))
                st.rerun()

    with st.container(border=True):
        st.dataframe(df, hide_index=True)
