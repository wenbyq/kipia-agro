"""Модуль для подключения Python к базе данных PostgreSQL."""

import os
from decimal import Decimal
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

# Загружаем строку подключения DATABASE_URL из файла .env
load_dotenv(Path(__file__).with_name(".env"))


def get_database_url() -> str:
    """Возвращает строку подключения из локального .env или из Secrets облака Streamlit."""
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    import streamlit as st

    return st.secrets["DATABASE_URL"]


def get_connection():
    """Открывает соединение с PostgreSQL (локально или в облаке)."""
    return psycopg.connect(get_database_url())


def fetch_df(query: str, params=None) -> pd.DataFrame:
    """Выполняет SELECT и возвращает таблицу pandas DataFrame."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
    df = pd.DataFrame(rows, columns=columns)
    return df.map(lambda v: float(v) if isinstance(v, Decimal) else v)


def execute_query(query: str, params=None):
    """Выполняет INSERT / UPDATE / DELETE и сохраняет изменения."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            result = cur.fetchone()[0] if cur.description else None
        conn.commit()
    return result


def create_equipment_with_measurements(eq_params: tuple, measurements: list[tuple], status_params: tuple) -> int:
    """Атомарно создаёт прибор, все его каналы измерения и стартовый статус."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO equipment (
                    serial_number, equipment_type_id, model_name, manufacturer,
                    purchase_date, cost, lifespan_years, daily_hours
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                eq_params,
            )
            new_id = int(cur.fetchone()[0])

            for param_name, r_min, r_max, unit, acc in measurements:
                cur.execute(
                    """
                    INSERT INTO equipment_measurements (
                        equipment_id, parameter_name, range_min, range_max, unit, accuracy_class
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (new_id, param_name, r_min, r_max, unit, acc),
                )

            cur.execute(
                """
                INSERT INTO equipment_statuses (
                    equipment_id, status, department_id, employee_id, assigned_at, comment
                )
                VALUES (%s, 'В использовании', %s, %s, %s, 'Ввод в эксплуатацию')
                """,
                (new_id, *status_params),
            )
        conn.commit()
    return new_id


def delete_equipment_cascade_safe(equipment_id: int):
    """Атомарно удаляет прибор и все его подчинённые записи в порядке FK."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM verification_histories WHERE equipment_id = %s", (equipment_id,))
            cur.execute("DELETE FROM equipment_statuses WHERE equipment_id = %s", (equipment_id,))
            cur.execute("DELETE FROM equipment_measurements WHERE equipment_id = %s", (equipment_id,))
            cur.execute("DELETE FROM equipment WHERE id = %s", (equipment_id,))
        conn.commit()


if __name__ == "__main__":
    df = fetch_df(
        "SELECT id, model_name, cost, residual_cost, wear_percent FROM v_depreciation ORDER BY id"
    )
    print(f"Подключение успешно! Найдено приборов: {len(df)}")
    print(df.to_string(index=False))