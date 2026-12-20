"""CI 有效性回归测试：保证构建/测试步骤不会把失败吞成 echo。

运行：python -m pytest -q
可用 CI_FILE 环境变量指向另一份 ci.yml 做修复前后对照。
"""
import os
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
CI = pathlib.Path(os.environ.get("CI_FILE", ROOT / ".github/workflows/ci.yml"))


def _step(name):
    text = CI.read_text(encoding="utf-8")
    blocks = re.split(r"(?=^ +- name:)", text, flags=re.MULTILINE)
    return next(b for b in blocks if b.lstrip().startswith(f"- name: {name}"))


def _run_command(step):
    """取 `run: <cmd>` 的单行命令。"""
    m = re.search(r"^\s+run:\s*(.+)$", step, flags=re.MULTILINE)
    assert m, "步骤缺少 run 命令"
    return m.group(1).strip()


def test_run_tests_does_not_swallow_failures():
    step = _step("Run tests")
    assert "|| echo" not in step, "不能用 || echo 吞掉 pytest 失败"
    assert "continue-on-error" not in step
    assert "pytest" in step


def test_no_step_swallows_failures():
    text = CI.read_text(encoding="utf-8")
    assert "|| echo" not in text
    assert "continue-on-error" not in text


def test_ci_would_fail_on_a_failing_test(tmp_path):
    """在临时目录放一个必然失败的测试，跑 CI 的同一条命令，必须返回非 0。"""
    cmd = _run_command(_step("Run tests"))
    (tmp_path / "test_deliberate_failure.py").write_text(
        "def test_deliberate_failure():\n    assert False, 'intentional'\n",
        encoding="utf-8",
    )
    r = subprocess.run(["bash", "-c", cmd], cwd=tmp_path,
                       capture_output=True, text=True)
    assert r.returncode != 0, (
        f"CI 的 Run tests 对失败测试返回了 0：{cmd!r}\n"
        f"stdout={r.stdout[-400:]}\nstderr={r.stderr[-400:]}"
    )
