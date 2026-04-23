from pathlib import Path

import pandas as pd


columns = [
    "age", "workclass", "fnlwgt", "education", "education_num",
    "marital_status", "occupation", "relationship", "race", "sex",
    "capital_gain", "capital_loss", "hours_per_week", "native_country",
    "income",
]


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = repo_root / "data" / "Adult Dataset (UCI Official)"

    train_path = data_dir / "adult.data"
    test_path = data_dir / "adult.test"
    output_path = repo_root / "data" / "clean_adult.csv"

    df_train = pd.read_csv(train_path, names=columns, skipinitialspace=True)
    df_test = pd.read_csv(test_path, names=columns, skiprows=1, skipinitialspace=True)

    df_test["income"] = df_test["income"].str.replace(".", "", regex=False)

    df = pd.concat([df_train, df_test], ignore_index=True)
    df = df.replace("?", pd.NA).dropna()

    df.to_csv(output_path, index=False)

    print(f"Done. Clean dataset saved to: {output_path}")
    print(f"Rows: {len(df):,} | Columns: {len(df.columns)}")


if __name__ == "__main__":
    main()
