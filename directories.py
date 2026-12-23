"""Справочники и журналы базы данных КИПиА (просмотр, поиск, добавление и удаление)."""

from datetime import date

import pandas as pd
import psycopg
import streamlit as st
from db import (
    create_equipment_with_measurements,
    delete_equipment_cascade_safe,
    execute_query,
    fetch_df,
)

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
    """4. Типы оборудования КИПиА (единицы измерения агрегируются из приборов)."""
    df = fetch_df(
        """
        SELECT t.id AS "ID",
               t.name AS "Тип оборудования",
               t.verification_interval_months AS "МПИ, мес.",
               COALESCE(vt.units, '—') AS "Ед. изм. (по приборам)",
               COALESCE(t.description, '') AS "Описание"
        FROM equipment_types t
        LEFT JOIN v_report_by_types vt ON vt.id = t.id
        ORDER BY t.id
        """
    )

    h_title, h_add, h_del = st.columns([5, 1.3, 1.3], vertical_alignment="center")
    h_title.subheader("Типы оборудования")

    with h_add.popover("Добавить", type="primary", width="stretch"):
        with st.form("add_type_form"):
            name = st.text_input("Название типа*")
            mpi = st.number_input("Межповерочный интервал (мес.)*", min_value=1, value=12, step=1)
            desc = st.text_input("Описание")
            if st.form_submit_button("Сохранить", type="primary"):
                if name.strip():
                    execute_query(
                        "INSERT INTO equipment_types (name, verification_interval_months, description) VALUES (%s, %s, %s)",
                        (name.strip(), int(mpi), desc.strip() or None),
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


def show_parameters():
    """5. Справочник измеряемых величин и единиц измерения (measurement_parameters)."""
    df = fetch_df(
        """
        SELECT mp.id AS "ID",
               mp.name AS "Измеряемая величина",
               mp.unit AS "Ед. изм.",
               COUNT(em.id)::int AS "Каналов СИ"
        FROM measurement_parameters mp
        LEFT JOIN equipment_measurements em ON em.parameter_id = mp.id
        GROUP BY mp.id, mp.name, mp.unit
        ORDER BY mp.id
        """
    )

    h_title, h_add, h_del = st.columns([4.4, 1.7, 1.5], vertical_alignment="center")
    h_title.subheader("Измеряемые величины")

    with h_add.popover("Добавить величину", type="primary", width="stretch"):
        with st.form("add_param_form"):
            p_name = st.text_input("Измеряемая величина*", placeholder="Освещённость")
            p_unit = st.text_input("Ед. изм.*", placeholder="лк")
            if st.form_submit_button("Сохранить", type="primary"):
                if not p_name.strip() or not p_unit.strip():
                    st.error("Введите название величины и единицу измерения.")
                else:
                    try:
                        execute_query(
                            "INSERT INTO measurement_parameters (name, unit) VALUES (%s, %s)",
                            (p_name.strip(), p_unit.strip()),
                        )
                        st.rerun()
                    except psycopg.errors.UniqueViolation:
                        st.error("Такая величина с этой единицей измерения уже есть в справочнике.")

    with h_del.popover("Удалить величину", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Величина",
                df["ID"].tolist(),
                format_func=lambda x: (
                    f"#{x} — {df.loc[df['ID'] == x, 'Измеряемая величина'].iloc[0]} "
                    f"({df.loc[df['ID'] == x, 'Ед. изм.'].iloc[0]})"
                ),
                key="del_param",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_param"):
                try:
                    execute_query("DELETE FROM measurement_parameters WHERE id = %s", (int(del_id),))
                    st.rerun()
                except Exception:
                    st.error("Нельзя удалить: эта величина используется в каналах приборов.")

    with st.container(border=True):
        search = st.text_input("Поиск по величине или ед. изм.", placeholder="Температура, мА, Ом...")
        view_df = df
        if search.strip():
            mask = (
                df["Измеряемая величина"].str.contains(search, case=False, na=False)
                | df["Ед. изм."].str.contains(search, case=False, na=False)
            )
            view_df = df[mask]
        st.dataframe(view_df, hide_index=True)


@st.dialog("Добавить прибор КИПиА", width="large")
def _add_equipment_dialog(types_df, params_df, depts_df, emps_df):
    """Диалог добавления прибора с выбором величин из справочника (единицы подставляются по FK)."""
    if params_df.empty:
        st.error("Справочник «Измеряемые величины» пуст. Сначала добавьте хотя бы одну величину.")
        return

    c1, c2 = st.columns(2)
    serial = c1.text_input("Заводской номер*", placeholder="AK-2026-2101", key="dlg_eq_serial")
    model = c2.text_input("Модель прибора*", placeholder="АКИП-2101", key="dlg_eq_model")

    c3, c4 = st.columns(2)
    maker = c3.selectbox(
        "Производитель",
        MANUFACTURERS,
        accept_new_options=True,
        placeholder="Выберите или введите свой",
        key="dlg_eq_maker",
    )
    type_id = c4.selectbox(
        "Тип прибора",
        types_df["id"].tolist(),
        format_func=lambda x: types_df.loc[types_df["id"] == x, "name"].iloc[0],
        key="dlg_eq_type",
    )

    c5, c6, c7, c8 = st.columns(4)
    p_date = c5.date_input("Дата покупки", value=date.today(), key="dlg_eq_date")
    cost = c6.number_input("Стоимость, ₽", min_value=0.0, value=15000.0, step=500.0, key="dlg_eq_cost")
    life = c7.number_input("Срок службы, лет", min_value=1, value=8, step=1, key="dlg_eq_life")
    hours = c8.number_input("Часов/сут", min_value=1.0, max_value=24.0, value=16.0, step=1.0, key="dlg_eq_hours")

    c9, c10 = st.columns(2)
    dept_id = c9.selectbox(
        "Подразделение",
        depts_df["id"].tolist(),
        format_func=lambda x: depts_df.loc[depts_df["id"] == x, "name"].iloc[0],
        key="dlg_eq_dept",
    )
    emp_id = c10.selectbox(
        "Ответственный",
        emps_df["id"].tolist(),
        format_func=lambda x: emps_df.loc[emps_df["id"] == x, "name"].iloc[0],
        key="dlg_eq_emp",
    )

    param_labels = [f"{r['name']} ({r['unit']})" for _, r in params_df.iterrows()]
    label_to_id = {f"{r['name']} ({r['unit']})": int(r["id"]) for _, r in params_df.iterrows()}

    st.markdown("**Измеряемые параметры и диапазоны** *(выберите величину из списка — единица подтянется из справочника)*")
    starter_df = pd.DataFrame(
        [
            {
                "Величина (ед. изм.)": param_labels[0],
                "От": 0.0,
                "До": 100.0,
                "Кл. точности": 0.5,
            }
        ]
    )
    edited_df = st.data_editor(
        starter_df,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key="dlg_eq_metrics",
        column_config={
            "Величина (ед. изм.)": st.column_config.SelectboxColumn(
                "Измеряемая величина*",
                options=param_labels,
                required=True,
                width="large",
            ),
            "От": st.column_config.NumberColumn("От*", format="%.3f"),
            "До": st.column_config.NumberColumn("До*", format="%.3f"),
            "Кл. точности": st.column_config.NumberColumn("Кл. точности", min_value=0.001, format="%.3f"),
        },
    )

    if st.button("Сохранить прибор", type="primary", width="stretch", key="dlg_eq_save"):
        if not serial.strip() or not model.strip() or not (maker and str(maker).strip()):
            st.error("Укажите заводской номер, модель и производителя.")
            return

        measurements = []
        for idx, r in edited_df.iterrows():
            raw_label = r.get("Величина (ед. изм.)")
            p_label = "" if pd.isna(raw_label) else str(raw_label).strip()
            r_min = r.get("От")
            r_max = r.get("До")
            acc = r.get("Кл. точности")

            # Пропускаем полностью пустые добавленные строки
            if not p_label and pd.isna(r_min) and pd.isna(r_max):
                continue
            if not p_label or p_label not in label_to_id or pd.isna(r_min) or pd.isna(r_max):
                st.error(f"Строка {idx + 1}: выберите величину из списка и заполните границы «От»/«До».")
                return
            r_min_f = float(r_min)
            r_max_f = float(r_max)
            if r_min_f > r_max_f:
                st.error(f"Строка {idx + 1}: нижняя граница «От» ({r_min_f}) не может быть больше «До» ({r_max_f}).")
                return
            acc_f = None if pd.isna(acc) else float(acc)
            measurements.append((label_to_id[p_label], r_min_f, r_max_f, acc_f))

        if not measurements:
            st.error("Добавьте хотя бы один измеряемый параметр.")
            return

        create_equipment_with_measurements(
            (serial.strip(), int(type_id), model.strip(), str(maker).strip(),
             p_date, float(cost), int(life), float(hours)),
            measurements,
            (int(dept_id), int(emp_id), p_date),
        )
        st.rerun()


def show_equipment():
    """6. Оборудование КИПиА (сводка всех измеряемых параметров прибора в одной строке)."""
    df = fetch_df(
        """
        SELECT e.id AS "ID", e.serial_number AS "Зав. №", e.manufacturer AS "Производитель",
               e.model_name AS "Модель", t.name AS "Тип прибора",
               COALESCE(em.metrics_count, 0) AS "Каналов",
               COALESCE(em.measurement_summary, 'Не указаны') AS "Измеряемые параметры и диапазоны",
               TO_CHAR(e.purchase_date, 'DD.MM.YYYY') AS "Дата покупки",
               e.cost AS "Стоимость, ₽", e.lifespan_years AS "Срок, лет",
               e.daily_hours AS "Часов/сут"
        FROM equipment e
        JOIN equipment_types t ON e.equipment_type_id = t.id
        LEFT JOIN v_equipment_measurements em ON em.equipment_id = e.id
        ORDER BY e.id
        """
    )
    types_df = fetch_df("SELECT id, name FROM equipment_types ORDER BY id")
    params_df = fetch_df("SELECT id, name, unit FROM measurement_parameters ORDER BY id")
    depts_df = fetch_df("SELECT id, name FROM departments ORDER BY id")
    emps_df = fetch_df(
        "SELECT emp.id, p.last_name || ' ' || p.first_name AS name "
        "FROM employees emp JOIN people p ON emp.person_id = p.id ORDER BY emp.id"
    )

    h_title, h_add, h_edit = st.columns([4.6, 1.4, 1.6], vertical_alignment="center")
    h_title.subheader("Оборудование КИПиА")

    if h_add.button("Добавить", type="primary", width="stretch", key="btn_open_add_eq"):
        _add_equipment_dialog(types_df, params_df, depts_df, emps_df)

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
                    delete_equipment_cascade_safe(int(sel_id))
                    st.rerun()

    with st.container(border=True):
        search = st.text_input("Поиск по модели, заводскому номеру, производителю или параметру")
        view_df = df
        if search.strip():
            mask = (
                df["Модель"].str.contains(search, case=False, na=False)
                | df["Зав. №"].str.contains(search, case=False, na=False)
                | df["Производитель"].str.contains(search, case=False, na=False)
                | df["Измеряемые параметры и диапазоны"].str.contains(search, case=False, na=False)
            )
            view_df = df[mask]
        st.dataframe(view_df, hide_index=True)


def show_measurements():
    """7. Каналы и диапазоны СИ (таблица equipment_measurements)."""
    df = fetch_df(
        """
        SELECT m.id AS "ID",
               e.id AS "ID прибора",
               e.serial_number AS "Зав. №",
               e.model_name AS "Модель",
               mp.name AS "Измеряемая величина",
               m.range_min AS "От",
               m.range_max AS "До",
               mp.unit AS "Ед. изм.",
               m.accuracy_class AS "Кл. точности"
        FROM equipment_measurements m
        JOIN equipment e ON m.equipment_id = e.id
        JOIN measurement_parameters mp ON m.parameter_id = mp.id
        ORDER BY e.id, m.id
        """
    )
    eq_df = fetch_df("SELECT id, serial_number, model_name FROM equipment ORDER BY id")
    params_df = fetch_df("SELECT id, name, unit FROM measurement_parameters ORDER BY id")

    h_title, h_add, h_del = st.columns([4.4, 1.7, 1.5], vertical_alignment="center")
    h_title.subheader("Каналы и диапазоны СИ")

    with h_add.popover("Добавить канал", type="primary", width="stretch"):
        with st.form("add_metric_form"):
            eq_id = st.selectbox(
                "Прибор",
                eq_df["id"].tolist(),
                format_func=lambda x: f"#{x} — {eq_df.loc[eq_df['id'] == x, 'model_name'].iloc[0]}",
            )
            param_id = st.selectbox(
                "Измеряемая величина*",
                params_df["id"].tolist(),
                format_func=lambda x: (
                    f"{params_df.loc[params_df['id'] == x, 'name'].iloc[0]} "
                    f"({params_df.loc[params_df['id'] == x, 'unit'].iloc[0]})"
                ),
            )
            c1, c2 = st.columns(2)
            r_min = c1.number_input("От*", value=0.0, format="%.3f")
            r_max = c2.number_input("До*", value=100.0, format="%.3f")
            acc = st.number_input("Кл. точности", min_value=0.001, value=0.5, format="%.3f")
            if st.form_submit_button("Сохранить", type="primary"):
                if float(r_min) > float(r_max):
                    st.error("Нижняя граница «От» не может быть больше «До».")
                else:
                    execute_query(
                        """
                        INSERT INTO equipment_measurements (
                            equipment_id, parameter_id, range_min, range_max, accuracy_class
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (int(eq_id), int(param_id), float(r_min), float(r_max), float(acc)),
                    )
                    st.rerun()

    with h_del.popover("Удалить канал", width="stretch"):
        if not df.empty:
            del_id = st.selectbox(
                "Канал измерения",
                df["ID"].tolist(),
                format_func=lambda x: (
                    f"#{x} — {df.loc[df['ID'] == x, 'Модель'].iloc[0]}: "
                    f"{df.loc[df['ID'] == x, 'Измеряемая величина'].iloc[0]} "
                    f"({df.loc[df['ID'] == x, 'Ед. изм.'].iloc[0]})"
                ),
                key="del_metric",
            )
            if st.button("Подтвердить удаление", type="primary", key="btn_del_metric"):
                execute_query("DELETE FROM equipment_measurements WHERE id = %s", (int(del_id),))
                st.rerun()

    with st.container(border=True):
        f1, f2 = st.columns([2.2, 2.8])
        eq_opts = ["Все"] + [f"#{r['id']} — {r['model_name']}" for _, r in eq_df.iterrows()]
        sel_eq = f1.selectbox("Фильтр по прибору", eq_opts)
        search = f2.text_input("Поиск по величине или ед. изм.", placeholder="Напряжение, мА, °C...")
        view_df = df.drop(columns=["ID прибора"])
        if sel_eq != "Все":
            target_id = int(sel_eq.split(" ")[0].lstrip("#"))
            view_df = df[df["ID прибора"] == target_id].drop(columns=["ID прибора"])
        if search.strip():
            mask = (
                view_df["Измеряемая величина"].str.contains(search, case=False, na=False)
                | view_df["Ед. изм."].str.contains(search, case=False, na=False)
            )
            view_df = view_df[mask]
        st.dataframe(view_df, hide_index=True)


def show_statuses():
    """8. Статусы и закрепление оборудования."""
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
    """9. История поверок."""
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
