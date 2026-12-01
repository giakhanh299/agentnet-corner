"""Tra công cụ theo tầng.

  python nha_may/tai_nguyen.py            # in danh mục theo tầng
  python nha_may/tai_nguyen.py --kiem     # báo file nào trong danh mục bị thiếu

Trong code:  from tai_nguyen import cong_cu;  cong_cu("qc_video_may") -> Path tới bridges/qc_engine.py
"""
from __future__ import annotations

import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DANH_MUC = json.loads((REPO / "nha_may" / "tai_nguyen.json").read_text(encoding="utf-8"))["tang"]


def tat_ca() -> dict[str, tuple[str, str]]:
    """{ten_cong_cu: (tang, duong_dan)}. Tên công cụ là duy nhất trong cả nhà máy."""
    out: dict[str, tuple[str, str]] = {}
    for tang, t in DANH_MUC.items():
        for ten, p in t["cong_cu"].items():
            if ten in out:
                raise ValueError(f"trùng tên công cụ: {ten}")
            out[ten] = (tang, p)
    return out


def cong_cu(ten: str) -> pathlib.Path:
    return REPO / tat_ca()[ten][1]


def thieu() -> list[str]:
    return [f"{tang}/{ten}: {p}" for ten, (tang, p) in tat_ca().items() if not (REPO / p).exists()]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--kiem" in sys.argv:
        ds = thieu()
        print("Đủ hết." if not ds else "Thiếu:\n  " + "\n  ".join(ds))
        sys.exit(1 if ds else 0)
    for tang, t in DANH_MUC.items():
        print(f"\n== {tang} · {t['ten']} ==  ({t['viec']})")
        for ten, p in t["cong_cu"].items():
            print(f"  {ten:<22} {p}")


if __name__ == "__main__":
    main()
