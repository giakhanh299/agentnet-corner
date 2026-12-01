"""Git an toàn cho worker tự chạy. Mọi luật chặn nằm ở đây, worker không có đường nào khác để đụng git.

Luật:
  1. Không bao giờ push main / master / feat/core-shared, không bao giờ --force.
  2. Chỉ push nhánh được cho phép (nhánh trong BAN_GIAM_DOC, feat/nha-may, wf/*).
  3. Thư mục có file đã theo dõi bị sửa mà chưa commit → bỏ qua, không stash, không đụng.
  4. Merge xung đột → hủy merge, báo lỗi. Không tự sửa xung đột.
  5. Test trượt → quay về commit trước khi merge, không push.
  Chế độ thử (that=False): chỉ đọc, trả về "sẽ làm gì".
"""
from __future__ import annotations

import pathlib
import subprocess
from dataclasses import dataclass, field

CAM_PUSH = {"main", "master", "feat/core-shared"}


class GitLoi(RuntimeError):
    pass


@dataclass
class KetQua:
    doi_tuong: str
    ket_qua: str = "ok"  # ok | bo_qua | loi | thu
    chi_tiet: list[str] = field(default_factory=list)

    def ghi(self, s: str) -> None:
        self.chi_tiet.append(s)

    def __str__(self) -> str:
        return f"[{self.ket_qua}] {self.doi_tuong}: " + "; ".join(self.chi_tiet)


def git(thu_muc: pathlib.Path | str, *args: str, kiem: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", str(thu_muc), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if kiem and r.returncode != 0:
        raise GitLoi(f"git {' '.join(args[:3])}: {(r.stderr or r.stdout).strip()[:300]}")
    return r


def sha(thu_muc, ref: str) -> str:
    r = git(thu_muc, "rev-parse", "--verify", "-q", ref, kiem=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def nhanh_hien_tai(thu_muc) -> str:
    return git(thu_muc, "branch", "--show-current").stdout.strip()


def sach(thu_muc) -> bool:
    """Không có file đã theo dõi bị sửa / staged. File chưa theo dõi (output, log) không tính."""
    return git(thu_muc, "status", "--porcelain", "-uno").stdout.strip() == ""


def la_to_tien(thu_muc, a: str, b: str) -> bool:
    return git(thu_muc, "merge-base", "--is-ancestor", a, b, kiem=False).returncode == 0


def dem(thu_muc, tu: str, den: str) -> int:
    r = git(thu_muc, "rev-list", "--count", f"{tu}..{den}", kiem=False)
    return int(r.stdout.strip() or 0) if r.returncode == 0 else 0


def worktree_cua(repo, nhanh: str) -> pathlib.Path | None:
    """Thư mục worktree đang mở nhánh này (nếu có)."""
    out = git(repo, "worktree", "list", "--porcelain").stdout
    thu_muc = None
    for dong in out.splitlines():
        if dong.startswith("worktree "):
            thu_muc = dong[9:].strip()
        elif dong.strip() == f"branch refs/heads/{nhanh}" and thu_muc:
            return pathlib.Path(thu_muc)
    return None


def duoc_push(nhanh: str, cho_phep: set[str]) -> bool:
    if not nhanh or nhanh in CAM_PUSH:
        return False
    return nhanh in cho_phep or nhanh.startswith("wf/")


def chay_test(thu_muc: pathlib.Path, lenh_test: list[list[str]]) -> tuple[bool, str]:
    """Chạy các lệnh test có tồn tại trong thư mục. Lệnh dạng ["python", "-m", "unittest", "discover", "-s", "<thư mục>"]."""
    for lenh in lenh_test:
        if "-s" in lenh and not (thu_muc / lenh[lenh.index("-s") + 1]).exists():
            continue
        r = subprocess.run(lenh, cwd=thu_muc, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            return False, f"test trượt: {' '.join(lenh[-2:])}: {(r.stderr or r.stdout).strip()[-200:]}"
    return True, "test đạt"


def push(thu_muc, nhanh: str, cho_phep: set[str], that: bool, kq: KetQua) -> None:
    goc = f"origin/{nhanh}"
    truoc = dem(thu_muc, goc, "HEAD") if sha(thu_muc, goc) else -1
    if truoc == 0:
        return
    if not duoc_push(nhanh, cho_phep):
        kq.ghi(f"có commit chưa lên GitHub nhưng không được push {nhanh}")
        return
    mo_ta = "nhánh mới" if truoc < 0 else f"{truoc} commit"
    if not that:
        kq.ghi(f"sẽ push {nhanh} ({mo_ta})")
        return
    git(thu_muc, "push", "origin", f"HEAD:refs/heads/{nhanh}")  # không bao giờ --force
    kq.ghi(f"đã push {nhanh} ({mo_ta})")


def cap_nhat_nhanh(thu_muc: pathlib.Path, nhanh: str, nguon: list[str], cho_phep: set[str],
                   lenh_test: list[list[str]], that: bool, fetch: bool = True) -> KetQua:
    """Pull nhánh của mình → merge các nhánh nguồn → test → push. Đúng 5 luật ở đầu file."""
    kq = KetQua(f"{nhanh} @ {thu_muc.name}", "ok" if that else "thu")
    try:
        if not thu_muc.exists():
            kq.ket_qua = "bo_qua"
            kq.ghi("không thấy thư mục")
            return kq
        if nhanh_hien_tai(thu_muc) != nhanh:
            kq.ket_qua = "bo_qua"
            kq.ghi(f"thư mục đang ở nhánh khác ({nhanh_hien_tai(thu_muc)})")
            return kq
        if not sach(thu_muc):
            kq.ket_qua = "bo_qua"
            kq.ghi("có file đang sửa dở, không đụng")
            return kq
        if fetch:
            git(thu_muc, "fetch", "-q", "origin")
        dau = sha(thu_muc, "HEAD")

        goc = f"origin/{nhanh}"
        if sha(thu_muc, goc) and not la_to_tien(thu_muc, goc, "HEAD"):
            if not la_to_tien(thu_muc, "HEAD", goc):
                kq.ket_qua = "loi"
                kq.ghi(f"nhánh trên máy và {goc} đã rẽ hai ngả, cần người xử lý")
                return kq
            n = dem(thu_muc, "HEAD", goc)
            if that:
                git(thu_muc, "merge", "--ff-only", "-q", goc)
                kq.ghi(f"pull {n} commit")
            else:
                kq.ghi(f"sẽ pull {n} commit")

        da_merge = []
        for ng in nguon:
            ref = f"origin/{ng}" if sha(thu_muc, f"origin/{ng}") else ng
            if not sha(thu_muc, ref) or la_to_tien(thu_muc, ref, "HEAD"):
                continue
            n = dem(thu_muc, "HEAD", ref)
            if not that:
                kq.ghi(f"sẽ merge {ng} ({n} commit)")
                continue
            r = git(thu_muc, "merge", "--no-edit", "-q", ref, kiem=False)
            if r.returncode != 0:
                git(thu_muc, "merge", "--abort", kiem=False)
                kq.ket_qua = "loi"
                kq.ghi(f"merge {ng} xung đột, đã hủy merge, cần người xử lý")
                return kq
            da_merge.append(ng)
            kq.ghi(f"merge {ng} ({n} commit)")

        if da_merge:
            dat, ghi_chu = chay_test(thu_muc, lenh_test)
            kq.ghi(ghi_chu)
            if not dat:
                git(thu_muc, "reset", "--hard", "-q", dau)  # thư mục đã sạch từ đầu nên an toàn
                kq.ket_qua = "loi"
                kq.ghi("đã quay về trước khi merge, không push")
                return kq
        push(thu_muc, nhanh, cho_phep, that, kq)
        if not kq.chi_tiet:
            kq.ghi("đã mới nhất")
    except GitLoi as e:
        kq.ket_qua = "loi"
        kq.ghi(str(e))
    return kq


def luu_va_day(thu_muc: pathlib.Path, nhanh: str, duong_dan: list[str], thong_diep: str,
               cho_phep: set[str], that: bool) -> KetQua:
    """Commit đúng các đường dẫn được chỉ định (vd. channels/<slug>/episodes) rồi push."""
    kq = KetQua(f"{nhanh} @ {thu_muc.name}", "ok" if that else "thu")
    try:
        if nhanh_hien_tai(thu_muc) != nhanh:
            kq.ket_qua = "bo_qua"
            kq.ghi("thư mục đang ở nhánh khác")
            return kq
        co = git(thu_muc, "status", "--porcelain", "--", *duong_dan).stdout.strip()
        if co:
            if not that:
                kq.ghi(f"sẽ commit {len(co.splitlines())} file trong {', '.join(duong_dan)}")
            else:
                git(thu_muc, "add", "--", *duong_dan)
                git(thu_muc, "-c", "user.name=NhaMay-Worker", "-c", "user.email=worker@nha-may.local",
                    "commit", "-q", "-m", thong_diep, "--", *duong_dan)
                kq.ghi(f"commit {len(co.splitlines())} file")
        push(thu_muc, nhanh, cho_phep, that, kq)
        if not kq.chi_tiet:
            kq.ghi("không có gì mới")
    except GitLoi as e:
        kq.ket_qua = "loi"
        kq.ghi(str(e))
    return kq
