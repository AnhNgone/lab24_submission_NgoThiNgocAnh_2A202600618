"""
Mô phỏng logic policies/opa_policy.rego bằng Python để test khi chưa cài
được binary OPA thật trên máy (Windows, không có Chocolatey).

QUAN TRỌNG: đây chỉ là bản mô phỏng dùng để kiểm tra logic rule trong lúc
phát triển. Khi có OPA thật, hãy chạy lệnh `opa eval` trong README để xác
nhận file .rego gốc cũng cho kết quả tương tự.
"""


def allow(input_data: dict) -> bool:
    role = input_data.get("user", {}).get("role")
    resource = input_data.get("resource")
    action = input_data.get("action")

    if role == "admin":
        return True

    if role == "ml_engineer" and resource in {"training_data", "model_artifacts"} \
            and action in {"read", "write"}:
        return True

    if role == "data_analyst" and resource == "aggregated_metrics" and action == "read":
        return True

    if role == "data_analyst" and resource == "reports" and action == "write":
        return True

    if role == "intern" and resource == "sandbox_data" and action in {"read", "write"}:
        return True

    return False


def deny_export(input_data: dict) -> bool:
    return (
        input_data.get("data_classification") == "restricted"
        and input_data.get("destination_country") != "VN"
    )


CASES = [
    ("admin doc bat ky thu gi", {"user": {"role": "admin"}, "resource": "patient_data", "action": "delete"}, True),
    ("ml_engineer doc training_data", {"user": {"role": "ml_engineer"}, "resource": "training_data", "action": "read"}, True),
    ("ml_engineer xoa production_data", {"user": {"role": "ml_engineer"}, "resource": "production_data", "action": "delete"}, False),
    ("data_analyst doc aggregated_metrics", {"user": {"role": "data_analyst"}, "resource": "aggregated_metrics", "action": "read"}, True),
    ("data_analyst doc patient_data (raw PII)", {"user": {"role": "data_analyst"}, "resource": "patient_data", "action": "read"}, False),
    ("intern doc sandbox_data", {"user": {"role": "intern"}, "resource": "sandbox_data", "action": "read"}, True),
    ("intern doc training_data (production)", {"user": {"role": "intern"}, "resource": "training_data", "action": "read"}, False),
]

if __name__ == "__main__":
    failed = 0
    for name, inp, expected in CASES:
        result = allow(inp)
        status = "OK" if result == expected else "FAIL"
        if result != expected:
            failed += 1
        print(f"[{status}] {name}: allow={result} (expected={expected})")

    print()
    print(f"data_classification=restricted, destination=US -> deny_export = "
          f"{deny_export({'data_classification': 'restricted', 'destination_country': 'US'})}")

    if failed:
        raise SystemExit(f"{failed} test case(s) FAILED")
    print("\nAll OPA policy logic cases passed.")
