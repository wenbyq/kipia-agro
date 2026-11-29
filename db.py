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


if __name__ == "__main__":
    df = fetch_df(
        "SELECT id, model_name, cost, residual_cost, wear_percent FROM v_depreciation ORDER BY id"
    )
    print(f"Подключение успешно! Найдено приборов: {len(df)}")
    print(df.to_string(index=False))