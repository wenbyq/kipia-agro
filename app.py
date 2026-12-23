"""Веб-интерфейс СУБД учёта и поверки оборудования КИПиА (АПК)."""

import streamlit as st
from db import fetch_df
from directories import (
    show_departments,
    show_employees,
    show_equipment,
    show_measurements,
    show_parameters,
    show_people,
    show_statuses,
    show_types,
    show_verifications,
)

st.set_page_config(
    page_title="АгроКИП — Учёт оборудования КИПиА",
    layout="wide",
)


def money(val: float) -> str:
    """Форматирует число в рубли: 479 283.07 ₽."""
    return f"{val:,.2f} ₽".replace(",", " ")


def csv_bytes(df) -> bytes:
    """Готовит таблицу в CSV (UTF-8 с BOM) для открытия в Excel."""
    return df.to_csv(index=False).encode("utf-8-sig")


# ============================================================================
# ОТЧЁТЫ И РАСЧЁТНЫЕ МАКРОСЫ
# ============================================================================
def show_summary_report():
    st.subheader("Сводный отчёт по оборудованию КИПиА")

    dep_df = fetch_df("SELECT * FROM v_depreciation")
    ver_df = fetch_df("SELECT * FROM v_verification_schedule")
    year_df = fetch_df(
        """
        SELECT COUNT(*) AS cnt
        FROM verification_histories
        WHERE result = 'Годен'
          AND EXTRACT(YEAR FROM verification_date) = EXTRACT(YEAR FROM CURRENT_DATE)
        """
    )

    total_cost = dep_df["cost"].sum()
    residual_cost = dep_df["residual_cost"].sum()
    keep_pct = (residual_cost / total_cost * 100) if total_cost else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.container(border=True).metric("Всего приборов", f"{len(dep_df)} ед.")
    c2.container(border=True).metric("Балансовая стоимость", money(total_cost))
    c3.container(border=True).metric(
        "Остаточная стоимость",
        money(residual_cost),
        delta=f"{keep_pct:.1f}% ресурса сохранено",
    )
    c4.container(border=True).metric("Поверено в текущем году", f"{int(year_df['cnt'].iloc[0])} ед.")

    with st.container(border=True):
        st.markdown("**Контроль сроков поверки**")
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Просрочено", int((ver_df["verification_state"] == "Просрочено").sum()))
        s2.metric("В этом месяце", int((ver_df["verification_state"] == "В этом месяце").sum()))
        s3.metric("В следующем месяце", int((ver_df["verification_state"] == "В следующем месяце").sum()))
        s4.metric("Передано в ЦСМ", int((ver_df["verification_state"] == "Сейчас на поверке").sum()))

    with st.container(border=True):
        st.markdown("**Состояние парка по статусам**")
        counts = dep_df["status"].value_counts().to_dict()
        b1, b2, b3, b4, _ = st.columns([1.3, 1.2, 1.7, 1.3, 3.5])
        b1.badge(f"В работе: {counts.get('В использовании', 0)}", color="green")
        b2.badge(f"На поверке: {counts.get('На поверке', 0)}", color="blue")
        b3.badge(f"В ремонте: {counts.get('В ремонте', 0)}", color="orange")
        b4.badge(f"Списано: {counts.get('Списано', 0)}", color="red")

    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown("**Распределение по подразделениям**")
        dept_df = fetch_df(
            """
            SELECT department_name AS "Подразделение",
                   equipment_count AS "Кол-во",
                   total_cost AS "Стоимость, ₽",
                   total_residual_cost AS "Остаточная, ₽"
            FROM v_report_by_departments
            """
        )
        st.dataframe(dept_df, hide_index=True)

    with right.container(border=True):
        st.markdown("**Распределение по группам приборов**")
        types_df = fetch_df(
            """
            SELECT type_name AS "Группа КИПиА",
                   equipment_count AS "Кол-во",
                   total_cost AS "Стоимость, ₽",
                   total_residual_cost AS "Остаточная, ₽"
            FROM v_report_by_types
            """
        )
        st.dataframe(types_df, hide_index=True)


def show_depreciation_report():
    head_l, head_r = st.columns([4, 1.3], vertical_alignment="center")
    head_l.subheader("Амортизация, остаточная стоимость и наработка")

    df = fetch_df(
        """
        SELECT id AS "ID",
               model_name AS "Модель",
               manufacturer AS "Производитель",
               measurement_range AS "Измеряемые параметры и диапазоны",
               status AS "Статус",
               TO_CHAR(purchase_date, 'DD.MM.YYYY') AS "Ввод в экспл.",
               cost AS "Стоимость, ₽",
               lifespan_years AS "Срок, лет",
               annual_depreciation AS "Аморт./год, ₽",
               residual_cost AS "Остаточная, ₽",
               wear_percent AS "Износ, %",
               operating_hours AS "Наработка, ч"
        FROM v_depreciation
        ORDER BY id
        """
    )

    with st.container(border=True):
        f1, f2, f3 = st.columns([2, 2, 2])
        sel_maker = f1.selectbox("Производитель", ["Все"] + sorted(df["Производитель"].unique().tolist()))
        sel_status = f2.selectbox("Статус", ["Все"] + sorted(df["Статус"].unique().tolist()))
        if sel_maker != "Все":
            df = df[df["Производитель"] == sel_maker]
        if sel_status != "Все":
            df = df[df["Статус"] == sel_status]
        f3.metric("Остаточная по выборке", money(df["Остаточная, ₽"].sum()))
        st.dataframe(df, hide_index=True)

    head_r.download_button("Скачать CSV", csv_bytes(df), "amortization.csv", "text/csv", width="stretch")


def show_verification_report():
    head_l, head_r = st.columns([4, 1.3], vertical_alignment="center")
    head_l.subheader("Приборы на поверку и остаток ресурса")

    df = fetch_df(
        """
        SELECT id AS "ID",
               serial_number AS "Зав. №",
               model_name AS "Модель",
               manufacturer AS "Производитель",
               department_name AS "Подразделение",
               COALESCE(TO_CHAR(last_verification_date, 'DD.MM.YYYY'), '—') AS "Посл. поверка",
               verification_interval_months AS "МПИ, мес.",
               TO_CHAR(next_verification_date, 'DD.MM.YYYY') AS "След. поверка",
               days_left AS "Остаток дней",
               verification_state AS "Статус поверки"
        FROM v_verification_schedule
        """
    )

    with st.container(border=True):
        mode = st.segmented_control(
            "Фильтр графика:",
            ["Требуют внимания", "Сейчас на поверке", "Все приборы"],
            default="Требуют внимания",
        )
        if mode == "Требуют внимания":
            df = df[df["Статус поверки"].isin(["Просрочено", "Сейчас на поверке", "В этом месяце", "В следующем месяце"])]
        elif mode == "Сейчас на поверке":
            df = df[df["Статус поверки"] == "Сейчас на поверке"]
        st.dataframe(df, hide_index=True)

    head_r.download_button("Скачать CSV", csv_bytes(df), "verifications.csv", "text/csv", width="stretch")


def show_departments_report():
    st.subheader(" Отчёт по подразделениям (местам установки)")
    summary = fetch_df(
        """
        SELECT code AS "Шифр", department_name AS "Подразделение",
               equipment_count AS "Приборов", total_cost AS "Стоимость, ₽",
               total_residual_cost AS "Остаточная, ₽"
        FROM v_report_by_departments
        """
    )
    with st.container(border=True):
        st.dataframe(summary, hide_index=True)
        dept = st.selectbox("Показать оборудование цеха:", summary["Подразделение"].tolist())
        details = fetch_df(
            """
            SELECT serial_number AS "Зав. №", manufacturer AS "Производитель", model_name AS "Модель",
                   employee_name AS "Ответственный", status AS "Статус",
                   cost AS "Стоимость, ₽", residual_cost AS "Остаточная, ₽"
            FROM v_depreciation
            WHERE department_name = %s ORDER BY id
            """,
            (dept,),
        )
        st.dataframe(details, hide_index=True)


def show_employees_report():
    st.subheader("Отчёт по закреплённым лицам")
    summary = fetch_df(
        """
        SELECT id AS "ID", full_name AS "Сотрудник", position AS "Должность",
               department_name AS "Подразделение", equipment_count AS "Приборов",
               total_cost AS "Стоимость, ₽", total_residual_cost AS "Остаточная, ₽"
        FROM v_report_by_employees
        """
    )
    with st.container(border=True):
        st.dataframe(summary, hide_index=True)
        emp_id = st.selectbox(
            "Показать приборы сотрудника:",
            summary["ID"].tolist(),
            format_func=lambda x: summary.loc[summary["ID"] == x, "Сотрудник"].iloc[0],
        )
        details = fetch_df(
            """
            SELECT serial_number AS "Зав. №", manufacturer AS "Производитель", model_name AS "Модель",
                   department_name AS "Подразделение", status AS "Статус",
                   cost AS "Стоимость, ₽", residual_cost AS "Остаточная, ₽"
            FROM v_depreciation
            WHERE employee_id = %s ORDER BY id
            """,
            (int(emp_id),),
        )
        st.dataframe(details, hide_index=True)


# ============================================================================
# БОКОВАЯ НАВИГАЦИЯ (как в веб-админке, без радио-кружков)
# ============================================================================
st.sidebar.markdown("### АгроКИП")
st.sidebar.caption("Учёт и метрология КИПиА")

nav = st.navigation(
    {
        "Справочники": [
            st.Page(show_departments, title="Отделы", url_path="departments"),
            st.Page(show_people, title="Физ. лица", url_path="people"),
            st.Page(show_employees, title="Сотрудники", url_path="employees"),
            st.Page(show_types, title="Типы оборудования", url_path="types"),
            st.Page(show_parameters, title="Измеряемые величины", url_path="parameters"),
            st.Page(show_equipment, title="Оборудование", url_path="equipment"),
            st.Page(show_measurements, title="Каналы и диапазоны", url_path="measurements"),
            st.Page(show_statuses, title="Статусы оборудования", url_path="statuses"),
            st.Page(show_verifications, title="История поверок", url_path="history"),
        ],
        "Отчёты": [
            st.Page(show_summary_report, title="Сводный отчёт", url_path="summary", default=True),
            st.Page(show_depreciation_report, title="Амортизация", url_path="amortization"),
            st.Page(show_verification_report, title="Приборы на поверку", url_path="verifications"),
            st.Page(show_departments_report, title="По подразделениям", url_path="by-departments"),
            st.Page(show_employees_report, title="По сотрудникам", url_path="by-employees"),
        ],
    }
)
nav.run()