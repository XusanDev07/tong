"""Daily report faktlari, loyihalar fayli va agentning umri"""
import subprocess
from pathlib import Path

from tong import life, report
from tong.config import Project, read_projects
from tong.when import parse_moment


async def test_report_facts_and_style(tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["commit", "-q", "--allow-empty", "-m", "First"]):
        subprocess.run(["git", "-C", str(main), *args], check=True)
    project = Project("Test", main)
    since = parse_moment("2026-01-01 00:00")  # 0 bo'lmaydi: git `@0` ni goh hozirgi vaqt deb o'qiydi
    known = await report.facts([project, Project("Yo'q", tmp_path / "yoq")], since, [{"kind": "task", "title": "a"}, {"kind": "question", "title": "b"}])
    assert known["commits"] == {"Test": ["First"]} and [t["title"] for t in known["tasks"]] == ["a"]
    assert (await report.facts([project], parse_moment("2100-01-01 00:00"), []))["commits"] == {}
    path = tmp_path / "p.md"
    path.write_text("<!-- izoh -->\nQoida\n- Til: <o'zbekcha>\n")
    assert "<" not in report.style(path) and "Qoida" in report.style(path) and "o'zbekcha" in report.style(path)
    path.write_text("Qoida\n- Til: ruscha")
    assert report.style(path) == "Qoida\n- Til: ruscha"
    path.unlink()
    path.with_suffix(".example.md").write_text("Namuna")
    assert report.style(path) == "Namuna"


def test_projects_file(tmp_path):
    example = Path(__file__).resolve().parents[2] / "projects.example.toml"
    assert read_projects(example)[0].name == "Loyiha"
    old = tmp_path / "eski.toml"
    old.write_text('[[project]]\nkey = "T"\nname = "Tong"\npath = "~/x"\nremote = "origin"\nbranch = "dev"\n')
    assert read_projects(old) == (Project("Tong", Path.home() / "x"),)
    assert read_projects(tmp_path / "yoq.toml") == ()


def test_life(tmp_path):
    lock = life.hold_lock(tmp_path / "l")
    assert lock and life.hold_lock(tmp_path / "l") is None
    lock.close()
    assert life.hold_lock(tmp_path / "l")

    def process(pid, name, parent):
        (tmp_path / str(pid)).mkdir()
        (tmp_path / str(pid) / "stat").write_text(f"{pid} ({name}) S {parent} 1")

    process(10, "bash (x)", 1)
    process(11, "claude", 99)
    assert not life.claude_open(tmp_path, me=99)
    process(12, "claude", 10)
    assert life.claude_open(tmp_path, me=99)
