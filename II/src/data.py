"""Загрузка датасетов, инженерия признаков и единые разбиения train/test.

В работе используются два независимых датасета из репозитория UCI:
1. Классификация — Steel Industry Energy Consumption (UCI #851): определение режима
   нагрузки металлургического завода (`Load_Type`: Light / Medium / Maximum).
2. Регрессия — Algerian Forest Fires (UCI #547): прогноз канадского индекса пожарной
   опасности погоды (`FWI`) по метеорологическим наблюдениям и кодам влажности топлива.
"""
import os
from pathlib import Path

# Ограничиваем число потоков Apple Accelerate / OpenBLAS / loky во избежание зависаний и предупреждений на macOS
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
STEEL_PATH = ROOT / "data" / "Steel_industry_data.csv"
FIRES_PATH = ROOT / "data" / "Algerian_forest_fires.csv"

RANDOM_STATE = 42
TEST_SIZE = 0.2

# --- Задача классификации: Steel Industry Energy Consumption ---
TARGET_CLF = "Load_Type"
CLASSES = ["Light_Load", "Medium_Load", "Maximum_Load"]

CLF_BASE_NUM = [
    "Lagging_Current_Reactive.Power_kVarh",
    "Leading_Current_Reactive_Power_kVarh",
    "Lagging_Current_Power_Factor",
    "Leading_Current_Power_Factor",
    "NSM",
]
CLF_CAT = ["WeekStatus", "Day_of_week"]

CLF_TIME_FEATURES = [
    "hour_sin", "hour_cos", "dow_sin", "dow_cos", "month_sin", "month_cos",
    "season", "is_weekend", "is_sunday", "is_holiday",
]
CLF_TREE_TIME_FEATURES = [
    "hour", "dayofweek", "month", "season", "is_weekend", "is_sunday", "is_holiday",
]

# Государственные праздники Южной Кореи в 2018 году + 1 мая (День труда)
KR_HOLIDAYS_2018 = pd.to_datetime([
    "2018-01-01", "2018-02-15", "2018-02-16", "2018-02-17", "2018-03-01",
    "2018-05-01", "2018-05-05", "2018-05-07", "2018-05-22", "2018-06-06",
    "2018-06-13", "2018-08-15", "2018-09-23", "2018-09-24", "2018-09-25",
    "2018-09-26", "2018-10-03", "2018-10-09", "2018-12-25",
])

# --- Задача регрессии: Algerian Forest Fires ---
TARGET_REG = "FWI"

# Исключены Classes (постфактум индикатор пожара), year (константа 2012), day,
# а также промежуточные субиндексы ISI и BUI, из которых FWI вычисляется по прямой формуле.
REG_BASE_NUM = ["Temperature", "RH", "Ws", "Rain", "FFMC", "DMC", "DC", "month"]
REG_CAT = ["region"]

REG_ENG_FEATURES = ["ws_x_ffmc", "dmc_dc_harm", "ffmc_exp"]
REG_FUEL_NUM = ["Ws", "FFMC", "DMC", "DC", "ws_x_ffmc", "dmc_dc_harm", "ffmc_exp"]


def load_steel_raw(path=STEEL_PATH):
    """Читает исходный CSV энергопотребления завода и восстанавливает метку времени.

    Запись «00:00» в конце каждых суток (`NSM == 0`) означает 24:00 текущего дня,
    поэтому к ней прибавляются одни сутки.
    """
    df = pd.read_csv(path)
    ts = pd.to_datetime(df["date"], format="%d/%m/%Y %H:%M")
    ts = ts + pd.to_timedelta((df["NSM"] == 0).astype(int), unit="D")
    df.insert(0, "timestamp", ts)
    return df.drop(columns="date")


def add_clf_features(df):
    """Добавляет циклические и календарные признаки расписания работы завода."""
    df = df.copy()
    ts = df["timestamp"]
    hour = ts.dt.hour + ts.dt.minute / 60.0
    dow = ts.dt.dayofweek
    month = ts.dt.month

    df["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)
    df["dow_sin"] = np.sin(2 * np.pi * dow / 7.0)
    df["dow_cos"] = np.cos(2 * np.pi * dow / 7.0)
    df["month_sin"] = np.sin(2 * np.pi * (month - 1) / 12.0)
    df["month_cos"] = np.cos(2 * np.pi * (month - 1) / 12.0)
    df["is_weekend"] = (dow >= 5).astype(int)
    df["is_sunday"] = (dow == 6).astype(int)
    df["is_holiday"] = ts.dt.normalize().isin(KR_HOLIDAYS_2018).astype(int)

    # Сезоны тарифа KEPCO: зима (ноябрь–февраль) = 0, весна/осень = 1, лето (июнь–август) = 2
    df["hour"] = ts.dt.hour
    df["dayofweek"] = dow
    df["month"] = month
    df["season"] = np.select([month.isin([11, 12, 1, 2]), month.isin([6, 7, 8])], [0, 2], default=1)

    df["day_type"] = np.select(
        [df["is_holiday"] == 1, df["is_sunday"] == 1, df["is_weekend"] == 1],
        ["holiday", "sunday", "saturday"],
        default="workday",
    )
    df["hour_day"] = df["hour"].astype(str) + "_" + df["day_type"]
    return df.reset_index(drop=True)


def load_clf_dataset(path=STEEL_PATH):
    """Возвращает подготовленный датасет классификации со всеми признаками (35 040 строк)."""
    return add_clf_features(load_steel_raw(path))


def clf_train_test_indices(df):
    """Единое разбиение 80/20 для классификации, стратифицированное по Load_Type."""
    idx = np.arange(len(df))
    return train_test_split(
        idx, test_size=TEST_SIZE, random_state=RANDOM_STATE, stratify=df[TARGET_CLF]
    )


def load_fires_raw(path=FIRES_PATH):
    """Читает CSV лесных пожаров Алжира и очищает артефакты форматирования UCI.

    В исходном файле UCI в названиях столбцов есть пробелы, а в одной строке
    (Sidi-Bel Abbes, 14.07.2012) пропущена запятая между DC и ISI (`DC = '14.6 9'`),
    из-за чего столбцы сдвинуты. Эта повреждённая запись удаляется (остаётся 243 строки).
    """
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    valid = pd.to_numeric(df["FWI"], errors="coerce").notna()
    df = df.loc[valid].copy().reset_index(drop=True)
    df["DC"] = df["DC"].astype(float)
    df["FWI"] = df["FWI"].astype(float)
    df["region"] = df["region"].astype(str).str.strip()
    df["Classes"] = df["Classes"].astype(str).str.strip()
    return df


def add_reg_features(df):
    """Добавляет физически мотивированные нелинейные комбинации кодов топлива и ветра.

    * `ws_x_ffmc` — произведение скорости ветра и сухости мелкого горючего материала
      (физический прокси скорости распространения пламени без использования готового ISI);
    * `dmc_dc_harm` — взвешенное гармоническое среднее кодов DMC и DC
      (прокси суммарного запаса доступного топлива в подстилке и гумусе без готового BUI);
    * `ffmc_exp` — экспоненциальная шкала воспламеняемости мелкого горючего материала,
      растягивающая критический диапазон высоких значений `FFMC > 85`.
    """
    df = df.copy()
    df["ws_x_ffmc"] = df["Ws"] * df["FFMC"] / 100.0
    df["dmc_dc_harm"] = (df["DMC"] * df["DC"]) / (df["DMC"] + 0.4 * df["DC"] + 1e-6)
    df["ffmc_exp"] = np.exp((df["FFMC"] - 85.0) / 10.0)
    return df


def load_reg_dataset(path=FIRES_PATH):
    """Возвращает подготовленный датасет регрессии со всеми признаками (243 строки)."""
    return add_reg_features(load_fires_raw(path))


def reg_train_test_indices(df):
    """Единое разбиение 80/20 для регрессии со стратификацией по квантилям FWI."""
    idx = np.arange(len(df))
    bins = pd.qcut(df[TARGET_REG], q=5, labels=False, duplicates="drop")
    return train_test_split(
        idx, test_size=TEST_SIZE, random_state=RANDOM_STATE, stratify=bins
    )
