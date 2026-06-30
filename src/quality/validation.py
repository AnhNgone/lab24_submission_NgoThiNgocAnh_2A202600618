# src/quality/validation.py
import pandas as pd
import great_expectations as gx
from great_expectations.core.expectation_suite import ExpectationSuite

RAW_DATA_PATH = "data/raw/patients_raw.csv"
CSV_DTYPES = {"patient_id": str, "cccd": str, "so_dien_thoai": str}


def build_patient_expectation_suite() -> ExpectationSuite:
    """
    Tạo expectation suite cho anonymized patient data.

    Lưu ý: great_expectations 1.x đã đổi sang Fluent API.
    `context.sources.pandas_default` / `Validator.expect_*()` (bản 0.17-0.18)
    không còn tồn tại — thay bằng `context.data_sources.pandas_default` và
    các class `gx.expectations.Expect*` được add vào ExpectationSuite.
    """
    context = gx.get_context()

    df = pd.read_csv(RAW_DATA_PATH, dtype=CSV_DTYPES)
    batch = context.data_sources.pandas_default.read_dataframe(df)

    suite = ExpectationSuite(name="patient_data_suite")
    suite = context.suites.add(suite)

    # 1. patient_id không được null
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToNotBeNull(column="patient_id")
    )

    # 2. cccd phải có đúng 12 ký tự
    suite.add_expectation(
        gx.expectations.ExpectColumnValueLengthsToEqual(
            column="cccd",
            value=12,
        )
    )

    # 3. ket_qua_xet_nghiem phải trong khoảng [0, 50]
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="ket_qua_xet_nghiem",
            min_value=0,
            max_value=50,
        )
    )

    # 4. benh phải thuộc danh sách hợp lệ
    valid_conditions = ["Tiểu đường", "Huyết áp cao", "Tim mạch", "Khỏe mạnh"]
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeInSet(
            column="benh",
            value_set=valid_conditions,
        )
    )

    # 5. email phải match regex pattern
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToMatchRegex(
            column="email",
            regex=r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$",
        )
    )

    # 6. Không được có duplicate patient_id
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeUnique(column="patient_id")
    )

    # Chạy thử ngay để phát hiện sớm nếu suite không khớp với dữ liệu thật
    validation_result = batch.validate(suite)
    if not validation_result.success:
        failed = [
            r.expectation_config.type
            for r in validation_result.results
            if not r.success
        ]
        raise AssertionError(f"patients_raw.csv không pass expectation suite: {failed}")

    return suite


def validate_anonymized_data(filepath: str) -> dict:
    """
    Validate anonymized data.
    Trả về dict: {"success": bool, "failed_checks": list, "stats": dict}
    """
    df = pd.read_csv(filepath, dtype=CSV_DTYPES)
    results = {
        "success": True,
        "failed_checks": [],
        "stats": {
            "total_rows": len(df),
            "columns": list(df.columns),
        },
    }

    original_df = pd.read_csv(RAW_DATA_PATH, dtype=CSV_DTYPES)

    # Check 1: Không còn CCCD gốc dạng số thuần túy
    # (sau anonymization, cccd phải là fake hoặc masked)
    if "cccd" in df.columns:
        original_cccds = set(original_df["cccd"].astype(str))
        anonymized_cccds = set(df["cccd"].astype(str))
        leaked = original_cccds & anonymized_cccds
        if leaked:
            results["success"] = False
            results["failed_checks"].append(
                f"CCCD gốc vẫn còn xuất hiện trong output ({len(leaked)} giá trị)"
            )

    # Check 2: Không có null values trong các cột quan trọng
    important_columns = ["patient_id", "benh", "ket_qua_xet_nghiem"]
    for col in important_columns:
        if col in df.columns and df[col].isnull().any():
            results["success"] = False
            results["failed_checks"].append(f"Cột '{col}' có giá trị null")

    # Check 3: Số rows phải bằng original
    if len(df) != len(original_df):
        results["success"] = False
        results["failed_checks"].append(
            f"Số dòng không khớp: anonymized={len(df)}, raw={len(original_df)}"
        )

    return results
