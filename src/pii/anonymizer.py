# src/pii/anonymizer.py
import hashlib
import random

import pandas as pd
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig
from faker import Faker
from .detector import build_vietnamese_analyzer, detect_pii

fake = Faker("vi_VN")


def _fake_cccd() -> str:
    """Sinh CCCD giả: 12 chữ số."""
    # random (không phải secrets) là đủ ở đây: chỉ sinh dữ liệu giả để thay
    # thế PII, không dùng cho mục đích bảo mật/cryptographic.
    return "".join(str(random.randint(0, 9)) for _ in range(12))  # nosec B311


def _fake_phone() -> str:
    """Sinh SĐT giả đúng định dạng VN: 0[3|5|7|8|9] + 8 chữ số."""
    head = random.choice([3, 5, 7, 8, 9])  # nosec B311
    rest = "".join(str(random.randint(0, 9)) for _ in range(8))  # nosec B311
    return f"0{head}{rest}"


def _mask_keep_first_char(text: str) -> str:
    """Giữ ký tự đầu mỗi từ, che phần còn lại bằng '*'."""
    words = text.split(" ")
    masked_words = [
        w[0] + "*" * (len(w) - 1) if len(w) > 1 else w
        for w in words
    ]
    return " ".join(masked_words)


class MedVietAnonymizer:

    def __init__(self):
        self.analyzer = build_vietnamese_analyzer()
        self.anonymizer = AnonymizerEngine()

    def anonymize_text(self, text: str, strategy: str = "replace") -> str:
        """
        Anonymize text với strategy được chọn.

        Strategies:
        - "mask"    : Nguyen Van A → N****** V** A
        - "replace" : thay bằng fake data (dùng Faker)
        - "hash"    : SHA-256 one-way hash
        - "generalize": chỉ dùng cho tuổi/năm sinh
        """
        results = detect_pii(text, self.analyzer)
        if not results:
            return text

        operators = {}

        if strategy == "replace":
            operators = {
                "PERSON": OperatorConfig("replace",
                          {"new_value": fake.name()}),
                "EMAIL_ADDRESS": OperatorConfig("replace",
                                 {"new_value": fake.email()}),
                "VN_CCCD": OperatorConfig("replace",
                           {"new_value": _fake_cccd()}),
                "VN_PHONE": OperatorConfig("replace",
                            {"new_value": _fake_phone()}),
            }
        elif strategy == "mask":
            # Giữ ký tự đầu mỗi từ, che phần còn lại (vd: Nguyen Van A -> N***** V** A)
            partial_mask = OperatorConfig("custom", {"lambda": _mask_keep_first_char})
            operators = {
                "PERSON": partial_mask,
                "EMAIL_ADDRESS": partial_mask,
                "VN_CCCD": partial_mask,
                "VN_PHONE": partial_mask,
            }
        elif strategy == "hash":
            hash_op = OperatorConfig("hash", {"hash_type": "sha256"})
            operators = {
                "PERSON": hash_op,
                "EMAIL_ADDRESS": hash_op,
                "VN_CCCD": hash_op,
                "VN_PHONE": hash_op,
            }

        anonymized = self.anonymizer.anonymize(
            text=text,
            analyzer_results=results,
            operators=operators
        )
        return anonymized.text

    def anonymize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Anonymize toàn bộ DataFrame.
        - Cột text (ho_ten, dia_chi, email): dùng anonymize_text()
        - Cột cccd, so_dien_thoai: replace trực tiếp bằng fake data
        - Cột benh, ket_qua_xet_nghiem: GIỮ NGUYÊN (cần cho model training)
        - Cột patient_id: GIỮ NGUYÊN (pseudonym đã đủ an toàn)
        """
        df_anon = df.copy()

        for col in ("ho_ten", "dia_chi", "email"):
            if col in df_anon.columns:
                df_anon[col] = df_anon[col].astype(str).apply(
                    lambda v: self.anonymize_text(v, strategy="replace")
                )

        if "cccd" in df_anon.columns:
            df_anon["cccd"] = [_fake_cccd() for _ in range(len(df_anon))]

        if "so_dien_thoai" in df_anon.columns:
            df_anon["so_dien_thoai"] = [_fake_phone() for _ in range(len(df_anon))]

        return df_anon

    def calculate_detection_rate(self, 
                                  original_df: pd.DataFrame,
                                  pii_columns: list) -> float:
        """
        Tính % PII được detect thành công.
        Mục tiêu: > 95%

        Logic: với mỗi ô trong pii_columns,
               kiểm tra xem detect_pii() có tìm thấy ít nhất 1 entity không.
        """
        total = 0
        detected = 0

        for col in pii_columns:
            for value in original_df[col].astype(str):
                total += 1
                results = detect_pii(value, self.analyzer)
                if len(results) > 0:
                    detected += 1

        return detected / total if total > 0 else 0.0
